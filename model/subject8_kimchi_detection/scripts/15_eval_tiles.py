"""타일 추론 평가 (원본 이미지 기준으로 공정 비교)
- 원본 Val 이미지를 rows x cols 타일로 잘라 예측 → 원본 좌표로 합침 → 원본 정답과 비교
- rows=1, cols=1 이면 일반 평가와 같은 상황 (스크립트 검증용)
- 데이터·모델은 읽기만 함. 결과는 runs/eval_tiles_<name>/ 에만 저장
- Frozen Test · Bridge Holdout 경로는 받지 않음
"""
import argparse
import csv
import math
import sys
import time
from pathlib import Path
 
import cv2
import numpy as np
 
PROJECT_ROOT = Path(__file__).resolve().parents[1]          # subject8_kimchi_detection
NAMES = ["나뭇잎·종이류", "플라스틱·돌·금속류", "나뭇가지류", "벌레류",
         "고무장갑", "병해·갈변", "파·고추"]
IOUV = np.linspace(0.5, 0.95, 10)      # mAP50-95 계산용 IoU 기준 10단계
EDGE = 2.0                             # 타일 안쪽 경계에 닿았다고 보는 거리(px)
TOUCH_PENALTY = 0.5                    # 경계에 닿은(잘린) 박스는 합칠 때 우선순위를 낮춤
 
 
def parse_args():
    p = argparse.ArgumentParser(description="타일 추론 평가")
    p.add_argument("--model", required=True, help="best.pt 경로")
    p.add_argument("--name", required=True, help="결과 폴더 이름 (runs/eval_tiles_<name>)")
    p.add_argument("--images", default="data/yolo_v3/images/val")
    p.add_argument("--labels", default="data/yolo_v3/labels/val")
    p.add_argument("--rows", type=int, default=2)
    p.add_argument("--cols", type=int, default=2)
    p.add_argument("--overlap", type=float, default=0.2, help="학습 타일과 같은 값")
    p.add_argument("--imgsz", type=int, default=1920)
    p.add_argument("--conf", type=float, default=0.001, help="Ultralytics val 기본값")
    p.add_argument("--max-det", type=int, default=300, help="이미지당 남기는 예측 수 (val 기본값)")
    p.add_argument("--dup-iou", type=float, default=0.5, help="다른 타일의 같은 대상으로 보는 IoU")
    p.add_argument("--frag-cover", type=float, default=0.7, help="잘린 박스가 이 비율 이상 덮이면 제거")
    return p.parse_args()
 
 
def tile_rects(W, H, rows, cols, ov):
    """이미지 크기 → 타일 목록 [(행, 열, x0, y0, 폭, 높이)] (14_build_tiles.py 와 같은 계산)"""
    tw = math.ceil(W / (cols - (cols - 1) * ov))
    th = math.ceil(H / (rows - (rows - 1) * ov))
    xs = [round(c * (W - tw) / (cols - 1)) if cols > 1 else 0 for c in range(cols)]
    ys = [round(r * (H - th) / (rows - 1)) if rows > 1 else 0 for r in range(rows)]
    return [(r, c, xs[c], ys[r], tw, th) for r in range(rows) for c in range(cols)]
 
 
def read_gt(path, W, H):
    """YOLO txt → (박스 [n,4] 원본 픽셀 xyxy, 클래스 [n])"""
    boxes, cls = [], []
    for line in path.read_text().splitlines():
        v = line.split()
        if not v:
            continue
        c, cx, cy, w, h = int(v[0]), *map(float, v[1:5])
        boxes.append([(cx - w / 2) * W, (cy - h / 2) * H, (cx + w / 2) * W, (cy + h / 2) * H])
        cls.append(c)
    return np.array(boxes, dtype=np.float64).reshape(-1, 4), np.array(cls, dtype=np.int64)
 
 
