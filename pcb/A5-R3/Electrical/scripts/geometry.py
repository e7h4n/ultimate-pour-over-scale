"""KiCad polygon extraction. Coordinates are in mm in the native A5 local frame."""

import json
import sys
from pathlib import Path

import pcbnew as p
from shapely import Polygon, unary_union


def xy(v):
    return (round(v.x / 1e6 - 60, 6), round(v.y / 1e6 - 60, 6))


def poly(ps, i):
    def line(v):
        return [xy(v.CPoint(k)) for k in range(v.PointCount())]

    return Polygon(
        line(ps.Outline(i)), [line(ps.Hole(i, j)) for j in range(ps.HoleCount(i))]
    ).buffer(0)


def net(t):
    return t.GetNetname().lstrip("/")


def extract(file):
    b = p.LoadBoard(str(file))
    layers = [p.F_Cu, p.In1_Cu, p.In2_Cu, p.B_Cu]
    pads = []
    vias = []
    tracks = []
    zones = []
    for f in b.GetFootprints():
        for a in f.Pads():
            for j, l in enumerate(layers):
                if not a.IsOnLayer(l):
                    continue
                ps = a.GetEffectivePolygon(l)
                g = unary_union([poly(ps, k) for k in range(ps.OutlineCount())])
                pads.append(
                    [
                        net(a),
                        j,
                        xy(a.GetPosition()),
                        f.GetReference() + "." + a.GetNumber(),
                        g.wkb_hex,
                        a.GetDrillSize().x * 1e-6,
                    ]
                )
    for z in b.Zones():
        for j, l in enumerate(layers):
            if not z.IsOnLayer(l):
                continue
            ps = z.GetFilledPolysList(l)
            g = unary_union([poly(ps, k) for k in range(ps.OutlineCount())])
            zones.append([net(z), j, g.wkb_hex])
    for t in b.GetTracks():
        if isinstance(t, p.PCB_VIA):
            vias.append(
                [
                    net(t),
                    xy(t.GetPosition()),
                    t.GetWidth(p.F_Cu) / 1e6,
                    t.GetDrillValue() / 1e6,
                ]
            )
        else:
            assert not isinstance(t, p.PCB_ARC)
            tracks.append(
                [
                    net(t),
                    layers.index(t.GetLayer()),
                    xy(t.GetStart()),
                    xy(t.GetEnd()),
                    t.GetWidth() / 1e6,
                ]
            )
    return dict(pads=pads, vias=vias, tracks=tracks, zones=zones)


if __name__ == "__main__":
    d = extract(sys.argv[1])
    print({k: len(v) for k, v in d.items()})
    Path(sys.argv[2]).write_text(json.dumps(d))
