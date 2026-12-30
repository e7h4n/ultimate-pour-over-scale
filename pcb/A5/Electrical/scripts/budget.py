"""Recalculate parametric wire and excitation error from the board and harness."""

import csv
import json
import math
from pathlib import Path


def delta(name):
    return {
        k: v[0]
        for k, v in json.loads(Path("raw/" + name + ".json").read_text())[
            "delta_mV"
        ].items()
    }


Rbridge = 350
I = 3.3 / Rbridge
alpha = 0.00393
# One-way path in bom/A5/Harness.csv. Gauge and actual cut lengths not measured.
lengths = [0.11319, 0.12942]


def jumper_r(ch, p):
    return max(delta(f"X{ch}_{p}").values()) / 1000


with open("data/drift.csv", "w") as f:
    w = csv.writer(f)
    w.writerow(
        "ch choice awg one_way_mm bridge_ohm delta_T_K copper_cable_loop_mOhm board_copper_mOhm fixed_contact_mOhm error_after_tare_and_1kg_cal_g".split()
    )
    a = delta("av3160")
    for ch, length in enumerate(lengths, 1):
        prefix = "R1" + str(1 + ch)
        pos = a[prefix + "1.2"] - a[f"NT{2 * ch}.1"]
        for opt, pin, socket in [("A", "2", 2), ("B", "5", 3)]:
            b = delta("bridge-return-" + opt)
            neg = b[prefix + pin + ".2"] - b[f"NT{2 * ch - 1}.1"]
            # Local gradient from both 350 ohm bridges plus 2 mA/ADC. Transfer resistance,
            # not isolated lead resistance. Scaling to 1k is illustrative.
            rboard = jumper_r(ch, 1) + jumper_r(ch, socket) + (pos + neg) / (1000 * I)
            for awg in [30, 32, 34, 36, 38, 40]:
                wire_d_mm = 0.127 * 92 ** ((36 - awg) / 39)
                rcable = 2 * length * 0.01724 / (math.pi * wire_d_mm**2 / 4)
                for R in [350, 1000]:
                    for dt in [10, 20, 40]:
                        copper = rcable + rboard
                        contact = 0.03
                        error = (
                            -1000
                            * copper
                            * alpha
                            * dt
                            / (R + contact + copper * (1 + alpha * dt))
                        )
                        w.writerow(
                            [
                                ch,
                                opt,
                                awg,
                                length * 1000,
                                R,
                                dt,
                                rcable * 1e3,
                                rboard * 1e3,
                                contact * 1e3,
                                error,
                            ]
                        )
                        if R == 350 and dt == 20 and awg in [34, 38]:
                            print(
                                ch,
                                opt,
                                awg,
                                round(rcable, 4),
                                round(rboard, 5),
                                round(error, 4),
                            )
with open("data/ground.csv", "w") as f:
    w = csv.writer(f)
    w.writerow(
        "case ch option drop_EXminus_vs_REFn_uV magnitude_gain_equiv_g_per_kg".split()
    )
    for case in [
        "gndhp",
        "gndv33",
        "gndbat",
        "gndusb",
    ]:
        a = delta(case)
        for ch in [1, 2]:
            for opt, pin in [("A", 2), ("B", 5)]:
                r = 1000 * (a[f"R1{ch + 1}{pin}.2"] - a[f"NT{ch * 2 - 1}.1"])
                w.writerow([case, ch, opt, r, abs(r) / 3300])
