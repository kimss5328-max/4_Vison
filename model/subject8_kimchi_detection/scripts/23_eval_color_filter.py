"""
23_eval_color_filter.py
모델이 낸 병해 후보에 '색·대비·질감 점수' 필터를 적용해, 필터 전/후 P·R·F1을 비교한다.

- 필터 기준: 21번 csv(train)로 22번 방식의 합친 점수를 만들고, train 병해의 keep%가 남는 값
- 평가: 고정 평가셋(val), 19번과 같은 방식(예측 conf 1회 → conf 기준별 매칭)
- 다른 클래스 예측은 건드리지 않음
"""
import argparse
import csv
import importlib.util
from pathlib import Path

import cv2
import numpy as np


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parent / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ev = _load("eval_post", "19_eval_postprocess.py")   # list_val_images, load_gt, predict_all, sweep
cc = _load("color_check", "21_color_check.py")      # box_features
cb = _load("color_combo", "22_color_combo.py")      # load, arrays, fit_scaler, score


# ── 1. 필터 기준 만들기 (train csv) ─────────────────────────
def build_filter(csv_path, feats, keep):
    rows = cb.load(csv_path)
    X, y = cb.arrays(rows, "train", feats)
    mu, sd, sign = cb.fit_scaler(X, y)
    thr = float(np.quantile(cb.score(X, mu, sd, sign)[y], 1 - keep))
    return mu, sd, sign, thr


# ── 2. 후보마다 점수 매기기 ─────────────────────────────────
def score_candidates(preds, cls, feats, mu, sd, sign, margin):
    """preds: {이미지경로: [(cls, conf, x1n, y1n, x2n, y2n), ...]} → 대상 클래스 후보에 점수 추가"""
    scored = {}
    for key, boxes in preds.items():
        targets = [b for b in boxes if b[0] == cls]
        out = []
        if targets:
            img = cv2.imread(key)
            H, W = img.shape[:2]
            lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
            L = lab[..., 0].astype(np.float32)
            grad = cv2.magnitude(cv2.Sobel(L, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(L, cv2.CV_32F, 0, 1, ksize=3))
        for b in boxes:
            s = None
            if b[0] == cls:
                x1, y1 = int(max(0, b[2] * W)), int(max(0, b[3] * H))
                x2, y2 = int(min(W, b[4] * W)), int(min(H, b[5] * H))
                if x2 > x1 and y2 > y1:
                    f = cc.box_features(lab, hsv, grad, x1, y1, x2, y2, margin)
                    if f is not None:
                        s = float(cb.score(np.array([[f[k] for k in feats]]), mu, sd, sign)[0])
            out.append((b, s))
        scored[key] = out
    return scored


def apply_filter(scored, thr):
    """점수가 기준값보다 낮은 대상 클래스 후보만 제거 (점수 계산 못 한 후보는 남김)"""
    return {k: [b for b, s in v if s is None or s >= thr] for k, v in scored.items()}


# ── 3. 실행 ─────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="configs/dataset_v4.yaml")
    ap.add_argument("--weights", required=True)
    ap.add_argument("--csv", default="reports/color_check_v4.csv", help="21번 결과")
    ap.add_argument("--feats", default="grad_ratio,d_L,in_H")
    ap.add_argument("--keep", type=float, default=0.9)
    ap.add_argument("--cls", type=int, default=5)
    ap.add_argument("--base-conf", type=float, default=0.5)
    ap.add_argument("--pred-conf", type=float, default=0.05)
    ap.add_argument("--nms-iou", type=float, default=0.7)
    ap.add_argument("--iou-match", type=float, default=0.5)
    ap.add_argument("--imgsz", type=int, default=1920)
    ap.add_argument("--margin", type=int, default=12)
    ap.add_argument("--out", default="reports/color_filter_v4.csv")
    args = ap.parse_args()

    out = Path(args.out)
    if out.exists():
        raise SystemExit(f"[중단] 결과 파일이 이미 있어요(덮어쓰기 방지): {out}")
    if not Path(args.weights).exists():
        raise SystemExit(f"[중단] 가중치 파일이 없어요: {args.weights}")
    feats = args.feats.split(",")

    mu, sd, sign, thr = build_filter(args.csv, feats, args.keep)
    print(f"필터: {' + '.join(feats)} / 기준값 {thr:.3f} (train 병해 {args.keep:.0%} 남김)")

    images, _ = ev.list_val_images(args.data)
    gt = ev.load_gt(images)
    preds = ev.predict_all(args.weights, images, args.pred_conf, args.nms_iou, args.imgsz)
    scored = score_candidates(preds, args.cls, feats, mu, sd, sign, args.margin)
    filtered = apply_filter(scored, thr)

    n_before = sum(1 for v in preds.values() for b in v if b[0] == args.cls)
    n_after = sum(1 for v in filtered.values() for b in v if b[0] == args.cls)
    print(f"병해 후보(conf≥{args.pred_conf}): {n_before}개 → 필터 후 {n_after}개")

    thresholds = [round(args.pred_conf + 0.05 * i, 2)
                  for i in range(int((args.base_conf - args.pred_conf) / 0.05 + 1.5))]
    before = ev.sweep(gt, preds, args.cls, args.base_conf, thresholds, args.iou_match)
    after = ev.sweep(gt, filtered, args.cls, args.base_conf, thresholds, args.iou_match)

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cls_conf", "tp", "fp", "F1", "all_F1", "f_tp", "f_fp", "f_F1", "f_all_F1"])
        for b, a in zip(before, after):
            w.writerow([b["cls_conf"], b["tp"], b["fp"], b["F1"], b["all_F1"], a["tp"], a["fp"], a["F1"], a["all_F1"]])

    print(f"\n{'conf':>5} | {'필터 전 TP':>9} {'FP':>4} {'F1':>6} {'전체F1':>6} | {'필터 후 TP':>9} {'FP':>4} {'F1':>6} {'전체F1':>6}")
    for b, a in zip(before, after):
        print(f"{b['cls_conf']:>5} | {b['tp']:>9} {b['fp']:>4} {b['F1']:>6} {b['all_F1']:>6} | "
              f"{a['tp']:>9} {a['fp']:>4} {a['F1']:>6} {a['all_F1']:>6}")
    print(f"\n저장: {out}")


if __name__ == "__main__":
    main()
    