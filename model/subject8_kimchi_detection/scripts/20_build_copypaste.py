"""
20_build_copypaste.py
병해(특정 클래스) 박스를 잘라 다른 train 이미지의 '김치 위'에 붙여 넣은 사본을 만든다.

- 패치 출처: train의 대상 클래스 박스만 (val/test 미사용 → 정답 유출 없음)
- 붙일 위치: 기존 박스와 겹치지 않고, 주변 색이 원래 병해 주변 색과 비슷한 곳만
- 섞기: 가장자리만 부드럽게(feather) → 병해 색은 그대로
- 기본 = 미리보기(샘플 그림만 저장) / --apply = 데이터셋·yaml 생성
- 원본 train은 그대로 두고 사본만 추가, val/test는 원래 폴더를 그대로 가리킴(고정 평가셋 유지)
"""
import argparse
import os
import random
import shutil
from pathlib import Path

import cv2
import numpy as np
import yaml

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp"}


# ── 1. 경로 도우미 ─────────────────────────────────────────
def resolve_split(cfg, data_yaml, key):
    root = Path(cfg.get("path", Path(data_yaml).parent))
    if not root.is_absolute():
        root = (Path(data_yaml).parent / root).resolve()
    p = Path(cfg[key])
    return root, (p if p.is_absolute() else root / p)


def label_path(img):
    s = str(img)
    i = s.rfind("/images/")
    if i == -1:
        raise SystemExit(f"[중단] 경로에 /images/ 가 없어요: {img}")
    return Path(s[:i] + "/labels/" + s[i + 8:]).with_suffix(".txt")


def read_labels(lp):
    rows = []
    if lp.exists():
        for line in lp.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 5:
                rows.append((int(float(parts[0])), *map(float, parts[1:5])))
    return rows


def to_px(row, w, h):
    c, x, y, bw, bh = row
    return c, int(round((x - bw / 2) * w)), int(round((y - bh / 2) * h)), \
        int(round((x + bw / 2) * w)), int(round((y + bh / 2) * h))


def link_or_copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


# ── 2. 패치 모으기 (train 대상 클래스 박스 + 여백) ───────────
def ring_mean(lab, x1, y1, x2, y2, m):
    """박스 바깥 여백(m px) 띠의 평균 Lab 색"""
    H, W = lab.shape[:2]
    X1, Y1, X2, Y2 = max(0, x1 - m), max(0, y1 - m), min(W, x2 + m), min(H, y2 + m)
    region = lab[Y1:Y2, X1:X2].astype(np.float32)
    mask = np.ones(region.shape[:2], bool)
    mask[y1 - Y1:y2 - Y1, x1 - X1:x2 - X1] = False
    return region[mask].mean(axis=0) if mask.any() else None


def collect_patches(images, cls, margin):
    patches = []
    for img_path in images:
        rows = [r for r in read_labels(label_path(img_path)) if r[0] == cls]
        if not rows:
            continue
        img = cv2.imread(str(img_path))
        if img is None:
            continue
        H, W = img.shape[:2]
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        for r in rows:
            _, x1, y1, x2, y2 = to_px(r, W, H)
            if x1 - margin < 0 or y1 - margin < 0 or x2 + margin > W or y2 + margin > H:
                continue  # 여백이 이미지 밖으로 나가면 제외
            crop = img[y1 - margin:y2 + margin, x1 - margin:x2 + margin].copy()
            color = ring_mean(lab, x1, y1, x2, y2, margin)
            patches.append({"img": crop, "color": color, "src": img_path.name})
    return patches


# ── 3. 붙일 위치 고르기 ─────────────────────────────────────
def overlaps(a, boxes):
    return any(not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]) for b in boxes)


def pick_position(lab, patch, occupied, margin, max_de, tries, rng):
    H, W = lab.shape[:2]
    ph, pw = patch["img"].shape[:2]
    if ph >= H or pw >= W:
        return None
    for _ in range(tries):
        X1, Y1 = rng.randint(0, W - pw), rng.randint(0, H - ph)
        outer = (X1, Y1, X1 + pw, Y1 + ph)
        if overlaps(outer, occupied):
            continue
        color = ring_mean(lab, X1 + margin, Y1 + margin, X1 + pw - margin, Y1 + ph - margin, margin)
        if color is None:
            continue
        if float(np.linalg.norm(color - patch["color"])) <= max_de:
            return outer
    return None


