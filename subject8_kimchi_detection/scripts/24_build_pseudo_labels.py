"""
24_build_pseudo_labels.py
train 이미지에서 모델이 conf 기준 이상으로 낸 병해 후보 중 '라벨에 없는 것'을
자동으로 라벨에 추가해 새 버전(v4_1)을 만든다. (의사 라벨링, 사람 확인 없음)

- train만 보완, val/test는 원래 v4 폴더를 그대로 가리킴(고정 평가셋 유지)
- 이미지는 하드링크, 라벨은 '복사 후 수정'(원본 v4 라벨은 절대 안 바뀜)
- 박스 기준 v4와 동일: 짧은 변 min-short px(원본) 미만 후보는 추가 안 함
- 기본 = 미리보기(개수·샘플 그림만) / --apply = 데이터셋·yaml·추가 목록 생성
"""
import argparse
import csv
import importlib.util
from pathlib import Path

import cv2
import yaml
from PIL import Image


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parent / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ev = _load("eval_post", "19_eval_postprocess.py")   # predict_all, iou
cp = _load("copypaste", "20_build_copypaste.py")    # resolve_split, label_path, link_or_copy, IMG_EXT


# ── 1. 후보 고르기 ──────────────────────────────────────────
def pick_new_boxes(img_path, preds, cls, iou_new, min_short):
    """라벨에 없는 대상 클래스 후보만 반환: [(conf, x1n, y1n, x2n, y2n)]"""
    W, H = Image.open(img_path).size
    gt = []
    lp = cp.label_path(img_path)
    if lp.exists():
        for line in lp.read_text(encoding="utf-8").splitlines():
            p = line.split()
            if len(p) >= 5 and int(float(p[0])) == cls:
                x, y, w, h = map(float, p[1:5])
                gt.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2))
    new = []
    for c, s, x1, y1, x2, y2 in preds:
        if c != cls:
            continue
        if min((x2 - x1) * W, (y2 - y1) * H) < min_short:
            continue
        if any(ev.iou((x1, y1, x2, y2), g) >= iou_new for g in gt):
            continue  # 이미 라벨 있음
        new.append((s, x1, y1, x2, y2))
    return new


def to_line(cls, x1, y1, x2, y2):
    return f"{cls} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}"


def draw(img_path, new, out_path):
    img = cv2.imread(str(img_path))
    H, W = img.shape[:2]
    for s, x1, y1, x2, y2 in new:
        cv2.rectangle(img, (int(x1 * W), int(y1 * H)), (int(x2 * W), int(y2 * H)), (0, 255, 255), 4)
        cv2.putText(img, f"{s:.2f}", (int(x1 * W), max(30, int(y1 * H) - 8)), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 255), 3)
    scale = 1600 / W if W > 1600 else 1.0
    cv2.imwrite(str(out_path), cv2.resize(img, (int(W * scale), int(H * scale))))


# ── 2. 실행 ─────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="configs/dataset_v4.yaml")
    ap.add_argument("--weights", required=True)
    ap.add_argument("--version", default="v4_1")
    ap.add_argument("--cls", type=int, default=5)
    ap.add_argument("--conf", type=float, default=0.3, help="이 값 이상 후보만 추가")
    ap.add_argument("--iou-new", type=float, default=0.3, help="기존 라벨과 이 값 이상 겹치면 이미 있는 것으로 봄")
    ap.add_argument("--min-short", type=float, default=30, help="짧은 변(원본 px) 최소값 = v4 기준")
    ap.add_argument("--imgsz", type=int, default=1920)
    ap.add_argument("--preview-n", type=int, default=20)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    if not Path(args.weights).exists():
        raise SystemExit(f"[중단] 가중치 파일이 없어요: {args.weights}")
    cfg = yaml.safe_load(Path(args.data).read_text(encoding="utf-8"))
    root, train_dir = cp.resolve_split(cfg, args.data, "train")
    train_imgs = [f for f in sorted(train_dir.rglob("*")) if f.suffix.lower() in cp.IMG_EXT]

    out_root = root.parent / f"yolo_{args.version}"
    out_yaml = Path(args.data).parent / f"dataset_{args.version}.yaml"
    out_list = Path("reports") / f"pseudo_labels_{args.version}.csv"
    preview_dir = Path("reports") / f"pseudo_preview_{args.version}"
    if args.apply and (out_root.exists() or out_yaml.exists()):
        raise SystemExit(f"[중단] 출력이 이미 있어요: {out_root} 또는 {out_yaml}")

    print(f"train {len(train_imgs)}장 예측 중 (conf ≥ {args.conf}) ...")
    preds = ev.predict_all(args.weights, train_imgs, args.conf, 0.7, args.imgsz)

    added = {}
    for img in train_imgs:
        new = pick_new_boxes(img, preds.get(str(img), []), args.cls, args.iou_new, args.min_short)
        if new:
            added[img] = new
    n_box = sum(len(v) for v in added.values())
    confs = sorted(s for v in added.values() for s, *_ in v)
    print(f"추가할 병해 박스 {n_box}개 / 이미지 {len(added)}장")
    if confs:
        print(f"추가 박스 conf: 최소 {confs[0]:.2f} · 중간 {confs[len(confs) // 2]:.2f} · 최대 {confs[-1]:.2f}")

    preview_dir.mkdir(parents=True, exist_ok=True)
    for f in preview_dir.glob("*.jpg"):
        f.unlink()
    for img in list(added)[:args.preview_n]:
        draw(img, added[img], preview_dir / img.name)
    print(f"미리보기: {preview_dir} (노란 박스 = 새로 추가될 라벨)")

    if not args.apply:
        print("\n[미리보기만 했어요] 확인 후 --apply 로 실제 생성")
        return

    # 이미지는 링크, 라벨은 복사(+추가)
    rel_train = train_dir.relative_to(root)
    for img in train_imgs:
        dst = out_root / img.relative_to(root)
        cp.link_or_copy(img, dst)
        src_lbl = cp.label_path(img)
        dst_lbl = cp.label_path(dst)
        dst_lbl.parent.mkdir(parents=True, exist_ok=True)
        lines = src_lbl.read_text(encoding="utf-8").splitlines() if src_lbl.exists() else []
        lines = [l for l in lines if l.strip()]
        lines += [to_line(args.cls, x1, y1, x2, y2) for _, x1, y1, x2, y2 in added.get(img, [])]
        dst_lbl.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")  # 새 파일로 씀(링크 아님)

    new_cfg = dict(cfg)
    new_cfg["path"] = str(out_root)
    new_cfg["train"] = str(rel_train)
    for key in ("val", "test"):
        if key in cfg:
            new_cfg[key] = str(cp.resolve_split(cfg, args.data, key)[1])
    out_yaml.write_text(yaml.safe_dump(new_cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

    out_list.parent.mkdir(parents=True, exist_ok=True)
    with out_list.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["image", "conf", "x1n", "y1n", "x2n", "y2n"])
        for img, v in added.items():
            for s, x1, y1, x2, y2 in v:
                w.writerow([img.name, round(s, 3), round(x1, 6), round(y1, 6), round(x2, 6), round(y2, 6)])
    print(f"생성 완료: {out_root} / {out_yaml} / 추가 목록 {out_list}")


if __name__ == "__main__":
    main()