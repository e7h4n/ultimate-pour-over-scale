import pcbnew as p, json, sys
from collections import Counter


def inspect(path):
    b = p.LoadBoard(path)

    def q(v):
        return [round(c / 1e6 - 60, 6) for c in [v.x, v.y]]

    a = []
    for x in b.GetDrawings():
        if x.GetLayer() != p.Edge_Cuts:
            continue
        r = [q(x.GetStart()), q(x.GetEnd())]
        if x.GetShape() == p.SHAPE_T_ARC:
            r.insert(1, q(x.GetArcMid()))
        else:
            assert x.GetShape() == p.SHAPE_T_SEGMENT
        a.append(r)
    t = Counter(
        (
            x.GetNetname(),
            x.GetLayer(),
            *q(x.GetStart()),
            *q(x.GetEnd()),
            (x.GetWidth(p.F_Cu), x.GetDrillValue())
            if isinstance(x, p.PCB_VIA)
            else x.GetWidth(),
        )
        for x in b.GetTracks()
    )
    f = {
        x.GetReference(): (
            x.GetFPID().GetLibItemName(),
            x.GetLayer(),
            q(x.GetPosition()),
            x.GetOrientationDegrees(),
            sorted(
                (j.GetNumber(), j.GetNetname(), q(j.GetPosition())) for j in x.Pads()
            ),
        )
        for x in b.GetFootprints()
    }
    return a, t, f


a, t, f = inspect("Main/Main.kicad_pcb")
print(len(a), "edges", len(t), "track and via signatures", len(f), "footprints")
if len(sys.argv) > 1:
    old, ct, cf = inspect(sys.argv[1] + "/Main/Main.kicad_pcb")
    assert f == cf
    for u in (ct - t, t - ct):
        print(list(u))
        assert u.total() == 3 and {i[0] for i in u} == {"/TP_SDA"}
with open("Checks/actual_edges.json", "w") as out:
    json.dump(a, out, indent=1)
    out.write("\n")
