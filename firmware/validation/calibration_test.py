import csv
import sys
from pathlib import Path

import numpy as np

from calibration import fit

root = Path(sys.argv[1])
root.mkdir(parents=True, exist_ok=True)
fixtures = [
    (0, 0, 0),
    (200, 0, 0),
    (0, 500, 0),
    (0, 0, 1),
    (100, 0, 1),
    (0, 200, 1),
    (342, 254, 1),
    (500, 500, 1),
]


def write(name, K, offset=0):
    path = root / (name + ".csv")
    with path.open("w") as f:
        w = csv.writer(f)
        w.writerow(["filter_g", "server_g", "j4_mean", "j5_mean", "holdout"])
        for i, (a, b, h) in enumerate(fixtures):
            x, y = np.array([a, b]) @ K + [10240, -19000]
            w.writerow([a, b, x + (offset if i == 6 else 0), y, h])
    return path


k = np.array([[1424.0, -23.0], [15.0, -1437.0]])
ok = write("synthetic", k)
text, worst = fit(ok)
assert worst < 1e-8
(root / "test_header.h").write_text(text)
for invalid in [
    write("singular", np.ones((2, 2))),
    write("shifted", k, 500),
    write("clipped", k * 20),
]:
    try:
        fit(invalid)
    except ValueError as e:
        print(invalid.name, "rejected", e)
    else:
        raise AssertionError(invalid)
print("synthetic cross-coupling and reversed polarity validated")
