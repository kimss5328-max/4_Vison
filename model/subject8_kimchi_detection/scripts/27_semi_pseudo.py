"""
27_semi_pseudo.py
반자동 의사 라벨링: 후보 박스를 사람이 real / not 으로 나눈 뒤, real 만 라벨에 추가한다.

 export : 후보 목록(24번 csv)의 박스를 '박스 1개 = 사진 1장'으로 잘라 저장 + real/not 폴더 생성
 apply  : real 폴더에 들어간 박스만 기존 라벨에 추가해 새 데이터셋 생성

- 이미지는 하드링크, 라벨은 '복사 후 추가'(원본 라벨은 안 바뀜)
- val/test 는 원래 yaml 이 가리키는 폴더 그대로(고정 평가셋 유지)
"""
import argparse
import csv
import importlib.util
from pathlib import Path

import cv2
import yaml


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parent / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cp = _load("copypaste", "20_build_copypaste.py")     # resolve_split, label_path, link_or_copy, IMG_EXT
pl = _load("pseudo", "24_build_pseudo_labels.py")    # to_line


# ── 1. export: 박스마다 잘라 저장 ───────────────────────────
def export(cands_csv, train_dir, work, pad_min, max_side):
    rows = list(csv.DictReader(Path(cands_csv).open(encoding="utf-8")))
    if not rows:
        raise SystemExit("[중단] 후보 목록이 비어 있어요")
    if work.exists():
        raise SystemExit(f"[중단] 작업 폴더가 이미 있어요: {work}")
    imgs = {f.name: f for f in train_dir.rglob("*") if f.suffix.lower() in cp.IMG_EXT}
    (work / "real").mkdir(parents=True)
    (work / "not").mkdir()
    index = []
    for i, r in enumerate(rows):
        img_path = imgs.get(r["image"])
        if img_path is None:
            print(f"[건너뜀] train에 없는 이미지: {r['image']}")
            continue
        img = cv2.imread(str(img_path))
        H, W = img.shape[:2]
        x1, y1 = int(float(r["x1n"]) * W), int(float(r["y1n"]) * H)
        x2, y2 = int(float(r["x2n"]) * W), int(float(r["y2n"]) * H)
        pad = max(pad_min, x2 - x1, y2 - y1)
        X1, Y1, X2, Y2 = max(0, x1 - pad), max(0, y1 - pad), min(W, x2 + pad), min(H, y2 + pad)
        crop = img[Y1:Y2, X1:X2].copy()
        cv2.rectangle(crop, (x1 - X1, y1 - Y1), (x2 - X1, y2 - Y1), (0, 255, 255), 3)
        s = max_side / max(crop.shape[:2])
        if s < 1:
            crop = cv2.resize(crop, (int(crop.shape[1] * s), int(crop.shape[0] * s)))
        name = f"{i:03d}_{Path(r['image']).stem}_c{float(r['conf']):.2f}.jpg"
        cv2.imwrite(str(work / name), crop)
        index.append({"id": f"{i:03d}", **r})
    with (work / "index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "image", "conf", "x1n", "y1n", "x2n", "y2n"])
        w.writeheader()
        w.writerows(index)
    print(f"잘라 낸 후보 {len(index)}장 → {work}")
    print("사진을 보고 real(진짜 병해) / not(아님) 폴더로 옮긴 뒤 apply 를 실행하세요")


# ── 2. apply: real 만 라벨에 추가 ───────────────────────────
def apply(cfg, data_yaml, work, version, cls):
    index = {r["id"]: r for r in csv.DictReader((work / "index.csv").open(encoding="utf-8"))}
    real_ids = {p.name[:3] for p in (work / "real").glob("*.jpg")}
    not_ids = {p.name[:3] for p in (work / "not").glob("*.jpg")}
    left = len(list(work.glob("*.jpg")))
    print(f"real {len(real_ids)} / not {len(not_ids)} / 미분류 {left}")
    if not real_ids:
        raise SystemExit("[중단] real 폴더가 비어 있어요")
    if left:
        print(f"[주의] 미분류 {left}장은 추가하지 않아요")

    root, train_dir = cp.resolve_split(cfg, data_yaml, "train")
    out_root = root.parent / f"yolo_{version}"
    out_yaml = Path(data_yaml).parent / f"dataset_{version}.yaml"
    out_list = Path("reports") / f"semi_labels_{version}.csv"
    if out_root.exists() or out_yaml.exists():
        raise SystemExit(f"[중단] 출력이 이미 있어요: {out_root} 또는 {out_yaml}")

    add = {}
    for i in sorted(real_ids):
        r = index[i]
        add.setdefault(r["image"], []).append(r)

    train_imgs = [f for f in sorted(train_dir.rglob("*")) if f.suffix.lower() in cp.IMG_EXT]
    for img in train_imgs:
        dst = out_root / img.relative_to(root)
        cp.link_or_copy(img, dst)
        src_lbl, dst_lbl = cp.label_path(img), cp.label_path(dst)
        dst_lbl.parent.mkdir(parents=True, exist_ok=True)
        lines = [l for l in (src_lbl.read_text(encoding="utf-8").splitlines() if src_lbl.exists() else []) if l.strip()]
        lines += [pl.to_line(cls, float(r["x1n"]), float(r["y1n"]), float(r["x2n"]), float(r["y2n"]))
                  for r in add.get(img.name, [])]
        dst_lbl.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")  # 새 파일(링크 아님)

    new_cfg = dict(cfg)
    new_cfg["path"] = str(out_root)
    new_cfg["train"] = str(train_dir.relative_to(root))
    for key in ("val", "test"):
        if key in cfg:
            new_cfg[key] = str(cp.resolve_split(cfg, data_yaml, key)[1])
    out_yaml.write_text(yaml.safe_dump(new_cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

    out_list.parent.mkdir(parents=True, exist_ok=True)
    with out_list.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "image", "conf", "x1n", "y1n", "x2n", "y2n"])
        w.writeheader()
        w.writerows(index[i] for i in sorted(real_ids))
    n_box = sum(len(v) for v in add.values())
    print(f"생성 완료: {out_root} (추가 {n_box}박스 / {len(add)}장) / {out_yaml} / {out_list}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["export", "apply"])
    ap.add_argument("--data", default="configs/dataset_v4_1.yaml", help="라벨을 추가할 기준 데이터셋")
    ap.add_argument("--cands", default="reports/pseudo_labels_v4_2.csv", help="후보 목록(24번 결과)")
    ap.add_argument("--work", default="reports/semi_v4_1", help="분류 작업 폴더")
    ap.add_argument("--version", default="v4_1s")
    ap.add_argument("--cls", type=int, default=5)
    ap.add_argument("--pad-min", type=int, default=150, help="박스 주변 여백 최소(원본 px)")
    ap.add_argument("--max-side", type=int, default=900, help="잘라 낸 사진 긴 변 최대(px)")
    args = ap.parse_args()

    cfg = yaml.safe_load(Path(args.data).read_text(encoding="utf-8"))
    work = Path(args.work)
    if args.mode == "export":
        _, train_dir = cp.resolve_split(cfg, args.data, "train")
        export(args.cands, train_dir, work, args.pad_min, args.max_side)
    else:
        apply(cfg, args.data, work, args.version, args.cls)


if __name__ == "__main__":
    main()