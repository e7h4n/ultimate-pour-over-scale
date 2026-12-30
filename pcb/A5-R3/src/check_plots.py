"""Read back absolute KiCad 9 Gerbers and Excellon files for the two A5 boards.

Run from pcb/A5-R3 with python3 src/check_plots.py. This exports temporary
plots, not fabrication archives. Coordinates here use the Gerber Y direction.
"""
import csv
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from gerbonara import ExcellonFile, GerberFile
from gerbonara.graphic_primitives import Arc, ArcPoly, Circle, Line, Rectangle
from gerbonara.utils import MM
import shapely as geo

from vias import drill, LANDS
from thermal import SPLITS
from thermal_view import plot_windows

MIN_WEB = 0.100
EPS = 0.000002
LAYERS = {
    "F.Mask": "F_Mask.gts", "B.Mask": "B_Mask.gbs",
    "F.Paste": "F_Paste.gtp", "B.Paste": "B_Paste.gbp",
    "F.Cu": "F_Cu.gtl", "B.Cu": "B_Cu.gbl",
}


def plot(folder, board):
    cmd = [os.environ.get("KC", "kicad-cli"), "pcb", "export"]
    source = f"{board}/{board}.kicad_pcb"
    names = list(LAYERS)
    if board == "Main":
        names.extend(["F.Silkscreen", "B.Silkscreen"])
    for verb, options in (
        ("gerbers", ["--layers", ",".join(names), "--no-netlist"]),
        ("drill", ["--excellon-separate-th"]),
    ):
        subprocess.run([*cmd, verb, *options, "-o", str(folder) + "/", source],
                       check=True, stdout=subprocess.DEVNULL)


def pad_shape(primitive):
    # A5 plots only use positive flashes, straight edges, and filled regions.
    # Fail closed if the plotter or local library starts emitting other shapes.
    p = primitive
    assert p.polarity_dark, "Unexpected clear polarity"
    if isinstance(p, Rectangle):
        assert abs(math.sin(2 * p.rotation)) < 1e-8
        w, h = (p.h, p.w) if abs(math.sin(p.rotation)) > .5 else (p.w, p.h)
        return geo.box(p.x - w/2, p.y - h/2, p.x + w/2, p.y + h/2)
    if isinstance(p, ArcPoly):
        assert not any(p.arc_centers)
        return geo.make_valid(geo.Polygon(p.outline))
    if isinstance(p, Circle):
        return geo.Point(p.x, p.y).buffer(p.r, quad_segs=128)
    if isinstance(p, Line):
        return geo.LineString([(p.x1, p.y1), (p.x2, p.y2)]).buffer(p.width/2, quad_segs=128)
    raise ValueError(f"Unsupported Gerber primitive {type(p)}")


def read_layer(path, hits, via_pads):
    data = GerberFile.open(path)
    if path.suffix in (".gtl", ".gbl"):
        board = path.name.split("-")[0]
        flashes = sorted((round(obj.x, 6), round(obj.y, 6), round(obj.aperture.diameter, 4))
                         for obj in data.objects
                         if type(obj).__name__ == "Flash"
                         and round(getattr(obj.aperture, "diameter", 0), 6) in LANDS[board])
        # KiCad writes 3 decimal places for Excellon and 6 for Gerber.
        rounded = [(round(x, 3), round(y, 3), d) for x, y, d in flashes]
        # Compare annuli to the route table separately from bore sizes.
        with open(f"{board}/Copper.csv", encoding="utf-8-sig") as stream:
            expected = [(round(60+float(r['X']),3),round(-60-float(r['Y']),3),float(r['Width']))
                        for r in csv.DictReader(stream) if r["LayerIndex"]=="-1"]
        assert sorted(rounded)==sorted(expected),path
        assert { (x,y) for x,y,d in hits }=={ (x,y) for x,y,w in expected }
        assert len(hits)==len(expected)
        min_ring = .065 if board == "Main" else .100
        assert all((w - .30)/2 >= min_ring - EPS for x,y,w in expected)
        if via_pads:
            assert via_pads == flashes
        else:
            via_pads.extend(flashes)
    shapes = [pad_shape(p) for obj in data.objects for p in obj.to_primitives(unit=MM)]
    assert shapes, path
    return geo.STRtree(shapes)


