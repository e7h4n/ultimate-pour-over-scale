# SPDX-License-Identifier: Apache-2.0
"""Check the two digit treatments and a live switch against independent runs."""
import hashlib
import os
import subprocess


def frames(**options):
    hashes = []
    command = ["build-host/sim", "0", "26", "6", "60"]
    with subprocess.Popen(command, env={**os.environ, **options}, stdout=subprocess.PIPE) as sim:
        for i in range(360):
            data = sim.stdout.read(960 * 192 * 3)
            if len(data) != 960 * 192 * 3:
                raise ValueError(f"incomplete frame {i}")
            if i == 180:
                # Match the panel probe coordinates, in the simulator's RGB order.
                liquid = (102 * 960 + 493) * 3
                stream = (42 * 960 + 480) * 3
                r, g, b = data[liquid:liquid + 3]
                if not g > b > r > 0 or data[stream:stream + 3] != b"\xff\xff\xff":
                    raise ValueError(f"expected celadon liquid and a white stream, got {(r, g, b)} "
                                     f"and {tuple(data[stream:stream + 3])}")
            hashes.append(hashlib.sha256(data).digest())
        if sim.stdout.read(1) or sim.wait():
            raise ValueError("expected exactly 360 frames and a successful exit")
    return hashes


edge, bloom, switched = frames(), frames(BLOOM="1"), frames(SWITCH="1")
for i, actual in enumerate(switched):
    if edge[i] == bloom[i]:
        raise ValueError(f"indistinguishable styles at frame {i}")
    if actual != (edge, bloom)[(i // 90) % 2][i]:
        raise ValueError(f"style switch changed the animation at frame {i}")
print("PASS  celadon liquid, white stream, 360/360 A-B-A-B frames")
