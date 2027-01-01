#!/usr/bin/env python3
"""Refresh Main only in the C5.3 directory. Requires KiCad 9 CLI/pcbnew and rsvg-convert.
Main.kicad_pcb owns routing and zone fills. Parts.csv owns the purchasing map.
"""

import csv
import json
import math
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PCB = ROOT / "Main/Main.kicad_pcb"
SCH = ROOT / "Main/Main.kicad_sch"
PROD = ROOT / "Production"


def table(path, rows, bom=False):
    with (ROOT / path).open(
        "w", encoding="utf-8-sig" if bom else "utf-8", newline=""
    ) as f:
        csv.writer(f, lineterminator="\n").writerows(rows)


def cli(*args):
    subprocess.run(["kicad-cli", *args], cwd=ROOT, check=True)


def angle(v):
    x, y = v
    a = math.degrees(math.atan2(y, x)) % 360
    assert abs(a - 90 * round(a / 90)) < 0.2, v
    return round(a / 90) * 90 % 360


def jlc_rotation(k, t):
    def pos(i):
        p = next(p for p in t["p"] if p[0] == str(i))
        return ((1 if t["side"] == "F" else -1) * p[1], -p[2])

    x, y = pos(1)
    u, v = pos(2)
    if k.startswith(("U", "Q")):
        return (angle((u - x, v - y)) + 90) % 360, "IC"
    if k.startswith(("RN", "Y")):
        return angle((u - x, v - y)), ("ARRAY" if not k.startswith("Y") else "XTAL")
    if k.startswith("J"):
        return angle((u - x, v - y)), ("BTB" if k == "J1" else "WIRE")
    if k.startswith("D"):
        return angle((u - x, v - y)), ("DIODE" if k == "D1" else "ESD")
    return angle((u - x, v - y)) % 180, "AXIS"


def export_copper(parts):
    board = pcbnew.LoadBoard(str(PCB))

    def xy(v):
        return tuple(round(a / 1e6 - 60, 6) for a in v)

    assert {fp.GetReference() for fp in board.GetFootprints()} == parts.keys()
    bounds = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        d = parts[ref]
        assert fp.GetValue() == d["val"], ref
        assert math.dist(xy(fp.GetPosition()), (d["x"], d["y"])) < 0.001
        for pad in fp.Pads():
            bb = pad.GetBoundingBox()
            bounds.append(
                tuple(
                    a / 1e6 - 60
                    for a in (bb.GetX(), bb.GetY(), bb.GetRight(), bb.GetBottom())
                )
            )
            pin = pad.GetNumber()
            if pin:
                pts = [(d["x"] + x, d["y"] + y) for i, x, y, *_ in d["p"] if i == pin]
                assert min(math.dist(xy(pad.GetPosition()), a) for a in pts) < 0.002, (
                    ref,
                    pin,
                )
                net = pad.GetNetname().lstrip("/")
                assert net.startswith("unconnected-") or net == d["ns"].get(pin, ""), (
                    ref,
                    pin,
                )
    layers = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"]
    rows = [["Net", "LayerIndex", "X", "Y", "X2", "Y2", "Width"]]
    gaps = []
    dsi = {k: [0.0, 0] for k in ("D0_P", "D0_N", "CK_P", "CK_N")}
    for t in board.GetTracks():
        net = t.GetNetname().lstrip("/")
        x, y = xy(t.GetStart())
        if isinstance(t, pcbnew.PCB_VIA):
            drill = t.GetDrillValue() / 1e6
            gap = (
                min(
                    math.hypot(max(0, l - x, x - r), max(0, a - y, y - b))
                    for l, a, r, b in bounds
                )
                - drill / 2
            )
            gaps.append(gap)
            rows.append([net, -1, x, y, "", "", t.GetWidth(pcbnew.F_Cu) / 1e6])
            if net in dsi:
                dsi[net][1] += 1
        else:
            layer = layers.index(board.GetLayerName(t.GetLayer()))
            rows.append([net, layer, x, y, *xy(t.GetEnd()), t.GetWidth() / 1e6])
            if net in dsi:
                dsi[net][0] += t.GetLength() / 1e6
    assert min(gaps) >= 0.09999, min(gaps)
    assert all(v == 2 and length > 0 for length, v in dsi.values())
    spread = max(x for x, _ in dsi.values()) - min(x for x, _ in dsi.values())
    assert spread < 0.04
    table("Main/Copper.csv", rows, True)
    report = [
        f"Tracks {len(rows) - 1 - len(gaps)}, vias {len(gaps)}",
        f"Minimum via bore to pad bounding rectangle {min(gaps):.6f} mm",
        "DSI surface lengths excluding via barrels",
    ]
    report.extend(f"{n} {length:.6f} mm, {v} vias" for n, (length, v) in dsi.items())
    report.append(f"Spread {spread:.6f} mm. No impedance or return-path signoff.")
    (ROOT / "Checks/Main-routing.txt").write_text("\n".join(report) + "\n")


