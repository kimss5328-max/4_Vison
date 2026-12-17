"""
30_build_synthetic.py — v5 합성 데이터 (병해·갈변 스티커 붙이기)

 export : 사람이 단 병해 박스(v4 원래 라벨 + 27번 real)를 잘라 '작게 줄이고 돌려서'
          v4_1s train 사진의 김치 위에 붙인 합성 사진을 만든다
          → 사람이 미리보기를 보고 work/keep 또는 work/reject 폴더로 옮김 (미분류는 제외)
 apply  : keep 에 들어간 합성 사진만 v4_1s train 에 더해 새 데이터셋(yolo_v5)을 만든다

- 24번 자동 라벨(57개)은 재료로 쓰지 않는다 (v4 라벨 + 27번 real 목록만 사용)
- 붙인 박스 짧은 변 30px 이상 (v4 기준), 기존 박스(모든 클래스)와 안 겹침
- 원본 이미지·라벨은 바뀌지 않음 (이미지 하드링크, 합성 사진만 새 파일)
- val/test 는 기준 yaml 이 가리키는 폴더 그대로 (평가는 실제 사진만)
- 붙이는 위치 찾기·가장자리 섞기는 20번 함수를 그대로 씀
"""
import argparse
import csv
import importlib.util
import random
from pathlib import Path

import cv2
import numpy as np
import yaml


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parent / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cp = _load("copypaste", "20_build_copypaste.py")  # resolve_split, label_path, read_labels, to_px, link_or_copy,
                                                 # ring_mean, pick_position, blend_paste, IMG_EXT


# ── 1. 재료(패치) 모으기: v4 원래 라벨 + 27번 real ─────────────
def cut_patch(img, lab, x1, y1, x2, y2, margin, src):
    H, W = img.shape[:2]
    if x1 - margin < 0 or y1 - margin < 0 or x2 + margin > W or y2 + margin > H or x2 <= x1 or y2 <= y1:
        return None  # 여백이 이미지 밖으로 나가면 제외
    return {"img": img[y1 - margin:y2 + margin, x1 - margin:x2 + margin].copy(),
            "color": cp.ring_mean(lab, x1, y1, x2, y2, margin),
            "short": min(x2 - x1, y2 - y1), "src": src}


def collect_patches(patch_imgs, semi_csv, cls, margin):
    by_name = {f.name: f for f in patch_imgs}
    semi = {}
    if semi_csv:
        for r in csv.DictReader(Path(semi_csv).open(encoding="utf-8")):
            semi.setdefault(r["image"], []).append(r)
    patches, n_v4, n_semi = [], 0, 0
    for name in sorted(set(by_name) | set(semi)):
        img_path = by_name.get(name)
        if img_path is None:
            print(f"[건너뜀] 사진이 없어요: {name}")
            continue
        boxes = []
        rows = [r for r in cp.read_labels(cp.label_path(img_path)) if r[0] == cls]
        img = None
        if rows or name in semi:
            img = cv2.imread(str(img_path))
        if img is None:
            continue
        H, W = img.shape[:2]
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        for r in rows:
            boxes.append(("v4", cp.to_px(r, W, H)[1:]))
        for r in semi.get(name, []):
            boxes.append(("semi", (int(float(r["x1n"]) * W), int(float(r["y1n"]) * H),
                                   int(float(r["x2n"]) * W), int(float(r["y2n"]) * H))))
        for kind, (x1, y1, x2, y2) in boxes:
            p = cut_patch(img, lab, x1, y1, x2, y2, margin, name)
            if p is None or p["color"] is None:
                continue
            p["kind"] = kind
            patches.append(p)
            n_v4 += kind == "v4"
            n_semi += kind == "semi"
    return patches, n_v4, n_semi


# ── 2. 패치 변형: 크기 줄이기 · 90° 회전 · 좌우 반전 ─────────
def pick_scale(p, want_small, a, rng):
    lo = max(a.scale_min, a.min_short / p["short"])          # 줄여도 짧은 변 30px 이상
    hi = a.scale_max
    if want_small:
        hi = min(hi, a.small_px / p["short"])               # 짧은 변 89px 이하로
    if lo > hi:
        return None
    return rng.uniform(lo, hi)


def transform(p, s, rot, flip, margin):
    img = p["img"]
    h, w = img.shape[:2]
    m2 = max(2, int(round(margin * s)))
    iw, ih = max(1, int(round((w - 2 * margin) * s))), max(1, int(round((h - 2 * margin) * s)))
    out = cv2.resize(img, (iw + 2 * m2, ih + 2 * m2), interpolation=cv2.INTER_AREA)
    out = np.rot90(out, rot).copy()
    if flip:
        out = out[:, ::-1].copy()
    return out, m2


