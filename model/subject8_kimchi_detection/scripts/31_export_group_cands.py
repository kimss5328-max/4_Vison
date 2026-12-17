"""
31_export_group_cands.py — v6 1단계: 병해·갈변 "묶음 박스" 후보 사진 만들기

- train(v4_1s 라벨)과 val(v4.2 평가셋 라벨)의 병해 박스를 박스 하나씩 잘라 사진으로 저장
- 큰 박스부터 번호를 붙임 (묶음은 대개 큰 박스)
- 사람이 '떨어진 얼룩 여러 개를 한 박스로 묶은 것'만 work/group 으로 옮김
  (그대로 두면 '하나'로 봄)
- 원본 이미지·라벨은 읽기만 함, 결과는 --work 폴더에만 씀
- 자르기·노란 사각형 표시는 28번 crop() 을 그대로 씀 (28번 코드는 안 바뀜)
"""
import argparse
import csv
import importlib.util
from pathlib import Path

import cv2


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parent / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ev = _load("eval41", "28_build_eval_v41.py")  # list_images, crop


def collect(split, img_dir, lbl_dir, cls):
    """split 한 개의 cls 박스를 (이미지, 라벨 줄 번호, 좌표) 목록으로"""
    rows = []
    images = ev.list_images(img_dir)
    for img in images:
        lf = Path(lbl_dir) / f"{img.stem}.txt"
        if not lf.exists():
            continue
        for i, line in enumerate(lf.read_text(encoding="utf-8").splitlines()):
            v = line.split()
            if len(v) != 5 or int(float(v[0])) != cls:
                continue
            cx, cy, w, h = map(float, v[1:])
            rows.append({"split": split, "img": img, "line": i,
                         "box": (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)})
    return len(images), rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-images", default="data/yolo_v4_1s/images/train")
    ap.add_argument("--train-labels", default="data/yolo_v4_1s/labels/train")
    ap.add_argument("--val-images", default="data/yolo_v4_eval42/images/val")
    ap.add_argument("--val-labels", default="data/yolo_v4_eval42/labels/val")
    ap.add_argument("--work", default="reports/group_v6")
    ap.add_argument("--cls", type=int, default=5)
    ap.add_argument("--pad-min", type=int, default=150)
    ap.add_argument("--max-side", type=int, default=900)
    a = ap.parse_args()

    work = Path(a.work)
    if work.exists() and any(work.iterdir()):
        raise SystemExit(f"이미 있음: {work} (분류한 결과를 덮어쓰지 않도록 중단, 다시 하려면 --work 를 바꾸세요)")

    rows = []
    for split, idir, ldir in (("train", a.train_images, a.train_labels), ("val", a.val_images, a.val_labels)):
        if not Path(idir).is_dir() or not Path(ldir).is_dir():
            raise SystemExit(f"폴더 없음: {idir} 또는 {ldir}")
        n_img, r = collect(split, idir, ldir, a.cls)
        print(f"{split}: 이미지 {n_img}장 / 클래스 {a.cls} 박스 {len(r)}개")
        if n_img == 0 or not r:
            raise SystemExit(f"{split} 에서 이미지나 박스를 못 찾음 — 경로 확인")
        rows += r

    # 원본 px 크기 계산 후 큰 박스부터
    size = {}
    for r in rows:
        if r["img"] not in size:
            h, w = cv2.imread(str(r["img"])).shape[:2]
            size[r["img"]] = (w, h)
        w, h = size[r["img"]]
        x1, y1, x2, y2 = r["box"]
        r["w"], r["h"] = (x2 - x1) * w, (y2 - y1) * h
    rows.sort(key=lambda r: -(r["w"] * r["h"]))

    (work / "group").mkdir(parents=True)
    out = []
    for n, r in enumerate(rows, 1):
        short = min(r["w"], r["h"])
        fname = f"{n:04d}_{r['split']}_{r['img'].stem}_L{r['line']}_s{short:.0f}.jpg"
        bgr = cv2.imread(str(r["img"]))
        cv2.imwrite(str(work / fname), ev.crop(bgr, r["box"], a.pad_min, a.max_side))
        out.append([fname, r["split"], r["img"].name, r["line"], f"{r['w']:.0f}", f"{r['h']:.0f}", f"{short:.0f}"]
                   + [f"{v:.6f}" for v in r["box"]])
    with open(work / "index.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["file", "split", "image", "line", "w_px", "h_px", "short_px", "x1n", "y1n", "x2n", "y2n"])
        wr.writerows(out)
    print(f"사진 {len(out)}장 → {work} (큰 박스부터)")
    print(f"분류: 떨어진 얼룩 여러 개를 한 박스로 묶은 것만 {work}/group 으로 옮기기 (나머지는 그대로 = 하나)")


if __name__ == "__main__":
    main()
