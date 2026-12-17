"""
29_plot_curves.py — 학습 곡선(epoch별 loss·성능) 비교

여러 runs/<이름>/results.csv를 읽어 한 그림에 겹쳐 그리고,
모델마다 "언제 가장 좋았는지"를 숫자로 출력한다. (학습 없음, GPU 불필요)
- 그래프 글자는 한글 폰트 문제를 피하려고 영어로 씀
- results.csv의 성능은 전체 클래스 기준 (병해만 따로는 없음)
"""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

PANELS = [  # (제목, [(컬럼, 선 모양)])
    ("box loss (train - / val --)", [("train/box_loss", "-"), ("val/box_loss", "--")]),
    ("cls loss (train - / val --)", [("train/cls_loss", "-"), ("val/cls_loss", "--")]),
    ("mAP50 (val)", [("metrics/mAP50(B)", "-")]),
    ("mAP50-95 (val)", [("metrics/mAP50-95(B)", "-")]),
]


def read_results(run_dir):
    with open(Path(run_dir) / "results.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    cols = {}
    for r in rows:
        for k, v in r.items():
            cols.setdefault(k.strip(), []).append(float(v))
    return cols


def summary(name, c):
    ep = c["epoch"]
    m = c["metrics/mAP50-95(B)"]
    vl = c["val/cls_loss"]
    best = max(range(len(m)), key=lambda i: m[i])
    low = min(range(len(vl)), key=lambda i: vl[i])
    last10 = sum(m[-10:]) / len(m[-10:])
    print(f"{name:28s} epoch {int(ep[-1]):3d} | mAP50-95 최고 {m[best]:.3f} @ {int(ep[best]):3d} "
          f"/ 마지막 10개 평균 {last10:.3f} | val cls_loss 최저 @ {int(ep[low]):3d} "
          f"(마지막 {vl[-1]:.3f} / 최저 {vl[low]:.3f})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="+", default=["runs/baseline_v4_1", "runs/baseline_v4_1s"])
    ap.add_argument("--out", default="reports/curves_v4_1_vs_v4_1s.png")
    a = ap.parse_args()

    data = {}
    for r in a.runs:
        if not (Path(r) / "results.csv").exists():
            print(f"건너뜀(results.csv 없음): {r}")
            continue
        data[Path(r).name] = read_results(r)
    if not data:
        raise SystemExit("그릴 results.csv가 없음")

    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    for ax, (title, series) in zip(axes.flat, PANELS):
        for i, (name, c) in enumerate(data.items()):
            color = f"C{i}"
            for col, ls in series:
                if col in c:
                    ax.plot(c["epoch"], c[col], ls, color=color, label=name if ls == "-" else None)
        ax.set_title(title)
        ax.set_xlabel("epoch")
        ax.grid(alpha=0.3)
    axes[0][0].legend(fontsize=8)
    fig.tight_layout()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.out, dpi=120)

    for name, c in data.items():
        summary(name, c)
    print(f"저장: {a.out}")


if __name__ == "__main__":
    main()
