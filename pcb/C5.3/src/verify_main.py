"""U116.1 interface cross-check, production consistency and GPIO reference export.
Run in pcb/C5.3 following export_c53_factory.py.
"""

import csv
import json
import re
import zipfile
from pathlib import Path


def read(path):
    with Path(path).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with Path(path).open("w", encoding="utf-8-sig") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)


p = json.loads(Path("Main/layout.json").read_text())["parts"]
c6 = re.fullmatch(r"ESP32-C6-MINI-1-N(\d+)", p["U3"]["val"])
profile = Path("../../firmware/profiles/C6-R3.defaults").read_text()
flash = re.findall(r"^CONFIG_ESPTOOLPY_FLASHSIZE_(\d+)MB=y$", profile, re.M)
assert c6 and flash == [c6[1]], (p["U3"]["val"], flash)
pins = read("Main/Pins.csv")
nets = {d["Ref"] + "." + d["Pad"]: d["Net"] for d in pins}
for r, d in p.items():
    for pad, n in d["ns"].items():
        assert nets[f"{r}.{pad}"] == n, (r, pad, n)
assert not {"V_NFC", "N_PWR_EN"} & set(nets.values())
assert not {"C146", "Q5", "Q7", "R16", "R148"} & p.keys()
required = {
    "GND": "U16.1 U16.2 U16.3 U16.4 U16.9 U16.20 U16.41 R149.2 J3.2 J4.3 J5.3 J2.1 J2.3",
    "SYS": "U16.12 U16.13 U16.28 Q3.2 U9.4",
    "V33": "U16.6 R164.1 R165.1 Q4.3",
    "N_RST": "R149.1 U16.10 U1.5",
    "N_IRQ": "U16.8 U1.3",
    "N_SDA": "U16.5 U1.4 R164.2",
    "N_SCL": "U16.7 U1.63 R165.2",
    "-": "U1.10 U16.11 U16.38",
    "NFC_VDDTX": "U16.14 U16.18 U16.22",
    "NFC_VDD": "U16.26 U16.27 U16.31",
    "NFC_TX1": "U16.21 L5.1",
    "NFC_TX2": "U16.19 L6.1",
    "NFC_ANT1": "J9.2 R160.2 R162.1",
    "NFC_ANT2": "J9.1 R161.2 R163.1",
    "CK_P": "J1.15 U1.38",
    "CK_N": "J1.17 U1.37",
    "D0_P": "J1.21 U1.39",
    "D0_N": "J1.23 U1.40",
    "ELVSS": "J1.6 J1.8 TP3.1",
    "ELVDD": "J1.12 J1.14 TP2.1",
    "BAT": "J3.1 F2.1",
    "OUTN": "J7.1 U15.5 C23.1",
    "OUTP": "J7.2 U15.8 C22.1",
    "CELL": "F2.2 Q3.3 U8.5",
    "VBUS": "J2.2 U8.4",
    "AV3": "J4.1 J5.1 U13.7 U14.7",
    "P1": "J4.2",
    "P2": "J5.2",
    "N1": "J4.4",
    "N2": "J5.4",
}
for n, keys in required.items():
    for k in keys.split():
        assert nets[k] == n, (k, n, nets[k])
for d in read("Rear/Pins.csv"):
    if d["Ref"] == "J2" and d["Pad"] in list("123456"):
        assert nets["J2." + d["Pad"]] == d["Net"]
for d in read("../../bom/C5.3/Harness.csv"):
    assert not d["线号"].startswith("H07")
    if d["线号"].startswith(("H08.", "H06.", "H05.", "H02.", "H01.")):
        assert nets[d["主板 B 面"]] == d["网络"], d
print(
    "Main pin map and harness",
    len(nets),
    "pads,",
    sum(len(s.split()) for s in required.values()),
    "interface checks",
)

