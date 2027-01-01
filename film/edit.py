"""Shot timing, camera paths and title design. All times are in seconds."""

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from cards import card, font, panel
from studio import T, clip, ease, ramp, vec


def smooth(u):
    return (u + ease(u)) * 0.5


def interp(a, b, s):
    return a + (b - a) * s


def mix(a, b, s):
    return tuple(interp(i, j, s) for i, j in zip(a, b))


def shot(t, start, end):
    u = clip((t - start) / (end - start))
    return u, smooth(u)


def cardframe(i, u):
    return card(i, round(clip(u) * 40))


dose = np.loadtxt("volume.dat")


def fillat(s):
    return dose[round(s * 24)] / 222.17911


def brew(s):
    return panel(s)


def frame(S, t, typ=True):
    def show(a, b, **kwargs):
        c = mix(a, b, s)
        return S.render(t, c[:3], *c[3:], **kwargs)

    def captions(img):
        return typeover(img, t) if typ else img

    def std(**kwargs):
        return dict(cone=T(y=152.0), server=T(y=21.75), **kwargs)

    if t < 3.75:
        u, s = shot(t, 0, 3.75)
        im = show(
            (0, 107, 47, 26, 14, 313, 0.197),
            (0, 107, 47, 6, 19, 305, 0.191),
            light=-0.95 + 1.7 * s,
            ar=-0.36 + 0.32 * s,
            back=1.23,
            **std(display=brew(49 + t), fill=fillat(49 + t), flow=0.8),
        )
    elif t < 6:
        u, s = shot(t, 3.75, 6)
        im = show(
            (0, 22, 122, -7, 37, 123, 0.15),
            (0, 22, 122, 0, 52, 105, 0.15),
            **std(display=brew(49 + t), fill=fillat(49 + t), flow=0.76),
            light=0.7 - 1.1 * s,
            ar=0.98 - 0.51 * s,
            dof=15,
        )
    elif t < 7.75:
        u, s = shot(t, 6, 7.75)
        im = show(
            (0, 10, 64, -43, 24, 264, 0.08),
            (0, 12, 64, -32, 31, 235, 0.08),
            floor=0,
            back=0.8,
            cnc=(
                1,
                -61,
                None if t < 6.9 else (-46, 23 + 250 * (1 - ramp(t, 6.85, 7.77)), 91),
            ),
            light=-0.95 + 1.75 * s,
        )
    elif t < 10:
        u, s = shot(t, 7.75, 10)
        x = -46 + 86 * s
        up = max(0, 20 * (1 - ramp(t, 7.75, 8.14)))
        im = show(
            (-45, 20, 91, 22, 15, 49, 0.21),
            (42, 20, 91, -14, 25, 58, 0.21),
            floor=0,
            back=0.95,
            cnc=(1, x, (x, 8 + up, 91)),
            light=-0.8 + 1.55 * s,
            dof=38,
        )
    elif t < 14:
        u, s = shot(t, 10, 14)
        rem = 1 - ramp(t, 11.38, 12.71)
        dis = -66 * (ramp(t, 10, 11.32) - ramp(t, 12.68, 13.74))
        im = show(
            (0, 11, 64, -28, 46, 208, 0.18),
            (0, 7, 64, 27, 14, 235, 0.16),
            floor=0,
            cnc=(rem, -100, None),
            base=dis,
            light=-0.57 + 1.4 * s,
            back=1.27,
        )
    elif t < 16.5:
        u, s = shot(t, 14, 16.5)
        im = show(
            (-3, 1.8, 51, -30, -29, 24, 0.0),
            (2, 1.8, 51, -53, -64, 20, 0.0),
            floor=0,
            bottom=True,
            light=-0.9 + 1.8 * s,
            dof=18,
        )
    elif t < 19:
        u, s = shot(t, 16.5, 19)
        im = show(
            (-26, 11, 141, -48, 6, 101, 0.0),
            (-48, 12, 139, -31, 3.8, 72, 0.0),
            display=brew(49 + t),
            light=0.95 - 1.65 * s,
            roll=12 - 5 * s,
            back=1.5,
            dof=24,
            ar=0.72 - 0.65 * s,
        )
    elif t < 22:
        u, s = shot(t, 19, 22)
        im = show(
            (52, 20, 135, 22, 3, 32, 0.09),
            (51, 20, 132, 44, 12, 41, 0.09),
            display=brew(49 + t),
            light=-0.98 + 2 * s,
            roll=-8 - 6 * s,
            dof=27,
            glass=4.7 * (1 - ramp(t, 19.24, 21.28)),
            ar=1.46 - 1.12 * s,
        )
    elif t < 26:
        u, s = shot(t, 22, 26)
        im = show(
            (0, 21.75, 95, 6, 40, 151, 0.04),
            (0, 21.75, 104, 0, 62, 125, 0.05),
            display=brew(12 + t),
            light=0.72 - 1.32 * s,
            ar=-0.68 + 2 * s,
            back=1.06,
            dof=8,
        )
    elif t < 30.5:
        u, s = shot(t, 26, 30.5)
        k = ramp(t, 25.86, 27.61)
        p = ramp(t, 28.5, 30.95)
        s = s * 0.18 + p * 0.82
        im = show(
            (0, 72, 70, 0, 21, 185, -0.15),
            (0, 24, 123, 0, 52, 107, 0.025),
            bag=T(y=21.75 + 12 * (1 - k), z=138 * (1 - k)),
            light=-0.7 + 1.37 * u,
            display=cardframe(9, (t - 27.83) / 1.75),
            amp=ramp(t, 27.79, 28.18),
            dof=12,
            ar=1.1 + 0.1 * u,
        )
    elif t < 33.25:
        u, s = shot(t, 30.5, 33.25)
        im = show(
            (-10, 21.75, 124, 0, 73, 68, 0.02),
            (28, 21.75, 124, 0, 73, 48, 0.02),
            display=card(9),
            light=0.73 - 0.85 * s,
            back=0.73,
            dof=4,
        )
    elif t < 35.5:
        u, s = shot(t, 33.25, 35.5)
        im = show(
            (0, 21.75, 124, 0, 71, 102, 0.0),
            (0, 21.75, 124, 0, 62, 114, 0.0),
            display=card(9),
            light=0.8 - 1.6 * s,
            dof=6,
        )
    elif t < 39:
        u, s = shot(t, 35.5, 39)
        im = gallery(S, t)
    elif t < 43:
        u, s = shot(t, 39, 43)
        k = ramp(t, 39, 40.47)
        j = ramp(t, 40.37, 42.08)
        im = show(
            (0, 111, 54, 28, 13, 318, -0.096),
            (0, 111, 54, 9, 12, 282, -0.096),
            server=T(y=21.75 + 13 * (1 - k), z=231 * (1 - k)),
            cone=T(y=152.0 + 178 * (1 - j)),
            light=-0.65 + 1.45 * s,
            display=brew(9.67 if t < 42.04 else 7.18 + t - 42.04),
            back=1.28,
        )
    elif t < 45.75:
        u, s = shot(t, 43, 45.75)
        im = show(
            (38, 12.4, -14, 149, 10, 28, 0.14),
            (34.8, 12.4, -14, 170, 5, 37, 0.14),
            roll=15 - 9 * s,
            light=-0.9 + 1.85 * s,
            dof=20,
            back=1.15,
        )
    elif t < 48.5:
        u, s = shot(t, 45.75, 48.5)
        im = show(
            (0, 21.75, 124, 0, 63, 121, 0.015),
            (1.2, 21.75, 124, 0, 64, 103, 0.015),
            **std(display=brew(t - 36.42)),
            light=0.55 - 1.07 * s,
            dof=9,
        )
    elif t < 49.75:
        u, s = shot(t, 48.5, 49.75)
        im = show(
            (0, 21.75, 124, -5, 69, 35, 0.06),
            (3, 21.75, 124, 0, 75, 29, 0.06),
            **std(display=brew(t - 36.42)),
            light=-0.72 + 1.65 * s,
            dof=6,
        )
    elif t < 51.75:
        from insert import splash

        im = splash(S, t)
    elif t < 54:
        u, s = shot(t, 51.75, 54)
        im = show(
            (33, 21.75, 124, 8, 66, 49, 0.03),
            (29, 21.75, 124, -4, 56, 62, 0.03),
            **std(display=brew(32 + t - 51), fill=fillat(32 + t - 51), flow=0.85),
            light=-0.84 + 1.75 * s,
            dof=9,
        )
    elif t < 57:
        u, s = shot(t, 54, 57)
        im = show(
            (-22, 21.75, 124, -8, 54, 61, 0.05),
            (-26, 21.75, 124, 1.5, 68, 54, 0.05),
            **std(display=brew(45 + t - 54), fill=fillat(45 + t - 54), flow=0.8),
            light=0.93 - 1.72 * s,
            dof=7,
        )
    elif t < 60.25:
        u, s = shot(t, 57, 60.25)
        im = show(
            (3, 79, 52, 15, 10, 163, 0.02),
            (3, 39, 88, 5, 24, 168, 0.07),
            **std(display=brew(55 + t - 57), fill=fillat(55 + t - 57), flow=0.81),
            light=-0.65 + 1.27 * s,
            back=1.39,
            dof=13,
        )
    elif t < 63.5:
        u, s = shot(t, 60.25, 63.5)
        k = ramp(t, 60.92, 62.45)
        z = 236 * k
        im = show(
            (2, 62, 64, 25, 10, 204, 0.015),
            (0, 26, 107, 24, 29, 159, 0.08),
            server=T(
                -z * 0.46,
                21.75 + 8 * ramp(t, 60.82, 61.46) + 61 * ramp(t, 62.13, 63.4),
                z,
            ),
            cone=T(y=152.0),
            display=brew(78.17 + t - 60.25),
            light=-0.55 + 0.99 * s,
            back=1.31,
            fill=1,
            dof=9,
        )
    elif t < 66.25:
        u, s = shot(t, 63.5, 66.25)
        im = show(
            (0, 21.75, 124, 0, 55, 124, 0),
            (0, 21.75, 124, 0, 70, 103.5, 0),
            display=brew(81.42 + t - 63.5),
            light=-0.46 + 1 * s,
            dof=7,
        )
    elif t < 69.5:
        u, s = shot(t, 66.25, 69.5)
        im = show(
            (0, 21.75, 124, 0, 69, 59, 0.12),
            (1, 21.75, 124, 0, 73, 47, 0.12),
            display=brew(85.52 + t - 66.25),
            light=0.67 - 1.34 * s,
            dof=6,
        )
    elif t < 72.75:
        u, s = shot(t, 69.5, 72.75)
        im = show(
            (0, 21.75, 124, 0, 72, 106, 0.02),
            (24.7, 21.75, 124, 0, 72, 56, 0.02),
            display=brew(88.77 + t - 69.5),
            light=-0.87 + 1.55 * s,
            dof=6,
        )
    elif t < 75:
        u, s = shot(t, 72.75, 75)
        im = show(
            (22, 21.75, 124, 0, 65, 63, 0.03),
            (0, 21.75, 124, 0, 61, 107, 0.03),
            display=brew(92.02 + t - 72.75),
            light=0.65 - 1.16 * s,
            dof=6,
        )
    else:
        u, s = shot(t, 75, 80)
        im = show(
            (0, 110, 51, -30, 19, 298, -0.148),
            (0, 110, 51, 0, 24, 310, -0.148),
            display=brew(41 + t - 75),
            back=1.33,
            light=-0.92 + 1.25 * s,
            ar=-0.7 + 1.8 * s,
            dof=12,
        )
    if 43.39 <= t < 45.08:
        pt = S.VP @ vec([35.7, 12.4, -14.0, 1.0])
        cx, cy = pt[:2] / pt[3]
        x, y = (1 + cx) * S.w * 0.5, (1 - cy) * S.h * 0.5
        ink = Image.new("L", im.size)
        dr = ImageDraw.Draw(ink)
        for j in range(3):
            r = (t - 43.45 - 0.122 * j) / 1.15
            if 0 < r < 1:
                R = (0.102 + 0.47 * r) * S.w
                dr.ellipse(
                    (x - R, y - R, x + R, y + R),
                    outline=int(126 * ramp(r, 0.0, 0.11) * (1 - r) ** 1.7),
                    width=max(1, int(0.0025 * S.w)),
                )
        im.paste((218, 246, 240), (0, 0, S.w, S.h), ink)
    im = captions(im)
    if t > 79.32:
        im = im.point(lambda x: x * ramp(t, 80.0, 79.32))
    return im


