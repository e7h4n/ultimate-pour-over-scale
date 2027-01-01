"""Refresh Rear against its routed KiCad 9 board. SW1 is hand-placed."""

import csv
import json
import math
import subprocess
import tempfile
import zipfile
from pathlib import Path

import pcbnew

from export_c53_factory import PROD, cli, table

pcb = Path("Rear/Rear.kicad_pcb")
sch = pcb.with_suffix(".kicad_sch")
cli(
    "sch",
    "erc",
    "--severity-all",
    "--exit-code-violations",
    "--format",
    "json",
    "-o",
    "Checks/Rear-ERC.json",
    sch,
)
cli(
    "pcb",
    "drc",
    "--schematic-parity",
    "--all-track-errors",
    "--severity-all",
    "--exit-code-violations",
    "--format",
    "json",
    "-o",
    "Checks/Rear-DRC.json",
    pcb,
)
cli("sch", "export", "pdf", "--exclude-pdf-property-popups", "-o", "View/Rear.pdf", sch)
b = pcbnew.LoadBoard(str(pcb))
layout = json.loads(Path("Rear/layout.json").read_text())
parts = layout["parts"]


def xy(v):
    return tuple(round(i / 1e6 - 60, 6) for i in v)


def rows(f):
    return list(csv.reader(Path(f).read_text(encoding="utf-8-sig").splitlines()))


B = rows("Rear/BOM.csv")[:1]
pins = rows("Rear/Pins.csv")[:1]
a = [r for r in rows("Assembly/pin1.csv") if r[0] != "Rear"]
for r, d in parts.items():
    fp = b.FindFootprintByReference(r)
    assert (
        fp.GetValue() == d["val"]
        and math.dist(xy(fp.GetPosition()), (d["x"], d["y"])) < 0.001
    )
    B.append(
        [r]
        + [d[k] for k in ("val", "pkg", "side", "x", "y", "w", "h", "z", "sec", "desc")]
    )
    seen = False
    for i, x, y, *_ in d["p"]:
        u, v = round(d["x"] + x, 6), round(d["y"] + y, 6)
        pins.append([r, i, d["pn"].get(i, ""), d["ns"].get(i, "-"), d["side"], u, v])
        if not seen and i:
            a.append(
                [
                    "Rear",
                    r,
                    d["pkg"],
                    d["side"],
                    round(d["x"] - 48.2, 5),
                    round(12.6 - d["y"], 5),
                    10.85,
                    i,
                    round(u - 48.2, 5),
                    round(12.6 - v, 5),
                ]
            )
            seen = True
table("Assembly/pin1.csv", a, True)
table("Rear/BOM.csv", B, True)
table("../../bom/C5.3/Rear-BOM.csv", B, True)
table("Rear/Pins.csv", pins, True)
copper = rows("Rear/Copper.csv")[:1]
for t in b.GetTracks():
    via = isinstance(t, pcbnew.PCB_VIA)
    copper.append(
        [
            t.GetNetname().lstrip("/"),
            -1 if via else ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"].index(t.GetLayerName()),
            *xy(t.GetStart()),
            *(["", ""] if via else xy(t.GetEnd())),
            (t.GetWidth(pcbnew.F_Cu) if via else t.GetWidth()) / 1e6,
        ]
    )
table("Rear/Copper.csv", copper, True)
for kind in ("BOM", "CPL"):
    f = PROD / ("C5.3-Rear-JLC-" + kind + ".csv")
    rec = rows(f)
    for row in rec[1:]:
        if kind == "BOM" and row[1] == "J2":
            row[:] = [parts["J2"]["val"], "J2", parts["J2"]["pkg"], "C720038"]
        if kind == "CPL":
            row[1:3] = [
                f"{parts[row[0]]['x']:.4f}mm",
                f"{layout['H'] - parts[row[0]]['y']:.4f}mm",
            ]
    table(f, rec)
with tempfile.TemporaryDirectory() as td:
    g = Path(td) / "gerber"
    g.mkdir()
    cli(
        "pcb",
        "export",
        "gerbers",
        "--use-drill-file-origin",
        "--layers",
        "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts",
        "-o",
        str(g) + "/",
        pcb,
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
        pcb,
    )
    with zipfile.ZipFile(
        PROD / "Float35-C5.3-Rear-Gerber.zip", "w", zipfile.ZIP_DEFLATED
    ) as z:
        for file in sorted(g.iterdir()):
            z.write(file, file.name)
    for face in "FB":
        cli(
            "pcb",
            "export",
            "svg",
            "--mode-single",
            "--page-size-mode",
            "2",
            "--exclude-drawing-sheet",
            *(["--mirror"] if face == "B" else []),
            "--layers",
            f"{face}.Cu,{face}.Mask,{face}.Fab,Edge.Cuts",
            "-o",
            Path(td) / "preview.svg",
            pcb,
        )
        subprocess.run(
            [
                "rsvg-convert",
                "-w",
                "1600",
                "-b",
                "white",
                "-o",
                f"View/Rear-{face}.png",
                Path(td) / "preview.svg",
            ],
            check=True,
        )
