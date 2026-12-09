"""
22_color_combo.py
21번 결과(csv)로 특징을 '합친 점수'가 병해/정상을 얼마나 잘 나누는지(AUC) 확인하고,
필터 기준값(병해를 keep% 남기는 값)에서 정상이 몇 % 걸러지는지 본다. 학습·이미지 읽기 없음.

- 합치는 방법: train 평균·표준편차로 표준화(z) → 병해 쪽이 커지도록 부호 맞춤 → 평균
- 기준값은 train에서 정하고 val로 확인
"""
import argparse
import csv
import importlib.util
from pathlib import Path

import numpy as np

# 21번의 auc 함수를 그대로 사용 (중복 작성 방지)
_spec = importlib.util.spec_from_file_location("color_check", Path(__file__).parent / "21_color_check.py")
_cc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cc)
auc = _cc.auc

COMBOS = [
    ["grad_ratio"],
    ["d_L"],
    ["grad_ratio", "d_L"],
    ["grad_ratio", "d_L", "in_H"],
    ["grad_ratio", "d_L", "dark_depth"],
    ["grad_ratio", "d_L", "in_H", "dark_depth"],
]


def load(csv_path):
    rows = list(csv.DictReader(Path(csv_path).open(encoding="utf-8")))
    if not rows:
        raise SystemExit("[중단] csv가 비어 있어요")
    return rows


def arrays(rows, split, feats):
    sel = [r for r in rows if r["split"] == split]
    X = np.array([[float(r[f]) for f in feats] for r in sel])
    y = np.array([r["label"] == "disease" for r in sel])
    return X, y


def fit_scaler(X, y):
    """train 기준 평균·표준편차, 그리고 병해가 큰 쪽이 되도록 부호(+1/-1)"""
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1.0
    sign = np.array([1.0 if auc(X[y, j], X[~y, j]) >= 0.5 else -1.0 for j in range(X.shape[1])])
    return mu, sd, sign


def score(X, mu, sd, sign):
    return (((X - mu) / sd) * sign).mean(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="reports/color_check_v4.csv")
    ap.add_argument("--keep", type=float, default=0.9, help="필터 후 남길 병해 비율(train 기준)")
    args = ap.parse_args()

    rows = load(args.csv)
    print(f"{'조합':<40} | {'train AUC':>9} {'val AUC':>7} | {'val 병해 남음':>11} {'val 정상 걸러짐':>13}")
    for feats in COMBOS:
        Xtr, ytr = arrays(rows, "train", feats)
        Xva, yva = arrays(rows, "val", feats)
        mu, sd, sign = fit_scaler(Xtr, ytr)
        s_tr, s_va = score(Xtr, mu, sd, sign), score(Xva, mu, sd, sign)
        thr = np.quantile(s_tr[ytr], 1 - args.keep)   # train 병해의 keep%가 남는 기준값
        kept = (s_va[yva] >= thr).mean()
        removed = (s_va[~yva] < thr).mean()
        print(f"{' + '.join(feats):<40} | {auc(s_tr[ytr], s_tr[~ytr]):9.2f} {auc(s_va[yva], s_va[~yva]):7.2f} | "
              f"{kept:11.0%} {removed:13.0%}")
    print(f"\n기준값: train 병해의 {args.keep:.0%}가 남도록 정함 → val에서 병해가 얼마나 남고 정상이 얼마나 걸러지는지")


if __name__ == "__main__":
    main()