# ── 3. 합성 사진 1장 ───────────────────────────────────────
def make_synth(bg_path, patches, a, rng):
    img = cv2.imread(str(bg_path))
    H, W = img.shape[:2]
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    rows = cp.read_labels(cp.label_path(bg_path))
    occupied = [cp.to_px(r, W, H)[1:] for r in rows]  # 모든 클래스 박스 피하기
    new = []
    for _ in range(rng.randint(a.k_min, a.k_max)):
        want_small = rng.random() < a.small_ratio
        for _try in range(20):  # 조건 맞는 패치 고르기
            p = rng.choice(patches)
            if p["src"] == bg_path.name:
                continue
            s = pick_scale(p, want_small, a, rng)
            if s is not None:
                break
        else:
            continue
        rot, flip = rng.randint(0, 3), rng.random() < 0.5
        pimg, m2 = transform(p, s, rot, flip, a.margin)
        outer = cp.pick_position(lab, {"img": pimg, "color": p["color"]}, occupied, m2, a.max_de, a.tries, rng)
        if outer is None:
            continue
        cp.blend_paste(img, pimg, outer, m2)
        inner = (outer[0] + m2, outer[1] + m2, outer[2] - m2, outer[3] - m2)
        occupied.append(outer)
        new.append({"box": inner, "src": p["src"], "kind": p["kind"], "scale": round(s, 3),
                    "rot": rot * 90, "flip": int(flip)})
    lines = [f"{r[0]} {r[1]:.6f} {r[2]:.6f} {r[3]:.6f} {r[4]:.6f}" for r in rows]
    for n in new:
        x1, y1, x2, y2 = n["box"]
        lines.append(f"{a.cls} {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} {(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}")
    return img, lines, new


