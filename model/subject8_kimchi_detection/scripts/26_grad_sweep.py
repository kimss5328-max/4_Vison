"""
26_grad_sweep.py
'얼룩(grad_ratio = 박스 안 밝기 변화량 / 주변 밝기 변화량)' 기준값을 조금씩 바꿔 가며

 ① 기준서·등급용: 병해 / 정상 김치 중 몇 %가 기준 이상인지 (21번 csv, train·val)
 ② 보조 기준 효과: YOLO 병해 후보 중 기준 미만을 지웠을 때 TP / FP / F1 (고정 평가셋)

를 표로 만든다. ①은 이미지를 다시 읽지 않음, ②는 예측 1회.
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


# ── ① 기준서용: 21번 csv로 기준값별 비율 ─────────────────────
def grade_table(csv_path, thresholds):
    rows = list(csv.DictReader(Path(csv_path).open(encoding="utf-8")))
    if not rows:
        raise SystemExit("[중단] 21번 csv가 비어 있어요")
    out = []
    for t in thresholds:
        r = {"thr": t}
        for split in ("train", "val"):
            for lab in ("disease", "normal"):
                v = [float(x["grad_ratio"]) for x in rows if x["split"] == split and x["label"] == lab]
                r[f"{split}_{lab}"] = round(sum(g >= t for g in v) / len(v), 3) if v else float("nan")
        out.append(r)
    return out


# ── ② 보조 기준: 후보마다 얼룩 계산 ──────────────────────────
def grad_of_candidates(preds, cls, margin):
    """preds의 대상 클래스 후보에 grad_ratio를 붙임: {key: [(box, grad 또는 None), ...]}"""
    scored = {}
    for key, boxes in preds.items():
        out = []
        if any(b[0] == cls for b in boxes):
            img = cv2.imread(key)
            H, W = img.shape[:2]
            lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
            L = lab[..., 0].astype(np.float32)
            grad = cv2.magnitude(cv2.Sobel(L, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(L, cv2.CV_32F, 0, 1, ksize=3))
        for b in boxes:
            g = None
            if b[0] == cls:
                x1, y1 = int(max(0, b[2] * W)), int(max(0, b[3] * H))
                x2, y2 = int(min(W, b[4] * W)), int(min(H, b[5] * H))
                if x2 > x1 and y2 > y1:
                    f = cc.box_features(lab, hsv, grad, x1, y1, x2, y2, margin)
                    if f is not None:
                        g = float(f["grad_ratio"])
            out.append((b, g))
        scored[key] = out
    return scored


def filter_by(scored, thr):
    """얼룩이 기준 미만인 대상 클래스 후보만 제거 (계산 못 한 후보는 남김)"""
    return {k: [b for b, g in v if g is None or g >= thr] for k, v in scored.items()}


# ── 실행 ────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="configs/dataset_v4.yaml")
    ap.add_argument("--weights", required=True)
    ap.add_argument("--csv", default="reports/color_check_v4.csv", help="21번 결과")
    ap.add_argument("--cls", type=int, default=5)
    ap.add_argument("--cls-conf", type=float, nargs="+", default=[0.30], help="병해 conf (여러 개 가능)")
    ap.add_argument("--base-conf", type=float, default=0.5)
    ap.add_argument("--thr-min", type=float, default=1.00)
    ap.add_argument("--thr-max", type=float, default=1.60)
    ap.add_argument("--thr-step", type=float, default=0.05)
    ap.add_argument("--margin", type=int, default=12)
    ap.add_argument("--imgsz", type=int, default=1920)
    ap.add_argument("--iou-match", type=float, default=0.5)
    ap.add_argument("--out", default="reports/grad_sweep_v4_1.csv")
    args = ap.parse_args()

    out = Path(args.out)
    if out.exists():
        raise SystemExit(f"[중단] 결과 파일이 이미 있어요(덮어쓰기 방지): {out}")
    if not Path(args.weights).exists():
        raise SystemExit(f"[중단] 가중치 파일이 없어요: {args.weights}")
    n = int(round((args.thr_max - args.thr_min) / args.thr_step)) + 1
    thresholds = [round(args.thr_min + args.thr_step * i, 3) for i in range(n)]

    # ①
    grades = grade_table(args.csv, thresholds)
    print("① 기준서용 — 얼룩 기준 이상인 비율 (병해는 높을수록, 정상은 낮을수록 좋음)")
    print(f"{'기준':>5} | {'train 병해':>9} {'train 정상':>9} | {'val 병해':>8} {'val 정상':>8}")
    for r in grades:
        print(f"{r['thr']:>5} | {r['train_disease']:>9.0%} {r['train_normal']:>9.0%} | "
              f"{r['val_disease']:>8.0%} {r['val_normal']:>8.0%}")

    # ②
    images, _ = ev.list_val_images(args.data)
    gt = ev.load_gt(images)
    low = min(args.cls_conf)
    preds = ev.predict_all(args.weights, images, low, 0.7, args.imgsz)
    scored = grad_of_candidates(preds, args.cls, args.margin)

    effect = []
    for c in args.cls_conf:
        base = ev.sweep(gt, preds, args.cls, args.base_conf, [c], args.iou_match)[0]
        effect.append({"cls_conf": c, "thr": "없음", **base})
        for t in thresholds:
            r = ev.sweep(gt, filter_by(scored, t), args.cls, args.base_conf, [c], args.iou_match)[0]
            effect.append({"cls_conf": c, "thr": t, **r})

    print("\n② 보조 기준 효과 — YOLO 병해 후보 중 얼룩 기준 미만 제거 (고정 평가셋)")
    print(f"{'conf':>5} {'기준':>5} | {'TP':>4} {'FP':>4} {'P':>6} {'R':>6} {'F1':>6} | {'전체F1':>6}")
    for r in effect:
        print(f"{r['cls_conf']:>5} {str(r['thr']):>5} | {r['tp']:>4} {r['fp']:>4} {r['P']:>6} {r['R']:>6} {r['F1']:>6} | {r['all_F1']:>6}")

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["part", "cls_conf", "thr", "train_disease", "train_normal", "val_disease", "val_normal",
                    "tp", "fp", "P", "R", "F1", "all_F1"])
        for r in grades:
            w.writerow(["grade", "", r["thr"], r["train_disease"], r["train_normal"], r["val_disease"], r["val_normal"],
                        "", "", "", "", "", ""])
        for r in effect:
            w.writerow(["effect", r["cls_conf"], r["thr"], "", "", "", "",
                        r["tp"], r["fp"], r["P"], r["R"], r["F1"], r["all_F1"]])
    print(f"\n저장: {out}")


if __name__ == "__main__":
    main()