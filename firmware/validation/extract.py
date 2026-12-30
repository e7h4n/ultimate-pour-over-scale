"""KiCad 9 pcbnew. Read saved copper, verify the bridge nets and export local rectangular pads."""

import csv
import sys
from pathlib import Path

import pcbnew as p

R = Path(__file__).resolve().parents[2]
dst = Path(sys.argv[1])
dst.mkdir(parents=True, exist_ok=True)
b = p.LoadBoard(str(R / "pcb/A5/Main/Main.kicad_pcb"))
assert b.GetCopperLayerCount() == 4


def pad(ref, n):
    return b.FindFootprintByReference(ref).FindPadByNumber(str(n))


def net(ref, n):
    return pad(ref, n).GetNetname().lstrip("/")


for i in (1, 2):
    adc = f"U{12 + i}"
    required = {
        1: "V33",
        2: "GND",
        3: "GND",
        5: "GND",
        6: "GND",
        7: "GND",
        8: "GND",
        9: f"CP{i}",
        10: f"CN{i}",
        11: f"INP{i}",
        12: f"INN{i}",
        13: "GND",
        14: "GND",
        15: f"REFN{i}",
        16: f"REFP{i}",
        17: "GND",
        18: "AV3",
        19: "V33",
        20: "V33",
        21: "V33",
        22: "A_PD",
        23: f"A{i}_CK",
        24: f"A{i}_RDY",
    }
    for k, name in required.items():
        assert net(adc, k) == name, (adc, k, name)
    for k, n in enumerate(("A_PD", "A1_CK", "A1_RDY", "A2_CK", "A2_RDY")):
        assert net("U1", 16 + k) == n
    for sign, index in [("P", 0), ("N", 1)]:
        r = f"R{80 + 2 * i + index}"
        assert (net(r, 1), net(r, 2)) == (f"{sign}{i}", f"IN{sign}{i}")
        assert net(f"C{93 + 8 * i}", index + 1) == f"IN{sign}{i}"
        assert (
            net(f"C{94 + 8 * i + index}", 1) == f"IN{sign}{i}"
            and net(f"C{94 + 8 * i + index}", 2) == "GND"
        )
    for k in range(1, 5):
        assert net("J" + str(i + 3), k) == f"X{i}_{k}"
    for k in (0, 1):
        tie = f"NT{i * 2 - 1 + k}"
        assert (
            net(tie, 1) == ("AV3" if k else "GND")
            and net(tie, 2) == f"REF{'P' if k else 'N'}{i}"
        )
assert (net("FB3", 1), net("FB3", 2)) == ("V33", "AV3")
with (R / "pcb/A5/Assembly/Options.csv").open(encoding="utf-8-sig") as file:
    options = list(csv.DictReader(file))
for line in options:
    r = line["fit after test"]
    j, n = line["Main socket"].split(".")
    assert net(r, 1) == net(j, n) and net(r, 2) == line["net"]
with (dst / "rectangles.txt").open("w") as f:
    for ref in ("J2", "R82", "C101", "R83"):
        for k in range(1, 7 if ref == "J2" else 3):
            x = pad(ref, k)
            assert (
                x.GetShape() == p.PAD_SHAPE_RECT
                and x.IsOnLayer(p.B_Cu)
                and not x.IsOnLayer(p.F_Cu)
                and x.GetOrientationDegrees() % 180 == 0
            )
            pos, size = x.GetPosition(), x.GetSize()
            edges = [
                round((a - 60e6 + u * w / 2) / 1000)
                for a, w in [(pos.x, size.x), (pos.y, size.y)]
                for u in (-1, 1)
            ]
            print(net(ref, k), *edges, file=f)
print(
    "Both ADS1232 pin maps, excitation, RC nets, selector options and MCU wiring verified."
)
