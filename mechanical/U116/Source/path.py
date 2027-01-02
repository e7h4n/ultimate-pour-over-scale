from model import *


def batch(keys):
    return t.util.concatenate([g[k] for k in sorted(keys)])


def path(label, parts, against, points, step=0.1, margin=1.1):
    m = batch(parts) if isinstance(parts, set) else parts
    a = obj(m)
    seq = np.vstack(
        [
            np.linspace(
                u,
                v,
                max(1, int(np.ceil(np.linalg.norm(np.subtract(u, v)) / step))),
                endpoint=False,
            )
            for u, v in pairwise(points)
        ]
        + [points[-1]]
    )
    low, high = m.bounds + np.stack([seq.min(0), seq.max(0)])
    nearK = sorted(
        k
        for k in against
        if np.all(g[k].bounds[1] + margin >= low)
        and np.all(g[k].bounds[0] - margin <= high)
    )
    hits = []
    mins = {}
    for i, p in enumerate(seq):
        a.setTranslation(p)
        for k in nearK:
            d = gap(a, k)
            if d <= 0:
                hits.append((k, i))
            if d < mins.get(k, 9999):
                mins[k] = d
    print(
        label,
        "samples",
        len(seq),
        "min",
        sorted((round(v, 5), k) for k, v in mins.items())[:5],
        "first contact",
        [(k, i) for k, i in hits if k not in {q for q, j in hits if j < i}][:6],
        flush=True,
    )


def ztest(n, parts, fixed, z0=-24):
    path(n, parts, fixed, [(0, 0, z0), (0, 0, 0)])


if __name__ == "__main__":
    ztest("Top", upper, frame, 24)
    ztest(
        "J9 mating before carrier",
        {"H08_plug"},
        frame | main - {"M_J9"} | {"M2_0", "M2_1"},
        -10,
    )
    v = g["H08_plug"].copy()
    v.apply_translation([-1, -1, 0] - v.bounds.mean(0) + [0, -47.5, 20.75])
    ztest("H08 loose plug through window", v, frame, -10)
    for i, x in enumerate(xs):
        y = -106.5
        tool = circle(x, y, -20, 13.35, 2)
        print("driver", x, near(obj(tool), main | frame | wires | {"H08_plug"}))
        ztest(
            "M2" + str(i),
            t.util.concatenate([tool, g["M2_" + str(i)]]),
            main | frame | {"H08_plug"} | wires,
        )
    built = upper | frame | wires | {"H08_plug", "M2_0", "M2_1"}
    path("cap", {"Btn"}, built, [(0, -3, -17), (0, -3, 0), (0, 0, 0)])
    path(
        "rear",
        rear,
        built | {"Btn"},
        [(0, -1.8, -17), (0, -1.8, -0.14), (0, 0, -0.14), (0, 0, 0)],
    )
    for k in ["BoardScrew2", "BoardScrew3"]:
        x, y, z = g[k].bounds.mean(0)
        ztest(k, {k}, built | rear | {"Btn"})
        print(
            "rear driver",
            near(obj(circle(x, y, -20, 7.95, 1.9)), built | rear | {"Btn"}),
        )
    built |= rear | {"Btn", "BoardScrew2", "BoardScrew3", "H06_plug", "H06.1", "H06.2"}
    ztest("Speaker", {"Spk_Driver"}, frame)
    ztest(
        "Battery",
        {"E_cell", "E_wrap", "E_terminal", "E_foam"},
        built | sensor | {"H04", "H03", "H05.1", "H05.2", "Spk_Lid", "Spk_Driver"},
    )
    ztest(
        "carrier with beam + post",
        sensor - {"K_pins", "K_screws"},
        built | {"E_cell", "H01.1", "H01.6"},
    )
    ztest(
        "K fasteners", {"K_pins", "K_screws"}, built | sensor - {"K_pins", "K_screws"}
    )
    ztest("Base", {"Plate", "Feet"}, allkeys - rigid - {"A02_Film"})
    print(
        "H08 feed order: antenna on glass, lower loose plug from top, then seat glass, secure guides and H08 before C01"
    )
