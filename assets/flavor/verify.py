# SPDX-License-Identifier: Apache-2.0
"""Check the flavor library and reproduce the demo palette in memory."""
import csv
import hashlib
import json
import struct
import zlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROLES = ("bed", "flow", "hero", "accent")
HEADER = struct.Struct("<4sBBBBHHBBBB")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(asset, key):
    path = ROOT / asset["files"][key]
    data = path.read_bytes()
    check(hashlib.sha256(data).hexdigest() == asset[key + "_sha256"], f"{path}: SHA-256")
    return data


def texture(asset, key, fmt, stride):
    data = read(asset, key)
    raw = zlib.decompress(data)
    role = ROLES.index(asset["role"])
    w, h = asset["device_size"]
    expected = HEADER.pack(b"P4FA", 1, fmt, role, role < 2, w, h, *asset["tint"], 0)
    label = asset["id"] + " " + key
    check(raw.startswith(expected), label + " header")
    check(len(raw) == HEADER.size + w * h * stride == asset[key + "_raw_bytes"], label + " length")
    check(len(data) == asset[key + "_zlib_bytes"], label + " compressed length")
    return raw, data


def main():
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    assets = manifest["assets"]
    ids = {a["id"] for a in assets}
    summary = manifest["summary"]
    check(len(ids) == len(assets) == summary["total_assets"] == 73, "asset count or duplicate ID")
    check(Counter(a["role"] for a in assets) == summary["roles"], "role counts")
    with (ROOT / "catalog.csv").open(encoding="utf-8", newline="") as f:
        check([r["资产ID"] for r in csv.DictReader(f)] == [a["id"] for a in assets], "catalog order")

    nodes = manifest["sca_wheel_mappings"]
    notes = manifest["coffee_catalog_notes"]
    beans = manifest["beans"]
    check(len(nodes) == summary["sca_nodes_covered"] == 110, "flavor wheel nodes")
    check(sum(n["is_leaf"] for n in nodes) == summary["sca_leaf_nodes_covered"] == 85, "leaf count")
    check(len(notes) == 33 and len(beans) == 12, "catalog notes or recipes")
    demo = {manifest["style_bible"]["universal_bed_asset"]}
    for bean in beans:
        check(len(bean["labels"]) == len(bean["asset_ids"]), bean["name"])
        demo.update(bean["asset_ids"])
    check(demo | {n["asset_id"] for n in nodes + notes} == ids, "missing or unused asset ID")

    palette = bytearray()
    for a in sorted(assets, key=lambda item: item["id"]):
        name = a["id"]
        png = read(a, "master_png")
        ihdr = struct.pack(">IIBB", *a["master_size"], 8, 6)
        check(png.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + ihdr), name + " RGBA PNG")
        bgra, packed = texture(a, "p4x_bgra8888", 1, 4)
        rgb565, _ = texture(a, "p4x_rgb565a8", 2, 3)
        alpha = bgra[HEADER.size + 3::4]
        check(rgb565.endswith(alpha), name + " alpha plane")
        if name in demo:
            palette.extend(struct.pack("<24sIII", name.encode("ascii"), len(packed),
                                       len(bgra), zlib.crc32(bgra)))
            palette.extend(packed)

    expected = ROOT.parents[1] / "demos/flavor/assets/palette.pak"
    check(palette == expected.read_bytes(), "flavor demo palette differs from the library")
    print(f"PASS  {len(ids)} PNG masters, {2 * len(ids)} P4FA textures, "
          f"{len(nodes)} wheel nodes, {len(beans)} recipes, {len(demo)} demo textures")


if __name__ == "__main__":
    main()