titles = [
    (-0.35, 3.71, 102, 80, "The ultimate scale\nfor pour-over purists.", ""),
    (6.03, 7.78, 118, 84, "6061 aluminum.", ""),
    (8.01, 9.94, 1174, 78, "CNC machined.", ""),
    (10.12, 13.94, 112, 77, "Frame and base.", "Bead-blasted. Anodized black."),
    (14.1, 16.47, 120, 75, "Down to the screws.", ""),
    (16.63, 18.96, 113, 75, "A 50° bevel.", ""),
    (19.14, 21.91, 1118, 84, "Floating glass.", ""),
    (22.29, 25.86, 1112, 77, "Anti-reflective glass.", ""),
    (26.76, 30.23, 1117, 80, "Set down the bag.", "NFC reads the tag."),
    (30.76, 35.28, 124, 82, "Taste, illustrated.", ""),
    (35.65, 38.99, 87, 74, "73 illustrations.", ""),
    (
        39.42,
        42.85,
        1203,
        73,
        "Two scales in one.",
        "Dripper and server, weighed separately.",
    ),
    (43.04, 45.61, 105, 90, "Real sound.", "Beyond the beep."),
    (43.27, 45.11, 1085, 95, "Tare.", ""),
    (46.93, 48.49, 1115, 102, "Start.", ""),
    (51.83, 53.91, 123, 79, "Every gram.", ""),
    (54.06, 56.91, 118, 78, "Every change in flow.", ""),
    (60.29, 62.02, 1170, 77, "Lift to stop.", ""),
    (61.985, 63.48, 1170, 97, "Done.", ""),
    (63.63, 66.16, 121, 78, "Two curves. One brew.", ""),
    (66.41, 69.38, 127, 82, "TDS, synced.", "From a paired refractometer."),
    (69.62, 74.78, 114, 84, "The Golden Cup.", "Strength and extraction yield."),
    (75.27, 79.8, 1145, 95, "Float 35", "Pour-over without compromise."),
]


