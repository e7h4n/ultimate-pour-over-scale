"""Small-signal bridge excitation sweep and analog signal step in ngspice.
Run from the kit root. Includes the external network only, with a direct ideal reference.
Cross-check every frequency against a separate 2x2 complex nodal solve.
"""

import csv
import itertools
import json
import subprocess
from pathlib import Path

import numpy as np

dest = Path("raw/spice")
dest.mkdir(exist_ok=True, parents=True)
pads = {p[3]: p[0] for p in json.load(open("raw/Main.json"))["pads"]}
for n in [1, 2]:
    c = 101 + (n - 1) * 8
    for ref, nets in [
        (f"C{c}", [f"INP{n}", f"INN{n}"]),
        (f"C{c + 1}", [f"INP{n}", "GND"]),
        (f"C{c + 2}", [f"INN{n}", "GND"]),
        (f"R{80 + 2 * n}", [f"P{n}", f"INP{n}"]),
        (f"R{81 + 2 * n}", [f"N{n}", f"INN{n}"]),
    ]:
        assert [pads[f"{ref}.{i}"] for i in [1, 2]] == nets
    assert [pads[f"U{12 + n}.{i}"] for i in [15, 16, 19, 20, 21]] == [
        f"REFN{n}",
        f"REFP{n}",
        "V33",
        "V33",
        "V33",
    ]


def run(case, ckt, ctrl):
    f = dest / (case + ".cir")
    f.write_text(
        "* A5 ADS1232 external input / "
        + case
        + "\n"
        + ckt
        + "\n.control\nset numdgt=15\nset wr_singlescale\n"
        + ctrl
        + f"\nwrdata {case}.txt v(ap,an)\nquit\n.endc\n.end\n"
    )
    with (dest / (case + ".log")).open("w") as log:
        subprocess.run(
            ["ngspice", "-b", f.name],
            cwd=dest,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
    return np.loadtxt(dest / (case + ".txt")).T


fs_g = 3000
ratio = 0.002
vex = 3.3
sensitivity = vex * ratio / fs_g
ripple = 0.01
cases = {
    "nominal": (100, 100, 1, 1, 100),
    "plus_high": (100.1, 99.9, 1.05, 0.95, 100),
    "minus_high": (99.9, 100.1, 0.95, 1.05, 100),
    "paired_1pct": (100.1, 99.9, 1.01, 0.99, 100),
    "diff_low": (100, 100, 1, 1, 90),
    "diff_high": (100, 100, 1, 1, 110),
}


def rc(v):
    rp, rn, cp, cn, cd = v
    return f"""Rpos p ap {rp}
Rneg n an {rn}
Cdiff ap an {cd}n
Cpos ap 0 {cp}n
Cneg an 0 {cn}n"""


errors = []
with open("data/bridge_ac.csv", "w") as f:
    out = csv.writer(f)
    out.writerow(
        "bridge_ohm load_g case freq_Hz mag_diff_VperV residual_VperV equiv_g_pk_per_10mVpk max_mVpk_for_0p1g".split()
    )
    for R, load, (case, v) in itertools.product(
        [350, 1000], [0, 1000, 3000], cases.items()
    ):
        e = load / fs_g * ratio
        p = R * (1 - e)
        q = R * (1 + e)
        ckt = f"""Vex x 0 DC {vex} AC 1
R1 x p {p:.12g}
R2 p 0 {q:.12g}
R3 x n {q:.12g}
R4 n 0 {p:.12g}
""" + rc(v)
        # Evaluate exact requested frequencies with .ac lin to avoid interpolation.
        hz, re, im = run(f"ac_{R}_{load}_{case}", ckt, "ac lin 1000 1 1000")
        rp, rn, cp, cn, cd = v
        # Use the bridge's exact Thevenin equivalent with an ideal voltage excitation.
        gp, gn = [1 / (p * q / (p + q) + r) for r in [rp, rn]]
        jw = 2j * np.pi * hz * 1e-9
        a, b, d = gp + jw * (cp + cd), -jw * cd, gn + jw * (cn + cd)
        analytic = (gp * (1 + e) / 2 * (d + b) - gn * (1 - e) / 2 * (a + b)) / (
            a * d - b * b
        )
        meas = re + 1j * im
        err = max(abs(meas - analytic))
        errors.append(err)
        assert err < 1e-11
        # Ratio linearization: delta (Vdiff/Vref) = (Hsignal - e Href)*delta Vex / Vex
        residual = abs(meas - e)
        for i in [0, 4, 9, 19, 39, 49, 59, 79, 99, 119, 399, 999]:
            r = residual[i] if residual[i] > 1e-13 else 0
            out.writerow(
                [
                    R,
                    load,
                    case,
                    hz[i],
                    abs(meas[i]),
                    r,
                    ripple * r / sensitivity,
                    1000 * 0.1 * sensitivity / r if r else "inf",
                ]
            )
print("Maximum abs. error against nodal solution", max(errors))
with open("data/bridge_step.csv", "w") as f:
    out = csv.writer(f)
    out.writerow(
        "bridge_ohm case t10_us t90_us t99_us t99p9_us t99p99_us tau_us".split()
    )
    for R, case in itertools.product([350, 1000], ["nominal", "diff_low", "diff_high"]):
        v = cases[case]
        # 1 kg ideal step in bridge generated voltage. Source impedances each R/2.
        ckt = f"""Vpos p0 0 PULSE(1.65 1.6511 1u 1n 1n 5m 10m)
Vneg n0 0 PULSE(1.65 1.6489 1u 1n 1n 5m 10m)
Rbp p0 p {R / 2}
Rbn n0 n {R / 2}
""" + rc(v)
        t, z = run(f"step_{R}_{case}", ckt, "tran 0.25u 1.6m")
        times = np.interp([0.1, 0.9, 0.99, 0.999, 0.9999], z / 0.0022, (t - 1e-6) * 1e6)
        tau = (R + 200) * (v[-1] + 0.5) * 0.001
        assert abs(times[2] - np.log(100) * tau) < 0.02
        out.writerow([R, case, *times, tau])
