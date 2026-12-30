"""Offline screening only. No connected instrument, GPIO, writes to hardware or flashing."""

import argparse
import csv
import itertools
import json
import math
from pathlib import Path

import numpy as np


def wiring(path):
    with path.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    obs = {"J4": {}, "J5": {}}
    for r in rows:
        j = r["socket"]
        pair = tuple(sorted([int(r["a"]), int(r["b"])]))
        if (
            j not in obs
            or r["ch"] != {"J4": "1", "J5": "2"}[j]
            or pair in obs[j]
            or pair not in itertools.combinations(range(1, 5), 2)
        ):
            raise ValueError("socket or pair")
        obs[j][pair] = float(r["Ohm"]) if r["Ohm"].strip() else None
    result = {}
    options = {"A": [(1, 2), (3, 4)], "B": [(1, 3), (2, 4)]}
    for j, g in obs.items():
        if len(g) != 6 or any(v is None for v in g.values()):
            result[j] = {
                "status": "unmeasured",
                "missing": 6 - sum(v is not None for v in g.values()),
            }
            continue
        if not all(math.isfinite(v) and v > 0 for v in g.values()):
            raise ValueError("invalid resistance")
        # Equal-arm full bridge: adjacent corner reads 3/4 R, opposite reads R.
        # +/-5% is an engineering screen. This cannot determine polarity,
        # which pair is safe to excite or the permitted voltage.
        matches = []
        for label, d in options.items():
            R = sum(g[i] for i in d) / 2
            if all(
                abs(v / (R if k in d else 0.75 * R) - 1) < 0.05 for k, v in g.items()
            ):
                matches.append(label)
        result[j] = (
            {"status": "topology only", "consistent": matches}
            if len(matches) == 1
            else {"status": "unresolved"}
        )
    return {
        "sockets": result,
        "power_authorized": False,
        "missing_evidence": [
            "OEM bridge type / rated excitation",
            "polarity and physical axis",
            "actual response under known load",
        ],
    }


def capture(path):
    lanes = [[], []]
    for line in path.read_text(encoding="utf-8").splitlines():
        if "A5FAULT" in line:
            raise ValueError("device fault")
        if "A5RAW" not in line:
            continue
        a = line.strip().split(",")
        if len(a) != 5 or a[0] != "A5RAW":
            raise ValueError("damaged line")
        us, ch, x, valid = map(int, a[1:])
        if ch not in (0, 1) or valid != 1 or us <= 0 or abs(x) >= 8388607:
            raise ValueError("invalid reading")
        lanes[ch].append([us, x])
    if min(map(len, lanes)) < 800:
        raise ValueError("capture at least 12 s at a fixed load, both channels")
    if any(abs(lanes[0][i][0] - lanes[1][i][0]) > 30000 for i in (0, -1)):
        raise ValueError("incomplete overlap")
    out = {}
    for k, l in enumerate(lanes):
        t, x = np.asarray(l, dtype=float).T
        dt = np.diff(t)
        if dt.min() < 10000 or dt.max() > 15000:
            raise ValueError("timing gap or duplicate")
        hz = 1e6 / dt.mean()
        if not 77.9 <= hz <= 82.5:
            raise ValueError("average conversion rate")
        x = x[t >= t[0] + 1e6]
        if np.ptp(x) == 0:
            raise ValueError("constant converter code")
        out[f"J{k + 4}"] = {
            "hz": hz,
            "max_us": int(dt.max()),
            "samples": len(x),
            "mean_codes": float(x.mean()),
            "sd_codes": float(x.std()),
            "last_minus_first_quarter_codes": float(
                x[-(len(x) // 4) :].mean() - x[: len(x) // 4].mean()
            ),
        }
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("wiring", "capture"))
    cli.add_argument("file", type=Path)
    args = cli.parse_args()
    print(
        json.dumps((wiring if args.mode == "wiring" else capture)(args.file), indent=2)
    )
