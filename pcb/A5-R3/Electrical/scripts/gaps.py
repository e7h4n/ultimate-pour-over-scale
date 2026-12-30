"""Distances of physical copper on a common layer. PCB-side local contacts, no plug model."""

from pathlib import Path
import shapely as sh, json, math, csv


def geometry(d, sel, l):
    g = [(k, sh.from_wkb(s)) for n, j, p, k, s, t in d["pads"] if n in sel and j == l]
    g += [
        (n + "/via", sh.Point(p).buffer(w / 2, quad_segs=32))
        for n, p, w, r in d["vias"]
        if n in sel
    ]
    g += [
        (n + "/line", sh.LineString([p, q]).buffer(w / 2, quad_segs=32))
        for n, j, p, q, w in d["tracks"]
        if n in sel and j == l
    ]
    return [(k, s) for k, s in g if not s.is_empty]


def calc(d, l):
    g = geometry(d, ["USB_DP", "USB_DM"], l)
    h = geometry(d, ["INN1", "INP1", "P1", "N1"], l)
    return min(
        [(a.distance(b), r, s) for r, a in g for s, b in h], default=(None, "", "")
    )


with open("data/clearance.csv", "w") as f:
    w = csv.writer(f)
    w.writerow(["layout", "layer", "min_gap_mm", "digital", "analog"])
    for rev in ["Base", "Main"]:
        d = json.loads(Path("raw/" + rev + ".json").read_text())
        for l in [0, 1, 2, 3]:
            t = calc(d, l)
            w.writerow([rev, l, *t])
            print(rev, l, t)
        for n in ["INP1", "INN1"]:
            print(
                n,
                round(
                    sum(math.dist(x, y) for k, l, x, y, s in d["tracks"] if k == n), 4
                ),
                len([i for i in d["vias"] if i[0] == n]),
            )
