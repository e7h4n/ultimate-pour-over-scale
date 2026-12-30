"""Odd-mode static capacitance on a symmetric half-section.
P1 triangular FEM on a cosine-refined tensor mesh. All dimensions in micrometres.
"""

import csv

import numpy as np
import skfem as fem
from scipy.sparse.linalg import spsolve
from skfem.models.poisson import laplace


def coords(x, n, m):
    return np.unique(
        np.concatenate(
            [
                np.r_[
                    a,
                    a
                    + (b - a)
                    * (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, t * m + 1)[1:-1])),
                    b,
                ]
                for a, b, t in zip(x, x[1:], n)
                if b > a
            ]
        )
    )


def solve(w, p, g=105.5, h=80, er=4.15, mask=15, t=35, edge=1100, m=1):
    x1, x2 = (p - w) / 2, (p + w) / 2
    x3 = x2 + g
    top = h + t
    x = coords([0, x1, x2, x3, edge], [10, 14, 12, 24], m)
    y = coords([0, h, top, top + mask, edge], [14, 7, 6, 28], m)
    grid = fem.MeshTri.init_tensor(x, y)
    b = fem.Basis(grid, fem.ElementTriP1())
    Y = grid.p[1, grid.t].mean(axis=0)
    x, y = b.doflocs
    c = (y >= h) & (y <= top)
    u = np.zeros_like(x)
    u[c & (x >= x1) & (x <= x2)] = 1
    ground = (x == 0) | (y == 0) | (x == edge) | (y == edge) | (c & (x >= x3))
    live = np.where(~(ground | (u == 1)))[0]
    k = fem.asm(laplace, b)
    parts = [
        fem.asm(laplace, fem.Basis(grid, fem.ElementTriP1(), elements=np.where(q)[0]))
        for q in [Y < h, (Y >= h) & (Y < top + mask)]
    ]

    def energy(M):
        a = u.copy()
        a[live] = spsolve(M[live][:, live], -(M @ a)[live])
        assert a.min() > -1e-7 and a.max() < 1 + 1e-7
        return a @ (M @ a)

    c0 = energy(k)
    c1 = energy(k + (er - 1) * parts[0] + (2.5 if mask else 0) * parts[1])
    return len(x), c0, c1, c1 / c0, 2 * 376.730313668 / np.sqrt(c0 * c1)


with open("data/field_fem.csv", "w") as fp:
    out = csv.writer(fp)
    out.writerow(
        "pair case w_um pitch_um gap_um height_um Dk mask_um copper_um boundary_um mesh_factor nodes C0_per_eps0 C_per_eps0 er_effective Zdiff_ohm".split()
    )
    for name, w, p in [("USB", 120, 300), ("DSI", 108, 350)]:
        for case, changes in [
            ("coarse", dict(m=1)),
            ("nominal", {}),
            ("refined", dict(m=3)),
            ("widebox", dict(edge=1950)),
            ("thin", dict(h=70)),
            ("thick", dict(h=90)),
            ("no_mask", dict(mask=0)),
            ("10um_mask", dict(mask=10)),
            ("etch_minus10um", dict(w=w - 10, g=115.5)),
            ("etch_plus10um", dict(w=w + 10, g=95.5)),
            ("Dk_low", dict(er=3.9)),
            ("Dk_high", dict(er=4.4)),
            ("Cu30", dict(t=30)),
            ("Cu40", dict(t=40)),
        ]:
            pars = dict(w=w, p=p, g=105.5, h=80, er=4.15, mask=15, t=35, edge=1100, m=2)
            pars.update(changes)
            values = solve(**pars)
            print(name, case, round(values[-1], 3), flush=True)
            out.writerow([name, case, *pars.values(), *values])
            fp.flush()
