"""Solderable lands on the uninterrupted B.Cu ground pour, in footprint mm.
Keep the original ground pin number on every land. The 0.50 mm channels
retain their full width with a 1:1 mask opening.
Do not route signals in the thermal area or remove its ground pour.
"""

# ref: ground pin, axis across the lands, full exposed-pad size, channel centres
SPLITS = {
    "U1": ("105", 0, (7.50, 7.50), (-2.85, -0.95, 0.95, 2.85)),
    "U8": ("17", 0, (1.68, 1.68), (0.,)),
    "U9": ("15", 0, (1.58, 2.85), (0.,)),
    "U6": ("11", 1, (1.20, 2.00), (0.,)),
    "U15": ("17", 1, (1.55, 1.55), (0.,)),
}
CHANNEL = 0.50

def split_lands(parts):
    for ref, (pin, axis, size, cuts) in SPLITS.items():
        part = parts[ref]
        assert part["side"] == "B" and part["ns"][pin] == "GND"
        # Keep all other pads, including U9's narrow ground fingers.
        pads = part["p"]
        index = pads.index([pin, 0, 0, *size, 0])
        lands = []
        left = -size[axis] / 2
        for right in [c - CHANNEL / 2 for c in cuts] + [size[axis] / 2]:
            xy = [0, 0]
            wh = list(size)
            xy[axis] = round((left + right) / 2, 5)
            wh[axis] = round(right - left, 5)
            assert wh[axis] >= .50
            lands.append([pin, *xy, *wh, 0])
            left = right + CHANNEL
        pads[index:index+1] = lands

def paste_windows(x, y, w, h):
    """Tile each exposed land with paste windows inset 50 um on all sides."""
    nx = max(1, round(w / 1.25))
    ny = max(1, round(h / 1.25))
    for i in range(nx):
        for j in range(ny):
            yield (x + w*((i+.5)/nx-.5), y + h*((j+.5)/ny-.5),
                   w/nx-.10, h/ny-.10)
