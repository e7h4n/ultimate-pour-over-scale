"""All drawings are made from the solved fields, SPICE waveform files and real copper geometry."""

import json
from pathlib import Path

import matplotlib
import numpy as np
import shapely as sh

matplotlib.use("Agg")
import matplotlib.colors as col
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.tri import Triangulation

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.spines.bottom": False,
        "axes.labelcolor": "#415451",
        "text.color": "#142d2d",
        "xtick.color": "#405756",
        "ytick.color": "#405756",
        "font.size": 9,
        "figure.facecolor": "none",
        "axes.facecolor": "none",
    }
)
out = Path("maps")
out.mkdir(exist_ok=True)
board = json.loads(Path("raw/Main.json").read_text())


def polygon(ax, g, fc, ec="none", lw=0.1, order=2):
    for v in sh.get_parts(g):
        if v.geom_type == "Polygon":
            ax.add_patch(
                Polygon(
                    np.asarray(v.exterior.coords),
                    facecolor=fc,
                    edgecolor=ec,
                    lw=lw,
                    zorder=order,
                )
            )
            for hole in v.interiors:
                ax.add_patch(
                    Polygon(
                        np.asarray(hole.coords), fc="#f7f8f5", ec="none", zorder=order
                    )
                )


def save(name):
    plt.savefig(
        out / (name + ".png"),
        dpi=240,
        bbox_inches="tight",
        pad_inches=0.018,
        transparent=True,
    )
    plt.close()


cm = col.LinearSegmentedColormap.from_list(
    "drop",
    [
        "#094747",
        "#097875",
        "#11a293",
        "#77b797",
        "#c8ca65",
        "#f4ae49",
        "#e77931",
        "#bf3b1d",
    ],
)


def print_map(case):
    field = np.load(("baseline/" if case == "Base" else "") + "raw/HP45.npz")
    p = field["points"] - 60
    fig, ax = plt.subplots(figsize=(4.45, 4.65))
    ax.set_xlim(31.5, 50)
    ax.set_ylim(32.4, 12.1)
    ax.axis("off")
    ax.set_aspect("equal")
    for net, l, xy, k, g, _ in board["pads"]:
        if l == 3 and 31 < xy[0] < 50 and xy[1] > 11 and net != "HP":
            polygon(ax, sh.from_wkb(g), "#e0e6e1", order=0.1)
    for net, xy, w, d in board["vias"]:
        if net == "HP":
            ax.add_patch(plt.Circle(xy, w / 2, fc="#8fa39d", zorder=1))
    for l in [3, 5, 34]:
        ids = field["tris"][field["layer"] == l]
        if len(ids) == 0:
            continue
        tri = Triangulation(p[:, 0], p[:, 1], ids)
        ax.tripcolor(
            tri,
            field["voltage_drop_mV"],
            shading="gouraud",
            cmap=cm,
            vmin=0,
            vmax=70,
            zorder=2 if l == 34 else 1,
            alpha=1.0 if l == 34 else 0.18,
        )
    for k, xy, t in [
        ("L2", (41.75, 16.5), (43.8, 15.1)),
        ("26", (46.375, 20.95), (43.35, 22.7)),
        ("54", (46.025, 30.75), (43.4, 29.0)),
        ("76", (38.325, 30.75), (40.3, 29.0)),
        ("91", (37.1, 26.025), (39.6, 25.2)),
    ]:
        ax.scatter(*xy, s=18, fc="#102c2b", ec="white", lw=0.9, zorder=6)
        ax.annotate(
            k,
            xy,
            xytext=t,
            ha="center",
            va="center",
            size=9.2,
            weight="bold",
            color="#103b37",
            arrowprops=dict(arrowstyle="-", color="#1e3936", lw=0.7),
            bbox=dict(boxstyle="round,pad=.19", fc="white", ec="none"),
            zorder=5,
        )
    ax.add_patch(
        plt.Circle(
            (45.83, 19.68), 0.91, fc="none", ec="#ad4029", lw=1.25, ls="--", zorder=3
        )
    )
    ax.text(
        42, 26.38, "P4X", ha="center", size=11, weight=700, color="#8ba096", zorder=4
    )
    ax.plot([32.25, 37.25], [31.82] * 2, lw=1.25, c="#274743")
    ax.text(34.75, 31.5, "5 mm", size=8, ha="center")
    save(case)


for t in ["Base", "Main"]:
    board = json.loads(Path("raw/" + t + ".json").read_text())
    print_map(t)