gpio = [["GPIO", "U1 pad", "Net", "U1 signal", "startup", "other pads"]]
notes = {
    1: "drive low before init",
    3: "input",
    4: "open drain after V33",
    5: "hold VEN low until V33 valid",
    7: "open drain",
    8: "open drain",
    10: "drive low before init",
    14: "drive low before init",
    16: "ADC",
    17: "ADC",
    18: "drive low before init",
    32: "open drain after V33",
    33: "low until shutdown complete",
    34: "strap - Hi-Z",
    35: "strap - Hi-Z",
    36: "strap - Hi-Z",
}
for d in pins:
    if d["Ref"] != "U1":
        continue
    match = re.fullmatch(r"[=<>]?IO(\d+)", d["Signal"])
    if not match:
        continue
    i = int(match[1])
    n = d["Net"]
    other = (
        ""
        if n == "-"
        else ";".join(k for k, v in nets.items() if v == n and not k.startswith("U1."))
    )
    gpio.append(
        [
            i,
            d["Pad"],
            n,
            d["Signal"],
            notes.get(i, "NC" if n == "-" else "verify with firmware"),
            other,
        ]
    )
assert sorted(x[0] for x in gpio[1:]) == list(range(55))
write("Firmware/P4-GPIO.csv", [gpio[0], *sorted(gpio[1:])])
write(
    "Firmware/C6-Pins.csv",
    [list(pins[0]), *[list(d.values()) for d in pins if d["Ref"] == "U3"]],
)
write(
    "Firmware/Probe.csv",
    [
        ["Point", "Signal", "X_mm", "Y_mm", "side", "Z_mm"],
        *[
            [
                r,
                d["ns"]["1"],
                round(d["x"] - 37.4, 4),
                round(-104 - d["y"], 4),
                d["side"],
                16.65,
            ]
            for r, d in p.items()
            if r.startswith("TP")
        ],
    ],
)

directory = Path("Production")
# Check each upload set in the same lower-left reference frame as its drills.
for name, prefix, layer, count in (("Main", "", "Bottom", 198), ("Rear", "Rear-", "Top", 6)):
    board = json.loads(Path(name, "layout.json").read_text())
    bom = read(directory / f"C5.3-{prefix}JLC-BOM.csv")
    refs = [r for row in bom for r in row["Designator"].split(",")]
    placements = read(directory / f"C5.3-{prefix}JLC-CPL.csv")
    assert sorted(refs) == sorted(row["Designator"] for row in placements)
    assert len(set(refs)) == len(refs) == count
    if name == "Rear":
        assert set(board["parts"]) - set(refs) == {"SW1"}
    for row in placements:
        part = board["parts"][row["Designator"]]
        assert row["Layer"] == layer and part["side"] == ("F" if layer == "Top" else "B")
        assert abs(float(row["Mid X"].removesuffix("mm")) - part["x"]) < 0.0001
        assert abs(float(row["Mid Y"].removesuffix("mm")) - (board["H"] - part["y"])) < 0.0001
    with zipfile.ZipFile(directory / f"Float35-C5.3-{name}-Gerber.zip") as z:
        assert z.testzip() is None
        for ext in ("gtl", "g1", "g2", "gbl", "gts", "gbs", "gtp", "gbp", "gto", "gbo", "gm1"):
            assert any(file.endswith("." + ext) for file in z.namelist()), ext
        for kind in ("PTH", "NPTH"):
            assert f"{name}-{kind}.drl" in z.namelist()
        for side, ext in (("F", "gtp"), ("B", "gbp")):
            paste = z.read(f"{name}-{side}_Paste.{ext}").decode()
            expected = sorted(refs) if (side == "B") == (layer == "Bottom") else []
            assert sorted(re.findall(r"%TO\.C,([^*]+)\*", paste)) == expected
        print(name, len(z.namelist()), "archive entries,", len(bom), "BOM lines,",
              count, layer, "placements. BOM, CPL, paste and layout positions agree.")
