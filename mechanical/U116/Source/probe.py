from path import *

for k in ("H05.1", "H05.2"):
    print(k, near(k, sensor, 9))
    for i in range(234, 241):
        for n in sensor - {"K_pins", "K_screws"}:
            O[n].setTranslation(np.array([0, 0, (i - 240) / 10]))
        print(i, near(k, sensor, 4))
ztest(
    "Carrier with probe and moving free tail; rigid obstacles only",
    sensor - {"K_pins", "K_screws", "N_Bond", "N_Probe"},
    upper | frame | wires | rear | {"H05.1", "H05.2"},
)
