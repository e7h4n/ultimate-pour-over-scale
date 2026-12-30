"""Main-board routed pad-centre paths, avoiding pull-up stubs. Separate copper from package gaps."""

import csv
import itertools
import json
import math
from pathlib import Path

import networkx as nx
import shapely as sh

d = {}
z = [0, 0.1065, 1.4585, 1.565]


def node(l, p):
    return (l, *[round(x, 5) for x in p])


def load_data(path="raw/Main.json"):
    global d, pads
    d = json.loads(Path(path).read_text())
    pads = {p[3]: (p[0], node(p[1], p[2])) for p in d["pads"]}


load_data()


def path(n, start, end):
    ps = [k for k, (name, v) in pads.items() if name == n]

    def pin(ref):
        matches = [k for k in ps if k.split(".")[0] == ref]
        assert len(matches) == 1, (ref, ps)
        return pads[matches[0]][1]

    a, b = pin(start), pin(end)
    lines = [(node(l, p), node(l, q)) for name, l, p, q, w in d["tracks"] if name == n]
    nodes = set(itertools.chain.from_iterable(lines))
    g = nx.Graph()
    for x, y in lines:
        xy = math.dist(x, y)
        # include any endpoint lying on a segment, also catches unsplit T joints
        edge = sorted(
            [
                v
                for v in nodes
                if v[0] == x[0] and math.dist(x, v) + math.dist(v, y) < xy + 1e-8
            ],
            key=lambda v: math.dist(x, v),
        )
        for r, s in itertools.pairwise(edge):
            g.add_edge(r, s, mm=math.dist(r, s))
    for name, p, diam, _ in d["vias"]:
        if name != n:
            continue
        for pt in list(nodes):
            center = node(pt[0], p)
            if center != pt and math.dist(center, pt) <= diam / 2:
                g.add_edge(center, pt, mm=math.dist(center, pt), inpad=True)
                nodes.add(center)
    for name, p, _, _ in d["vias"]:
        if name != n:
            continue
        for v, w in itertools.combinations(
            [node(l, p) for l in range(4) if node(l, p) in nodes], 2
        ):
            g.add_edge(v, w, mm=abs(z[v[0]] - z[w[0]]))
    # Router snaps tracks on a grid. Connect centres only within their own pad outlines.
    for _, l, pt, key, wkb, _ in d["pads"]:
        if key not in ps:
            continue
        center = node(l, pt)
        poly = sh.from_wkb(wkb)
        for v in nodes:
            if v[0] == l and v != center and poly.covers(sh.Point(v[1:])):
                g.add_edge(center, v, mm=math.dist(center, v), inpad=True)
    assert a in g and b in g, (
        n,
        a,
        b,
        min(math.dist(a, p) for p in nodes),
        min(math.dist(b, p) for p in nodes),
    )
    p = nx.shortest_path(g, a, b, "mm")
    mm = sum(math.dist(x, y) for x, y in itertools.pairwise(p) if x[0] == y[0])
    vias = [abs(z[x[0]] - z[y[0]]) for x, y in itertools.pairwise(p) if x[0] != y[0]]
    spur = (
        sum(math.dist(x, y) for x, y in lines)
        - mm
        + sum(math.dist(x, y) for x, y in itertools.pairwise(p) if g[x][y].get("inpad"))
    )
    return mm, sum(vias), len(vias), spur, 0


def series(n1, r, n2, end):
    return (
        *[x + y for x, y in zip(path(n1, "U1", r), path(n2, r, end))][:4],
        math.dist(pads[r + ".1"][1], pads[r + ".2"][1]),
    )


if __name__ == "__main__":
    out = {}
    for pref, end, r in [("RAD", "U3", "R64"), ("TF", "J8", "R63")]:
        out[pref + "_CLK"] = series(pref + "_CLK", r, pref + "_SCK", end)
        for suf in ["0", "1", "2", "3", "_CMD"]:
            out[pref + suf] = path(pref + suf, "U1", end)
    for pol, r in [("P", "R141"), ("M", "R142")]:
        out["USB_D" + pol] = series("DBG_D" + pol, r, "USB_D" + pol, "J2")
    for net in ["CK_P", "CK_N", "D0_P", "D0_N"]:
        out[net] = path(net, "U1", "J1")
    for j in [1, 2]:
        for pol, k in [("P", 0), ("N", 1)]:
            out[f"IN{pol}{j}"] = path(f"IN{pol}{j}", f"R{80 + j * 2 + k}", f"U{12 + j}")
    with open("data/routes.csv", "w") as f:
        w = csv.writer(f)
        w.writerow(
            "path planar_mm vertical_mm n_vias non_path_planar_mm resistor_pad_pitch_mm planar_plus_vertical_mm all_with_pad_pitch_mm".split()
        )
        for n, (xy, dz, k, s, gap) in out.items():
            w.writerow([n, xy, dz, k, s, gap, xy + dz, xy + dz + gap])
            print(
                n, *(round(v, 3) for v in [xy, dz, k, s, gap, xy + dz, xy + dz + gap])
            )
