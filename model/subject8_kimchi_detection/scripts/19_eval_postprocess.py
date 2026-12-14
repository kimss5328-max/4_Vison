"""
19_eval_postprocess.py
학습 없이 '병해(특정 클래스)만 conf 기준 낮추기' 효과를 확인하는 스크립트.

- 고정 평가셋(dataset yaml의 val)에 대해 낮은 conf로 1회만 예측
- 대상 클래스 기준값만 바꿔가며 P / R / F1 계산 (다른 클래스는 기본값 고정)
- 결과를 CSV로 저장하고 표로 출력
"""
import argparse
import csv
from pathlib import Path

import yaml
from ultralytics import YOLO

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}


# ── 1. 평가 이미지 목록 만들기 ──────────────────────────────
def list_val_images(data_yaml):
    cfg = yaml.safe_load(Path(data_yaml).read_text(encoding="utf-8"))
    root = Path(cfg.get("path", Path(data_yaml).parent))
    if not root.is_absolute():
        root = (Path(data_yaml).parent / root).resolve()
    val = cfg["val"]
    vals = val if isinstance(val, list) else [val]

    images = []
    for v in vals:
        p = Path(v)
        if not p.is_absolute():
            p = root / p
        if p.is_dir():
            images += [f for f in sorted(p.rglob("*")) if f.suffix.lower() in IMG_EXT]
        elif p.suffix == ".txt":
            for line in p.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    f = Path(line)
                    images.append(f if f.is_absolute() else (root / f))
        else:
            raise SystemExit(f"[중단] val 경로를 찾을 수 없어요: {p}")
    if not images:
        raise SystemExit("[중단] val 이미지가 0장이에요")
    return images, cfg.get("names", {})


# ── 2. 정답(GT) 읽기 ───────────────────────────────────────
def label_path(img):
    s = str(img)
    i = s.rfind("/images/")
    if i == -1:
        raise SystemExit(f"[중단] 경로에 /images/ 가 없어요: {img}")
    return Path(s[:i] + "/labels/" + s[i + 8:]).with_suffix(".txt")


def load_gt(images):
    gt = {}
    for img in images:
        boxes = []
        lp = label_path(img)
        if lp.exists():
            for line in lp.read_text(encoding="utf-8").splitlines():
                parts = line.split()
                if len(parts) < 5:
                    continue
                c = int(float(parts[0]))
                x, y, w, h = map(float, parts[1:5])
                boxes.append((c, x - w / 2, y - h / 2, x + w / 2, y + h / 2))
        gt[str(img)] = boxes
    return gt


# ── 3. 예측 1회 (낮은 conf로) ─────────────────────────────
def predict_all(weights, images, conf, nms_iou, imgsz):
    model = YOLO(weights)
    preds = {}
    for img in images:
        r = model.predict(source=str(img), conf=conf, iou=nms_iou, imgsz=imgsz,
                          batch=1, verbose=False)[0]
        boxes = []
        for xyxy, c, s in zip(r.boxes.xyxyn.tolist(), r.boxes.cls.tolist(), r.boxes.conf.tolist()):
            boxes.append((int(c), float(s), *xyxy))
        preds[str(img)] = boxes
    return preds


# ── 4. 박스 맞추기 (IoU) ───────────────────────────────────
def iou(a, b):
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def match(gt, preds, thr_of, iou_match):
    """클래스별 TP/FP/FN 집계. thr_of(cls) = 그 클래스의 conf 기준값"""
    stat = {}
    for key, g_boxes in gt.items():
        p_boxes = [p for p in preds.get(key, []) if p[1] >= thr_of(p[0])]
        p_boxes.sort(key=lambda p: -p[1])
        used = [False] * len(g_boxes)
        for c, s, *pb in p_boxes:
            best, best_j = 0.0, -1
            for j, (gc, *gb) in enumerate(g_boxes):
                if used[j] or gc != c:
                    continue
                v = iou(pb, gb)
                if v > best:
                    best, best_j = v, j
            st = stat.setdefault(c, [0, 0, 0])
            if best >= iou_match:
                used[best_j] = True
                st[0] += 1
            else:
                st[1] += 1
        for j, (gc, *_) in enumerate(g_boxes):
            if not used[j]:
                stat.setdefault(gc, [0, 0, 0])[2] += 1
    return stat


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


# ── 5. 기준값 바꿔가며 계산 ───────────────────────────────
def sweep(gt, preds, cls, base_conf, thresholds, iou_match):
    rows = []
    for t in thresholds:
        stat = match(gt, preds, lambda c: t if c == cls else base_conf, iou_match)
        tp, fp, fn = stat.get(cls, [0, 0, 0])
        p, r, f = prf(tp, fp, fn)
        atp = sum(v[0] for v in stat.values())
        afp = sum(v[1] for v in stat.values())
        afn = sum(v[2] for v in stat.values())
        ap, ar, af = prf(atp, afp, afn)
        rows.append({"cls_conf": t, "tp": tp, "fp": fp, "fn": fn,
                     "P": round(p, 3), "R": round(r, 3), "F1": round(f, 3),
                     "all_P": round(ap, 3), "all_R": round(ar, 3), "all_F1": round(af, 3)})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="configs/dataset_v4.yaml")
    ap.add_argument("--weights", required=True)
    ap.add_argument("--cls", type=int, default=5)
    ap.add_argument("--base-conf", type=float, default=0.5)
    ap.add_argument("--pred-conf", type=float, default=0.05)
    ap.add_argument("--nms-iou", type=float, default=0.7)
    ap.add_argument("--iou-match", type=float, default=0.5)
    ap.add_argument("--imgsz", type=int, default=1920)
    ap.add_argument("--out", default="reports/postprocess_v4.csv")
    args = ap.parse_args()

    if not Path(args.weights).exists():
        raise SystemExit(f"[중단] 가중치 파일이 없어요: {args.weights}")
    out = Path(args.out)
    if out.exists():
        raise SystemExit(f"[중단] 결과 파일이 이미 있어요(덮어쓰기 방지): {out}")

    images, names = list_val_images(args.data)
    gt = load_gt(images)
    n_cls = sum(1 for b in gt.values() for g in b if g[0] == args.cls)
    print(f"평가 이미지 {len(images)}장 / 클래스 {args.cls}({names.get(args.cls, '?')}) 정답 박스 {n_cls}개")

    preds = predict_all(args.weights, images, args.pred_conf, args.nms_iou, args.imgsz)

    thresholds = [round(args.pred_conf + 0.05 * i, 2) for i in range(int((args.base_conf - args.pred_conf) / 0.05 + 1.5))]
    rows = sweep(gt, preds, args.cls, args.base_conf, thresholds, args.iou_match)

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"\n{'conf':>5} {'TP':>4} {'FP':>4} {'FN':>4} {'P':>6} {'R':>6} {'F1':>6} | {'전체P':>6} {'전체R':>6} {'전체F1':>6}")
    for r in rows:
        print(f"{r['cls_conf']:>5} {r['tp']:>4} {r['fp']:>4} {r['fn']:>4} {r['P']:>6} {r['R']:>6} {r['F1']:>6} | "
              f"{r['all_P']:>6} {r['all_R']:>6} {r['all_F1']:>6}")
    print(f"\n저장: {out}")


if __name__ == "__main__":
    main()
