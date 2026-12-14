"""
21_color_check.py
병해(특정 클래스) 박스와 정상 김치 조각의 '색·대비·그라데이션'을 비교해
색 기준으로 나눌 수 있는지(AUC) 확인한다. 학습 없음.

- 병해: 라벨 박스
- 정상: 같은 이미지·같은 크기·주변 색이 비슷한 김치 위 무작위 조각 (라벨 박스와 안 겹침)
- 특징: 박스 안 평균 색 / 주변 대비 / 진해지는 깊이 / 그라데이션(경계에서 갑자기 변하는 정도)
- train으로 보고 val로 확인
"""
import argparse
import csv
import random
from pathlib import Path

import cv2
import numpy as np
import yaml

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp"}
FEATURES = ["in_L", "in_a", "in_b", "in_H", "in_S", "in_V",
            "d_L", "d_a", "d_b", "dark_depth", "grad_in", "grad_edge", "grad_ratio"]


# ── 1. 경로·라벨 ───────────────────────────────────────────
def split_images(cfg, data_yaml, key):
    root = Path(cfg.get("path", Path(data_yaml).parent))
    if not root.is_absolute():
        root = (Path(data_yaml).parent / root).resolve()
    p = Path(cfg[key])
    p = p if p.is_absolute() else root / p
    if not p.is_dir():
        raise SystemExit(f"[중단] {key}가 폴더가 아니에요: {p}")
    return [f for f in sorted(p.rglob("*")) if f.suffix.lower() in IMG_EXT]


def label_path(img):
    s = str(img)
    i = s.rfind("/images/")
    if i == -1:
        raise SystemExit(f"[중단] 경로에 /images/ 가 없어요: {img}")
    return Path(s[:i] + "/labels/" + s[i + 8:]).with_suffix(".txt")


def read_boxes(img_path, w, h):
    boxes = []
    lp = label_path(img_path)
    if lp.exists():
        for line in lp.read_text(encoding="utf-8").splitlines():
            p = line.split()
            if len(p) < 5:
                continue
            c = int(float(p[0]))
            x, y, bw, bh = map(float, p[1:5])
            boxes.append((c, int(round((x - bw / 2) * w)), int(round((y - bh / 2) * h)),
                          int(round((x + bw / 2) * w)), int(round((y + bh / 2) * h))))
    return boxes


# ── 2. 특징 계산 ───────────────────────────────────────────
def ring_mask(H, W, x1, y1, x2, y2, m):
    """박스 바깥 m px 띠 (이미지 좌표 기준 잘라낸 영역 + 마스크)"""
    X1, Y1, X2, Y2 = max(0, x1 - m), max(0, y1 - m), min(W, x2 + m), min(H, y2 + m)
    mask = np.ones((Y2 - Y1, X2 - X1), bool)
    mask[y1 - Y1:y2 - Y1, x1 - X1:x2 - X1] = False
    return (X1, Y1, X2, Y2), mask


def box_features(lab, hsv, grad, x1, y1, x2, y2, m):
    H, W = lab.shape[:2]
    inner = lab[y1:y2, x1:x2].reshape(-1, 3).astype(np.float32)
    (X1, Y1, X2, Y2), mask = ring_mask(H, W, x1, y1, x2, y2, m)
    if not mask.any() or inner.size == 0:
        return None
    ring = lab[Y1:Y2, X1:X2][mask].astype(np.float32)
    in_mean, ring_mean = inner.mean(0), ring.mean(0)
    in_hsv = hsv[y1:y2, x1:x2].reshape(-1, 3).astype(np.float32).mean(0)

    g_in = grad[y1:y2, x1:x2].mean()
    g_ring = grad[Y1:Y2, X1:X2][mask].mean()
    e = max(2, min(x2 - x1, y2 - y1) // 10)  # 박스 경계 안팎 띠 두께
    EX1, EY1, EX2, EY2 = max(0, x1 - e), max(0, y1 - e), min(W, x2 + e), min(H, y2 + e)
    band = np.ones((EY2 - EY1, EX2 - EX1), bool)
    band[(y1 + e) - EY1:(y2 - e) - EY1, (x1 + e) - EX1:(x2 - e) - EX1] = False
    g_edge = grad[EY1:EY2, EX1:EX2][band].mean()

    return {
        "in_L": in_mean[0], "in_a": in_mean[1], "in_b": in_mean[2],
        "in_H": in_hsv[0], "in_S": in_hsv[1], "in_V": in_hsv[2],
        "d_L": in_mean[0] - ring_mean[0], "d_a": in_mean[1] - ring_mean[1], "d_b": in_mean[2] - ring_mean[2],
        "dark_depth": ring_mean[0] - np.percentile(inner[:, 0], 10),
        "grad_in": g_in, "grad_edge": g_edge,
        "grad_ratio": g_in / g_ring if g_ring > 0 else 0.0,
        "_ring": ring_mean,
    }


# ── 3. 정상 김치 조각 뽑기 ─────────────────────────────────
def overlaps(a, boxes):
    return any(not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]) for b in boxes)


