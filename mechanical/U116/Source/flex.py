from model import *
import trimesh as tr

# Same neutral-axis length as FPC-section.csv. Hold first turn fixed.
rows = np.loadtxt(pcb / "Assembly/FPC-section.csv", delimiter=",", skiprows=1)


def flex(fraction):
    q = rows.copy()
    angles = np.radians(q[:, 3])
    angles[42:] += (-np.pi / 2 - angles[42:]) * min(fraction, 1)

    ds = np.diff(q[:, 0])
    for i in range(42, len(q)):
        a = (angles[i] + angles[i - 1]) / 2
        q[i, 1:3] = q[i - 1, 1:3] + ds[i - 1] * np.array([np.cos(a), np.sin(a)])
    # With the tail vertical, move the top bend 0.40 mm into the middle of the slot.
    shift = max(0, fraction - 1) * 2
    q[1:, 1] -= shift
    q[42:, 2] -= shift

    def strip(xz, aa, lo, hi, y, w):
        out = []
        for dy, d in [(-w / 2, lo), (w / 2, lo), (w / 2, hi), (-w / 2, hi)]:
            out.append(
                np.stack(
                    [
                        xz[:, 0] + d * np.sin(aa),
                        np.full(len(aa), y + dy),
                        xz[:, 1] - d * np.cos(aa),
                    ],
                    axis=1,
                )
            )
        pts = np.stack(out, axis=1).reshape((-1, 3))
        faces = [[0, 1, 2], [0, 2, 3], [-4, -3, -2], [-4, -2, -1]]
        for j in range(0, len(pts) - 4, 4):
            for r in range(4):
                u = j + r
                v = j + (r + 1) % 4
                faces.extend([[u, v, u + 4], [u + 4, v, v + 4]])
        return tr.Trimesh(pts, np.array(faces) % len(pts), process=False)

    a = angles[-1]

    def at(d):
        return q[-1, 1:3] + d * np.array([np.cos(a), np.sin(a)])

    return tr.util.concatenate(
        [
            strip(q[:, 1:3], angles, -0.1, 0.1, -129.15, 5.1),
            strip(np.array([at(0), at(3.4)]), [a, a], -0.1, 0.1, -130.15, 7.15),
            strip(np.array([at(0.8), at(2.8)]), [a, a], 0.1, 0.3, -130.15, 6.8),
        ]
    )


def group(keys):
    return obj(tr.util.concatenate([g[k] for k in keys]))


def sweep(label, moving, fixed, z_values, y_values=None):
    a = group(moving)
    d = []
    if y_values is None:
        y_values = np.zeros_like(z_values)
    for dy, dz in zip(y_values, z_values, strict=True):
        a.setTranslation(np.array([0, dy, dz], float))
        d.append([gap(a, b) for b in fixed.values()])
    for k, values in zip(fixed, np.array(d).T):
        print(
            label,
            k,
            round(min(values), 6),
            "at Y/Z",
            round(float(y_values[np.argmin(values)]), 4),
            round(float(z_values[np.argmin(values)]), 4),
            "before seating",
            round(min(values[:-1]), 6),
            flush=True,
        )
    assert np.min(d[:-1]) > 0, label
    return np.array(d)


board = sorted(main)
bench = sweep(
    "bench",
    board,
    {
        "tail": obj(flex(1.2)),
        "display": group(["AMOLED", "DriverArea"]),
    },
    np.linspace(-24, 0, 121),
)
D = []
obs = {
    "J1": O["M_J1"],
    "screen": group(["DriverArea", "AMOLED"]),
    "pcba": group([k for k in board if k != "M_J1"]),
}
for t in np.linspace(1.2, 0, 241):
    a = obj(flex(t))
    D.append([gap(a, b) for b in obs.values()])
print("bend", list(obs), np.min(D, axis=0), np.min(D[:-1], axis=0), flush=True)
assert np.min(D[:-1]) > 0 and np.min(np.array(D)[:, 2]) > 0.19
