"""Build the local 73-asset catalog, retaining original compressed pixels and emitting
metadata + curated promo-film multi-layer recipes into flavor_index.h (pure stdlib)."""
import csv, json, sys, struct, zlib
from pathlib import Path

ROLE_MAP = {"bed": 0, "flow": 1, "hero": 2, "accent": 3}

# 13 curated multi-layer recipes (12 from manifest.json + #13 SEY Finca Sophia from launch film)
# Tuple: (origin, title, notes, mist_id_name, [(asset_name, cx, cy, height, angle), ...])
CURATED_RECIPES = [
    ("COSTA RICA", "Huellas de\nJaguar", "Clementine, jasmine,\npeach, bergamot", "tea", [
        ("peach", 758, 101, 230, 7),
        ("jasmine", 611, 93, 202, -4),
        ("mandarin", 462, 99, 230, -5),
    ]),
    ("PANAMA", "Green Tip\nGesha", "Jasmine, bergamot,\npeach, lemongrass", "honey", [
        ("peach", 757, 101, 230, 7),
        ("jasmine", 611, 93, 202, -4),
        ("bergamot", 464, 98, 232, -5),
    ]),
    ("ETHIOPIA", "Gesha\nVillage", "Kumquat, white peach,\nhoney", "honey", [
        ("peach", 706, 97, 230, 6),
        ("kumquat", 518, 98, 228, -5),
    ]),
    ("COLOMBIA", "El Tambo", "Lychee, oolong,\nmango", "tea", [
        ("mango", 710, 95, 230, 6),
        ("lychee", 513, 100, 226, -5),
    ]),
    ("ETHIOPIA", "Yaye\nArbegona", "Watermelon, blossom,\nwild berries", "coffee_aroma", [
        ("berries", 763, 100, 228, 7),
        ("blossom", 620, 93, 202, -4),
        ("watermelon", 462, 98, 232, -5),
    ]),
    ("COLOMBIA", "Huila\nDecaf", "Orange marmalade,\nchocolate, strawberry", "coffee_aroma", [
        ("strawberry", 761, 96, 228, 8),
        ("chocolate", 622, 100, 232, -4),
        ("marmalade", 476, 99, 230, -7),
    ]),
    ("ETHIOPIA", "Guji\nHambella", "Rose, strawberry,\npeach, mandarin", "coffee_aroma", [
        ("mandarin", 802, 96, 224, 7),
        ("peach", 668, 102, 226, -4),
        ("rose", 536, 92, 204, 4),
        ("strawberry", 417, 100, 218, -6),
    ]),
    ("BLEND", "Dark Rider", "Chocolate, hazelnut,\napple", "coffee_aroma", [
        ("apple", 770, 96, 226, 8),
        ("hazelnut", 616, 100, 232, -4),
        ("chocolate", 460, 98, 230, -7),
    ]),
    ("BRAZIL", "Sao\nAntonio", "Chocolate, pecan,\ntoffee", "coffee_aroma", [
        ("toffee", 772, 96, 226, 8),
        ("nuts", 610, 100, 232, -4),
        ("chocolate", 455, 98, 230, -7),
    ]),
    ("ETHIOPIA", "Alo\nBoore", "Chrysanthemum,\nmandarin, green tea", "tea", [
        ("chrysanthemum", 704, 93, 204, 3),
        ("mandarin", 520, 99, 228, -4),
    ]),
    ("ETHIOPIA", "Gotiti", "Lily, mandarin,\napricot, stone fruit", "tea", [
        ("apricot", 756, 100, 228, 7),
        ("lily", 612, 92, 212, -4),
        ("mandarin", 462, 99, 230, -5),
    ]),
    ("COLOMBIA", "Syrina", "Dark berries, plum,\nguava", "fruit_wine", [
        ("guava", 710, 97, 230, 6),
        ("plum", 514, 98, 228, -5),
    ]),
    ("PANAMA", "Finca\nSophia", "Strawberry, blueberry,\njasmine, white peach", "tea", [
        ("peach", 804, 98, 224, 7),
        ("jasmine", 670, 92, 200, -4),
        ("blueberry", 538, 99, 222, 4),
        ("strawberry", 418, 98, 220, -6),
    ]),
]