def sample_negative(lab, hsv, grad, bw, bh, ref_ring, occupied, m, max_de, tries, rng):
    H, W = lab.shape[:2]
    if bw + 2 * m >= W or bh + 2 * m >= H:
        return None
    for _ in range(tries):
        x1, y1 = rng.randint(m, W - bw - m), rng.randint(m, H - bh - m)
        cand = (x1 - m, y1 - m, x1 + bw + m, y1 + bh + m)
        if overlaps(cand, occupied):
            continue
        f = box_features(lab, hsv, grad, x1, y1, x1 + bw, y1 + bh, m)
        if f is not None and float(np.linalg.norm(f["_ring"] - ref_ring)) <= max_de:
            occupied.append(cand)
            return f
    return None


# ── 4. 분리 점수 (AUC) ─────────────────────────────────────
def auc(pos, neg):
    """병해 값이 정상보다 클 확률. 0.5=못 나눔, 1.0 또는 0.0=완전히 나뉨"""
    pos, neg = np.asarray(pos), np.asarray(neg)
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    allv = np.concatenate([pos, neg])
    ranks = allv.argsort().argsort().astype(float) + 1
    _, inv, cnt = np.unique(allv, return_inverse=True, return_counts=True)
    sums = np.bincount(inv, ranks)
    ranks = (sums / cnt)[inv]  # 같은 값은 평균 순위
    return (ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


# ── 5. 한 split 측정 ───────────────────────────────────────
def measure(images, cls, m, max_de, tries, rng, split):
    rows = []
    for img_path in images:
        img = cv2.imread(str(img_path))
        if img is None:
            continue
        H, W = img.shape[:2]
        boxes = read_boxes(img_path, W, H)
        targets = [b for b in boxes if b[0] == cls]
        if not targets:
            continue
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        L = lab[..., 0].astype(np.float32)
        grad = cv2.magnitude(cv2.Sobel(L, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(L, cv2.CV_32F, 0, 1, ksize=3))
        occupied = [(x1 - m, y1 - m, x2 + m, y2 + m) for _, x1, y1, x2, y2 in boxes]
        for _, x1, y1, x2, y2 in targets:
            f = box_features(lab, hsv, grad, x1, y1, x2, y2, m)
            if f is None:
                continue
            rows.append({"split": split, "label": "disease", "image": img_path.name, **f})
            n = sample_negative(lab, hsv, grad, x2 - x1, y2 - y1, f["_ring"], occupied, m, max_de, tries, rng)
            if n is not None:
                rows.append({"split": split, "label": "normal", "image": img_path.name, **n})
    return rows


def summarize(rows, split):
    pos = [r for r in rows if r["split"] == split and r["label"] == "disease"]
    neg = [r for r in rows if r["split"] == split and r["label"] == "normal"]
    out = {}
    for k in FEATURES:
        a = auc([r[k] for r in pos], [r[k] for r in neg])
        out[k] = (np.mean([r[k] for r in pos]) if pos else np.nan,
                  np.mean([r[k] for r in neg]) if neg else np.nan, a)
    return len(pos), len(neg), out


def draw(rows, out_png):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(3, 5, figsize=(20, 11))
    tr = [r for r in rows if r["split"] == "train"]
    for ax, k in zip(axes.flat, FEATURES):
        for lab, color in (("normal", "tab:green"), ("disease", "tab:red")):
            v = [r[k] for r in tr if r["label"] == lab]
            if v:
                ax.hist(v, bins=30, alpha=0.5, color=color, label=lab, density=True)
        ax.set_title(k)
    axes.flat[0].legend()
    for ax in list(axes.flat)[len(FEATURES):]:
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(out_png, dpi=90)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="configs/dataset_v4.yaml")
    ap.add_argument("--cls", type=int, default=5)
    ap.add_argument("--margin", type=int, default=12, help="주변 띠 두께(원본 px)")
    ap.add_argument("--max-de", type=float, default=15.0, help="정상 조각 주변 색 허용 차이(Lab)")
    ap.add_argument("--tries", type=int, default=300)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="reports/color_check_v4")
    args = ap.parse_args()

    out_csv, out_png = Path(args.out + ".csv"), Path(args.out + ".png")
    if out_csv.exists():
        raise SystemExit(f"[중단] 결과 파일이 이미 있어요(덮어쓰기 방지): {out_csv}")

    cfg = yaml.safe_load(Path(args.data).read_text(encoding="utf-8"))
    rng = random.Random(args.seed)
    rows = []
    for split in ("train", "val"):
        imgs = split_images(cfg, args.data, split)
        rows += measure(imgs, args.cls, args.margin, args.max_de, args.tries, rng, split)
        print(f"{split}: 이미지 {len(imgs)}장 측정 완료")

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["split", "label", "image"] + FEATURES)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(float(r[k]), 3) if k in FEATURES else r[k]) for k in ["split", "label", "image"] + FEATURES})

    s_tr, s_va = summarize(rows, "train"), summarize(rows, "val")
    print(f"\ntrain 병해 {s_tr[0]} / 정상 {s_tr[1]}   |   val 병해 {s_va[0]} / 정상 {s_va[1]}")
    print(f"{'특징':>11} | {'병해평균':>8} {'정상평균':>8} {'AUC':>5} | {'val AUC':>7}")
    for k in FEATURES:
        p, n, a = s_tr[2][k]
        va = s_va[2][k][2]
        print(f"{k:>11} | {p:8.2f} {n:8.2f} {a:5.2f} | {va:7.2f}")
    print("\nAUC: 0.5=못 나눔, 0.8 이상(또는 0.2 이하)=색 기준으로 나눌 만함")

    draw(rows, out_png)
    print(f"저장: {out_csv} / {out_png}")


if __name__ == "__main__":
    main()