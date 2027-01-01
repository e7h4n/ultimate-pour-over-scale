"""Build display textures from the public P4 host demos, without touching firmware."""

import argparse
import os
import struct
import subprocess as sp
import tempfile
import zlib
from pathlib import Path

BASE = Path(__file__).resolve().parent
DEMO = "9a1d3e29154f0ea88d0f5504becf1ea54105e994"
FRAME = 960 * 192 * 3


def cache(command, directory, count, dest):
    """Retain random access without keeping 1.5 GB of raw RGB in memory."""
    target = directory / dest
    lengths = []
    with (
        sp.Popen(command, cwd=directory, stdout=sp.PIPE) as proc,
        target.open("wb") as data,
    ):
        data.seek(4 * count)
        for i in range(count):
            pixels = proc.stdout.read(FRAME)
            if len(pixels) != FRAME:
                raise RuntimeError(f"{dest} ended at frame {i}")
            lengths.append(data.write(zlib.compress(pixels, 1)))
        if proc.stdout.read(1) or proc.wait():
            raise RuntimeError(f"Unexpected output from {command}")
        data.seek(0)
        data.write(struct.pack(f"<{count}I", *lengths))
    target.replace(BASE / dest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        help="Offline directory containing the pinned main, tools/sim and demos subtrees",
    )
    source = parser.parse_args().source
    with tempfile.TemporaryDirectory(dir=BASE) as tmp:
        work = Path(tmp)

        def run(*command, cwd=work, **kwargs):
            sp.run(command, cwd=cwd, check=True, **kwargs)

        files = ["main", "tools/sim", "demos/celadon", "demos/flavor"]
        if source:
            for folder in files:
                import shutil

                shutil.copytree(source.resolve() / folder, work / folder)
        else:
            run(
                "git",
                "-C",
                BASE.parent,
                "archive",
                DEMO,
                *files,
                "-o",
                work / "demo.tar",
            )
            run("tar", "-xf", "demo.tar")
        cc = os.environ.get("CC", "cc")
        cel = work / "demos/celadon"
        host = cel / "build-host"
        run("sh", cel / "prepare.sh", host)
        (host / "fx_sim.c").write_bytes((work / "tools/sim/fx_sim.c").read_bytes())
        run("patch", "-p1", "-F0", "--batch", "-i", cel / "host/sim.patch", cwd=host)
        flags = ["-std=c11", "-O3", "-I", cel / "main", "-Imain", "-Itools/sim"]
        common = ["tools/sim/fx_demo.c", "main/flow.c", "-lm"]
        run(
            cc,
            *flags,
            host / "fx_sim.c",
            host / "fx_common.c",
            host / "fx_neon.c",
            *common,
            "-o",
            work / "sim",
        )
        run("./sim", "check")
        run(cc, *flags, BASE / "volume.c", *common, "-o", work / "volume")
        with (work / "volume.dat").open("wb") as out:
            run("./volume", stdout=out)
        (work / "volume.dat").replace(BASE / "volume.dat")
        cache(["./sim", "0", "0", "98", "24"], work, 2352, "ui.rgb")
        flavor = work / "demos/flavor"
        renderer = (flavor / "host/check.c").read_text()
        # Retain the original panel compositor and sample every card at 41 poses.
        renderer = (
            renderer[: renderer.index("    if (argc >")]
            + """
    for (int i=0; i<COUNT; ++i)
        for (int j=0; j<=40; ++j)
            check(i, j*ENTER/40, stdout);
    return 0;
}
"""
        )
        dest = flavor / "build-host"
        dest.mkdir(exist_ok=True)
        (dest / "cards.c").write_text(renderer)
        for file in ["../host/prepare.c", "cards.c"]:
            run(
                cc,
                "-std=c11",
                "-I../main",
                "-O2",
                "-ffp-contract=off",
                file,
                "-lz",
                "-lm",
                "-o",
                Path(file).stem,
                cwd=dest,
            )
        run("./prepare", cwd=dest)
        cache(["./cards"], dest, 12 * 41, "fl.bgr")
        print("Display assets ready.")


if __name__ == "__main__":
    main()