@lru_cache(96)
def label(w, pt, txt, sub):
    fac = w / 1080.0

    def lfont(sz, wt, s):
        while True:
            f = font(round(sz * fac), wt)
            if max(f.getlength(ln) for ln in s.splitlines()) < w * 0.873:
                return f
            sz -= 1

    lay = Image.new("L", (w, round(fac * 350)))
    d = ImageDraw.Draw(lay)
    f = lfont(pt, 568, txt)
    y = round(fac * 13)
    for ln in txt.splitlines():
        d.text((w * 0.068, y), ln, anchor="lt", fill=250, font=f)
        y += round(f.size * 1.08)
    if sub:
        f = lfont(43, 436, sub)
        d.text((w * 0.071, y + 8 * fac), sub, anchor="lt", fill=190, font=f)
    return lay


def typeover(img, t):
    W, _H = img.size
    for start, end, yy, pt, head, sub in titles:
        if start <= t < end:
            m = label(W, pt, head, sub)
            k = ramp(t, start, start + 0.34)
            alpha = k * ramp(t, end, end - 0.24)
            if alpha < 1:
                m = m.point(lambda x, alpha=alpha: x * alpha)
            y = round((yy + 19 * (1 - k)) * W / 1080)
            img.paste((255, 255, 253), (0, y, W, y + m.height), m)
    return img