# ── 4. 가장자리 부드럽게 붙이기 (feather) ──────────────────
def blend_paste(img, patch_img, outer, margin):
    X1, Y1, X2, Y2 = outer
    ph, pw = patch_img.shape[:2]
    alpha = np.zeros((ph, pw), np.float32)
    alpha[margin // 2:ph - margin // 2, margin // 2:pw - margin // 2] = 1.0
    k = max(3, (margin // 2) * 2 + 1)
    alpha = cv2.GaussianBlur(alpha, (k, k), 0)[..., None]
    roi = img[Y1:Y2, X1:X2].astype(np.float32)
    img[Y1:Y2, X1:X2] = (alpha * patch_img + (1 - alpha) * roi).astype(np.uint8)


# ── 5. 사본 1장 만들기 ──────────────────────────────────────
def make_copy(img_path, patches, cls, k_range, margin, max_de, tries, rng):
    img = cv2.imread(str(img_path))
    H, W = img.shape[:2]
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    rows = read_labels(label_path(img_path))
    occupied = [to_px(r, W, H)[1:] for r in rows]
    new_boxes = []
    for _ in range(rng.randint(*k_range)):
        p = rng.choice(patches)
        if p["src"] == img_path.name:
            continue
        patch_img = p["img"][:, ::-1].copy() if rng.random() < 0.5 else p["img"]
        outer = pick_position(lab, {"img": patch_img, "color": p["color"]}, occupied, margin, max_de, tries, rng)
        if outer is None:
            continue
        blend_paste(img, patch_img, outer, margin)
        inner = (outer[0] + margin, outer[1] + margin, outer[2] - margin, outer[3] - margin)
        occupied.append(outer)
        new_boxes.append(inner)
    lines = [f"{r[0]} {r[1]:.6f} {r[2]:.6f} {r[3]:.6f} {r[4]:.6f}" for r in rows]
    for x1, y1, x2, y2 in new_boxes:
        lines.append(f"{cls} {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} {(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}")
    return img, lines, new_boxes


def draw_preview(img, lines, new_boxes, cls, out_path):
    H, W = img.shape[:2]
    vis = img.copy()
    for line in lines:
        c, x, y, bw, bh = line.split()
        if int(c) == cls:
            x, y, bw, bh = map(float, (x, y, bw, bh))
            cv2.rectangle(vis, (int((x - bw / 2) * W), int((y - bh / 2) * H)),
                          (int((x + bw / 2) * W), int((y + bh / 2) * H)), (0, 0, 255), 3)
    for x1, y1, x2, y2 in new_boxes:
        cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 255, 0), 3)
    scale = 1600 / W if W > 1600 else 1.0
    vis = cv2.resize(vis, (int(W * scale), int(H * scale)))
    cv2.imwrite(str(out_path), vis)


# ── 6. 전체 실행 ───────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="configs/dataset_v4.yaml")
    ap.add_argument("--version", default="v4_cp")
    ap.add_argument("--cls", type=int, default=5)
    ap.add_argument("--n-copies", type=int, default=300)
    ap.add_argument("--k-min", type=int, default=1)
    ap.add_argument("--k-max", type=int, default=3)
    ap.add_argument("--margin", type=int, default=8)
    ap.add_argument("--max-de", type=float, default=15.0, help="주변 색 차이 허용값(Lab 거리)")
    ap.add_argument("--tries", type=int, default=200)
    ap.add_argument("--preview-n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    cfg = yaml.safe_load(Path(args.data).read_text(encoding="utf-8"))
    root, train_dir = resolve_split(cfg, args.data, "train")
    if not train_dir.is_dir():
        raise SystemExit(f"[중단] train이 폴더가 아니에요: {train_dir}")
    train_imgs = [f for f in sorted(train_dir.rglob("*")) if f.suffix.lower() in IMG_EXT]

    out_root = root.parent / f"yolo_{args.version}"
    out_yaml = Path(args.data).parent / f"dataset_{args.version}.yaml"
    preview_dir = Path("reports") / f"copypaste_preview_{args.version}"
    if args.apply and (out_root.exists() or out_yaml.exists()):
        raise SystemExit(f"[중단] 출력이 이미 있어요: {out_root} 또는 {out_yaml}")

    rng = random.Random(args.seed)
    patches = collect_patches(train_imgs, args.cls, args.margin)
    print(f"train {len(train_imgs)}장 / 클래스 {args.cls} 패치 {len(patches)}개")
    if not patches:
        raise SystemExit("[중단] 패치가 0개예요")

    if preview_dir.exists():
        shutil.rmtree(preview_dir)
    preview_dir.mkdir(parents=True)

    rel_train = train_dir.relative_to(root)
    n_make = args.n_copies if args.apply else args.preview_n
    total_new, zero = 0, 0
    for i in range(n_make):
        src = rng.choice(train_imgs)
        img, lines, new_boxes = make_copy(src, patches, args.cls, (args.k_min, args.k_max),
                                          args.margin, args.max_de, args.tries, rng)
        total_new += len(new_boxes)
        zero += (len(new_boxes) == 0)
        name = f"cp{i:04d}_{src.stem}"
        if i < args.preview_n:
            draw_preview(img, lines, new_boxes, args.cls, preview_dir / f"{name}.jpg")
        if args.apply:
            dst_img = out_root / rel_train / f"{name}.jpg"
            dst_img.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(dst_img), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
            dst_lbl = label_path(dst_img)
            dst_lbl.parent.mkdir(parents=True, exist_ok=True)
            dst_lbl.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"사본 {n_make}장 / 붙인 병해 {total_new}개 / 하나도 못 붙인 사본 {zero}장")
    print(f"미리보기: {preview_dir} (빨강=원래 병해, 초록=붙인 병해)")

    if not args.apply:
        print("\n[미리보기만 했어요] 그림 확인 후 --apply 로 실제 생성")
        return

    for f in train_imgs:  # 원본 train 연결
        dst = out_root / f.relative_to(root)
        link_or_copy(f, dst)
        lp = label_path(f)
        if lp.exists():
            link_or_copy(lp, label_path(dst))

    new_cfg = dict(cfg)
    new_cfg["path"] = str(out_root)
    new_cfg["train"] = str(rel_train)
    for key in ("val", "test"):
        if key in cfg:
            new_cfg[key] = str(resolve_split(cfg, args.data, key)[1])  # 원래 폴더 절대경로
    out_yaml.write_text(yaml.safe_dump(new_cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    n_train = len([f for f in (out_root / rel_train).iterdir() if f.suffix.lower() in IMG_EXT])
    print(f"생성 완료: {out_root} (train {n_train}장) / {out_yaml}")


if __name__ == "__main__":
    main()