fig, ax = plt.subplots(figsize=(8, 0.33))
ax.set_xlim(0, 70)
ax.set_ylim(-0.4, 1.1)
ax.axis("off")
ax.imshow(
    np.linspace(0, 70, 701)[None, :], aspect="auto", extent=(0, 70, 0.42, 1.05), cmap=cm
)
for x in range(0, 71, 10):
    ax.text(x, -0.24, str(x), ha="center", va="top", fontsize=10)
save("scale")


def crop(stage, face, polarity="navy"):
    pcb = json.loads(Path("raw/" + stage + ".json").read_text())
    fig, ax = plt.subplots(figsize=(4.2, 2.28))
    ax.set_xlim(5.9, 13.95)
    ax.set_ylim(9.28, 4.71)
    ax.axis("off")
    ax.set_aspect("equal")
    region = sh.box(5.9, 4.71, 13.95, 9.28)
    for n, l, g in pcb["zones"]:
        if l == face:
            polygon(ax, sh.from_wkb(g).intersection(region), "#ebefec", order=0.1)

    def color(n):
        return (
            "#bd5536"
            if n in ["USB_DP", "USB_DM"]
            else "#00675e"
            if n in ["INP1", "INN1", "P1", "N1"]
            else "#d0dad5"
        )

    for n, l, a, b, w in pcb["tracks"]:
        if l != face:
            continue
        g = sh.LineString([a, b])
        if region.intersects(g):
            polygon(ax, g.buffer(w / 2), color(n), order=2)
    for n, l, pt, k, g, drill in pcb["pads"]:
        g = sh.from_wkb(g)
        if l == face and region.intersects(g):
            polygon(ax, g, color(n), order=3)
    for n, pt, w, dr in pcb["vias"]:
        if not region.intersects(sh.Point(pt)):
            continue
        ax.add_patch(plt.Circle(pt, w / 2, fc=color(n), zorder=4))
        ax.add_patch(plt.Circle(pt, dr / 2, fc="white", zorder=5))

    def label(p, s, c="white", fs=8):
        ax.text(
            *p,
            s,
            ha="center",
            va="center",
            color=c,
            size=fs,
            weight="bold",
            zorder=8,
            clip_on=True,
        )

    if face == 3:
        for xx, t in [(10.75, "D+"), (11.75, "D-")]:
            label((xx, 5.42), t)
        a, b = ((10.93, 5.875), (10.93, 5.99))
        if stage == "Main":
            a, b = (10.45, 5.875), (8.82687, 7.15447)
            q = [8.02, 7.60]
            label(q, "U13", "#355452", 7)
        ax.plot(*zip(a, b), color="#44290f", lw=1.0, zorder=6)
        for p in (a, b):
            ax.add_patch(plt.Circle(p, 0.047, fc="#2a3332", zorder=7))
        if stage == "Base":
            ax.text(
                10.65,
                6.28,
                "C101",
                ha="center",
                va="center",
                size=6.8,
                weight=700,
                zorder=9,
                bbox=dict(boxstyle="round,pad=.15", fc="white", ec="none"),
            )
    else:
        for x, y, t in [
            (7.61, 8.26, "R82"),
            (7.61, 6.94, "R83"),
            (9.22, 7.6, "C101"),
            (10.04, 8.58, "C102"),
            (10.04, 6.62, "C103"),
        ]:
            ax.text(
                x,
                y,
                t,
                ha="center",
                va="center",
                size=6.8,
                weight=700,
                zorder=10,
                bbox=dict(boxstyle="round,pad=.16", fc="#fff", ec="#ced9d5", lw=0.3),
            )
    ax.plot([12.5, 13.5], [8.96] * 2, lw=1.3, color="#294c48", zorder=8)
    label((13.0, 8.68), "1 mm", "#294c48", 7)
    save(stage + str(face))


crop("Base", 3)
crop("Main", 3)
crop("Main", 0)
fig, axes = plt.subplots(1, 2, figsize=(8.1, 1.63))
for stage, ax, c in zip(["before", "after"], axes, ["#b94f30", "#006b61"]):
    src = next(Path("raw/edges").glob(stage + "-hi-8ns-*-both-zoom.txt"))
    t, v = np.loadtxt(src).T[:2]
    t = t * 1e9
    peak = np.argmax(abs(v))
    ax.axhline(0, lw=0.7, color="#97aba4")
    ax.plot(t, v * 1e9, color=c, lw=1.35)
    ax.scatter(t[peak], v[peak] * 1e9, fc=c, zorder=3, s=14)
    ax.grid(axis="y", alpha=0.15)
    ax.set_xlabel("")
    ax.set_xlim(0, 30)
    ax.tick_params(axis="both", length=0, labelsize=8)
    ax.set_ylabel("nV", size=8, rotation=0, labelpad=8)
fig.subplots_adjust(wspace=0.28)
save("edge")
