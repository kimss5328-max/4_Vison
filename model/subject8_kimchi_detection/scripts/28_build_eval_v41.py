"""
28_build_eval_v41.py — v4.1 평가셋(빠진 병해·갈변 보완) 만들기

export : 여러 모델로 v4 val을 예측해, 정답과 안 겹치는 병해 후보를 박스 하나씩 잘라 저장
         → 사람이 work/real 또는 work/not 폴더로 옮겨 분류 (애매하면 그대로 두면 제외)
apply  : work/real 에 있는 후보만 v4 val 라벨에 "추가"해 새 평가셋 폴더를 만듦
         (기존 v4 라벨·기존 평가셋은 바뀌지 않음, 이미지는 하드링크)
"""
import argparse
import csv
import hashlib
import os
import shutil
from pathlib import Path

import cv2
import yaml

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
DEFAULT_WEIGHTS = [
    "runs/baseline_v4/weights/best.pt",
    "runs/baseline_v4_1/weights/best.pt",
    "runs/baseline_v4_1s/weights/best.pt",
]


# ---------- 공통 ----------
def list_images(img_dir):
    return sorted(p for p in Path(img_dir).iterdir() if p.suffix.lower() in IMG_EXT)


def read_boxes(label_file, cls):
    """YOLO 라벨에서 cls 박스만 (x1, y1, x2, y2) 정규화 좌표로 반환"""
    boxes = []
    if not label_file.exists():
        return boxes
    for line in label_file.read_text(encoding="utf-8").splitlines():
        v = line.split()
        if len(v) != 5 or int(float(v[0])) != cls:
            continue
        cx, cy, w, h = map(float, v[1:])
        boxes.append((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2))
    return boxes


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


# ---------- export ----------
def collect_cands(weights, images, labels_dir, cls, conf, iou_gt, imgsz):
    """모델별 예측 중 정답과 안 겹치는 cls 박스를 모으고, 모델끼리 겹치는 건 하나로 합침"""
    from ultralytics import YOLO

    cands = {}  # 이미지 경로 -> [{"box", "conf", "models"}]
    for w in weights:
        name = Path(w).parent.parent.name  # runs/<이름>/weights/best.pt → <이름>
        model = YOLO(w)
        n_new = 0
        for img in images:
            r = model.predict(str(img), conf=conf, imgsz=imgsz, verbose=False)[0]
            gt = read_boxes(labels_dir / f"{img.stem}.txt", cls)
            for b, c, k in zip(r.boxes.xyxyn.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist()):
                if int(k) != cls or any(iou(b, g) >= iou_gt for g in gt):
                    continue
                lst = cands.setdefault(img, [])
                for d in lst:
                    if iou(b, d["box"]) >= 0.5:  # 다른 모델이 이미 낸 같은 자리
                        d["models"].add(name)
                        if c > d["conf"]:
                            d["box"], d["conf"] = b, c
                        break
                else:
                    lst.append({"box": b, "conf": c, "models": {name}})
                    n_new += 1
        print(f"  {name}: 새 후보 {n_new}개")
    return cands