def predict_tiled(model, img, rects, imgsz, conf):
    """타일별 예측 → 원본 좌표 [n, 8] = x1 y1 x2 y2 conf cls 타일번호 경계닿음"""
    H, W = img.shape[:2]
    crops = [np.ascontiguousarray(img[y0:y0 + th, x0:x0 + tw]) for _, _, x0, y0, tw, th in rects]
    results = model.predict(crops, imgsz=imgsz, conf=conf, iou=0.7, max_det=300, verbose=False)
    out = []
    for t, (res, (_, _, x0, y0, tw, th)) in enumerate(zip(results, rects)):
        if len(res.boxes) == 0:
            continue
        xyxy = res.boxes.xyxy.cpu().numpy().astype(np.float64)
        xyxy[:, [0, 2]] += x0
        xyxy[:, [1, 3]] += y0
        touch = (((xyxy[:, 0] - x0 <= EDGE) & (x0 > 0)) |
                 ((x0 + tw - xyxy[:, 2] <= EDGE) & (x0 + tw < W)) |
                 ((xyxy[:, 1] - y0 <= EDGE) & (y0 > 0)) |
                 ((y0 + th - xyxy[:, 3] <= EDGE) & (y0 + th < H)))
        out.append(np.column_stack([xyxy, res.boxes.conf.cpu().numpy(), res.boxes.cls.cpu().numpy(),
                                    np.full(len(xyxy), t), touch]))
    return np.concatenate(out) if out else np.zeros((0, 8))
 
 
def merge_boxes(p, dup_iou, frag_cover):
    """다른 타일에서 같은 대상을 두 번 잡은 예측 정리 (같은 타일 안은 모델 NMS가 이미 처리)
    - 규칙 A: 같은 클래스 · 다른 타일 · IoU ≥ dup_iou → 우선순위 낮은 쪽 제거
    - 규칙 B: 경계에 닿은(잘린) 박스가 다른 타일 박스에 frag_cover 이상 덮임 → 잘린 쪽 제거
    """
    if len(p) == 0:
        return p
    priority = p[:, 4] * np.where(p[:, 7] > 0, TOUCH_PENALTY, 1.0)
    p = p[np.argsort(-priority, kind="stable")]
    area = (p[:, 2] - p[:, 0]) * (p[:, 3] - p[:, 1])
    keep = np.ones(len(p), dtype=bool)
    for i in range(len(p)):
        if not keep[i]:
            continue
        j = np.arange(i + 1, len(p))
        j = j[keep[j] & (p[j, 5] == p[i, 5]) & (p[j, 6] != p[i, 6])]
        if len(j) == 0:
            continue
        iw = np.clip(np.minimum(p[i, 2], p[j, 2]) - np.maximum(p[i, 0], p[j, 0]), 0, None)
        ih = np.clip(np.minimum(p[i, 3], p[j, 3]) - np.maximum(p[i, 1], p[j, 1]), 0, None)
        inter = iw * ih
        iou = inter / (area[i] + area[j] - inter + 1e-9)
        cover = inter / (area[j] + 1e-9)
        drop = (iou >= dup_iou) | ((p[j, 7] > 0) & (cover >= frag_cover))
        keep[j[drop]] = False
    p = p[keep]
    return p[np.argsort(-p[:, 4], kind="stable")]
 
 
def box_iou(a, b):
    """IoU 행렬 [len(a), len(b)]"""
    iw = np.clip(np.minimum(a[:, None, 2], b[None, :, 2]) - np.maximum(a[:, None, 0], b[None, :, 0]), 0, None)
    ih = np.clip(np.minimum(a[:, None, 3], b[None, :, 3]) - np.maximum(a[:, None, 1], b[None, :, 1]), 0, None)
    inter = iw * ih
    area_a = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    area_b = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return inter / (area_a[:, None] + area_b[None, :] - inter + 1e-9)
 
 
def match(pred, gt_boxes, gt_cls):
    """예측마다 IoU 기준 10단계에서 정답과 맞았는지 [n_pred, 10] (Ultralytics val 과 같은 방식)"""
    correct = np.zeros((len(pred), len(IOUV)), dtype=bool)
    if len(pred) == 0 or len(gt_boxes) == 0:
        return correct
    iou = box_iou(gt_boxes, pred[:, :4]) * (gt_cls[:, None] == pred[None, :, 5].astype(np.int64))
    for k, thr in enumerate(IOUV):
        g, d = np.nonzero(iou >= thr)
        if len(g) == 0:
            continue
        m = np.stack([g, d], 1)
        if len(g) > 1:
            m = m[iou[g, d].argsort()[::-1]]                       # IoU 높은 순
            m = m[np.unique(m[:, 1], return_index=True)[1]]        # 예측 하나는 정답 하나에만
            m = m[np.unique(m[:, 0], return_index=True)[1]]        # 정답 하나는 예측 하나에만
        correct[m[:, 1], k] = True
    return correct
 
 
