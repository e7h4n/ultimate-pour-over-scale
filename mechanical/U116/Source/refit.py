import json
from path import *


def cad():
    def loc(p):
        return cq.Vector(p[0] - 37.4, -104 - p[1], 16.65)

    edges = json.load(open(pcb / "Checks/actual_edges.json"))
    es = [
        (cq.Edge.makeLine if len(e) == 2 else cq.Edge.makeThreePointArc)(*map(loc, e))
        for e in edges
    ]
    w = sorted(cq.Wire.combine(es, tol=0.00005), key=lambda m: -m.Length())
    print("outline loops", len(w), [i.IsClosed() for i in w])
    assert len(w) == 3 and all(i.IsClosed() for i in w)
    m = cq.Solid.extrudeLinear(w[0], w[1:], (0, 0, 1.6))
    m.exportStep(str(Path("Outputs/Main-PCB.step")))
    m = test(cq.importers.importStep(str(Path("Outputs/Main-PCB.step"))).val(), "board")
    for i in [0, 1]:
        x = xs[i]
        y = -106.50
        mask = cyl(x, y, 16.6, 18.4, 2)
        print("PI seat area", m.intersect(mask).Volume() / 1.6)
    a = stepmesh(m)
    assert a.is_volume
    print(a.bounds)
    pose = a.copy().apply_translation((83.9, 210.25, -16.65))
    pose.export(Path("Print/Board-gauge.3mf"))
    return a


g["M_pcb"] = cad()
O["M_pcb"] = obj(g["M_pcb"])
print("new PCB volume", g["M_pcb"].volume)
for n in (
    "H08.1",
    "H08.2",
    "C54_FPC",
    "Panel_BTB",
    "Frame",
    "M2_0",
    "M2_1",
    "Nut_0",
    "Nut_1",
    "PI_0",
    "PI_1",
    "AMOLED",
    "DriverArea",
    "G_cover",
    "EndFold-1",
    "EndFold1",
):
    r = fcl.DistanceResult()
    print(
        n,
        round(
            fcl.distance(
                O[n], O["M_pcb"], fcl.DistanceRequest(enable_nearest_points=True), r
            ),
            6,
        ),
        r.nearest_points[1].round(4),
    )
for k in ("H08.1", "H08.2", "C54_FPC"):
    for dy in [-0.1, 0, 0.1]:
        for dx in [-0.1, 0, 0.1]:
            O["M_pcb"].setTranslation(np.array([dx, dy, 0.0]))
            print("offset", k, dx, dy, round(gap(k, "M_pcb"), 4))
    O["M_pcb"].setTranslation(np.zeros(3))
ztest("new board through frame", {"M_pcb"}, frame, 24)
print("H08 plug contacts", near("H08_plug", {"Frame", "M_pcb", "M2_0", "M_R6"}))
