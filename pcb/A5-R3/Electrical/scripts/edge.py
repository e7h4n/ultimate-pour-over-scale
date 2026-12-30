"""Drive the local J2 parasitic network with a hypothetical USB edge.
A two-arm zero-load Thevenin equivalent produces the bridge's incremental impedances.
Edge is a half-cosine, 0 to 100% in the time listed. Here voltages are deviations
about the DC operating point, not ADC samples or static weighing errors.
"""

import csv
import json
import subprocess
from pathlib import Path

import numpy as np

dest = Path("raw/edges")
dest.mkdir(exist_ok=True, parents=True)


def case(geo, edge=8, skew=0, L=0, R=0, sign="both", refine=False):
    tag = f"{geo}-{edge}ns-{skew}delay-{L}nH-{R}ohm-{sign}" + (
        "-zoom" if refine else ""
    )
    d = json.loads(Path("raw/field3d-" + geo + ".json").read_text())
    cap = d["coupling_fF"]

    def trans(n, shift, direction):
        if direction == "off":
            return f"V{n} {n} 0 0"
        # smooth analytic half cosine, without an artificial slope step
        return f"B{n} {n} 0 v=1.65*(1-{direction}*cos(3.141592653589793*min(1,max(0,(time-{12 + shift}n)/{edge}n))))"

    def branch(n, x, y, c):
        if not L:
            return f"C{n} {x} {y} {c}n"
        return f"R{n} {x} r{n} {R}\nL{n} r{n} l{n} {L}n\nC{n} l{n} {y} {c}n"

    lines = [
        "* Incremental J2 USB edge to ADS1232 input. Bridge 350 ohm.",
        ".options reltol=1e-6 vntol=1e-13 abstol=1e-16 method=gear maxord=2",
        trans("dp", 0, "off" if sign == "dm" else 1),
        trans("dm", skew, -1),
        "Rbp p 0 175",
        "Rbn n 0 175",
        "R82 p a 100",
        "R83 n b 100",
        branch("101", "a", "b", 100),
        branch("102", "a", "0", 1),
        branch("103", "b", "0", 1),
    ]
    for u in ["dp", "dm"]:
        for src, q in [("P1", "p"), ("N1", "n"), ("INP1", "a"), ("INN1", "b")]:
            lines.append(f"C{u}{q} {u} {q} {cap['USB_' + u.upper()][src]}f")
    step = 0.0125 if refine else 0.05
    lines += [
        ".control",
        "set numdgt=10",
        "set wr_singlescale",
        f"tran {step}n 160n 0 {step}n",
        f"wrdata {tag}.txt v(a,b) v(a) v(b) v(dp) v(dm)",
        "quit",
        ".endc",
        ".end",
    ]
    file = dest / (tag + ".cir")
    file.write_text("\n".join(lines) + "\n")
    with (dest / (tag + ".log")).open("w") as l:
        subprocess.run(
            ["ngspice", "-b", file.name],
            stdout=l,
            stderr=subprocess.STDOUT,
            cwd=dest,
            check=True,
        )
    t, diff, v1, v2, p, m = np.loadtxt(dest / (tag + ".txt")).T
    assert t[-1] > 159e-9 and (np.ptp(p) > 3.29 or sign == "dm") and np.ptp(m) > 3.29
    cm = (v1 + v2) / 2
    out = [
        geo,
        edge,
        skew,
        L,
        R,
        sign,
        step,
        max(abs(diff)) * 1e9,
        max(abs(cm)) * 1e6,
        diff[-1] * 1e9,
    ]
    print(*out[:7], *(round(v, 3) for v in out[7:]))
    return out


with open("data/edges.csv", "w") as f:
    w = csv.writer(f)
    w.writerow(
        "geometry edge_ns skew_ns cap_ESL_nH cap_ESR_ohm active step_ns diff_peak_nV common_peak_uV diff_end_nV".split()
    )
    for stage in ("before-", "after-"):
        for name in ("lo", "nom", "hi", "air", "wide"):
            w.writerow(case(stage + name))
        for edge in [4, 8, 20]:
            for L, R in [(0, 0), (0.5, 0.05)]:
                w.writerow(case(stage + "hi", edge=edge, L=L, R=R, skew=0.5))
        w.writerow(case(stage + "hi", L=0.5, R=0.05))
        w.writerow(case(stage + "hi", L=0.5, R=0.05, refine=True))
        w.writerow(case(stage + "hi", sign="dm"))
        w.writerow(case(stage + "hi", sign="dm", L=0.5, R=0.05))
