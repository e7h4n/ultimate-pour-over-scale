"""Sensitivity calculations, not a measured USB model. Requires ngspice 42 and NumPy."""

import csv
import subprocess
import sys
from pathlib import Path

import numpy as np

out = Path(sys.argv[1]).resolve()
work = out / "spice"
work.mkdir(exist_ok=True)


def solve(name, deck):
    (work / (name + ".cir")).write_text(deck)
    result = subprocess.run(
        ["ngspice", "-b", name + ".cir"],
        cwd=work,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if result.returncode or "aborted" in result.stderr:
        raise RuntimeError(result.stderr[-600:])
    data = np.loadtxt(work / "wave.txt")
    return data


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


caps = read(out / "coupling.csv")


def study(top, off, z, setting, edge, factor=1):
    vals = [
        r
        for r in caps
        if int(r["mesh_um"]) == 30
        and float(r["top_er"]) == top
        and int(r["offset_um"]) == off
    ]
    assert len(vals) == 12
    connections = "\n".join(
        f"C{k + 20} {r['source']} {r['node']} {float(r['C_fF']) * factor:.9g}f"
        for k, r in enumerate(vals)
    )
    levels = {
        "vbus": ((0, 0), (0, 0), (0, 5)),
        "data": ((0, 3.3), (3.3, 0), (5, 5)),
        "attach": ((0, 3.3), (0, 0), (5, 5)),
    }
    ramps = "\n".join(
        f"V{i} {pin} 0 pwl(0 {a} 2u {a} {2 + edge * 0.001:.9g}u {b})"
        for i, (pin, (a, b)) in enumerate(
            zip(("USB_DP", "USB_DM", "VBUS"), levels[setting])
        )
    )
    deck = f"""A5, unloaded bridge differential Thevenin source. SI scale, nominal values
.options reltol=1e-6 abstol=1e-16 vntol=1e-13 method=gear numdgt=14
{ramps}
{connections}
Rp P1 0 {z * 0.5}
Rn N1 0 {z * 0.5}
R82 P1 INP1 100
R83 N1 INN1 100
C101 INP1 INN1 100n
C102 INP1 0 1n
C103 INN1 0 1n
Ediff diff 0 INP1 INN1 1
Rpga diff filt 2210
Cpga filt 0 100n
.control
set wr_singlescale
set numdgt=14
tran 0.5u 4m 0 0.5u
wrdata wave.txt v(diff) v(filt)
quit
.endc
.end
"""
    d = solve(f"edge_{top}_{off}_{z}_{setting}_{edge}_{factor}", deck)
    assert d[-1, 0] >= 0.00399
    t, a, f = d.T
    # Four 1-period box filters. Positive normalized kernel; max is 2/(3T).
    # Bound for ONE transition at arbitrary sample phase from integrated |LPF|.
    integral = np.trapezoid(abs(f), t)
    bound = integral * (2 / 3) * 82.4
    assert abs(f[-1]) < max(abs(f)) * 1e-4
    return [
        top,
        off,
        z,
        setting,
        edge,
        factor,
        max(abs(a)) * 1e9,
        max(abs(f)) * 1e9,
        bound * 1e9,
        bound / 2.2e-6,
    ]


def frequencies(z):
    # Independently solve low-pass response and compare to closed form.
    d = solve(
        f"rc_{z}",
        f"""A5 RC check
Vdiff src 0 ac 1
R1 src p {z / 2 + 100}
R2 n 0 {z / 2 + 100}
C101 p n 100n
C102 p 0 1n
C103 n 0 1n
.control
set wr_singlescale
set numdgt=14
ac dec 100 1 1meg
wrdata wave.txt mag(v(p)-v(n))
quit
.endc
.end
""",
    )
    fc = 1 / (2 * np.pi * (z + 200) * 100.5e-9)
    actual = np.interp(2**-0.5, d[::-1, 1], d[::-1, 0])
    assert abs(actual / fc - 1) < 0.0003
    return [z, fc, actual, 100 * (actual / fc - 1)]


with (out / "rc.csv").open("w") as f:
    w = csv.writer(f)
    w.writerow(["bridge_ohm", "formula_Hz", "spice_Hz", "diff_percent"])
    for z in (350, 1000):
        w.writerow(frequencies(z))
with (out / "steps.csv").open("w") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "top_er",
            "offset_um",
            "bridge_Ohm",
            "edge",
            "slew_ns",
            "C_multiplier",
            "ADC_input_peak_nV",
            "PGA_model_peak_nV",
            "one_edge_sinc4_bound_nV",
            "equiv_g",
        ]
    )
    for top, off, factor in [
        (1, 0, 1),
        (3.5, 0, 1),
        (3.5, 800, 1),
        (3.5, 0, 10),
        (3.5, 0, 100),
    ]:
        for z in (350, 1000):
            for typ, dt in [("data", 4), ("attach", 10), ("vbus", 1000)]:
                w.writerow(study(top, off, z, typ, dt, factor))
