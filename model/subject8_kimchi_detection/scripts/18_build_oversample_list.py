"""오버샘플링용 학습 목록 만들기
- data/yolo_{version}/images/train 전체 + 대상 클래스(기본 5 병해·갈변)가 있는 이미지를 (factor-1)번 더 적은
  이미지 경로 목록(txt)과, 그 목록을 train으로 쓰는 yaml을 만든다
- 이미지·라벨은 복사하지 않음 (Ultralytics가 목록의 경로를 그대로 읽음, 같은 경로가 여러 번 있으면 여러 번 학습)
- val·test는 원래 yaml 그대로 (고정 평가셋 유지)
- 기본: 미리보기 / --apply: 파일 생성
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]          # subject8_kimchi_detection
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp")


def label_classes(label_path):
    """라벨 파일 → 클래스별 박스 수"""
    if not label_path.exists():
        return Counter()
    return Counter(int(line.split()[0]) for line in label_path.read_text().splitlines() if line.split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v4", help="데이터셋 버전 (기본 v4)")
    ap.add_argument("--cls", type=int, default=5, help="늘릴 클래스 (기본 5 병해·갈변)")
    ap.add_argument("--factor", type=int, default=2, help="그 클래스가 있는 이미지를 몇 배로 (기본 2)")
    ap.add_argument("--apply", action="store_true", help="실제로 파일 생성 (없으면 미리보기)")
    args = ap.parse_args()
    if args.factor < 2:
        sys.exit("중단: --factor는 2 이상")

    tag = f"{args.version}_os{args.factor}"
    img_dir = PROJECT_ROOT / "data" / f"yolo_{args.version}" / "images" / "train"
    lbl_dir = PROJECT_ROOT / "data" / f"yolo_{args.version}" / "labels" / "train"
    src_yaml = PROJECT_ROOT / "configs" / f"dataset_{args.version}.yaml"
    out_txt = PROJECT_ROOT / "configs" / f"train_{tag}.txt"
    out_yaml = PROJECT_ROOT / "configs" / f"dataset_{tag}.yaml"

    for p in (img_dir, lbl_dir, src_yaml):
        if not p.exists():
            sys.exit(f"중단: 없음 {p}")

    images = sorted(p for p in img_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    lines, before, after = [], Counter(), Counter()
    extra_images = 0
    for img in images:
        counts = label_classes(lbl_dir / f"{img.stem}.txt")
        repeat = args.factor if counts[args.cls] else 1
        extra_images += repeat - 1
        lines += [str(img)] * repeat
        for k, n in counts.items():
            before[k] += n
            after[k] += n * repeat

    print(f"{tag}: train 이미지 {len(images)}장 → 목록 {len(lines)}줄 (클래스 {args.cls} 있는 이미지 {extra_images // (args.factor - 1)}장 × {args.factor})")
    print("클래스  박스(원래 → 학습 때 보는 횟수)")
    for k in sorted(before):
        mark = "  ← 대상" if k == args.cls else ""
        print(f"{k:>4}   {before[k]:5d} → {after[k]:5d}{mark}")

    if not args.apply:
        print("\n미리보기만 했습니다. 실제로 만들려면 --apply 를 붙여 실행하세요.")
        return

    for out in (out_txt, out_yaml):
        if out.exists():
            sys.exit(f"중단: 이미 있음 → {out}")

    out_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
    body = [ln for ln in src_yaml.read_text(encoding="utf-8").splitlines() if not ln.startswith("#")]
    if not any(re.match(r"^train:", ln) for ln in body):
        sys.exit(f"중단: {src_yaml.name}에 train: 줄이 없음")
    body = [re.sub(r"^train:.*", f"train: {out_txt}", ln) for ln in body]
    out_yaml.write_text(
        f"# kimchi_{tag}: {args.version} train에서 클래스 {args.cls}가 있는 이미지를 {args.factor}배로 (목록 방식)\n"
        f"# val·test는 dataset_{args.version}.yaml과 같음 (고정 평가셋 유지)\n"
        + "\n".join(body) + "\n", encoding="utf-8")
    print(f"\n생성 완료\n- {out_txt}\n- {out_yaml}")


if __name__ == "__main__":
    main()
