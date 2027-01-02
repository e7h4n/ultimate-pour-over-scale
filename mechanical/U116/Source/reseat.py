from path import *

built = upper | frame | wires | {"H08_plug", "M2_0", "M2_1"}
built |= rear | {"Btn", "BoardScrew2", "BoardScrew3", "H06_plug", "H06.1", "H06.2"}
ztest(
    "Battery",
    {"E_cell", "E_wrap", "E_terminal", "E_foam"},
    built | sensor | {"H04", "H03", "H05.1", "H05.2", "Spk_Lid", "Spk_Driver"},
)
ztest("Base", {"Plate", "Feet"}, allkeys - rigid - {"A02_Film"})
ztest(
    "carrier with H05 already present",
    sensor - {"K_pins", "K_screws"},
    built | {"E_cell", "H05.1", "H05.2"} | {k for k in g if k.startswith("H01.")},
)
