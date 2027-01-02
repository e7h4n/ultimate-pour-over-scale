from model import *

# Pure vertical translation of pan-side rigid groups vs base. Fractional deformation of gauges and beam checked separately.
beam = {k for k in g if k.startswith("B0")}
move = allkeys - rigid - beam - stand


def sweep(v, sign, axis, target, steps):
    keys = sorted(k for k in move if gap(k, v) < target + 0.09)
    record = []
    for x in np.linspace(0, target, steps):
        O[v].setTranslation(np.eye(3)[axis] * sign * x)
        ds = sorted((round(gap(v, k), 6), k) for k in keys)
        record.append([x, *[gap(v, k) for k in keys]])
        if ds[0][0] <= 0 or len(record) % 10 == 1:
            print(v, sign, round(x, 3), ds[:3])
        if ds[0][0] <= 0:
            break
    O[v].setTranslation(np.zeros(3))
    np.savetxt(
        "Checks/" + v + str(sign) + ".csv",
        np.array(record),
        delimiter=",",
        header=",".join(["mm"] + keys),
        fmt="%.6f",
    )


for v in ["Plate", "A02_Film", "A03_Center", "A04_Center", "Feet"]:
    print("base", v, near(v, move, 6))
for sign in (1, -1):
    sweep("Plate", sign, 2, 1.05, 106)
print("beam screens")
for k in sorted(beam):
    print(
        k,
        near(
            k,
            move
            - {
                "C01_PanBracket",
                "C02_Pan",
                "C03_Pan",
                "N_Bond",
                "N_Probe",
                "D01_PostSocket",
                "D02_Post",
                "D03_Post",
                "H05.1",
                "H05.2",
                "H03",
                "H04",
            },
            5,
        ),
    )
for k in ["H08.1", "H08.2", "Guide0", "Tape0", "Guide1", "Tape1"]:
    print(k, near(k, sensor | rigid, 7))
print("button approach")
for d in np.arange(0, 0.76, 0.05):
    O["Btn"].setTranslation(np.array([0.0, -d, 0.0]))
    print(round(d, 2), *[round(gap("Btn", k), 4) for k in ["Frame", "R_SW1", "R_pcb"]])
