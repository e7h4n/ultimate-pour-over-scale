"""KiCad 9. Extract saved filled GND zones, routed conductors, GND pads and vias."""

import json
import sys
from pathlib import Path

import pcbnew as p

repo = Path(__file__).resolve().parents[2]
b = p.LoadBoard(str(repo / "pcb/A5/Main/Main.kicad_pcb"))


def xy(a):
    return [round(a.x * 1e-6 - 60, 6), round(a.y * 1e-6 - 60, 6)]


def ground(x):
    return x.GetNetname().lstrip("/") == "GND"


layer = [p.F_Cu, p.In1_Cu, p.In2_Cu, p.B_Cu]
data = {"zones": [], "lines": [], "pads": [], "vias": []}
for z in b.Zones():
    if not ground(z):
        continue
    polys = z.GetFilledPolysList(z.GetLayer())
    for i in range(polys.OutlineCount()):
        assert polys.HoleCount(i) == 0
        a = polys.Outline(i)
        data["zones"].append(
            [
                layer.index(z.GetLayer()),
                [xy(a.CPoint(j)) for j in range(a.PointCount())],
            ]
        )
for t in b.GetTracks():
    if not ground(t):
        continue
    if isinstance(t, p.PCB_VIA):
        data["vias"].append(
            [*xy(t.GetPosition()), t.GetWidth(p.F_Cu) * 1e-6, t.GetDrillValue() * 1e-6]
        )
    else:
        assert not isinstance(t, p.PCB_ARC)
        data["lines"].append(
            [
                layer.index(t.GetLayer()),
                xy(t.GetStart()),
                xy(t.GetEnd()),
                t.GetWidth() * 1e-6,
            ]
        )
for fp in b.GetFootprints():
    for pad in fp.Pads():
        if not ground(pad):
            continue
        bb = pad.GetBoundingBox()
        data["pads"].append(
            [
                fp.GetReference() + "." + pad.GetNumber(),
                [i for i, l in enumerate(layer) if pad.IsOnLayer(l)],
                xy(pad.GetPosition()),
                bb.GetWidth() / 1e6,
                bb.GetHeight() / 1e6,
                pad.GetDrillSize().x / 1e6,
            ]
        )
assert len(data["vias"]) == 226
print({k: len(v) for k, v in data.items()})
Path(sys.argv[1], "ground.json").write_text(json.dumps(data))
