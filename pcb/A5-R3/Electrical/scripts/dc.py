"""Solve the declared rails, local conductors and ground paths from Electrical/."""

import csv
import json
import sys
from pathlib import Path

import numpy as np
from kipi.dc.solver import (
    CurrentLoad,
    NetProblem,
    SolveSettings,
    VoltageSource,
    pads_for,
    run,
)
from kipi.dc.solver.via_barrel import ViaRule
from kipi.sources.kicad_pcb.reader import read_board

file, mode = sys.argv[1:3]
choices = {"gnd": ("reader", "radio", "usbquiet", "hp", "usb", "bat", "v33"), "bridge": ("A", "B")}
if mode in choices:
    if len(sys.argv) != 4 or sys.argv[3] not in choices[mode]:
        raise SystemExit(f"{mode} requires one of {choices[mode]}")
elif mode not in ("main", "rear", "HP", "r3", "local") or len(sys.argv) != 3:
    raise SystemExit("Unknown DC case")
snap = read_board(file)
print("KiPI", mode, len(snap.tracks), len(snap.vias), len(snap.pads))
assert np.allclose(
    [l.thickness_mm for l in snap.stackup.copper], [0.035, 0.018, 0.018, 0.035]
)


def dump(row):
    return row.item() if hasattr(row, "item") else row.tolist()


def analyze(
    label,
    net,
    vin,
    source,
    loads,
    h=0.25,
    save=False,
    plating=0.020,
    temp=20,
    short=False,
):
    net = "/" + net

    def ids(name):
        part, _, pins = name.partition(".")
        pads = pads_for(snap, net, part, pins.split("+") if pins else None)
        if pins:
            assert set(pins.split("+")) == set(p.number for p in pads)
        return [p.id for p in pads]

    src = [VoltageSource(source, ids(source), vin)]
    consumers = [CurrentLoad(k, ids(k), v) for k, v in loads.items()]
    cfg = SolveSettings(
        max_edge_mm=h,
        min_edge_mm=min(0.018, h / 5),
        simplify_mm=min(0.0015, h / 50),
        rho_ohm_mm=1.724e-5 * (1 + 0.00393 * (temp - 20)),
        via_rules=[ViaRule("any", plating)],
    )
    if short:
        # Inverted boundary problem: short all HP balls and draw current at L2.
        assert list(loads.keys()) == ["U1"]
        src = [VoltageSource("U1", ids("U1"), vin)]
        consumers = [CurrentLoad("L2", ids("L2"), loads["U1"])]
    r = run(snap, NetProblem(net, src, consumers, cfg))
    f = r.fields
    terms = f.terminals
    m = r.mesh
    v = r.solution.node_v
    delta = (vin - v) * 1000
    assert abs(terms[0].current - sum(loads.values())) < 1e-6
    assert abs(f.summary["energy_balance_error"]) < 1e-4
    dp = {t.name: [1000 * (vin - x) for x in t.v_pads] for t in terms}
    result = {
        "case": label,
        "net": net,
        "max_edge_mm": h,
        "temp_C": temp,
        "plating_mm": plating,
        "src": src[0].name,
        "input_V": vin,
        "load_A": loads,
        "shared_silicon_limit": short,
        "triangles": len(m.tris),
        "delta_mV": dp,
        "details": f.summary,
        "terminals": [vars(t) for t in terms],
        "warnings": list(r.solution.warnings),
    }
    if save and mode == "HP":
        np.savez_compressed(
            "raw/" + label + ".npz",
            points=m.points,
            tris=m.tris,
            layer=m.tri_layer,
            voltage_drop_mV=delta,
            j=f.j_density,
            power=f.tri_power,
            area=f.tri_area,
        )
    # Retain only the DC cases used by the board and reader audits.
    reported = {
        "bridge-return-A", "bridge-return-B", "busR", "vbusR", "gndR",
        "HP25", "HPWarm", "aon100", "readerSeparated100", "nfcIn100", "nfcOut100", "v33160",
        "gndreader", "gndradio", "gndusbquiet", "gndhp", "gndusb", "gndbat", "gndv33",
    }
    dest = Path("data/dc" if label in reported else "raw", label + ".json")
    dest.write_text(json.dumps(result, default=dump, indent=2))
    print(
        label,
        len(m.tris),
        round(f.summary["power_loss"] * 1000, 5),
        "mW",
        {k: round(max(a), 5) for k, a in dp.items()},
    )
    return result


