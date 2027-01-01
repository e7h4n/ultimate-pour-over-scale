"""Decode the C demos and lay out the English labels and bag art."""

import zlib
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


class Buffer:
    def __init__(self, path, n):
        self.file = Path(path)
        with self.file.open("rb") as f:
            self.s = np.frombuffer(f.read(4 * n), dtype="<u4").astype(int)
        self.p = 4 * n + np.cumsum(self.s) - self.s

    def __getitem__(self, i):
        i = min(len(self.s) - 1, max(i, 0))
        with self.file.open("rb") as f:
            f.seek(self.p[i])
            return zlib.decompress(f.read(self.s[i]))


ui = Buffer("ui.rgb", 2352)
fl = Buffer("fl.bgr", 492)


def panel(s):
    return ui[round(s * 24)]


@lru_cache(96)
def font(pt, w=570):
    if not w:
        return ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", pt
        )
    f = ImageFont.truetype("Inter.ttf", pt)
    f.set_variation_by_axes([32, w])
    return f


names = [
    ("COSTA RICA", "Huellas de\nJaguar", "Clementine, jasmine,\npeach, bergamot"),
    ("PANAMA", "Green Tip\nGesha", "Jasmine, bergamot,\npeach, lemongrass"),
    ("ETHIOPIA", "Gesha\nVillage", "Kumquat, white peach,\nhoney"),
    ("COLOMBIA", "El Tambo", "Lychee, oolong,\nmango"),
    ("ETHIOPIA", "Yaye\nArbegona", "Watermelon, blossom,\nwild berries"),
    ("COLOMBIA", "Huila\nDecaf", "Orange marmalade,\nchocolate, strawberry"),
    ("ETHIOPIA", "Guji\nHambella", "Rose, strawberry,\npeach, mandarin"),
    ("BLEND", "Dark Rider", "Chocolate, hazelnut,\napple"),
    ("BRAZIL", "São\nAntonio", "Chocolate, pecan,\ntoffee"),
    ("ETHIOPIA", "Alo\nBoore", "Chrysanthemum,\nmandarin, green tea"),
    ("ETHIOPIA", "Gotiti", "Lily, mandarin,\napricot, stone fruit"),
    ("COLOMBIA", "Syrina", "Dark berries, plum,\nguava"),
]


@lru_cache(70)
def card(idx, u=40):
    src = (
        np.frombuffer(fl[idx * 41 + u], np.uint8)
        .reshape(960, 192, 3)
        .transpose(1, 0, 2)[::-1, :, ::-1]
        .copy()
    )
    src[:, :220] = 0
    src[:, 220:248] = (
        src[:, 220:248] * np.linspace(0.0, 1.0, 28)[None, :, None]
    ).astype("u1")
    a = Image.fromarray(src)
    d = ImageDraw.Draw(a)
    country, name, notes = names[idx]
    for j, (y, txt, pt, w, col) in enumerate(
        [
            (10, "  ".join(country), 15, 550, (218, 170, 99)),
            (33, name, 33, 0, (245, 240, 231)),
            (132, notes, 19, 425, (205, 200, 187)),
        ]
    ):
        k = min(1, max(0, (u - 6 - 5 * j) / 15))
        k = k * k * (3 - 2 * k)
        d.multiline_text(
            (17, y + round(10 * (1 - k))),
            txt,
            font=font(pt, w),
            fill=tuple(round(k * x) for x in col),
            spacing=0,
        )
    return a.tobytes()


def bag():
    a = Image.new("RGB", (960, 1500), "#eae6d8")
    d = ImageDraw.Draw(a)
    ink = "#fff3e0"
    bg = "#a7431d"
    d.rectangle((126, 285, 834, 1278), fill=bg)
    d.text((179, 351), "E  T  H  I  O  P  I  A", font=font(34, 550), fill=ink)
    d.text((178, 402), "Bensa   /   Sidama", font=font(34, 410), fill=ink)
    for j in range(7):
        d.arc(
            (512 + j * 16, 357 + j * 16, 781 - j * 16, 626 - j * 16),
            0,
            180,
            fill=ink,
            width=3,
        )
    d.multiline_text((172, 655), "Alo\nBoore", font=font(166, 0), fill=ink, spacing=-12)
    d.line((182, 1084, 521, 1084), fill=ink, width=3)
    d.text((182, 1119), "Washed   /   100 g", font=font(37, 480), fill=ink)
    for i in range(4):
        s = 26 + i * 22
        d.arc((657 - s, 1147 - s, 657 + s, 1147 + s), -57, 57, fill=ink, width=6)
    return a.tobytes()
