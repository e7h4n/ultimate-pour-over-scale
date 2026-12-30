"""Compare switching delay under identical hypothetical pin models.
Lossless, single-ended lines, uniform propagation. Not an IBIS or compliance test.
Triangle distances yield equivalent three-terminal star arms including pull-up stubs."""

import csv, subprocess
from pathlib import Path
import numpy as np
from routes import load_data, path

out = Path("raw/sdio")
out.mkdir(exist_ok=True)


def copper(n, a, b):
    return sum(path(n, a, b)[:2])


def geometry(rev):
    load_data("raw/" + rev + ".json")
    models = []
    for pref, end, r, r0 in [("RAD", "U3", "R64", 71), ("TF", "J8", "R63", 65)]:
        k = pref + "_CLK"
        models.append([k, copper(k, "U1", r), copper(pref + "_SCK", r, end), 0])
        for j, suf in enumerate(["0", "1", "2", "3", "_CMD"]):
            n = pref + suf
            pull = "R" + str(r0 + j)
            a, b, c = (
                copper(n, x, y) for x, y in [("U1", end), ("U1", pull), (end, pull)]
            )
            arms = [(a + b - c) / 2, (a + c - b) / 2, (b + c - a) / 2]
            assert min(arms) > -1e-6
            models.append([n] + [max(t, 0) for t in arms])
    return models


boards = {rev: geometry(rev) for rev in ["Base", "Main"]}
with open("data/branches.csv", "w") as f:
    w = csv.writer(f)
    w.writerow(
        "layout path drive_to_branch_or_R_mm branch_or_R_to_receiver_mm pullup_stub_mm".split()
    )
    for rev in boards:
        for rec in boards[rev]:
            print(rev, rec[0], *(round(t, 3) for t in rec[1:]))
            w.writerow([rev, *rec])


def pulse(edge, rev, name, z, ro, cl, tr, step=2):
    window = 2.5 if name.startswith("quick") else 3.5
    tag = f"{rev}-{name}-" + ("rise" if edge else "fall")
    u, v0 = (0, 3.3) if edge else (3.3, 0)
    # Positive and negative transitions are simultaneous only for a common timing reference.
    deck = [
        "* SDIO one-way step including the clock resistor and pull-up branch at its measured location.",
        ".options method=gear maxord=2 reltol=1e-4 abstol=1e-10 vntol=2e-6",
        f"Vx src 0 PWL(0 {u} .5n {u} {tr + 0.5}n {v0} {window}n {v0})",
        "Vcc vcc 0 3.3",
    ]
    outs = []
    for i, (n, a, b, c) in enumerate(boards[rev]):
        # Collapse sub-mm tap to the receiver, preserving total length and the pull-up stub.
        clk = n.endswith("CLK")
        if not clk:
            assert b < 1
            a += b
            b = 0
        deck.extend(
            [f"Rsrc{i} src d{i} {ro}", f"Ta{i} d{i} 0 r{i} 0 Z0={z} TD={a * 6}p"]
        )
        if clk:
            deck.extend(
                [
                    f"R22x{i} r{i} s{i} 22",
                    f"Tb{i} s{i} 0 o{i} 0 Z0={z} TD={b * 6}p",
                    f"Crr{i} r{i} 0 .2p",
                    f"Css{i} s{i} 0 .2p",
                ]
            )
            end = f"o{i}"
        else:
            deck.extend(
                [
                    f"Tc{i} r{i} 0 p{i} 0 Z0={z} TD={c * 6}p",
                    f"Rpu{i} p{i} vcc 10k",
                    f"Cpad{i} p{i} 0 .2p",
                ]
            )
            end = f"r{i}"
        deck.append(f"Cload{i} {end} 0 {cl}p")
        outs.append("v(" + end + ")")
    deck += [
        ".control",
        "set numdgt=10",
        "set wr_singlescale",
        f"tran {step}p {window}n 0 {step}p",
        "linearize",
        "wrdata " + tag + ".dat v(src) " + " ".join(outs),
        "quit",
        ".endc",
        ".end",
    ]
    (out / (tag + ".cir")).write_text("\n".join(deck) + "\n")
    with (out / (tag + ".log")).open("w") as log:
        subprocess.run(
            ["ngspice", "-b", tag + ".cir"],
            stdout=log,
            stderr=subprocess.STDOUT,
            cwd=out,
            check=True,
            timeout=60,
        )
    t, src, *v = np.loadtxt(out / (tag + ".dat")).T
    assert t[-1] > (window - 0.01) * 1e-9

    def half(w, rise):
        a = (w[:-1] - 1.65) * (1 if rise else -1)
        b = (w[1:] - 1.65) * (1 if rise else -1)
        hit = np.flatnonzero((a < 0) & (b >= 0))
        assert len(hit) > 0
        j = hit[0]
        return (t[j] - a[j] * (t[j + 1] - t[j]) / (b[j] - a[j])) * 1e12, len(hit)

    for i, (w, rec) in enumerate(zip(v, boards[rev])):
        at, k = half(w, edge)
        clk, _ = half(v[i // 6 * 6], edge)
        yield [
            rev,
            name,
            z,
            ro,
            cl,
            tr,
            step,
            rec[0],
            ("rise" if edge else "fall"),
            at - half(src, edge)[0],
            at - clk,
            k,
            w.min(),
            w.max(),
        ]


cases = [
    ("mid", 50, 35, 6, 1),
    ("mid_fine", 50, 35, 6, 1, 1),
    ("quick", 50, 20, 3, 0.5),
    ("quick35", 50, 35, 3, 0.5),
    ("quick50", 50, 50, 3, 0.5),
    ("slow", 50, 50, 12, 2),
    ("loZ", 45, 35, 6, 1),
    ("hiZ", 55, 35, 6, 1),
    ("weak", 50, 50, 6, 1),
    ("strong", 50, 20, 6, 1),
    ("highC", 50, 35, 12, 1),
    ("lowC", 50, 35, 3, 1),
]
with open("data/sdio.csv", "w") as f:
    w = csv.writer(f)
    w.writerow(
        "layout case Z_ohm Rout_ohm load_pF ramp_ns max_step_ps path edge delay_ps delta_vs_clock_ps crossings min_V max_V".split()
    )
    for row in cases:
        for rev in boards:
            r = [q for edge in [True, False] for q in pulse(edge, rev, *row)]
            w.writerows(r)
            print(
                row[0],
                rev,
                max(i[11] for i in r),
                *(
                    round(max(abs(i[10]) for i in block), 1)
                    for block in [r[:6] + r[12:18], r[6:12] + r[18:]]
                ),
                flush=True,
            )
