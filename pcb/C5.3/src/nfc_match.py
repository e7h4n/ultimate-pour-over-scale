"""Differential small-signal estimate only. See NFC/README.md for assumptions."""

import cmath

S = 2j * cmath.pi * 13.56e6


def impedance(cs, cp, lead_nh, extra_pf, rx_ohm, series=0):
    # Molex PS-1462360001 Rev B3 p.8. Rp at self-resonance is not a second loss term.
    coil = 1 / (1 / (5.2 + S * 3e-6) + S * 1.8e-12)
    z = coil + S * lead_nh * 1e-9
    y = 1 / z + S * extra_pf * 1e-12
    if rx_ohm is not None:
        y += 1 / (2 * (5100 + rx_ohm + 1 / (S * 1e-9)))
    # Each differential branch has one link and one series cap. Shunts are per leg.
    zm = 1 / (1 / (1 / y + 2 * series) + S * cp * 1e-12 / 2)
    zc = zm + 2 / (S * cs * 1e-12)
    return 2 * S * 160e-9 + 1 / (1 / zc + S * 330e-12 / 2)


if __name__ == "__main__":
    print(
        "13.56 MHz differential TX1 to TX2. Lossless EMC, 0 ohm links. No fixture calibration."
    )
    for l, c, r in [
        (0, 0, None),
        (40, 2, 5100),
        (40, 2, None),
        (40, 2, 0),
        (40, 1, 5100),
        (40, 3, 5100),
    ]:
        print(
            f"Llead={l} nH, Cextra={c} pF, assumed RX shunt per input={r} ohm (None=open)"
        )
        for cs, cp in [(33, 47), (47, 33)]:
            print(f"  Cs={cs} pF Cp={cp} pF -> {impedance(cs, cp, l, c, r):.2f} ohm")
