"""Off-screen studio in millimeters. Y points up, the lens looks toward -Z."""

from math import cos, radians, sin, tan
from pathlib import Path

import moderngl as gl
import numpy as np
from PIL import Image

from cards import bag


def clip(x):
    return max(0, min(1, x))


def ease(x):
    x = clip(x)
    return x * x * (3.0 - 2 * x)


def ramp(x, a, b):
    return ease((x - a) / (b - a))


def vec(a):
    return np.array(a, dtype=float)


def T(x=0, y=0, z=0):
    return (x, y, z)


zero = T()


class Studio:
    def __init__(self, W=1080, H=1440, ss=4, pour=False):
        self.w = W
        self.h = H
        self.size = (W, H)
        c = self.c = gl.create_standalone_context(backend="egl", require=330)
        prefix = "pour" if pour else "geo"
        self.pour = pour
        self.geo = g = c.program(
            vertex_shader=Path(prefix + ".vert").read_text(),
            fragment_shader=Path(prefix + ".frag").read_text(),
        )
        self.surfs = {}
        D = np.load("scene.npz")
        self.VY = D["VY"]
        self.wt = c.texture((100, 1), 1, D["VR"].astype("f4").tobytes(), dtype="f4")
        g["wall"] = 6
        self.wt.use(6)
        for name in D.files:
            if name + "i" in D:
                self.surfs[name] = c.vertex_array(
                    g,
                    [(c.buffer(D[name]), "3f 3f", "pos", "normal")],
                    index_buffer=c.buffer(D[name + "i"]),
                )
        self.bg = c.program(
            vertex_shader=Path("plane.vert").read_text(),
            fragment_shader=Path("bg.frag").read_text(),
        )
        self.opt = c.program(
            vertex_shader=Path("plane.vert").read_text(),
            fragment_shader=Path("optical.frag").read_text(),
        )
        self.bgv = c.vertex_array(self.bg, [])
        self.optv = c.vertex_array(self.opt, [])
        self.panel = c.texture((960, 192), 3)
        self.bag = c.texture((960, 1500), 3, bag())
        self.bag.build_mipmaps()
        self.grain = c.texture(
            (512, 512),
            1,
            np.random.default_rng(5).integers(0, 256, (512, 512), dtype="u1"),
        )
        self.grain.build_mipmaps()
        self.panel.repeat_x = self.panel.repeat_y = self.bag.repeat_x = (
            self.bag.repeat_y
        ) = False
        self.mt = c.texture((W // 2, H // 2), 4)
        self.mfb = c.framebuffer(self.mt, c.depth_renderbuffer(self.mt.size))
        self.ms = (
            c.simple_framebuffer(self.size, components=4, samples=ss)
            if ss > 1
            else None
        )
        self.color = c.texture(self.size, 4)
        self.depth = c.depth_texture(self.size)
        self.depth.compare_func = ""
        self.tmp = c.framebuffer(self.color, self.depth)
        self.out = c.simple_framebuffer(self.size, components=3)
        self.opt["scene"] = 4
        self.opt["Z"] = 5
        self.opt["res"] = self.size
        for i, (tex, u) in enumerate(
            zip(
                [self.panel, self.bag, self.mt, self.grain],
                ["panel", "paper", "mirrorTex", "grain"],
            )
        ):
            g[u] = i
            tex.use(i)
        self.color.use(4)
        self.depth.use(5)
        self.c.blend_func = (
            gl.SRC_ALPHA,
            gl.ONE_MINUS_SRC_ALPHA,
            gl.ONE,
            gl.ONE_MINUS_SRC_ALPHA,
        )
        self.geo["res"] = self.size

    def render(
        self,
        t,
        target,
        az,
        el,
        width,
        shift=0.0,
        side=0.0,
        fov=23.0,
        roll=0,
        focus=0,
        dof=18,
        back=0.91,
        floor=1,
        light=0.0,
        ar=-2,
        display=None,
        amp=1,
        glass=0,
        base=0,
        rig=True,
        cnc=None,
        bag=None,
        server=None,
        cone=None,
        fill=0,
        flow=0,
        blank=False,
        bottom=False,
    ):
        # all units in mm
        c = self.c
        g = self.geo
        f = 1 / tan(radians(fov * 0.5))
        D = f * width / 1.5
        a, b = radians(az), radians(el)
        z = vec([sin(a) * cos(b), sin(b), cos(a) * cos(b)])
        x = vec([cos(a), 0.0, -sin(a)])
        y = np.cross(z, x)
        l = radians(roll)
        x, y = x * cos(l) + y * sin(l), -x * sin(l) + y * cos(l)
        eye = target + z * D
        view = np.eye(4)
        view[:3] = np.column_stack(([x, y, z], -np.array([x, y, z]) @ eye))
        P = vec(
            [[f / 0.75, 0, 0, 0], [0, f, 0, 0], [0, 0, -1.0002, -2.0], [0, 0, -1, 0]]
        )
        P[0, 2] = side
        P[1, 2] = shift
        VP = P @ view
        self.VP = VP
        self.panel.write(display if display is not None else bytes(960 * 192 * 3))
        self.panel.build_mipmaps()
        fill = (
            float(np.interp(fill * 222.17911, np.arange(301), self.VY))
            if fill > 0
            else 0
        )
        raw, cut, tool = (0, -100, None) if cnc is None else cnc
        for k, v in {
            "t": t,
            "light": light,
            "bright": amp,
            "turn": t * 15.0,
            "fill": fill,
            "cut": cut,
            "raw": raw,
            "ar": ar,
        }.items():
            g[k] = v

        def draw(key, m, ofs=zero, scale=(1, 1, 1)):
            g["mat"] = m
            g["offset"] = ofs
            g["scale"] = scale
            self.surfs[key].render()

        def props(ref=False):
            if rig and not bottom:
                for k in [
                    "R_ring",
                    "R_post",
                    "R_stem",
                    "R_key",
                    "R_knob",
                    "R_stop",
                    "R_lockL",
                    "R_lockR",
                    "R_shoulder",
                ]:
                    draw(k, 0)
                draw("R_cushion", 3)
            if bag is not None:
                draw("bag", 12, bag, T(1, 0.88, 1))
            if cone is not None:
                draw("dripper", 13, cone)
                draw("filter", 17, cone)
                draw("bed", 20 if self.pour else 14, cone)
                if self.pour:
                    c.enable(gl.BLEND)
                    draw("stream", 19, T(y=cone[1] + 67.96), T(1, 168, 1))
                    c.disable(gl.BLEND)
            if server is not None:
                if fill > 0.0:
                    draw("coffee", 15, server)
                if flow > 0.0:
                    top = cone[1] + 1 if cone is not None else 148
                    bot = server[1] + fill - 0.12
                    draw("stream", 16, T(0, bot, 47.55), T(flow, top - bot, flow))
                c.enable(gl.BLEND)
                c.enable(gl.CULL_FACE)
                c.cull_face = "front" if ref else "back"
                draw("carafe", 18, server)
                c.disable(gl.BLEND | gl.CULL_FACE)

        def camera(mir):
            mat = VP
            if mir:
                M = np.diag([1.0, -1, 1, 1])
                M[1, 3] = 43.5 + 2 * glass
                mat = VP @ M
            g["VP"].write(mat.T.astype("f4").tobytes())
            g["eye"] = tuple(eye) if not mir else tuple((M @ np.r_[eye, 1])[:3])
            g["mir"] = mir

        self.mfb.use()
        self.mfb.clear(0, 0, 0, 0)
        c.enable_only(gl.DEPTH_TEST)
        if cnc is None and not bottom and not blank:
            camera(True)
            props(True)
        fb = self.ms if self.ms is not None else self.tmp
        fb.use()
        fb.clear(0, 0, 0, 1)
        camera(False)
        c.disable(gl.DEPTH_TEST)
        self.bg["eye"] = tuple(eye)
        self.bg["inv"].write(np.linalg.inv(VP).T.astype("f4").tobytes())
        self.bg["floorAlpha"] = floor
        self.bg["light"] = light
        self.bg["back"] = back
        self.bgv.render(vertices=3)
        c.enable(gl.DEPTH_TEST)
        if not blank:
            if cut < 60:
                draw("Ring", 0)
                draw("Plate", 1, T(y=base))
            if cnc is not None:
                if cut > -90:
                    draw("stock", 7)
                    if cut > -59:
                        mid = (cut - 46) / 2.0
                        w = (cut + 46) / 118.0
                        for zp in (84.751, 97.249):
                            draw(
                                "stock",
                                8,
                                T(mid, -0.16, zp - 64 * 0.002),
                                T(max(0.001, w), 1, 0.002),
                            )
                        draw(
                            "stock",
                            8,
                            T(mid, 4.2, 91 - 64 * 0.077),
                            T(max(0.001, w), 0.095, 0.077),
                        )
                if tool:
                    draw("bit", 9, tool)
                    draw("chuck", 8, tool)
                    if -62 < tool[0] < 62 and tool[1] < 20:
                        draw("chips", 10, (tool[0], 20, tool[2]))
            else:
                for k in ["A03_Center", "A04_Center", "D02_Post", "D03_Post"]:
                    draw(k, 1, T(y=base))
                draw("Feet", 3, T(y=base))
                draw("D01_PostSocket", 0)
                if not bottom:
                    draw("Btn", 0)
                    draw("Spk_Mesh", 4)
                    draw("R_J1", 6)
                    draw("R_J1_insert", 4)
                    draw("R_J1_contacts", 6)
                    draw("Deck", 4)
                    draw("G_cover", 11, T(y=glass))
                    props()
        if self.ms is not None:
            c.copy_framebuffer(self.tmp, fb)
        self.out.use()
        c.disable(gl.DEPTH_TEST)
        self.opt["focus"] = D + focus
        self.opt["DOF"] = dof
        self.optv.render(vertices=3)
        return Image.frombytes(
            "RGB",
            self.size,
            self.out.read(components=3, alignment=1),
            "raw",
            "RGB",
            0,
            -1,
        )
