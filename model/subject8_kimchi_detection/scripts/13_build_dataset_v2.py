"""kimchi_v2 데이터셋 만들기
- 기존 분할 배정(manifests/*.csv)은 그대로, 라벨만 교과7 재라벨링 결과로 교체
- 기본: 미리보기(검사 + 분포표 출력, 파일 생성 없음) / --apply: 실제 생성
- 기존 v1 데이터(data/yolo), manifest, 교과7 파일은 읽기만 함
"""
import argparse
import csv
import os
import shutil
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]          # subject8_kimchi_detection
S7_DATA = PROJECT_ROOT.parent / "subject7_kimchi_labeling" / "data"

NEW_LABEL_DIR = S7_DATA / "final_result" / "final" / "txt"   # v2 라벨 (재라벨링 최종본)
WORKING_DIR = S7_DATA / "final_result" / "working" / "txt"   # 미저장 임시본
IMAGE_DIR = S7_DATA / "final" / "images"                     # 이미지 900장
OLD_LABEL_DIR = S7_DATA / "final" / "labels"                 # v1 라벨 (비교용)

ROLES = ["train", "val", "test", "bridge_holdout"]
OUT_YOLO = PROJECT_ROOT / "data" / "yolo_v2"
OUT_HOLDOUT = PROJECT_ROOT / "data" / "bridge_holdout_v2"
OUT_YAML = PROJECT_ROOT / "configs" / "dataset_v2.yaml"
OUT_SUMMARY = PROJECT_ROOT / "reports" / "dataset_v2_summary.csv"

NAMES = ["나뭇잎·종이류", "플라스틱·돌·금속류", "나뭇가지류", "벌레류",
         "고무장갑", "병해·갈변", "파·고추"]      # 번호 재배치 금지 (4번 자리 유지)
REMOVED_CLASSES = {4}                            # v2에서 쓰지 않는 클래스


