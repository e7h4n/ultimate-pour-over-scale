"""Inspection view of the actual KiCad bottom mask and paste plots.

Coordinates follow the board layout (viewed through the top). No mirroring
or additional mask expansion. The five thermal areas use independent scales.
"""
from pathlib import Path
from shapely import get_parts

INK, MUTED = "#192d29", "#50645d"
MASK, LAND, PASTE, DRILL = "#116553", "#d79f59", "#f7ddae", "#082427"
SITES = {
    "U1": (194, 227, 360, "ESP32-P4"),
    "U8": (502, 122, 129, "BQ24074"),
    "U9": (709, 122, 129, "TPS63021"),
    "U6": (502, 335, 129, "TPS65631"),
    "U15": (709, 335, 129, "MAX98357A"),
}


def plot_windows(shapes):
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="806" height="525" viewBox="0 0 806 525">',
           '<title>Float 35 A5 · 散热区阻焊、钢网与钻孔</title>',
           '<rect width="806" height="525" fill="#fbfaf6"/>',
           '<g font-family="Noto Sans CJK SC, sans-serif" text-anchor="middle">']

    def text(x, y, label, bold=False):
        weight, size, color = (700, 17, INK) if bold else (400, 14, MUTED)
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}">{label}</text>')

    for ref, (cx, cy, span, name) in SITES.items():
        footprint, mask, paste, holes = shapes[ref]
        left, bottom, right, top = footprint.bounds
        scale = span / max(right - left, top - bottom)
        ox, oy = (left + right) / 2, (bottom + top) / 2

        def xy(x, y):
            return round(cx + (x - ox)*scale, 3), round(cy - (y - oy)*scale, 3)

        text(cx, cy - span/2 - 13, ref + "   " + name, True)
        for layer, color in ((footprint, MASK), (mask, LAND), (paste, PASTE)):
            for polygon in get_parts(layer):
                if polygon.area <= 1e-8:
                    continue
                assert polygon.geom_type == "Polygon" and not polygon.interiors
                pts = " ".join("%g,%g" % xy(x, y) for x, y in polygon.exterior.coords)
                svg.append(f'<polygon points="{pts}" fill="{color}"/>')
        for a, b, dia in holes:
            x, y = xy(a, b)
            for radius, color in ((.19 if dia == .18 else .225, "#468e77"), (dia/2, DRILL)):
                svg.append(f'<circle cx="{x}" cy="{y}" r="{radius*scale:.3f}" fill="{color}"/>')
        text(cx, cy + span/2 + 23, f"{len(holes)} 孔　·　锡膏 {100*paste.area/footprint.area:.1f}%")

    svg.append('<path d="M0 454 H806" stroke="#cdd5ce"/>')
    for x, color, label in [(6, MASK, "阻焊覆盖"), (210, LAND, "露铜边缘"),
                            (414, PASTE, "钢网开口"), (618, DRILL, "过孔钻孔")]:
        svg.append(f'<rect x="{x}" y="473" width="16" height="16" fill="{color}"/>')
        text(x+73, 487, label)
    text(403, 518, "从主板正面透视 B 面，五图分别放大。锡膏覆盖率以各芯片完整散热区面积为基准。")
    svg.append("</g></svg>")
    Path("View/Thermal.svg").write_text("\n".join(svg) + "\n", encoding="utf-8")
