"""kimchi_v4 데이터셋 만들기 — 기존 버전(기본 v2)에서 한 클래스의 작은 박스만 제거
- 분할 배정 · 이미지 · 다른 클래스 라벨은 그대로 (이미지는 하드링크)
- 대상 클래스(기본 5 병해·갈변) 박스 중 짧은 변(원본 px)이 --min-short 미만이면 제거
- 기본: 미리보기(검사 + 분포표, 파일 생성 없음) / --apply: 실제 생성
- 원본 데이터(data/yolo_{src}, data/bridge_holdout_{src})는 읽기만 함
"""
import argparse
import csv
import os
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]          # subject8_kimchi_detection
DATA = PROJECT_ROOT / "data"
ROLES = ["train", "val", "test", "bridge_holdout"]
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp")


def role_dirs(ver, role):
    """버전·역할 → (이미지 폴더, 라벨 폴더). holdout은 data/bridge_holdout_{ver}"""
    if role == "bridge_holdout":
        base = DATA / f"bridge_holdout_{ver}"
        return base / "images", base / "labels"
    base = DATA / f"yolo_{ver}"
    return base / "images" / role, base / "labels" / role


def find_image(img_dir, stem):
    for ext in IMAGE_EXTS:
        p = img_dir / f"{stem}{ext}"
        if p.exists():
            return p
    return None


def filter_label(text, w, h, target, min_short):
    """라벨 한 개 → (남길 줄, 원래 클래스별 수, 남은 클래스별 수, 오류)"""
    keep, before, after, errors = [], Counter(), Counter(), []
    for i, line in enumerate(text.splitlines(), 1):
        p = line.split()
        if not p:
            continue
        if len(p) != 5:
            errors.append(f"{i}행 칸 수 {len(p)}")
            continue
        cls = int(p[0])
        bw, bh = float(p[3]) * w, float(p[4]) * h
        before[cls] += 1
        if cls == target and min(bw, bh) < min_short:
            continue                                 # 작은 박스 제거
        keep.append(line.strip())
        after[cls] += 1
    return keep, before, after, errors


def link_or_copy(src, dst):
    """하드링크(용량 거의 0), 안 되면 복사"""
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="v2", help="원본 버전 (기본 v2)")
    ap.add_argument("--version", default="v4", help="만들 버전 (기본 v4)")
    ap.add_argument("--cls", type=int, default=5, help="작은 박스를 뺄 클래스 (기본 5 병해·갈변)")
    ap.add_argument("--min-short", type=float, default=30, help="짧은 변 최소 px, 원본 기준 (기본 30)")
    ap.add_argument("--apply", action="store_true", help="실제로 파일 생성 (없으면 미리보기)")
    args = ap.parse_args()

    src_yaml = PROJECT_ROOT / "configs" / f"dataset_{args.src}.yaml"
    out_yolo = DATA / f"yolo_{args.version}"
    out_holdout = DATA / f"bridge_holdout_{args.version}"
    out_yaml = PROJECT_ROOT / "configs" / f"dataset_{args.version}.yaml"
    out_summary = PROJECT_ROOT / "reports" / f"dataset_{args.version}_summary.csv"

    # ── 1. 읽기 + 검사 ──
    problems = []
    if not src_yaml.exists():
        problems.append(f"원본 yaml 없음: {src_yaml}")
    plan = {}                                         # role → [(이미지 경로, stem, 남길 줄)]
    totals = {}                                       # role → (before, after, img_before, img_after)
    for role in ROLES:
        img_dir, lbl_dir = role_dirs(args.src, role)
        if not lbl_dir.is_dir() or not img_dir.is_dir():
            problems.append(f"폴더 없음: {img_dir} 또는 {lbl_dir}")
            continue
        before, after, img_b, img_a = Counter(), Counter(), Counter(), Counter()
        items = []
        for lp in sorted(lbl_dir.glob("*.txt")):
            img = find_image(img_dir, lp.stem)
            if img is None:
                problems.append(f"이미지 없음: {img_dir}/{lp.stem}.*")
                continue
            w, h = Image.open(img).size
            keep, b, a, errs = filter_label(lp.read_text(), w, h, args.cls, args.min_short)
            problems += [f"{lp.name} {e}" for e in errs]
            before.update(b)
            after.update(a)
            img_b.update(b.keys())
            img_a.update(a.keys())
            items.append((img, lp.stem, keep))
        plan[role] = items
        totals[role] = (before, after, img_b, img_a)

    # ── 2. 분포표 ──
    c = args.cls
    print(f"클래스 {c} · 짧은 변 {args.min_short:g}px 미만 제거 ({args.src} → {args.version})")
    print(f"{'역할':15s} 이미지 | 박스 {args.src} → {args.version} (제거) | 그 클래스가 있는 이미지")
    rows = []
    for role, (b, a, ib, ia) in totals.items():
        print(f"{role:15s} {len(plan[role]):5d} | {b[c]:4d} → {a[c]:4d} ({b[c] - a[c]:3d}) | {ib[c]:3d}장 → {ia[c]:3d}장")
        for k in sorted(set(b) | set(a)):
            rows.append([role, k, b[k], a[k], ib[k], ia[k]])
        others = [k for k in b if k != c and b[k] != a[k]]
        if others:
            problems.append(f"{role}: 대상 아닌 클래스 수가 바뀜 {others}")

    if problems:
        sys.exit("\n중단 (파일 만들지 않음)\n- " + "\n- ".join(problems[:20]))
    print("\n검사 통과")
    if not args.apply:
        print("미리보기만 했습니다. 실제로 만들려면 --apply 를 붙여 실행하세요.")
        return

    # ── 3. 생성 ──
    for out in (out_yolo, out_holdout, out_yaml, out_summary):
        if out.exists():
            sys.exit(f"중단: 이미 있음 → {out} (지우거나 --version 을 바꾼 뒤 다시 실행)")

    for role, items in plan.items():
        img_out, lbl_out = role_dirs(args.version, role)
        img_out.mkdir(parents=True)
        lbl_out.mkdir(parents=True)
        for img, stem, keep in items:
            link_or_copy(img, img_out / img.name)
            (lbl_out / f"{stem}.txt").write_text("\n".join(keep) + ("\n" if keep else ""))

    note = f"{args.src} 기준, 클래스 {c} 박스 중 짧은 변 {args.min_short:g}px(원본) 미만 제거"
    body = [ln for ln in src_yaml.read_text(encoding="utf-8").splitlines() if not ln.startswith("#")]
    body = [re.sub(r"^path:.*", f"path: {out_yolo}", ln) for ln in body]
    out_yaml.write_text(
        f"# kimchi_{args.version}: {note}\n"
        f"# 분할 배정은 kimchi_v1과 같음 (Bridge Holdout은 data/{out_holdout.name}, 이 파일에 넣지 않음)\n"
        + "\n".join(body) + "\n", encoding="utf-8")

    out_summary.parent.mkdir(parents=True, exist_ok=True)
    with open(out_summary, "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["role", "class_id", f"{args.src}_boxes", f"{args.version}_boxes",
                     f"{args.src}_images", f"{args.version}_images"])
        wr.writerows(rows)

    print(f"생성 완료\n- {out_yolo}\n- {out_holdout}\n- {out_yaml}\n- {out_summary}")


if __name__ == "__main__":
    main()
