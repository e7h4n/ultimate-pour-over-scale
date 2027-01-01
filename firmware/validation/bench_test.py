import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from bench import capture, wiring

base = Path(__file__).resolve().parents[2] / "pcb/A5-R4E/Assembly/unpowered.csv"
assert all(v.get("missing") == 6 for v in wiring(base)["sockets"].values())
with TemporaryDirectory() as d:
    path = Path(d) / "demo"
    with base.open(encoding="utf-8-sig") as f:
        r = list(csv.DictReader(f))
    for row in r:
        a, b = row["a"], row["b"]
        diag = (a + b) in (["12", "34"] if row["socket"] == "J4" else ["13", "24"])
        row["Ohm"] = 350 if diag else 262.5

    def write():
        with path.open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(r[0]))
            w.writeheader()
            w.writerows(r)

    write()
    data = wiring(path)
    assert not data["power_authorized"]
    assert data["sockets"]["J4"]["consistent"] == ["A"] and data["sockets"]["J5"][
        "consistent"
    ] == ["B"]
    r[2]["Ohm"] = 10
    write()
    assert wiring(path)["sockets"]["J4"]["status"] == "unresolved"
    print(
        "PASS blank, A/B equal-arm topology, and inconsistent six-pair data. No excitation approved."
    )
    raw = [
        f"A5RAW,{1000 + i * 12500 + k * 6000},{k},{i % 7 + 1000 * k},1"
        for i in range(960)
        for k in range(2)
    ]
    path.write_text("\n".join(raw))
    assert capture(path)["J5"]["hz"] == 80
    for bad in [
        raw[:900] + raw[901:],
        raw + ["A5FAULT,100,missing"],
        raw[:40],
        raw + ["A5RAW,1234,0,5,0"],
        raw + ["A5RAW,1234,1,8388607,1"],
        raw + ["A5RAW"],
    ]:
        path.write_text("\n".join(bad))
        try:
            capture(path)
        except ValueError:
            pass
        else:
            raise AssertionError
    print(
        "PASS emulated USB logs. Reject missing, faulted, short, invalid, clipped and malformed input."
    )
