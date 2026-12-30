"""Build a unit-only 2x2 calibration from a weighed fixture, not from displayed grams.
Rows: filter_g,server_g,j4_mean,j5_mean,holdout (0 fit / 1 independent validation).
"""

import argparse
import csv
from pathlib import Path

import numpy as np


def fit(path):
    with path.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    fields = ["filter_g", "server_g", "j4_mean", "j5_mean", "holdout"]
    v = np.array([[float(r[k]) for k in fields] for r in rows], float)
    if len(v) < 7 or not np.isfinite(v).all() or not np.isin(v[:, 4], [0, 1]).all():
        raise ValueError("Require labelled fit and holdout observations")
    if (v[:, :2] < 0).any() or (abs(v[:, 2:4]) >= 8388607).any():
        raise ValueError("Invalid masses or clipped raw observation")
    used = v[v[:, 4] == 0]
    check = v[v[:, 4] == 1]
    for g in (used, check):
        a, b = g[:, 0], g[:, 1]
        if (
            not ((a == 0) & (b == 0)).any()
            or not ((a > 0) & (b == 0)).any()
            or not ((a == 0) & (b > 0)).any()
        ):
            raise ValueError("Both sets need zero and each support loaded alone")
    if not ((check[:, 0] > 0) & (check[:, 1] > 0)).any():
        raise ValueError("Validate both supports loaded together")
    A = np.column_stack((np.ones(len(used)), used[:, :2]))
    c, _, rank, _ = np.linalg.lstsq(A, used[:, 2:4], rcond=None)
    if rank != 3 or np.linalg.cond(c[1:]) > 50:
        raise ValueError("Unidentifiable support directions")
    M = np.linalg.inv(c[1:]).T
    if (abs(M) > 1).any() or (abs(c[0]) >= 8388607).any():
        raise ValueError("Out of range coefficient")
    err = (v[:, 2:4] - c[0]) @ M.T - v[:, :2]
    worst = float(np.max(abs(np.column_stack((err, err.sum(axis=1))))))
    if worst > 0.10000001:
        raise ValueError(f"Residual {worst:.4g} g exceeds 0.10 g")

    def pair(x):
        return "{" + ", ".join(format(float(k), ".15g") for k in x) + "}"

    text = (
        "// Generated from measurements for one unit. Never reuse on another scale.\n"
    )
    text += "static const bridge_cal_t unit_cal = { .zero = " + pair(c[0]) + ",\n"
    text += "    .grams_per_count = {" + pair(M[0]) + ", " + pair(M[1]) + "} };\n"
    return text, worst


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("csv", type=Path)
    cli.add_argument("header", type=Path)
    args = cli.parse_args()
    data, worst = fit(args.csv)
    with args.header.open("x") as out:
        out.write(data)
    print(f"Fixture worst residual (axes and sum) {worst:.6f} g")
