"""타일 데이터셋 만들기 (작은 대상 대응)
- data/yolo_v3 의 train·val 이미지를 rows x cols 타일로 자르고 라벨 좌표를 타일 기준으로 다시 계산
- 기본: 미리보기(개수만 계산, 파일 생성 없음) / --apply: 실제 생성
- 원본 데이터(data/yolo_v3)는 읽기만 함. test·bridge_holdout 은 만들지 않음
"""
import argparse
import csv
import math
import sys
from collections import Counter
from pathlib import Path

import cv2
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]          # subject8_kimchi_detection
ROLES = ["train", "val"]
NAMES = ["나뭇잎·종이류", "플라스틱·돌·금속류", "나뭇가지류", "벌레류",
         "고무장갑", "병해·갈변", "파·고추"]      # 번호 재배치 금지 (4번 자리 유지)


def parse_args():
    p = argparse.ArgumentParser(description="타일 데이터셋 생성")
    p.add_argument("--src", default="data/yolo_v3", help="원본 YOLO 데이터셋 폴더")
    p.add_argument("--name", default="yolo_v3_tile2x2", help="출력 폴더 이름 (data/ 아래)")
    p.add_argument("--rows", type=int, default=2)
    p.add_argument("--cols", type=int, default=2)
    p.add_argument("--overlap", type=float, default=0.2, help="타일끼리 겹치는 비율 (타일 크기 기준)")
    p.add_argument("--min-keep", type=float, default=0.3, help="박스 면적이 이 비율 이상 타일 안에 있으면 남김")
    p.add_argument("--apply", action="store_true", help="실제로 파일 생성 (없으면 미리보기)")
    return p.parse_args()


def tile_rects(W, H, rows, cols, ov):
    """이미지 크기 → 타일 목록 [(행, 열, x0, y0, 폭, 높이)]"""
    tw = math.ceil(W / (cols - (cols - 1) * ov))
    th = math.ceil(H / (rows - (rows - 1) * ov))
    xs = [round(c * (W - tw) / (cols - 1)) if cols > 1 else 0 for c in range(cols)]
    ys = [round(r * (H - th) / (rows - 1)) if rows > 1 else 0 for r in range(rows)]
    return [(r, c, xs[c], ys[r], tw, th) for r in range(rows) for c in range(cols)]


def read_boxes(path, W, H):
    """YOLO txt → [(클래스, x1, y1, x2, y2)] (원본 픽셀 좌표)"""
    boxes = []
    for line in path.read_text().splitlines():
        v = line.split()
        if not v:
            continue
        cls, cx, cy, w, h = int(v[0]), *map(float, v[1:5])
        boxes.append((cls, (cx - w / 2) * W, (cy - h / 2) * H, (cx + w / 2) * W, (cy + h / 2) * H))
    return boxes


