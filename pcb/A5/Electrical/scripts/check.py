"""Read-only checks on geometry and electrical evidence. Only NumPy and Shapely required."""

import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
import shapely as sh


def read(n):
    return json.loads(Path("raw", n + ".json").read_text())


def rows(n):
    return list(csv.DictReader(open("data/" + n + ".csv")))


def get(rows, **kw):
    a = [d for d in rows if all(d[k] == str(v) for k, v in kw.items())]
    assert len(a) == 1, kw
    return a[0]


def drop(n):
    d = read(n)["delta_mV"]
    return max(v for arr in d.values() for v in arr)


for n in ["Main", "Rear"]:
    d = read(n + "-DRC")
    assert all(
        not d[k] for k in ["violations", "schematic_parity", "unconnected_items"]
    )
    assert not any(s["violations"] for s in read(n + "-ERC")["sheets"])
    print(n, "KiCad rules / unrouted / parity OK")
a, b = read("Base"), read("Main")


def netpads(d):
    return Counter((n, key) for n, l, p, key, _, drill in d["pads"])


assert netpads(a) == netpads(b)


def bypin(d):
    return {
        (n, r): (l, pt)
        for n, l, pt, r, g, v in d["pads"]
        if r.split(".")[0].startswith(("R", "C"))
    }


pin1, pin2 = bypin(a), bypin(b)
moved = sorted(set(r.split(".")[0] for (n, r) in pin1 if pin1[n, r] != pin2[n, r]))
assert set(moved) == set("R82 R83 C101 C102 C103 R57 R58 R63 C51 C74".split()), moved
print("Same main pad netlist, moved", moved)
for key in ("tracks", "vias"):
    for net in "USB_DP USB_DM DBG_DP DBG_DM CK_P CK_N D0_P D0_N".split():

        def lines(d):
            return Counter(str(t) for t in d[key] if t[0] == net)

        assert lines(a) == lines(b), net
    print(key, len(a[key]), "->", len(b[key]), "USB/DSI unchanged")
print("Main HP B.Cu branch before package breakout")
g = sh.union_all(
    [sh.from_wkb(t) for n, l, t in b["zones"] if n == "HP" and l == 3]
    + [
        sh.LineString([p, q]).buffer(w / 2)
        for n, l, p, q, w in b["tracks"]
        if n == "HP" and l == 3
    ]
    + [sh.from_wkb(t) for n, l, p, k, t, v in b["pads"] if n == "HP" and l == 3]
)
assert any(
    part.covers(sh.Point(41.75, 16.5)) and part.covers(sh.Point(46.56, 20.51))
    for part in sh.get_parts(g.buffer(-0.254))
)
print(
    "B.Cu positive copper supports 0.508 mm along L2.2 to (46.56,20.51). Excludes package fan-in."
)
for ver in ("Base", "Main"):
    gap = min(float(d["min_gap_mm"]) for d in rows("clearance") if d["layout"] == ver)
    print(ver, "min same-layer signal-to-input gap in mm", round(gap, 6))
    if ver == "Main":
        assert gap > 2
    else:
        assert abs(gap - 0.115) < 1e-6
for net in ("INP1", "INN1"):
    d = get(rows("routes"), path=net)
    assert int(d["n_vias"]) == 1 and abs(float(d["planar_mm"]) - 1.64876) < 0.0001
    print(
        net, "pin to series resistor length mm", d["planar_mm"], "+", d["vertical_mm"]
    )


# Four source columns per board, validated by superposition and reciprocity.
def vector(label):
    return np.array(
        [read(label)["delta_mV"]["U1." + str(k)][0] for k in [26, 54, 76, 91]]
    )


def matrix(n):
    m = np.stack([vector(n + "col" + str(j)) for j in range(4)]).T
    assert np.max(abs(m - m.T)) < 1e-6
    assert np.max(abs(m.mean(axis=1) - vector(n + "45"))) < 1e-6
    return m


m0, m1 = matrix("../baseline/raw/HP"), matrix("HP")
assert np.all(m0 > m1) and np.all(m1 > 0)
print("45um response matrices, mOhm. Columns sink at U1.26,54,76,91")
print(m0.round(4), m1.round(4), sep="\n")
print("min/max fractional DC improvement", np.min(1 - m1 / m0), np.max(1 - m1 / m0))
for n, s in [
    ("../baseline/raw/HP", "../baseline/raw/stock-HP-0.0125"),
    ("HP", "stock-HP-0.0125"),
]:
    v = read(s)["rails"][0]
    assert v["worst_pad"] == "U1.91" and not v["unreached"]
    assert abs(v["worst_drop_mv"] - drop(n + "25")) < 1.5
    print(
        n,
        "max mV 180/90/45/25um FEM, 12.5um grid",
        *[round(drop(n + h), 3) for h in ["180", "90", "45", "25"]],
        v["worst_drop_mv"],
    )