def crop(img_bgr, box, pad_min, max_side):
    """후보 박스 주변을 여백과 함께 잘라 내고, 박스 위치를 사각형으로 표시"""
    H, W = img_bgr.shape[:2]
    x1, y1, x2, y2 = box[0] * W, box[1] * H, box[2] * W, box[3] * H
    pad = max(pad_min, int(max(x2 - x1, y2 - y1)))
    cx1, cy1 = max(0, int(x1) - pad), max(0, int(y1) - pad)
    cx2, cy2 = min(W, int(x2) + pad), min(H, int(y2) + pad)
    out = img_bgr[cy1:cy2, cx1:cx2].copy()
    cv2.rectangle(out, (int(x1) - cx1, int(y1) - cy1), (int(x2) - cx1, int(y2) - cy1), (0, 255, 255), 3)
    s = max_side / max(out.shape[:2])
    if s < 1:
        out = cv2.resize(out, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return out


def export(a):
    work = Path(a.work)
    if work.exists() and any(work.iterdir()):
        raise SystemExit(f"이미 있음: {work} (분류한 결과를 덮어쓰지 않도록 중단, 다시 하려면 --work 를 바꾸세요)")
    images = list_images(a.images)
    print(f"평가 이미지 {len(images)}장 / 모델 {len(a.weights)}개")
    cands = collect_cands(a.weights, images, Path(a.labels), a.cls, a.conf, a.iou_gt, a.imgsz)

    (work / "real").mkdir(parents=True, exist_ok=True)
    (work / "not").mkdir(parents=True, exist_ok=True)
    rows, n = [], 0
    for img in sorted(cands):
        bgr = cv2.imread(str(img))
        for d in sorted(cands[img], key=lambda d: -d["conf"]):
            n += 1
            fname = f"{n:03d}_{img.stem}_c{d['conf']:.2f}.jpg"
            cv2.imwrite(str(work / fname), crop(bgr, d["box"], a.pad_min, a.max_side))
            rows.append([fname, img.name, f"{d['conf']:.4f}", "+".join(sorted(d["models"]))]
                        + [f"{v:.6f}" for v in d["box"]])
    with open(work / "index.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["file", "image", "conf", "models", "x1n", "y1n", "x2n", "y2n"])
        wr.writerows(rows)
    print(f"후보 {n}개 / 이미지 {len(cands)}장 → {work}")
    print(f"분류: 진짜 병해는 {work}/real, 아니면 {work}/not 으로 옮기기 (애매하면 그대로 두기 = 제외)")


# ---------- apply ----------
def apply(a):
    work, out = Path(a.work), Path(a.out)
    if out.exists():
        raise SystemExit(f"이미 있음: {out} (덮어쓰지 않도록 중단)")
    with open(work / "index.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    real = {p.name for p in (work / "real").iterdir()}
    not_ = {p.name for p in (work / "not").iterdir()}
    both = real & not_
    if both:
        raise SystemExit(f"real과 not에 같은 파일이 있음: {sorted(both)[:5]}")
    left = sum(1 for r in rows if r["file"] not in real | not_)
    print(f"후보 {len(rows)}개 → real {len(real)} / not {len(not_)} / 미분류(제외) {left}")

    add = {}  # 이미지 이름 -> 추가할 박스들
    for r in rows:
        if r["file"] in real:
            add.setdefault(r["image"], []).append(tuple(float(r[k]) for k in ("x1n", "y1n", "x2n", "y2n")))

    images = list_images(a.images)
    labels = Path(a.labels)
    (out / "images" / "val").mkdir(parents=True)
    (out / "labels" / "val").mkdir(parents=True)
    h = hashlib.sha256()
    before = after = 0
    for img in images:
        dst = out / "images" / "val" / img.name
        try:
            os.link(img, dst)
        except OSError:
            shutil.copy2(img, dst)
        src_lbl = labels / f"{img.stem}.txt"
        text = src_lbl.read_text(encoding="utf-8") if src_lbl.exists() else ""
        before += len(read_boxes(src_lbl, a.cls))
        lines = [l for l in text.splitlines() if l.strip()]
        for x1, y1, x2, y2 in add.get(img.name, []):
            lines.append(f"{a.cls} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}")
        new_text = "\n".join(lines) + ("\n" if lines else "")
        dst_lbl = out / "labels" / "val" / f"{img.stem}.txt"
        dst_lbl.write_text(new_text, encoding="utf-8")
        after += len(read_boxes(dst_lbl, a.cls))
        h.update(img.name.encode() + b"\0" + new_text.encode() + b"\0")

    # 기준 yaml을 복사해 val만 새 폴더로 (train은 기존 절대경로, names 그대로)
    base = Path(a.base_data)
    cfg = yaml.safe_load(base.read_text(encoding="utf-8"))
    root = Path(cfg.get("path", base.parent))
    if not root.is_absolute():
        root = (base.parent / root).resolve()
    train = Path(cfg["train"])
    cfg["train"] = str(train if train.is_absolute() else (root / train).resolve())
    cfg["path"] = str(out.resolve())
    cfg["val"] = "images/val"
    cfg.pop("test", None)
    Path(a.out_yaml).write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

    log = Path(a.work) / "added_boxes.csv"
    with open(log, "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["image", "x1n", "y1n", "x2n", "y2n"])
        for k in sorted(add):
            for b in add[k]:
                wr.writerow([k] + [f"{v:.6f}" for v in b])

    n_img = sum(1 for k in add)
    print(f"클래스 {a.cls} 정답 박스 {before} → {after} (+{after - before}, 이미지 {n_img}장)")
    print(f"저장: {out} / {a.out_yaml} / {log}")
    print(f"v4.1 평가셋 해시(이미지 이름+라벨 내용): {h.hexdigest()[:12]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["export", "apply"])
    ap.add_argument("--weights", nargs="+", default=DEFAULT_WEIGHTS)
    ap.add_argument("--images", default="data/yolo_v4/images/val")
    ap.add_argument("--labels", default="data/yolo_v4/labels/val")
    ap.add_argument("--base-data", default="configs/dataset_v4.yaml")
    ap.add_argument("--work", default="reports/eval_v41")
    ap.add_argument("--out", default="data/yolo_v4_eval41")
    ap.add_argument("--out-yaml", default="configs/dataset_v4_eval41.yaml")
    ap.add_argument("--cls", type=int, default=5)
    ap.add_argument("--conf", type=float, default=0.2)
    ap.add_argument("--iou-gt", type=float, default=0.3, help="정답과 이 이상 겹치면 후보에서 제외")
    ap.add_argument("--imgsz", type=int, default=1920)
    ap.add_argument("--pad-min", type=int, default=150)
    ap.add_argument("--max-side", type=int, default=900)
    a = ap.parse_args()
    export(a) if a.mode == "export" else apply(a)


if __name__ == "__main__":
    main()
    