def main():
    args = parse_args()
    img_dir, lbl_dir = PROJECT_ROOT / args.images, PROJECT_ROOT / args.labels
    out = PROJECT_ROOT / "runs" / f"eval_tiles_{args.name}"
 
    # ── 1. 사전 검사 ──
    problems = []
    for d in (img_dir, lbl_dir):
        if not d.is_dir():
            problems.append(f"폴더 없음: {d}")
        if any(k in str(d).lower() for k in ("test", "holdout")):
            problems.append(f"Test · Holdout 경로는 이 스크립트로 평가하지 않음: {d}")
    if not Path(args.model).is_file():
        problems.append(f"모델 없음: {args.model}")
    if out.exists():
        problems.append(f"이미 있음 → {out}")
    if problems:
        sys.exit("중단\n- " + "\n- ".join(problems))
    images = sorted(img_dir.glob("*.jpg"))
    missing = [p.stem for p in images if not (lbl_dir / f"{p.stem}.txt").exists()]
    if not images or missing:
        sys.exit(f"중단: 이미지 {len(images)}장, 라벨 없음 {len(missing)}개 (예: {missing[:3]})")
 
    from ultralytics import YOLO
    from ultralytics.utils.metrics import ap_per_class
    model = YOLO(args.model)
 
    # ── 2. 예측 · 합치기 · 정답과 비교 ──
    tp, conf, pcls, tcls, pred_rows = [], [], [], [], []
    img_count = np.zeros(len(NAMES), dtype=int)
    n_raw = n_merged = 0
    elapsed = 0.0
    for n, p in enumerate(images, 1):
        img = cv2.imread(str(p))
        if img is None:
            sys.exit(f"중단: 이미지를 읽지 못함 → {p}")
        H, W = img.shape[:2]
        gt_boxes, gt_cls = read_gt(lbl_dir / f"{p.stem}.txt", W, H)
        t0 = time.perf_counter()
        raw = predict_tiled(model, img, tile_rects(W, H, args.rows, args.cols, args.overlap), args.imgsz, args.conf)
        pred = merge_boxes(raw, args.dup_iou, args.frag_cover)[:args.max_det]
        elapsed += time.perf_counter() - t0
        n_raw += len(raw)
        n_merged += len(pred)
        tp.append(match(pred, gt_boxes, gt_cls))
        conf.append(pred[:, 4])
        pcls.append(pred[:, 5])
        tcls.append(gt_cls)
        img_count[np.unique(gt_cls)] += 1
        pred_rows += [[p.name, int(b[5]), f"{b[4]:.4f}", *(f"{v:.1f}" for v in b[:4])] for b in pred]
        if n % 20 == 0 or n == len(images):
            print(f"  {n}/{len(images)}장", flush=True)
 
    # ── 3. 지표 계산 (Ultralytics 함수 그대로 사용) ──
    tp, conf, pcls, tcls = (np.concatenate(x) for x in (tp, conf, pcls, tcls))
    res = ap_per_class(tp, conf, pcls, tcls, plot=False)
    P, R, AP, classes = res[2], res[3], res[5], res[6]
    inst = np.bincount(tcls, minlength=len(NAMES))
 
    out.mkdir(parents=True)
    rows = [["all", len(images), int(inst.sum()), P.mean(), R.mean(), AP[:, 0].mean(), AP.mean()]]
    rows += [[NAMES[c], int(img_count[c]), int(inst[c]), P[i], R[i], AP[i, 0], AP[i].mean()]
             for i, c in enumerate(classes)]
    print(f"\n모델: {args.model}\n타일: {args.rows}x{args.cols} (겹침 {args.overlap}) · imgsz {args.imgsz} · conf {args.conf}")
    print(f"{'Class':>14s} {'Images':>7s} {'Inst':>6s} {'P':>7s} {'R':>7s} {'mAP50':>7s} {'mAP50-95':>9s}")
    for r in rows:
        print(f"{r[0]:>14s} {r[1]:7d} {r[2]:6d} {r[3]:7.3f} {r[4]:7.3f} {r[5]:7.3f} {r[6]:9.3f}")
    print(f"예측 수: 합치기 전 {n_raw} → 후 {n_merged} · 이미지당 {elapsed / len(images) * 1000:.0f} ms (예측+합치기)")
 
    with open(out / "metrics.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["class", "images", "instances", "P", "R", "mAP50", "mAP50-95"])
        w.writerows([r[:3] + [f"{v:.4f}" for v in r[3:]] for r in rows])
    with open(out / "preds.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["image", "class_id", "conf", "x1", "y1", "x2", "y2"])
        w.writerows(pred_rows)
    print(f"저장: {out}")
 
 
if __name__ == "__main__":
    main()
 