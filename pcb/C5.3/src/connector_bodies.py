"""Nominal envelopes for inspection, no latch details. Dimensions in mm."""

import json
from pathlib import Path

import cadquery as cq


def box(w, h, z, x, y):
    return cq.Workplane("XY").box(w, h, z).translate((x, y, z / 2)).val()


for board in ("Main", "Rear"):
    for ref, d in json.loads(Path(board, "layout.json").read_text())["parts"].items():
        if not d["pkg"].startswith(("DF52_", "DF58_")):
            continue
        parts = [box(d["w"], d["h"] - 0.42, d["z"], 0, 0)]
        for _, x, y, w, h, _ in d["p"]:
            parts.append(box(w * 0.73, h, 0.15, x, -y if board == "Rear" else y))
        cq.Compound.makeCompound(parts).exportStep(
            str(Path(board, "Bodies", ref + "_" + d["pkg"] + ".step"))
        )