def clip_boxes(boxes, x0, y0, tw, th, min_keep):
    """타일 안에 들어오는 박스만 잘라서 타일 기준 YOLO 줄로 변환 → (줄 목록, 남긴 박스 번호)"""
    lines, kept = [], set()
    for i, (cls, x1, y1, x2, y2) in enumerate(boxes):
        ix1, iy1 = max(x1, x0), max(y1, y0)
        ix2, iy2 = min(x2, x0 + tw), min(y2, y0 + th)
        inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
        area = (x2 - x1) * (y2 - y1)
        if area <= 0 or inter / area < min_keep:
            continue
        cx, cy = ((ix1 + ix2) / 2 - x0) / tw, ((iy1 + iy2) / 2 - y0) / th
        w, h = (ix2 - ix1) / tw, (iy2 - iy1) / th
        lines.append(f"{cls} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
        kept.add(i)
    return lines, kept


def main():
    args = parse_args()
    src = PROJECT_ROOT / args.src
    out = PROJECT_ROOT / "data" / args.name
    out_yaml = PROJECT_ROOT / "configs" / f"dataset_{args.name.replace('yolo_', '')}.yaml"

    # ── 1. 사전 검사 ──
    problems = []
    items = {}
    for role in ROLES:
        img_dir, lbl_dir = src / "images" / role, src / "labels" / role
        if not img_dir.is_dir() or not lbl_dir.is_dir():
            problems.append(f"폴더 없음: {img_dir} 또는 {lbl_dir}")
            continue
        items[role] = sorted(img_dir.glob("*.jpg"))
        missing = [p.stem for p in items[role] if not (lbl_dir / f"{p.stem}.txt").exists()]
        if missing:
            problems.append(f"{role} 라벨 없음 {len(missing)}개 (예: {missing[:3]})")
    for o in (out, out_yaml):
        if o.exists():
            problems.append(f"이미 있음 → {o}")
    if problems:
        sys.exit("중단 (파일 만들지 않음)\n- " + "\n- ".join(problems))

    # ── 2. 타일 계산 (--apply 면 저장까지) ──
    index_rows = []
    print(f"{'역할':6s} 원본 → 타일(빈 타일) | 병해·갈변 원본 → 타일 | 전체 박스 원본 → 타일 | 어느 타일에도 못 들어간 박스")
    for role in ROLES:
        lbl_dir = src / "labels" / role
        if args.apply:
            (out / "images" / role).mkdir(parents=True)
            (out / "labels" / role).mkdir(parents=True)
        orig, tiled = Counter(), Counter()
        n_tiles = n_empty = n_dropped = 0
        for p in items[role]:
            if args.apply:
                img = cv2.imread(str(p))
                if img is None:
                    sys.exit(f"중단: 이미지를 읽지 못함 → {p}")
                H, W = img.shape[:2]
            else:
                W, H = Image.open(p).size
            boxes = read_boxes(lbl_dir / f"{p.stem}.txt", W, H)
            orig.update(b[0] for b in boxes)
            kept_any = set()
            for r, c, x0, y0, tw, th in tile_rects(W, H, args.rows, args.cols, args.overlap):
                lines, kept = clip_boxes(boxes, x0, y0, tw, th, args.min_keep)
                kept_any |= kept
                tiled.update(int(s.split()[0]) for s in lines)
                n_tiles += 1
                n_empty += not lines
                name = f"{p.stem}_r{r}c{c}"
                index_rows.append([role, f"{name}.jpg", p.name, x0, y0, tw, th, W, H])
                if args.apply:
                    cv2.imwrite(str(out / "images" / role / f"{name}.jpg"), img[y0:y0 + th, x0:x0 + tw],
                                [cv2.IMWRITE_JPEG_QUALITY, 95])
                    (out / "labels" / role / f"{name}.txt").write_text("\n".join(lines) + ("\n" if lines else ""))
            n_dropped += len(boxes) - len(kept_any)
        print(f"{role:6s} {len(items[role]):4d} → {n_tiles:5d}({n_empty:4d}) | {orig[5]:4d} → {tiled[5]:4d} | "
              f"{sum(orig.values()):5d} → {sum(tiled.values()):5d} | {n_dropped}")

    print("\n검사 통과")
    if not args.apply:
        print("미리보기만 했습니다. 실제로 만들려면 --apply 를 붙여 실행하세요.")
        return

    # ── 3. 색인 · yaml ──
    with open(out / "tiles_index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["role", "tile", "source", "x0", "y0", "tile_w", "tile_h", "src_w", "src_h"])
        w.writerows(index_rows)

    names_yaml = "\n".join(f'  {i}: "{n}"' for i, n in enumerate(NAMES))
    out_yaml.write_text(
        f"# {args.name}: {args.src} 를 {args.rows}x{args.cols} 타일로 자름 "
        f"(겹침 {args.overlap}, 박스 유지 기준 {args.min_keep})\n"
        f"# 분할 배정은 kimchi_v1과 같음 · test / bridge_holdout 은 넣지 않음\n"
        f"path: {out}\ntrain: images/train\nval: images/val\n"
        f"nc: {len(NAMES)}\nnames:\n{names_yaml}\n", encoding="utf-8")

    print(f"생성 완료\n- {out}\n- {out_yaml}")


if __name__ == "__main__":
    main()