files = [json.loads(f.read_text()) for f in sorted(Path("raw").glob("*.json"))]
solves = [d for d in files if "triangles" in d]
assert len(solves)==37, [d['case'] for d in solves]
for d in solves:
    assert (
        abs(d["details"]["energy_balance_error"]) < 1e-4
        and abs(d["details"]["kcl_error"]) < 1e-4
    )
print(len(solves), "FEM DC cases passed energy/KCL checks")
for c in ["gndusb", "gndhp"]:
    d = read(c)["delta_mV"]
    t = read("../baseline/raw/" + c)["delta_mV"]
    diff = max(abs(x - y) for k in d for x, y in zip(d[k], t[k]))
    print(c, "largest probe change uV", 1000 * diff)
print(
    "BAT+CELL+SYS+GND mV at 1A",
    sum(drop(k) for k in ["bat160", "cell160", "sys160", "gndbat"]),
)
print(
    "BUS+VBUS positive copper mV at 0.5A",
    sum(drop(k) for k in ["busR", "vbusR", "vbus160"]),
)
for pair in ["USB", "DSI"]:
    fd = float(get(rows("atlc"), pair=pair, case="fine")["Zdiff_ohm"])
    fe = float(get(rows("field_fem"), pair=pair, case="refined")["Zdiff_ohm"])
    assert abs(fe - fd) < 2
    print(pair, "atlc / FEM differential ohms", fd, round(fe, 3))
for family in ["RAD", "TF"]:
    lines = rows("routes")
    clk = get(lines, path=family + "_CLK")
    for key in ["planar_mm", "planar_plus_vertical_mm", "all_with_pad_pitch_mm"]:
        dt = [
            float(get(lines, path=family + s)[key]) - float(clk[key])
            for s in ["0", "1", "2", "3", "_CMD"]
        ]
        print(family, key, "data minus clock mm", np.round(dt, 3))
        assert max(map(abs, dt)) <= 1.27
for case in sorted(set(row["case"] for row in rows("sdio"))):
    lines = [r for r in rows("sdio") if r["case"] == case]
    assert len(lines) == 48 and all(int(r["crossings"]) == 1 for r in lines)
    for family in ("TF", "RAD"):
        d0, d1 = [
            max(
                abs(float(r["delta_vs_clock_ps"]))
                for r in lines
                if r["path"].startswith(family) and r["layout"] == name
            )
            for name in ("Base", "Main")
        ]
        print(
            case,
            family,
            "maximum absolute threshold offset ps",
            round(d0, 2),
            round(d1, 2),
        )
        assert d1 < d0

for g in [
    stage + "-" + mesh
    for stage in ("before", "after")
    for mesh in ("lo", "nom", "hi", "air", "wide")
]:
    f = read("field3d-" + g)
    assert max(f["residual"].values()) < 2e-9
    a, b = f["coupling_fF"].values()
    assert abs(a["USB_DM"] - b["USB_DP"]) < 1e-4
edges = rows("edges")
assert len(edges) == 30
resp = [
    float(d["diff_peak_nV"])
    for d in edges
    if d["geometry"].endswith("-hi")
    and d["edge_ns"] == "8"
    and d["skew_ns"] == "0"
    and d["cap_ESL_nH"] == "0.5"
    and d["active"] == "both"
]
assert (
    len(resp) == 4
    and abs(resp[0] - resp[1]) < 0.2
    and abs(resp[2] - resp[3]) < 0.1
    and resp[3] < resp[1]
)
print("8ns USB peak nV, coarse and refined timestep", np.round(resp, 3))
assert len(rows("bridge_ac")) == 432 and len(rows("bridge_step")) == 6
for r in rows("bridge_step"):
    assert abs(float(r["t99_us"]) - np.log(100) * float(r["tau_us"])) < 0.02
assert len(rows("drift")) == 144
for e in edges:
    if e["geometry"].startswith("before"):
        t = [
            r
            for r in edges
            if list(r.values())[1:7] == list(e.values())[1:7]
            and r["geometry"] == e["geometry"].replace("before", "after")
        ]
        assert len(t) == 1 and float(t[0]["diff_peak_nV"]) < float(e["diff_peak_nV"])
print("Lower local differential peak for all 15 matched edge or model cases")

print("All consistency checks passed. Simulation only.")
