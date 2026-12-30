"""Run the external atlc 4.6.1 finite-difference solver on actual straight-line sections.
Units microns. Closed air box and full image grounded boundary. Green=ground, red/blue odd pair."""

import csv
import json
import math
import re
import subprocess
from pathlib import Path

import numpy as np
import shapely as sh
from PIL import Image, ImageDraw

root = Path("raw/fields")
root.mkdir(parents=True, exist_ok=True)
d = json.loads(Path("raw/Main.json").read_text())
ground = sh.union_all(
    [sh.from_wkb(g) for n, l, g in d["zones"] if n == "GND" and l == 0]
)
ref = sh.union_all([sh.from_wkb(g) for n, l, g in d["zones"] if n == "GND" and l == 1])


def section(p, n):
    def lines(name):
        return [
            (*[np.array(z) for z in (a, b)], w)
            for name0, l, a, b, w in d["tracks"]
            if name == name0 and l == 0
        ]

    a, b, w = max(lines(p), key=lambda v: np.linalg.norm(v[1] - v[0]))
    center = (a + b) / 2
    x, y = (b - a) / np.linalg.norm(b - a)
    v = np.array([-y, x])
    cross = sh.LineString([center - v * 2, center + v * 2])
    m = min(
        (sh.LineString([q, r]).intersection(cross) for q, r, _ in lines(n)),
        key=lambda t: t.distance(sh.Point(center)) if not t.is_empty else math.inf,
    )
    other = np.array(m.coords[0])
    pitch = np.linalg.norm(center - other)
    assert ref.contains(sh.LineString([center, other]))
    out = (center - other) / pitch

    def gap(pt, u):
        return (
            sh.Point(pt).distance(sh.LineString([pt, pt + u]).intersection(ground))
            - w / 2
        )

    g = [gap(center, out), gap(other, -out)]
    print(p, center, other, w, pitch, g, flush=True)
    assert max(g) - min(g) < 0.003
    return [round(w * 1000), round(pitch * 1000), round(1000 * np.mean(g))]


def run(tag, name, w, p, g, step=5, h=80, dk=4.15, edge=620, mask=15):
    # Bitmap copper occupies [start,stop). Use dimensions that preserve mirror symmetry.
    W = round((edge + p / 2 + w / 2) / step / 2) * 4
    H = round((edge + h + 35) / step) + 4
    N = round(w / step)
    P = round(p / step)
    if (N + P) % 2:
        P += 1
    gap = round(g / step)
    image = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(image)
    bottom = H - 3
    top = bottom - round(h / step)
    cu = top - round(35 / step)
    d.rectangle((0, top, W - 1, bottom - 1), "#a05674")
    if mask:
        d.rectangle((0, cu - round(mask / step), W - 1, top - 1), "#aaaaca")
    d.rectangle((0, 0, W - 1, H - 1), outline="#00ff00", width=3)
    left = (W - P - N) // 2
    d.rectangle((left, cu, left + N - 1, top - 1), "#ff0000")
    d.rectangle((left + P, cu, left + P + N - 1, top - 1), "#0000ff")
    if gap < left - 3:
        d.rectangle((0, cu, left - gap - 1, top - 1), "#00ff00")
        d.rectangle((W - left + gap, cu, W - 1, top - 1), "#00ff00")
    file = root / f"{name}-{tag}.bmp"
    image.save(file)
    cmd = [
        "atlc",
        "-s",
        "-S",
        "-c",
        "0.00005",
        "-d",
        f"a05674={dk}",
        "-d",
        "aaaaca=3.5",
        str(file),
    ]
    raw = subprocess.check_output(cmd, text=True, timeout=150)
    file.with_suffix(".txt").write_text(" ".join(cmd) + "\n" + raw)
    result = {
        k: float(z) for k, z in re.findall(r"(\w+)=\s*([\d.]+)", raw) if k != "VERSION"
    }
    assert result["Zeven"] > result["Zodd"] and 1 < result["Er_odd"] < dk
    print(
        name, tag, round(N * step, 2), round(P * step, 2), result["Zdiff"], flush=True
    )
    return [
        name,
        tag,
        step,
        edge,
        w,
        p,
        g,
        N * step,
        P * step,
        gap * step,
        round(h / step) * step,
        round(35 / step) * step,
        round(mask / step) * step,
        dk,
        result["Er_odd"],
        result["Zdiff"],
    ]


sections = {
    k: section(p, n)
    for k, p, n in [
        ("USB", "USB_DP", "USB_DM"),
        ("DSI", "CK_P", "CK_N"),
        ("DATA", "D0_P", "D0_N"),
    ]
}
with open("data/atlc.csv", "w") as f:
    w = csv.writer(f)
    w.writerow(
        "pair case grid_um edge_um design_width_um design_pitch_um design_gnd_gap_um width_um pitch_um gnd_gap_um h_um thickness_um mask_um er effective_odd Zdiff_ohm".split()
    )
    for tag, kw in [
        ("nominal", {}),
        ("wide_box", dict(edge=940)),
        ("no_side_copper", dict(g=1000)),
        ("thin", dict(h=70)),
        ("thick", dict(h=90)),
        ("no_mask", dict(mask=0)),
        ("fine", dict(step=2.5)),
    ]:
        for name, params in sections.items():
            if name == "DATA" and tag != "nominal":
                continue
            w.writerow(run(tag, name, **{**dict(zip(("w", "p", "g"), params)), **kw}))
            f.flush()
