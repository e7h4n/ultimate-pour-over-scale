"""A5 bridge DC, wiring and small-signal sensitivity checks. Assumptions, not measurements."""

import csv
import itertools
import sys
from pathlib import Path

import numpy as np
from scipy.linalg import eigh

root = Path(__file__).resolve().parents[2]
out = Path(sys.argv[1])


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def save(name, labels, rows):
    with (out / (name + ".csv")).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(labels.split())
        w.writerows(rows)


def laplace(i, j):
    a = np.zeros(4)
    a[i] = 1
    a[j] = -1
    return np.outer(a, a)


coupling = read(out / "coupling.csv")


def bounded(top, offset, z, mult):
    # C dv/dt + G v = B du/dt. v = (P1,N1,INP1,INN1), u = (D+,D-,VBUS).
    # Separate analog RC and continuous normalized sinc4. For each bounded
    # source center the voltage at half swing; differentiating sinc4 gives
    # L1 norm 2 * max(kernel) = 4/(3T). Positive unity-gain PGA adds no gain.
    # Excludes lead inductance, nonlinear pickup, sampled-data aliasing, ground
    # voltage, supply injection, and unmodelled traces. Evaluate settled runs.
    B = np.zeros((4, 3))
    rows = [
        r
        for r in coupling
        if float(r["top_er"]) == top
        and int(r["offset_um"]) == offset
        and int(r["mesh_um"]) == 30
    ]
    assert len(rows) == 12
    for r in rows:
        i = ("P1", "N1", "INP1", "INN1").index(r["node"])
        j = ("USB_DP", "USB_DM", "VBUS").index(r["source"])
        B[i, j] = float(r["C_fF"]) * mult * 1e-15
    assert np.all(B > 0)
    C = np.diag(B.sum(axis=1) + [0, 0, 1e-9, 1e-9]) + 100e-9 * laplace(2, 3)
    G = np.diag([2 / z, 2 / z, 0, 0]) + (laplace(0, 2) + laplace(1, 3)) / 100
    poles, U = eigh(G, C)
    assert np.all(poles > 0)
    D = np.array([0.0, 0.0, 1.0, -1.0])
    # Modal impulse responses have areas r_i / pole_i.
    areas = ((D @ U) / poles)[:, None] * (U.T @ B)
    exact = D @ np.linalg.solve(G, B)
    assert np.allclose(exact, areas.sum(axis=0), atol=1e-17, rtol=1e-4)
    b = (
        abs(areas).sum(axis=0)
        * np.array([3.3, 3.3, 5.0])
        * 0.5
        * (4 / 3)
        * 82.4
        / 2.2e-6
    )
    return [top, offset, z, mult, sum(b[:2]), b[2], sum(b)]


save(
    "repetitive",
    "top_er offset_um ohm multiplier data_g supply_pad_g all_pads_g",
    [
        bounded(*args)
        for args in itertools.product([1.0, 3.5], [0, 800], [350, 1000], [1, 10, 100])
        if args[:2] != (1.0, 800)
    ],
)


def bridge_map(ch, real, jump, sensitivity):
    options = [r for r in entries if r["channel"] == str(ch)]

    def pins(a):
        return {
            r["function"]: int(r["Main socket"][-1]) - 1
            for r in options
            if r["hypothesis"] == a
        }

    # Full bridge, four nominally equal arms. Verify signed differential.
    a = pins(real)
    b = pins(jump)
    e = sensitivity * 0.001
    G = np.zeros((4, 4))
    for i, j, sign in [
        ("E+", "S+", -1),
        ("E+", "S-", 1),
        ("E-", "S+", 1),
        ("E-", "S-", -1),
    ]:
        G += laplace(a[i], a[j]) / (350 * (1 + sign * e))
    src = [b["E+"], b["E-"]]
    sig = [b["S+"], b["S-"]]
    p, n = np.linalg.solve(G[np.ix_(sig, sig)], -G[np.ix_(sig, src)] @ [3.3, 0])
    if jump == real:
        assert abs(p - n - 3.3 * e) < 1e-10
    else:
        assert abs(p - n) > 1
    return [
        ch,
        real,
        jump,
        sensitivity,
        p,
        n,
        (p - n) * 1000,
        int(abs(p - n) < 3.3 / 256 and min(p, n) > 1.5 and max(p, n) < 1.8),
    ]


entries = read(root / "pcb/A5/Assembly/Options.csv")
save(
    "selectors",
    "channel true fitted mV_per_V P_V N_V diff_mV in_range",
    [bridge_map(*a) for a in itertools.product([1, 2], "AB", "AB", [0.0, 2.0])],
)
rows = []
for s, load, offset in itertools.product([1, 2, 3], [1, 1.25], [0, 0.1]):
    diff = 3.3 * s * (load + offset)
    rows.append(
        [
            s,
            load,
            offset,
            diff,
            3300 / 256 - diff,
            3.3 * s * 1e3 / 3000,
            100 * 3.3 * s * 1e3 / 3000,
        ]
    )
save(
    "headroom",
    "mV_per_V load_fraction offset_fraction diff_mV margin_mV uV_per_g nV_per_01g",
    rows,
)
harness = read(root / "bom/A5/Harness.csv")
rows = []
for item in harness:
    if item["线号"] not in ["H03", "H04"]:
        continue
    length = float(item["路径 mm"])
    for (awg, ohm), z, dt, load in itertools.product(
        [(32, 0.538), (34, 0.856), (38, 2.165)], [350, 1000], [5, 10, 20], [1000, 3000]
    ):
        # Excitation wires only. Assume factory calibration at 20 C and
        # a constant bridge impedance. Ignore contacts, beam creep, hidden slack.
        lead = 2 * length * 0.001 * ohm
        error = load * ((z + lead) / (z + lead * (1 + 0.00393 * dt)) - 1)
        rows.append([item["线号"], length, awg, ohm, z, dt, load, lead, error])
save(
    "heating",
    "loom path_mm awg ohm_per_m bridge_Ohm delta_C load_g loop_Ohm error_g",
    rows,
)
rows = []
for current, shared in itertools.product(
    [0.1, 0.5, 1.0], [0.1, 0.5, 0.66, 1.0, 2.0, 5.0]
):
    # Only the voltage NOT shared between reference and excitation counts.
    dv = current * shared * 1e-3
    rows.append(
        [current, shared, 1e6 * dv, 1e6 * dv / 3.3, 1000 * dv / 3.3, 3000 * dv / 3.3]
    )
save("return", "amp uncompensated_mOhm delta_uV ppm error_1kg_g error_3kg_g", rows)
print("PASS selector permutations, modal integrals, copper and reference sensitivity")