def read_manifest(role):
    """manifests/{role}.csv 의 file_name → 확장자 뺀 이름 목록 (BOM 허용)"""
    path = PROJECT_ROOT / "manifests" / f"{role}.csv"
    if not path.exists():
        raise FileNotFoundError(f"manifest 없음: {path}")
    with open(path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if "file_name" not in (reader.fieldnames or []):
            sys.exit(f"중단: {path.name} 에 file_name 열이 없음 — 실제 열: {reader.fieldnames}")
        return [Path(r["file_name"]).stem for r in reader]


def check_label(path):
    """YOLO txt 검사 → (클래스별 박스 수, 오류 목록)"""
    counts, errors = Counter(), []
    for i, line in enumerate(path.read_text().splitlines(), 1):
        p = line.split()
        if not p:
            continue
        if len(p) != 5:
            errors.append(f"{path.name}:{i} 칸 수 {len(p)}")
            continue
        cls, coords = int(p[0]), list(map(float, p[1:]))
        if not 0 <= cls < len(NAMES):
            errors.append(f"{path.name}:{i} 클래스 {cls}")
        if not all(0.0 <= v <= 1.0 for v in coords):
            errors.append(f"{path.name}:{i} 좌표 범위")
        counts[cls] += 1
    return counts, errors


def count_dir(label_dir, stems):
    """폴더의 라벨들에서 클래스별 박스 수 · 그 클래스가 있는 이미지 수"""
    boxes, images = Counter(), Counter()
    for s in stems:
        f = label_dir / f"{s}.txt"
        if f.exists():
            c, _ = check_label(f)
            boxes.update(c)
            images.update(c.keys())
    return boxes, images


def link_or_copy(src, dst):
    """하드링크(용량 거의 0), 안 되면 복사"""
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="실제로 파일 생성 (없으면 미리보기)")
    ap.add_argument("--version", default="v2", help="출력 버전 이름 (예: v3)")
    ap.add_argument("--note", default="병해·갈변 라벨 보완 + 고무장갑(4) 라벨 제거 + 나뭇가지→나뭇잎 정정 4건", help="yaml 머리 주석")
    args = ap.parse_args()
    global OUT_YOLO, OUT_HOLDOUT, OUT_YAML, OUT_SUMMARY
    ver = args.version
    OUT_YOLO = PROJECT_ROOT / "data" / f"yolo_{ver}"
    OUT_HOLDOUT = PROJECT_ROOT / "data" / f"bridge_holdout_{ver}"
    OUT_YAML = PROJECT_ROOT / "configs" / f"dataset_{ver}.yaml"
    OUT_SUMMARY = PROJECT_ROOT / "reports" / f"dataset_{ver}_summary.csv"

    # ── 1. 사전 검사 ──
    problems = []
    for d in (NEW_LABEL_DIR, IMAGE_DIR, OLD_LABEL_DIR):
        if not d.is_dir():
            problems.append(f"폴더 없음: {d}")
    if WORKING_DIR.is_dir() and any(WORKING_DIR.glob("*.txt")):
        problems.append(f"미저장 임시본 있음: {WORKING_DIR} (프로그램에서 저장 후 다시 실행)")
    if problems:
        sys.exit("중단\n- " + "\n- ".join(problems))

    stems = {r: read_manifest(r) for r in ROLES}
    all_stems = [s for r in ROLES for s in stems[r]]
    new_labels = {p.stem for p in NEW_LABEL_DIR.glob("*.txt")}

    if len(all_stems) != len(set(all_stems)):
        problems.append("manifest 사이에 같은 이미지가 두 번 있음")
    missing_label = sorted(set(all_stems) - new_labels)
    extra_label = sorted(new_labels - set(all_stems))
    missing_image = [s for s in all_stems if not (IMAGE_DIR / f"{s}.jpg").exists()]
    if missing_label:
        problems.append(f"v2 라벨 없음 {len(missing_label)}개 (예: {missing_label[:3]})")
    if extra_label:
        problems.append(f"manifest에 없는 v2 라벨 {len(extra_label)}개 (예: {extra_label[:3]})")
    if missing_image:
        problems.append(f"이미지 없음 {len(missing_image)}개 (예: {missing_image[:3]})")

    format_errors, removed_left = [], Counter()
    for s in all_stems:
        f = NEW_LABEL_DIR / f"{s}.txt"
        if f.exists():
            c, e = check_label(f)
            format_errors += e
            for k in REMOVED_CLASSES:
                removed_left[k] += c.get(k, 0)
    if format_errors:
        problems.append(f"라벨 형식 오류 {len(format_errors)}건 (예: {format_errors[:3]})")
    for k, n in removed_left.items():
        if n:
            problems.append(f"제거하기로 한 {k}번({NAMES[k]}) 박스가 {n}개 남아 있음")

    # ── 2. 분포표 (v1 → v2) ──
    rows = []
    print(f"{'역할':15s} 이미지 | 병해·갈변 v1 → {ver} (이미지)        | 고무장갑 v1 → {ver}")
    for r in ROLES:
        ob, oi = count_dir(OLD_LABEL_DIR, stems[r])
        nb, ni = count_dir(NEW_LABEL_DIR, stems[r])
        print(f"{r:15s} {len(stems[r]):5d} | {ob[5]:4d}({oi[5]:3d}장) → {nb[5]:4d}({ni[5]:3d}장) | {ob[4]:4d} → {nb[4]:4d}")
        for c, name in enumerate(NAMES):
            rows.append([r, c, name, ob[c], nb[c], oi[c], ni[c]])

    if problems:
        sys.exit("\n중단 (파일 만들지 않음)\n- " + "\n- ".join(problems))
    print("\n검사 통과")
    if not args.apply:
        print("미리보기만 했습니다. 실제로 만들려면 --apply 를 붙여 실행하세요.")
        return

    # ── 3. 생성 ──
    for out in (OUT_YOLO, OUT_HOLDOUT, OUT_YAML, OUT_SUMMARY):
        if out.exists():
            sys.exit(f"중단: 이미 있음 → {out} (지우거나 이름을 바꾼 뒤 다시 실행)")

    for r in ROLES:
        base_img = OUT_HOLDOUT / "images" if r == "bridge_holdout" else OUT_YOLO / "images" / r
        base_lbl = OUT_HOLDOUT / "labels" if r == "bridge_holdout" else OUT_YOLO / "labels" / r
        base_img.mkdir(parents=True)
        base_lbl.mkdir(parents=True)
        for s in stems[r]:
            link_or_copy(IMAGE_DIR / f"{s}.jpg", base_img / f"{s}.jpg")
            shutil.copy2(NEW_LABEL_DIR / f"{s}.txt", base_lbl / f"{s}.txt")

    names_yaml = "\n".join(f'  {i}: "{n}"' for i, n in enumerate(NAMES))
    OUT_YAML.write_text(
        f"# kimchi_{ver}: {args.note}\n"
        f"# 분할 배정은 kimchi_v1과 같음 (Bridge Holdout은 data/{OUT_HOLDOUT.name}, 이 파일에 넣지 않음)\n"
        f"path: {OUT_YOLO}\ntrain: images/train\nval: images/val\ntest: images/test\n"
        f"nc: {len(NAMES)}\nnames:\n{names_yaml}\n", encoding="utf-8")

    OUT_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_SUMMARY, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["role", "class_id", "name", "v1_boxes", f"{ver}_boxes", "v1_images", f"{ver}_images"])
        w.writerows(rows)

    print(f"생성 완료\n- {OUT_YOLO}\n- {OUT_HOLDOUT}\n- {OUT_YAML}\n- {OUT_SUMMARY}")


if __name__ == "__main__":
    main()