def c_esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")

def catalog(root: Path, target: Path):
    rows = list(csv.DictReader((root / "catalog.csv").open(encoding="utf-8-sig")))
    assert len(rows) == 73 and len({r["资产ID"] for r in rows}) == 73
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    by_id = {a["id"]: a for a in manifest["assets"]}

    offsets = [0]
    pixels = bytearray()
    limit = 0
    id_to_num = {}
    meta_lines = []

    for i, row in enumerate(rows, 1):
        assert i == int(row["编号"])
        aid = row["资产ID"]
        id_to_num[aid] = i
        z = (root / "p4x_bgra8888_zlib" / (aid + ".p4a.zlib")).read_bytes()
        raw = zlib.decompress(z)
        magic, v, fmt, role, flags, w, h = struct.unpack_from("<4sBBBBHH", raw)
        assert (magic, v, fmt) == (b"P4FA", 1, 1) and w and h and len(raw) == 16 + 4 * w * h
        pixels.extend(z)
        offsets.append(len(pixels))
        limit = max(limit, len(raw))
        info = by_id[aid]
        short_en = info["en_name"].split("/")[0].strip()
        cat = info["category"].upper()
        meta_lines.append(
            f'    {{{ROLE_MAP[info["role"]]}, "{c_esc(short_en)}", "{c_esc(cat)}"}}, /* {i}: {aid} */'
        )

    recipe_lines = []
    for ridx, (origin, title, notes, mist_name, bodies) in enumerate(CURATED_RECIPES):
        mist_num = id_to_num[mist_name]
        b_strs = []
        # Right-to-left staggered pop-in cues (matching promo film v3/v4)
        cues = [300, 520, 740, 940] if len(bodies) >= 4 else ([320, 580, 840] if len(bodies) == 3 else [360, 680])
        for bi in range(4):
            if bi < len(bodies):
                aname, cx, cy, bh, ang = bodies[bi]
                b_strs.append(f"{{{id_to_num[aname]},{cx},{cy},{bh},{ang},{cues[bi]}}}")
            else:
                b_strs.append("{0,0,0,0,0,0}")
        recipe_lines.append(
            f'    {{"{c_esc(origin)}","{c_esc(title)}","{c_esc(notes)}",{mist_num},{len(bodies)},{{{",".join(b_strs)}}}}},'
        )

    target.mkdir(exist_ok=True, parents=True)
    (target / "float_flavor.bin").write_bytes(pixels)
    hdr = [
        "// Auto-generated by pack_flavor.py — do not edit.",
        "#pragma once",
        "#include <stdint.h>",
        f"#define ART_COUNT 73",
        f"#define ART_LIMIT {limit}",
        f"#define FL_RECIPE_COUNT {len(CURATED_RECIPES)}",
        f"static const uint32_t art_offsets[ART_COUNT + 1] = {{{','.join(map(str, offsets))}}};",
        "typedef struct { uint8_t role; const char *name; const char *cat; } fl_asset_meta_t;",
        "static const fl_asset_meta_t art_meta[ART_COUNT] = {",
        *meta_lines,
        "};",
        "typedef struct { uint8_t id; int16_t cx, cy, h, angle; uint16_t cue_ms; } fl_body_spec_t;",
        "typedef struct {",
        "    const char *origin;",
        "    const char *title;",
        "    const char *notes;",
        "    uint8_t mist_id;",
        "    uint8_t body_count;",
        "    fl_body_spec_t bodies[4];",
        "} fl_recipe_t;",
        f"static const fl_recipe_t fl_recipes[FL_RECIPE_COUNT] = {{",
        *recipe_lines,
        "};",
        "",
    ]
    (target / "flavor_index.h").write_text("\n".join(hdr), encoding="utf-8")
    print(f"Validated {len(rows)} P4FA BGRA8888 assets ({len(pixels)} bytes, scratch {limit}, {len(CURATED_RECIPES)} recipes)")

if __name__ == "__main__":
    catalog(Path(sys.argv[1]), Path(sys.argv[2]))