def drills(folder, board):
    expected = []
    with open(f"{board}/Copper.csv", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            if row["LayerIndex"] == "-1":
                expected.append((round(60 + float(row["X"]), 3),
                                 round(-60 - float(row["Y"]), 3),
                                  drill(board, float(row["Width"]))))
    data = ExcellonFile.open(folder / f"{board}-PTH.drl")
    results = []
    for hit in data.objects:
        assert hit.unit == MM
        diameter = hit.tool.diameter
        if diameter in {"Main": (.75,), "Rear": (.60, 1.)}[board]:  # connector holes/slots
            continue
        assert diameter == .30, diameter
        results.append((hit.x, hit.y, diameter))
    assert sorted(results) == sorted(expected), "Mismatch between plotted drill hits and routes"
    return results


def clipped(tree, area):
    return geo.union_all(geo.intersection(tree.geometries.take(tree.query(area)), area))


def check_thermal(board, layers, holes):
    shapes = {}
    required = {"U1": 17, "U8": 1, "U9": 3, "U6": 1, "U15": 2}
    with open(f"{board}/Copper.csv", encoding="utf-8-sig") as stream:
        ground = {(round(60+float(row["X"]), 3), round(-60-float(row["Y"]), 3))
                  for row in csv.DictReader(stream)
                  if row["Net"] == "GND" and row["LayerIndex"] == "-1"}
    parts = json.loads(Path(f"{board}/layout.json").read_text())["parts"]
    for ref, (pin, axis, (w, h), cuts) in SPLITS.items():
        part = parts[ref]
        x, y = 60 + part["x"], -60 - part["y"]
        area = geo.box(x - w/2, y - h/2, x + w/2, y + h/2)
        copper = clipped(layers["B.Cu"], area)
        mask = clipped(layers["B.Mask"], area)
        paste = clipped(layers["B.Paste"], area)
        local = [(a, b, d) for a, b, d in holes if area.covers(geo.Point(a, b))]
        assert len(local) == required[ref] and all((a, b) in ground for a, b, _ in local), ref
        assert area.difference(copper).area < 1e-6, (ref, copper.area, area.area)
        assert paste.difference(mask).area < 1e-6
        assert .50 <= paste.area / area.area < .75, ref
        for a, b, d in local:
            offset = (a - x, y - b)[axis]
            assert min(abs(offset - cut) for cut in cuts) < EPS, (ref, a, b)
        shapes[ref] = area, mask, paste, local
        yield [ref, pin, len(local), round(copper.area, 5), round(mask.area, 5),
               round(paste.area, 5), round(100 * paste.area / area.area, 2)]
    plot_windows(shapes)
    # Front-side WSONs have intact ground pads without vias.
    for ref,pin,w,h,expected in (("U16","11",1.2,2.,2*1.13*.89),("U17","7",1.,1.6,2*.7)):
        part=parts[ref]
        x,y=60+part["x"],-60-part["y"]
        area=geo.box(x-w/2,y-h/2,x+w/2,y+h/2)
        copper,mask,paste=[clipped(layers["F."+layer],area) for layer in ("Cu","Mask","Paste")]
        assert not any(area.distance(geo.Point(a,b))<=d/2 for a,b,d in holes)
        assert area.difference(copper).area<1e-6 and paste.difference(mask).area<1e-6
        assert abs(paste.area-expected)<1e-6, (ref,paste.area)
        yield [ref,pin,0,round(copper.area,5),round(mask.area,5),round(paste.area,5),
               round(100*paste.area/area.area,2)]


def check_legend(folder, hits, layers):
    """Measure the main board artwork against plotted openings and nominal bodies."""
    parts = json.loads(Path("Main/layout.json").read_text())["parts"]
    rows = []
    for side, suffix in (("F", "gto"), ("B", "gbo")):
        silk = GerberFile.open(folder / f"Main-{side}_Silkscreen.{suffix}")
        shapes = []
        for obj in silk.objects:
            for p in obj.to_primitives(unit=MM):
                if isinstance(p, Arc):
                    # KiCad plots the filled J9 marker as two semicircles.
                    # A circumscribed disk conservatively bounds either half.
                    assert p.polarity_dark
                    r = math.hypot(p.x1 - p.cx, p.y1 - p.cy)
                    shapes.append(geo.Point(p.cx, p.cy).buffer(r + p.width / 2, quad_segs=128))
                else:
                    shapes.append(pad_shape(p))
        assert shapes
        tree = geo.STRtree(shapes)

        def distances(items):
            nearest = tree.geometries.take(tree.nearest(items))
            return geo.distance(items, nearest)

        mask = layers[side + ".Mask"].geometries
        holes = geo.points([(x, y) for x, y, d in hits])
        bodies = []
        for p in parts.values():
            if p["side"] != side or p["z"] < .05:
                continue
            x, y = 60 + p["x"], -60 - p["y"]
            w, h = p["w"] / 2, p["h"] / 2
            bodies.append(geo.box(x-w, y-h, x+w, y+h))
        gaps = (min(distances(mask)),
                min(d - h[2] / 2 for d, h in zip(distances(holes), hits)),
                min(distances(bodies)))
        assert min(gaps) + EPS >= MIN_WEB, (side, gaps)
        rows.append(["Main", side, *(round(float(g), 5) for g in gaps)])
    save("legend", ["board", "face", "to mask opening mm", "to via drill mm",
                    "to nominal body mm"], rows)
    print("Main legend clearances (mask, via drill, body) mm", rows)


def audit(board, folder):
    plot(folder, board)
    hits = drills(folder, board)
    via_pads = []
    layers = {k: read_layer(folder / f"{board}-{v}", hits, via_pads) for k, v in LAYERS.items()}
    pts = geo.points([(x, y) for x, y, _ in hits])
    centers = geo.points([(x, y) for x, y, _ in via_pads])
    for name, tree in layers.items():
        if name.endswith(".Cu"):
            continue
        nearest = tree.geometries.take(tree.nearest(pts))
        distances = geo.distance(pts, nearest)
        gaps = [d - hit[2]/2 for d, hit in zip(distances, hits)]
        copper_gap = geo.distance(centers, tree.geometries.take(tree.nearest(centers)))
        annular = [d - pad[2]/2 for d, pad in zip(copper_gap, via_pads)]
        # Tangency is allowed. No opening may cross the edge of a via flash.
        assert min(annular) >= -EPS, (board, name, min(annular))
        assert min(gaps) + EPS >= MIN_WEB, (board, name, min(gaps))
        x, y, dia = hits[gaps.index(min(gaps))]
        yield [board, name, len(hits), sum(g < EPS for g in gaps),
               round(min(gaps), 5), round(x - 60, 3), round(-60 - y, 3), dia,
               sum(g < -EPS for g in annular)]
    if board == "Main":
        check_legend(folder, hits, layers)
        save("thermal", ["Ref", "GND pad", "covered drills", "Cu predrill mm2",
                         "mask open mm2", "paste mm2", "paste % of original EP"],
             list(check_thermal(board, layers, hits)))


def save(name, header, rows):
    with open(f"Checks/{name}.csv", "w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows([header] + rows)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        rows = [row for board in ("Main", "Rear") for row in audit(board, Path(tmp))]
        save("plots", ["Board", "Layer", "via drills", "overlap", "min gap mm",
                       "closest via u", "v", "drill diameter mm", "overlapping annuli"], rows)
        for row in rows:
            print(*row[:2], "min drill-to-opening gap (mm)", row[4])