def path_row(net, src, dst, mesh, detailed=True):
    # The normalized 1 A load makes the voltage drop in mV equal to mOhm.
    # No physical current is applied to these parts or unpopulated links.
    label = f"{src}-{dst}-{round(mesh*1000)}"
    r = analyze(label, net, 1.0, src, {dst: 1.0}, mesh)
    assert not r["warnings"], r["warnings"]
    resistance = max(r["delta_mV"][dst])
    if detailed:
        return [net, src, dst, mesh, r["triangles"], round(resistance, 6)]
    return [net, src, dst, round(resistance, 5)]


def path_table(name, fields, rows):
    with Path("data", name + ".csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(rows)


if mode == "local":
    detail = ["max mesh mm", "elements", "copper mOhm"]
    inputs, sockets = [], []
    for ch in (1, 2):
        for pin, sign in ((11, "P"), (12, "N")):
            src = f"R{82 + 2*(ch-1) + pin-11}.2"
            for mesh in (.04, .02):
                inputs.append(path_row(f"IN{sign}{ch}", src, f"U{12+ch}.{pin}", mesh))
        for pin, options in enumerate(((1,), (2, 3), (4, 5), (6,)), 1):
            for option in options:
                dest = f"R{110+10*ch+option}.1"
                sockets.append(path_row(f"X{ch}_{pin}", f"J{3+ch}.{pin}", dest, .04, detailed=False))
    path_table("adc_inputs", ["net", "src", "dst", *detail], inputs)
    path_table("socket", ["net", "socket", "link", "copper mOhm"], sockets)
    # DC trace resistance only. Bead impedance and capacitor ESR are excluded.
    bead = [path_row(net, cap, pad, mesh)
            for net, cap, pad in (("V33", "C90.1", "FB3.1"), ("AV3", "C91.1", "FB3.2"))
            for mesh in (.16, .08)]
    path_table("bead", ["net", "from", "to", *detail], bead)


pins = ["U1.26", "U1.54", "U1.76", "U1.91"]
if mode == "HP":
    for micro in [180, 90, 45, 25]:
        analyze(
            mode + str(micro),
            "HP",
            1.2,
            "L2.2",
            dict.fromkeys(pins, 0.25),
            micro / 1000,
            save=micro == 45,
        )
    analyze(mode + "Tied", "HP", 1.2, "L2.2", {"U1": 1.0}, 0.045, short=True)
    analyze(
        mode + "Warm",
        "HP",
        1.2,
        "L2.2",
        dict.fromkeys(pins, 0.25),
        0.045,
        temp=60,
        plating=0.015,
    )
    for i in range(4):
        analyze(
            mode + "col" + str(i),
            "HP",
            1.2,
            "L2.2",
            {k: float(j == i) for j, k in enumerate(pins)},
            0.045,
        )
if mode == "main":
    for h in [0.32, 0.16]:

        def rail(n, net, v, s, loads, save=False):
            analyze(n + str(int(h * 1000)), net, v, s, loads, h, save and h == 0.16)

        rail(
            "v33",
            "V33",
            3.3,
            "U9.4+5",
            {
                "U9.3": 0,
                "U1": 0.2,
                "U11.1": 0.2,
                "U10.4": 0.4,
                "FB3.1": 0.024,
                "L3.2": 0.1,
                "U6.10": 0.046,
                "U15.7+8": 0.03,
            },
            True,
        )
        rail("sys", "SYS", 3.7, "U8.10+11", {"U9.10+11": 1.0, "U9.1": 0}, True)
        rail("cell", "CELL", 3.7, "F2.2", {"U8.2+3": 1.0})
        rail("bat", "BAT", 3.7, "J3.1", {"F2.1": 1.0})
        rail("vbus", "VBUS", 5.0, "J2.2", {"U8.13": 0.5})
        rail(
            "av3",
            "AV3",
            3.3,
            "FB3.2",
            {
                "R121.2": 3.3 / 350,
                "R131.2": 3.3 / 350,
                "NT2.1": 0,
                "NT4.1": 0,
                "U13.18": 0.002,
                "U14.18": 0.002,
            },
            True,
        )
if mode == "rear":
    for n, rail, s, d in [
        ("busR", "BUS", "J1", "F1.1"),
        ("vbusR", "VBUS", "F1.2", "J2.2"),
        ("gndR", "GND", "J1.A1B12+B1A12", "J2.1+3"),
    ]:
        analyze(n, rail, 5.0, s, {d: 0.5}, 0.12)
if mode == "gnd":
    # Additional reader burst sensitivity relative to converter GND.
    for n, s, loads in [
        ("reader", "U8.17", {"U17.1": 0.26, "J9.1": 0.3}),
        ("radio", "U16.3+11", {"U3.49": 0.4}),
        ("usbquiet", "J2.1+3", {"U8.17":0.5}),
        ("hp", "U10.2", {"U1.105": 1.0}),
        ("usb", "J2.1+3", {"J3.3": 0.5}),
        ("bat", "J3.3", {"U9.2+15": 1.0}),
        (
            "v33",
            "U9.2+15",
            {
                "U1.105": 0.2,
                "U17.1": 0.2,
                "U10.2": 0.4,
                "U13.17": 0.012,
                "U14.17": 0.012,
                "U6.2+11": 0.146,
                "U15.3+11+15+17": 0.03,
            },
        ),
    ]:
        if sys.argv[3] != n:
            continue
        watch = [
            "R122.2",
            "R125.2",
            "R132.2",
            "R135.2",
            "NT1.1",
            "NT3.1",
            "U13.17",
            "U14.17",
        ]
        analyze(
            mode + n, "GND", 0, s, {**dict.fromkeys(watch, 0.0), **loads}, 0.6, False
        )
if mode == "bridge":
    # Option A vs B move the EX- connection. Reference negatives still via NT1/3.
    for opt, port in [("A", "2"), ("B", "5")]:
        if sys.argv[3] != opt:
            continue
        analyze(
            "bridge-return-" + opt,
            "GND",
            0,
            "U9.2+15",
            {
                "R12" + port + ".2": 3.3 / 350,
                "R13" + port + ".2": 3.3 / 350,
                "U13.17": 0.002,
                "U14.17": 0.002,
                "NT1.1": 0.0,
                "NT3.1": 0.0,
            },
            0.6,
        )
# Sensitivity sweeps for the R3 sleep supervisor and 3.6 V reader.
if mode == "r3":
    for h in [0.20, 0.10]:
        for name,net,voltage,src,loads in [
          ('aon','VAON',3.3,'U16.1',{'U3.3':.4,'J1.11':.04}),
          ('sysAon','SYS',3.2,'U8.10+11',{'U16.5':.55,'U9.10+11':1.0}),
          ('nfcOut','V_NFC',3.6,'U17.2',{'J9.2':.30}),
          ('nfcIn','SYS',3.3,'U8.10+11',{'L6.2':.56,'U9.10+11':1.0,'U16.5':.55}),
          ('readerSeparated','V33',3.3,'U9.4+5',{'U1':.20,'U10.4':.40,'FB3.1':.024,'U6.10':.05})]:
            analyze(name+str(int(h*1000)),net,voltage,src,loads,h)
