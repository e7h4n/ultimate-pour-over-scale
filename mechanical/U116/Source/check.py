"""Share the read-only mesh inputs, reset FCL transforms between checks."""

import contextlib
import runpy
import sys
from pathlib import Path

directory = Path(__file__).resolve().parent
reports = directory.parent / "build/Checks"
reports.mkdir(parents=True, exist_ok=True)
for script in sys.argv[1:]:
    print(f"U116 / {script}", flush=True)
    if "model" in sys.modules:
        import model

        for obj in model.O.values():
            obj.setRotation(model.np.eye(3))
            obj.setTranslation(model.np.zeros(3))
    with (
        (reports / (script + ".txt")).open("w", buffering=1) as out,
        contextlib.redirect_stdout(out),
    ):
        runpy.run_path(str(directory / (script + ".py")), run_name="__main__")