def export_tables(parts, h, tmp):
    sites = {}
    for f in (tmp / "gerber").glob("*_Paste.*"):
        for ref in re.findall(r"%TO.C,([^*]+)\*", f.read_text()):
            assert "-B_" in f.name and ref not in sites, ref
            sites[ref] = "B"
    cad = {r["Ref"]: r for r in csv.DictReader((tmp / "pos.csv").open())}
    sources = list(csv.DictReader((ROOT / "Main/Parts.csv").open()))
    refs = [r for s in sources for r in s["Designators"].split(",")]
    assert len(set(refs)) == len(refs)
    assert (
        set(refs) == set(sites) == {r for r in parts if not r.startswith(("TP", "NT"))}
    ), set(refs) ^ set(sites)
    bom = [["Comment", "Designator", "Footprint", "LCSC Part #"]]
    detail = [bom[0] + ["Per board", "5 boards", "Note"]]
    lookup = {}
    for row in sources:
        rs = row["Designators"].split(",")
        lands = {parts[r]["pkg"] for r in rs}
        if row["LCSC"] == "C83423" and lands == {"XAL4020", "SWPA4020"}:
            lands = {"SWPA4020"}  # Same component, two local land patterns
        assert len(lands) == 1
        bom.append([row["MPN"], row["Designators"], lands.pop(), row["LCSC"]])
        detail.append(bom[-1] + [len(rs), len(rs) * 5, row["Note"]])
        for r in rs:
            lookup[r] = [row["MPN"], row["LCSC"]]
    assembly = [["Board", "Ref", "land", "Face", "X", "Y", "Z", "pin1", "X1", "Y1"]]
    audit = [
        [
            "Ref",
            "MPN",
            "LCSC",
            "Face",
            "Mid X",
            "Mid Y",
            "Rotation deg",
            "Zero convention",
            "Pin1 X",
            "Pin1 Y",
            "Pin2 X",
            "Pin2 Y",
            "Pin1 net",
            "Gerber paste face",
        ]
    ]
    skipped = [["Ref", "Side", "Type", "Value", "Package", "Paste", "Note"]]
    cpl = [["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]]
    pins = [["Ref", "Pad", "Signal", "Net", "Face", "local X", "local Y"]]
    body = [
        [
            "Ref",
            "Value / MPN",
            "Land",
            "Face",
            "X",
            "Y",
            "W",
            "D",
            "Zmax_nom",
            "Function",
            "Review",
        ]
    ]
    for r, d in parts.items():
        body.append(
            [r]
            + [
                d[k]
                for k in ("val", "pkg", "side", "x", "y", "w", "h", "z", "sec", "desc")
            ]
        )
        pts = {}
        for i, dx, dy, *_ in d["p"]:
            px, py = round(d["x"] + dx, 6), round(d["y"] + dy, 6)
            pts[i] = (px, py)
            pins.append(
                [r, i, d["pn"].get(i, ""), d["ns"].get(i, "-"), d["side"], px, py]
            )
        if "1" in pts:
            assembly.append(
                [
                    "Main",
                    r,
                    d["pkg"],
                    d["side"],
                    round(d["x"] - 37.4, 5),
                    round(-104 - d["y"], 5),
                    16.65 if d["side"] == "B" else 18.25,
                    1,
                    round(pts["1"][0] - 37.4, 5),
                    round(-104 - pts["1"][1], 5),
                ]
            )
        if r not in lookup:
            skipped.append(
                [
                    r,
                    d["side"],
                    "TEST" if r.startswith("TP") else "NET_TIE",
                    d["val"],
                    d["pkg"],
                    "no",
                    "",
                ]
            )
            continue
        x, y = d["x"], h - d["y"]
        assert (
            d["side"] == "B"
            and cad[r]["Side"] == "bottom"
            and cad[r]["Val"] == d["val"]
        ), r
        assert (
            math.dist((x, y), (float(cad[r]["PosX"]), float(cad[r]["PosY"]))) < 0.0001
        ), r
        rot, kind = jlc_rotation(r, d)
        cpl.append([r, f"{x:.4f}mm", f"{y:.4f}mm", "Bottom", rot])
        coords = [f"{a:.4f}" for i in ("1", "2") for a in (pts[i][0], h - pts[i][1])]
        audit.append(
            [
                r,
                *lookup[r],
                "Bottom",
                f"{x:.4f}",
                f"{y:.4f}",
                rot,
                kind,
                *coords,
                d["ns"]["1"],
                "B",
            ]
        )
    assembly.extend(
        row
        for row in csv.reader((ROOT / "Assembly/pin1.csv").open())
        if row[0] == "Rear"
    )
    table("Main/BOM.csv", body)
    table("Main/Pins.csv", pins)
    table("Assembly/pin1.csv", assembly, True)
    table(PROD / "Main-Orientation.csv", audit)
    table(PROD / "Main-Exclusions.csv", skipped)
    for rows, name, mirror in [
        (bom, "C5.3-JLC-BOM", "Main-JLC-BOM"),
        (cpl, "C5.3-JLC-CPL", "Main-JLC-CPL"),
        (detail, "Main-C5.3-BOM-detail", "Main-BOM-detail"),
    ]:
        table(PROD / (name + ".csv"), rows)
        shutil.copyfile(
            PROD / (name + ".csv"), ROOT.parent.parent / "bom/C5.3" / (mirror + ".csv")
        )
    print(len(sites), "bottom placements", len(sources), "BOM lines", flush=True)


def export(tmp):
    for domain, check, source in [("sch", "erc", SCH), ("pcb", "drc", PCB)]:
        opts = ["--all-track-errors", "--schematic-parity"] if domain == "pcb" else []
        cli(
            domain,
            check,
            *opts,
            "--severity-all",
            "--exit-code-violations",
            "--format",
            "json",
            "-o",
            f"Checks/Main-{check.upper()}.json",
            source,
        )
    layout = json.loads((ROOT / "Main/layout.json").read_text())
    export_copper(layout["parts"])
    g = tmp / "gerber"
    g.mkdir()
    layers = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts"
    cli(
        "pcb",
        "export",
        "gerbers",
        "--use-drill-file-origin",
        "--layers",
        layers,
        "-o",
        str(g) + "/",
        PCB,
    )
    cli(
        "pcb",
        "export",
        "drill",
        "--drill-origin",
        "plot",
        "--excellon-separate-th",
        "-o",
        str(g) + "/",
        PCB,
    )
    cli(
        "pcb",
        "export",
        "pos",
        "--format",
        "csv",
        "--units",
        "mm",
        "--side",
        "both",
        "--smd-only",
        "--exclude-dnp",
        "--use-drill-file-origin",
        "-o",
        tmp / "pos.csv",
        PCB,
    )
    export_tables(layout["parts"], layout["H"], tmp)
    with zipfile.ZipFile(
        PROD / "Float35-C5.3-Main-Gerber.zip", "w", zipfile.ZIP_DEFLATED
    ) as z:
        for file in sorted(g.iterdir()):
            z.write(file, file.name)
    cli(
        "sch",
        "export",
        "pdf",
        "--exclude-pdf-property-popups",
        "-o",
        "View/Main.pdf",
        SCH,
    )
    for side, name in [("B", "P4"), ("F", "front")]:
        opts = ["--mirror"] if side == "B" else []
        svg = [
            "pcb",
            "export",
            "svg",
            "--mode-single",
            "--page-size-mode",
            "2",
            "--exclude-drawing-sheet",
            *opts,
        ]
        cli(
            *svg,
            "--black-and-white",
            "--layers",
            side + ".Fab,Edge.Cuts",
            "-o",
            f"Assembly/Main-{name}.svg",
            PCB,
        )
        drawing = ROOT / f"Assembly/Main-{name}.svg"
        drawing.write_text(
            "\n".join(line.rstrip() for line in drawing.read_text().splitlines()) + "\n"
        )
        cli(
            *svg,
            "--layers",
            f"{side}.Cu,{side}.Mask,{side}.Fab,Edge.Cuts",
            "-o",
            tmp / "preview.svg",
            PCB,
        )
        subprocess.run(
            [
                "rsvg-convert",
                "-w",
                "2400",
                "-b",
                "white",
                "-o",
                ROOT / f"View/Main-{side}.png",
                tmp / "preview.svg",
            ],
            check=True,
        )
    for name, side, rotate in [
        ("Top", "top", "0,0,0"),
        ("Bottom", "bottom", "0,0,0"),
        ("Iso", "bottom", "25,0,12"),
    ]:
        cli(
            "pcb",
            "render",
            "--width",
            "2000",
            "--height",
            "1050",
            "--side",
            side,
            "--background",
            "opaque",
            "--zoom",
            "1.60" if name != "Iso" else "1.32",
            "--rotate",
            rotate,
            "-o",
            f"View/Main-PCBA-{name}.png",
            PCB,
        )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmpdir:
        export(Path(tmpdir))
