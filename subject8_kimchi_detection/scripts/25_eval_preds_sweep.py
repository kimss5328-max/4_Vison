"""
25_eval_preds_sweep.py
15번(타일 평가)이 저장한 preds.csv를 읽어, 19번과 같은 방식으로
conf 기준별 병해 TP / FP / F1 표를 만든다. 예측을 다시 하지 않음.

- preds.csv 열: image, class_id, conf, x1, y1, x2, y2 (원본 픽셀 좌표)
- 여러 preds.csv를 주면 나란히 비교
- 정답: dataset yaml의 val (고정 평가셋)
"""
import argparse
import csv
import importlib.util
from pathlib import Path

from PIL import Image

_spec = importlib.util.spec_from_file_location("eval_post", Path(__file__).parent / "19_eval_postprocess.py")
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)   # list_val_images, load_gt, sweep


# ── 1. preds.csv 읽기 → 19번 형식으로 변환 ─────────────────
def load_preds(csv_path, images):
    by_name = {img.name: img for img in images}
    sizes = {}
    preds = {str(img): [] for img in images}
    missing = set()
    for r in csv.DictReader(Path(csv_path).open(encoding="utf-8")):
        img = by_name.get(r["image"])
        if img is None:
            missing.add(r["image"])
            continue
        if img not in sizes:
            sizes[img] = Image.open(img).size
        W, H = sizes[img]
        preds[str(img)].append((int(r["class_id"]), float(r["conf"]),
                                float(r["x1"]) / W, float(r["y1"]) / H,
                                float(r["x2"]) / W, float(r["y2"]) / H))
    if missing:
        print(f"[주의] 평가셋에 없는 이미지 {len(missing)}장은 건너뜀 (예: {sorted(missing)[0]})")
    return preds


# ── 2. 실행 ─────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preds", nargs="+", required=True, help="15번 결과 preds.csv (여러 개 가능)")
    ap.add_argument("--data", default="configs/dataset_v4.yaml")
    ap.add_argument("--cls", type=int, default=5)
    ap.add_argument("--base-conf", type=float, default=0.5)
    ap.add_argument("--min-conf", type=float, default=0.05)
    ap.add_argument("--iou-match", type=float, default=0.5)
    ap.add_argument("--out", default="reports/preds_sweep.csv")
    args = ap.parse_args()

    out = Path(args.out)
    if out.exists():
        raise SystemExit(f"[중단] 결과 파일이 이미 있어요(덮어쓰기 방지): {out}")

    images, _ = ev.list_val_images(args.data)
    gt = ev.load_gt(images)
    n_cls = sum(1 for b in gt.values() for g in b if g[0] == args.cls)
    print(f"평가 이미지 {len(images)}장 / 클래스 {args.cls} 정답 박스 {n_cls}개")

    thresholds = [round(args.min_conf + 0.05 * i, 2)
                  for i in range(int((args.base_conf - args.min_conf) / 0.05 + 1.5))]
    names, results = [], []
    for p in args.preds:
        names.append(Path(p).parent.name.replace("eval_tiles_", ""))
        preds = load_preds(p, images)
        results.append(ev.sweep(gt, preds, args.cls, args.base_conf, thresholds, args.iou_match))

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["model", "cls_conf", "tp", "fp", "fn", "P", "R", "F1", "all_F1"])
        for n, rows in zip(names, results):
            for r in rows:
                w.writerow([n, r["cls_conf"], r["tp"], r["fp"], r["fn"], r["P"], r["R"], r["F1"], r["all_F1"]])

    head = f"{'conf':>5} | " + " | ".join(f"{n[:22]:>22}" for n in names)
    print("\n" + head)
    print(f"{'':>5} | " + " | ".join(f"{'TP':>4} {'FP':>4} {'R':>5} {'F1':>5}" + " " * 3 for _ in names))
    for i, t in enumerate(thresholds):
        cells = [f"{rs[i]['tp']:>4} {rs[i]['fp']:>4} {rs[i]['R']:>5} {rs[i]['F1']:>5}   " for rs in results]
        print(f"{t:>5} | " + " | ".join(cells))
    print(f"\n저장: {out}")


if __name__ == "__main__":
    main()