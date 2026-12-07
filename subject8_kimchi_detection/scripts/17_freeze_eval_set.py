"""고정 평가셋 만들기 · 확인
- 기본: data/yolo_{version}/{split} 의 이미지·라벨 해시를 manifests/eval_fixed_{version}_{split}.csv 로 고정
- --check: 지금 파일이 고정해 둔 해시와 같은지 확인 (실험 전에 실행)
- 이미지·라벨은 읽기만 함
"""
import argparse
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]          # subject8_kimchi_detection
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect(img_dir, lbl_dir):
    """이미지마다 (파일명, 이미지 해시, 라벨 해시, 클래스별 박스 수)"""
    rows = []
    for img in sorted(p for p in img_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS):
        lp = lbl_dir / f"{img.stem}.txt"
        if not lp.exists():
            sys.exit(f"중단: 라벨 없음 {lp}")
        counts = Counter(int(line.split()[0]) for line in lp.read_text().splitlines() if line.split())
        rows.append({
            "file_name": img.name,
            "image_sha256": sha256(img),
            "label_sha256": sha256(lp),
            "boxes": " ".join(f"{k}:{counts[k]}" for k in sorted(counts)),
        })
    return rows


def set_hash(rows):
    """평가셋 전체를 대표하는 해시 1개 (파일명 순서 고정)"""
    h = hashlib.sha256()
    for r in rows:
        h.update(f"{r['file_name']},{r['image_sha256']},{r['label_sha256']}\n".encode())
    return h.hexdigest()


def summary(rows, cls):
    total = Counter()
    with_cls = 0
    for r in rows:
        for part in r["boxes"].split():
            k, n = part.split(":")
            total[int(k)] += int(n)
        if any(p.startswith(f"{cls}:") for p in r["boxes"].split()):
            with_cls += 1
    return total, with_cls


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v4")
    ap.add_argument("--split", default="val")
    ap.add_argument("--cls", type=int, default=5, help="요약에 따로 보여줄 클래스 (기본 5 병해·갈변)")
    ap.add_argument("--check", action="store_true", help="고정해 둔 해시와 지금 파일 비교")
    args = ap.parse_args()

    base = PROJECT_ROOT / "data" / f"yolo_{args.version}"
    img_dir, lbl_dir = base / "images" / args.split, base / "labels" / args.split
    out = PROJECT_ROOT / "manifests" / f"eval_fixed_{args.version}_{args.split}.csv"
    for d in (img_dir, lbl_dir):
        if not d.is_dir():
            sys.exit(f"중단: 폴더 없음 {d}")

    rows = collect(img_dir, lbl_dir)
    total, with_cls = summary(rows, args.cls)
    now_hash = set_hash(rows)
    print(f"평가셋 {args.version}/{args.split}: 이미지 {len(rows)}장 · 클래스 {args.cls} 박스 {total[args.cls]}개({with_cls}장)")
    print(f"전체 해시: {now_hash[:12]}")

    if args.check:
        if not out.exists():
            sys.exit(f"중단: 고정 파일 없음 {out} (먼저 --check 없이 실행)")
        with open(out, encoding="utf-8") as f:
            saved = list(csv.DictReader(f))
        saved_hash = set_hash(saved)
        if saved_hash == now_hash:
            print(f"일치 — 고정 평가셋 그대로입니다 ({out.name})")
            return
        old = {r["file_name"]: r for r in saved}
        new = {r["file_name"]: r for r in rows}
        diff = sorted(set(old) ^ set(new)) + sorted(
            k for k in set(old) & set(new)
            if (old[k]["image_sha256"], old[k]["label_sha256"]) != (new[k]["image_sha256"], new[k]["label_sha256"]))
        sys.exit(f"불일치 — 고정 해시 {saved_hash[:12]} · 바뀐 파일 {len(diff)}개 (예: {diff[:5]})")

    if out.exists():
        sys.exit(f"중단: 이미 고정됨 → {out} (확인은 --check)")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    print(f"고정 완료 → {out}")


if __name__ == "__main__":
    main()