def gallery(S, t):
    W, H = S.size
    i = Image.new("RGB", (W, H), (4, 5, 6))
    for j, k in enumerate([9, 4, 5, 6, 1]):
        q = ramp(t, 35.5 + 0.254 * j, 36.42 + 0.254 * j)
        y = round((278 + 211 * j + 112 * (1 - q) - 38 * (t - 35.5) / 3.5) * W / 1080)
        if j == 0:
            k = ramp(t, 35.5, 36.32)
            h = int((0.155 + 0.033 * k) * W)
            w = int((0.877 + 0.063 * k) * W)
            y = round((H * 0.5 - 0.5 * h) * (1 - k) + k * y)
            m = Image.frombytes("RGB", (960, 192), card(9)).resize(
                (w, h), Image.Resampling.LANCZOS
            )
            if t < 35.96:
                b = S.render(
                    t, [0, 21.75, 124], 0, 62, 114, display=None, light=-0.80, dof=6
                )
                fade = ramp(t, 35.5, 35.96)
                i = Image.blend(b, i, fade)
            dr = ImageDraw.Draw(m)
            dr.rounded_rectangle(
                (0, 0, w - 1, h - 1),
                radius=W * 0.012,
                outline=tuple(round(x * k) for x in (44, 45, 46)),
                width=max(1, round(W * 0.001)),
            )
            i.paste(m, ((W - w) // 2, y))
        elif q > 0:
            m = Image.frombytes(
                "RGB", (960, 192), cardframe(k, (t - 35.5 - 0.254 * j) / 1.33)
            )
            m = m.resize((round(W * 0.94), round(W * 0.188)), Image.Resampling.LANCZOS)
            dr = ImageDraw.Draw(m)
            dr.rounded_rectangle(
                (0, 0, m.width - 1, m.height - 1),
                radius=W * 0.012,
                outline=(44, 45, 46),
                width=max(1, round(W * 0.001)),
            )
            if q < 1:
                m = m.point(lambda x, q=q: x * q)
            i.paste(m, (int(W * 0.03), y))
    return i