def draw_review(img, new, out_path):
    vis = img.copy()
    for n in new:
        x1, y1, x2, y2 = n["box"]
        pad = max(20, (x2 - x1) // 2)
        cv2.rectangle(vis, (x1 - pad, y1 - pad), (x2 + pad, y2 + pad), (0, 255, 0), 3)  # 박스 바깥에 표시 → 경계 확인 가능
    W = vis.shape[1]
    scale = 1600 / W if W > 1600 else 1.0
    cv2.imwrite(str(out_path), cv2.resize(vis, (int(W * scale), int(vis.shape[0] * scale))))


# ── 4. export ──────────────────────────────────────────────
def export(a):
    work = Path(a.work)
    if work.exists():
        raise SystemExit(f"[중단] 작업 폴더가 이미 있어요: {work}")
    base_cfg = yaml.safe_load(Path(a.base).read_text(encoding="utf-8"))
    _, bg_dir = cp.resolve_split(base_cfg, a.base, "train")
    patch_cfg = yaml.safe_load(Path(a.patch_data).read_text(encoding="utf-8"))
    _, patch_dir = cp.resolve_split(patch_cfg, a.patch_data, "train")
    bg_imgs = [f for f in sorted(bg_dir.rglob("*")) if f.suffix.lower() in cp.IMG_EXT]
    patch_imgs = [f for f in sorted(patch_dir.rglob("*")) if f.suffix.lower() in cp.IMG_EXT]

    patches, n_v4, n_semi = collect_patches(patch_imgs, a.semi, a.cls, a.margin)
    print(f"재료 패치 {len(patches)}개 (v4 라벨 {n_v4} + 27번 real {n_semi}) / 배경 {len(bg_imgs)}장")
    if not patches:
        raise SystemExit("[중단] 패치가 0개예요")

    for d in ("keep", "reject", "_full/images", "_full/labels"):
        (work / d).mkdir(parents=True)
    rng = random.Random(a.seed)
    meta, n_box, n_small, zero = [], 0, 0, 0
    for i in range(a.n):
        bg = rng.choice(bg_imgs)
        img, lines, new = make_synth(bg, patches, a, rng)
        if not new:
            zero += 1
            continue
        name = f"syn{i:04d}_{bg.stem}"
        cv2.imwrite(str(work / "_full/images" / f"{name}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
        (work / "_full/labels" / f"{name}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        draw_review(img, new, work / f"{name}.jpg")
        for n in new:
            x1, y1, x2, y2 = n["box"]
            short = min(x2 - x1, y2 - y1)
            n_box += 1
            n_small += short <= a.small_px
            meta.append({"name": name, "background": bg.name, "patch_src": n["src"], "patch_kind": n["kind"],
                         "scale": n["scale"], "rot": n["rot"], "flip": n["flip"],
                         "x1": x1, "y1": y1, "x2": x2, "y2": y2, "short": short})
    with (work / "meta.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(meta[0]) if meta else ["name"])
        w.writeheader()
        w.writerows(meta)
    made = a.n - zero
    print(f"합성 사진 {made}장 / 붙인 병해 {n_box}개 (짧은 변 {a.small_px}px 이하 {n_small}개 = "
          f"{(n_small / n_box * 100 if n_box else 0):.0f}%) / 못 붙여서 버린 사진 {zero}장")
    print(f"미리보기: {work} (초록 네모 안에 붙인 병해)")
    print("자연스러우면 keep, 어색하면 reject 폴더로 옮긴 뒤 apply 를 실행하세요 (미분류는 제외)")


# ── 5. apply ───────────────────────────────────────────────
def apply(a):
    work = Path(a.work)
    if not (work / "meta.csv").exists():
        raise SystemExit(f"[중단] export 결과가 없어요: {work}")
    keep = sorted(p.stem for p in (work / "keep").glob("*.jpg"))
    n_reject = len(list((work / "reject").glob("*.jpg")))
    left = len(list(work.glob("*.jpg")))
    print(f"keep {len(keep)} / reject {n_reject} / 미분류 {left}")
    if not keep:
        raise SystemExit("[중단] keep 폴더가 비어 있어요")
    if left:
        print(f"[주의] 미분류 {left}장은 넣지 않아요")

    base_cfg = yaml.safe_load(Path(a.base).read_text(encoding="utf-8"))
    root, train_dir = cp.resolve_split(base_cfg, a.base, "train")
    out_root = root.parent / f"yolo_{a.version}"
    out_yaml = Path(a.base).parent / f"dataset_{a.version}.yaml"
    out_list = Path("reports") / f"synthetic_{a.version}.csv"
    if out_root.exists() or out_yaml.exists():
        raise SystemExit(f"[중단] 출력이 이미 있어요: {out_root} 또는 {out_yaml}")

    rel_train = train_dir.relative_to(root)
    train_imgs = [f for f in sorted(train_dir.rglob("*")) if f.suffix.lower() in cp.IMG_EXT]
    for f in train_imgs:  # 실제 사진·라벨 연결 (원본 안 바뀜)
        dst = out_root / f.relative_to(root)
        cp.link_or_copy(f, dst)
        lp = cp.label_path(f)
        if lp.exists():
            cp.link_or_copy(lp, cp.label_path(dst))
    for name in keep:  # 합성 사진 추가
        src_img = work / "_full/images" / f"{name}.jpg"
        src_lbl = work / "_full/labels" / f"{name}.txt"
        if not src_img.exists() or not src_lbl.exists():
            raise SystemExit(f"[중단] 원본 합성 파일이 없어요: {name}")
        dst_img = out_root / rel_train / f"{name}.jpg"
        cp.link_or_copy(src_img, dst_img)
        cp.link_or_copy(src_lbl, cp.label_path(dst_img))

    new_cfg = dict(base_cfg)
    new_cfg["path"] = str(out_root)
    new_cfg["train"] = str(rel_train)
    for key in ("val", "test"):
        if key in base_cfg:
            new_cfg[key] = str(cp.resolve_split(base_cfg, a.base, key)[1])  # 원래 폴더 절대경로
    out_yaml.write_text(yaml.safe_dump(new_cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

    keep_set = set(keep)
    rows = [r for r in csv.DictReader((work / "meta.csv").open(encoding="utf-8")) if r["name"] in keep_set]
    out_list.parent.mkdir(parents=True, exist_ok=True)
    with out_list.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    n_train = len([f for f in (out_root / rel_train).iterdir() if f.suffix.lower() in cp.IMG_EXT])
    print(f"생성 완료: {out_root} (train {n_train}장 = 실제 {len(train_imgs)} + 합성 {len(keep)}, "
          f"붙인 병해 {len(rows)}개) / {out_yaml} / {out_list}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["export", "apply"])
    ap.add_argument("--base", default="configs/dataset_v4_1s.yaml", help="배경·결과 기준 데이터셋 (서비스 모델 데이터)")
    ap.add_argument("--patch-data", default="configs/dataset_v4.yaml", help="재료: 사람이 단 v4 라벨")
    ap.add_argument("--semi", default="reports/semi_labels_v4_1s.csv", help="재료: 27번 real 목록 (없으면 '')")
    ap.add_argument("--work", default="reports/synth_v5", help="미리보기·keep/reject 작업 폴더")
    ap.add_argument("--version", default="v5")
    ap.add_argument("--cls", type=int, default=5)
    ap.add_argument("--n", type=int, default=150, help="만들 합성 사진 수")
    ap.add_argument("--k-min", type=int, default=1)
    ap.add_argument("--k-max", type=int, default=3)
    ap.add_argument("--scale-min", type=float, default=0.5)
    ap.add_argument("--scale-max", type=float, default=1.0)
    ap.add_argument("--small-px", type=int, default=89, help="작은 병해 기준(짧은 변 px)")
    ap.add_argument("--small-ratio", type=float, default=0.6, help="작게 붙일 비율")
    ap.add_argument("--min-short", type=int, default=30, help="붙인 박스 짧은 변 최소 = v4 기준")
    ap.add_argument("--margin", type=int, default=8)
    ap.add_argument("--max-de", type=float, default=15.0, help="주변 색 차이 허용값(Lab 거리)")
    ap.add_argument("--tries", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    if a.semi and not Path(a.semi).exists():
        raise SystemExit(f"[중단] 27번 real 목록이 없어요: {a.semi}  (안 쓰려면 --semi '')")
    export(a) if a.mode == "export" else apply(a)


if __name__ == "__main__":
    main()