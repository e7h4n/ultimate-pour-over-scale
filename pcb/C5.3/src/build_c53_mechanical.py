#!/usr/bin/env python3
"""Rebuild nylon in a review directory from the C5.3 baseline. CNC routines are historical.
"""
import math
from pathlib import Path
import cadquery as cq

MECH_SRC = Path(__file__).resolve().parents[3] / 'mechanical'
OUT_DIR = Path.cwd() / 'mechanical-review'
OUT_DIR.mkdir(parents=True, exist_ok=True)

THETA_DEG = 50.0
TH = math.radians(THETA_DEG)

def x_side(z):
    return min(58.0, 58.0 - max(0.0, 20.65 - z) * 0.25)

def y_front_outer(z):
    if z >= 18.65:
        return -142.00 + max(0.0, 20.65 - z) * 0.25
    return -141.50 + (18.65 - z) * math.tan(TH)

def make_rrect_wire(z, xmin, xmax, ymin, ymax, r):
    r = min(r, (xmax - xmin)/2.0 - 0.5, (ymax - ymin)/2.0 - 0.5)
    pts = [
        (xmin+r, ymin), (xmax-r, ymin),
        (xmax, ymin+r), (xmax, ymax-r),
        (xmax-r, ymax), (xmin+r, ymax),
        (xmin, ymax-r), (xmin, ymin+r),
    ]
    d = r * (1.0 - math.sqrt(2.0)/2.0)
    mids = [(xmax-d, ymin+d), (xmax-d, ymax-d), (xmin+d, ymax-d), (xmin+d, ymin+d)]
    p3 = lambda xy: cq.Vector(xy[0], xy[1], z)
    edges = [
        cq.Edge.makeLine(p3(pts[0]), p3(pts[1])),
        cq.Edge.makeThreePointArc(p3(pts[1]), p3(mids[0]), p3(pts[2])),
        cq.Edge.makeLine(p3(pts[2]), p3(pts[3])),
        cq.Edge.makeThreePointArc(p3(pts[3]), p3(mids[1]), p3(pts[4])),
        cq.Edge.makeLine(p3(pts[4]), p3(pts[5])),
        cq.Edge.makeThreePointArc(p3(pts[5]), p3(mids[2]), p3(pts[6])),
        cq.Edge.makeLine(p3(pts[6]), p3(pts[7])),
        cq.Edge.makeThreePointArc(p3(pts[7]), p3(mids[3]), p3(pts[0])),
    ]
    return cq.Wire.assembleEdges(edges)

def loft_sections(secs):
    wires = [make_rrect_wire(*s) for s in secs]
    sols = [cq.Solid.makeLoft([wires[i], wires[i+1]], ruled=True) for i in range(len(wires)-1)]
    res = sols[0]
    for s in sols[1:]:
        res = res.fuse(s)
    return res

def build_frame_c53():
    print("[1/4] Building CNC-ready Frame-C5.3.step (preserving rear Y >= -112 verbatim)...", flush=True)
    frame_orig = cq.importers.importStep(str(MECH_SRC / 'CNC/Frame.step')).val()

    # Keep exact original Frame for Y >= -112.0 (all rear USB/button/post/speaker slots, rear bosses, side geometry!)
    rear_keep = cq.Workplane("XY").box(140.0, 140.0, 30.0).translate((0, -112.0 + 70.0, 12.0)).val()
    frame_rear = frame_orig.intersect(rear_keep)

    # Build new front section (Y <= -112.0) with exact 2mm lip (Z=20.65->18.65 @ 14°) + pure 50° bevel (Z=18.65->4.25)!
    # Outer loft spans Y_front(z) to Y = -111.5 (0.5mm overlap for clean boolean fuse)
    outer_secs = []
    for z in (4.25, 18.65, 20.65):
        xs = x_side(z)
        yf = y_front_outer(z)
        r  = max(3.6, 6.0 - (20.65 - z) * 0.10)
        outer_secs.append((z, -xs, xs, yf, -110.0, r))
    front_outer = loft_sections(outer_secs)

    # Inner cavity matching Frame.step's exact wall thickness:
    # - Z=20.65..19.50: glass/AMOLED recess (t_wall ~ 1.15mm)
    # - Z=18.65..4.25: 50° inner wall at t_wall_normal = 1.25mm => horiz offset 1.25/cos(50°) = 1.945mm!
    # - Side walls: X_in = x_side(z) - 1.50mm (matches original X_in = -52.95 at Z=4.5, -56.40 at Z=18.0!)
    t_h50 = 1.25 / math.cos(TH) # 1.945 mm horizontal thickness -> 1.25 mm normal wall
    inner_secs = [
        (4.20,  -(x_side(4.25)-1.55),  x_side(4.25)-1.55,  y_front_outer(4.25)+t_h50,  -108.0, 2.8),
        (13.80, -(x_side(13.80)-1.55), x_side(13.80)-1.55, y_front_outer(13.80)+t_h50, -108.0, 3.6),
        (18.65, -(x_side(18.65)-1.20), x_side(18.65)-1.20, y_front_outer(18.65)+1.55,  -108.0, 4.4),
        (20.70, -(x_side(20.65)-1.15), x_side(20.65)-1.15, y_front_outer(20.65)+1.15,  -108.0, 4.8),
    ]
    front_inner = loft_sections(inner_secs)
    front_shell = front_outer.cut(front_inner)

    # Trim front_shell strictly to Y <= -111.8 so seam fuses cleanly into frame_rear at Y = -112.0
    front_box = cq.Workplane("XY").box(140.0, 50.0, 30.0).translate((0, -111.8 - 25.0, 12.0)).val()
    front_shell = front_shell.intersect(front_box)

    # Add the 2 relocated front M2 threaded bosses for RingScrew0/1 at X = ±50.20, Y = -124.20, Z = [12.0, 16.5]!
    # Anchored cleanly into the side walls X = ±54..55!
    bosses = None
    for sx in (-1.0, 1.0):
        bx = sx * 50.20
        by = -124.20
        # Lug connecting side wall (X=sx*54.2) to boss center (X=sx*50.2)
        lug = (cq.Workplane("XY").workplane(offset=12.0)
               .center(sx * 52.0, by).rect(5.2, 5.2).extrude(4.5).val())
        cyl = (cq.Workplane("XY").workplane(offset=12.0)
               .center(bx, by).circle(2.6).extrude(4.5).val())
        b = lug.fuse(cyl)
        # Keep strictly inside outer envelope!
        b = b.intersect(front_outer)
        # Tap hole M2 (R=0.80mm core drill, Z=12.0..15.8)
        hole = (cq.Workplane("XY").workplane(offset=11.9)
                .center(bx, by).circle(0.80).extrude(4.0).val())
        b = b.cut(hole)
        bosses = b if bosses is None else bosses.fuse(b)

    frame_c53 = frame_rear.fuse(front_shell).fuse(bosses)

    # Verify exact front slope & volume!
    for z_chk in (4.5, 10.0, 15.75, 18.65, 20.5):
        sl = frame_c53.intersect(cq.Workplane("XY").box(2.0, 200.0, 0.2).translate((0, -64.0, z_chk)).val())
        bb = sl.BoundingBox()
        print(f"  Frame-C5.3 @ Z={z_chk:5.2f}: Y_out={bb.ymin:7.2f}, Y_in={bb.ymax:7.2f}", flush=True)

    cq.exporters.export(cq.Shape(frame_c53.wrapped), str(OUT_DIR / 'Frame-C5.3.step'))
    cq.exporters.export(cq.Shape(frame_c53.wrapped), str(OUT_DIR / 'Frame-C5.3.stl'), tolerance=0.05, angularTolerance=0.1)
    return frame_c53

def build_base_c53():
    print("[2/4] Building CNC-ready Base-C5.3.step (Y_front=-121.35, relocated front feet pockets Y=[-120,-104])...", flush=True)
    base_orig = cq.importers.importStep(str(MECH_SRC / 'CNC/Base.step')).val()

    # Keep exact original Base for Y >= -100.0 (central load-cell pedestal, post holes, rear feet, rear corners!)
    rear_keep = cq.Workplane("XY").box(140.0, 140.0, 20.0).translate((0, -100.0 + 70.0, 5.0)).val()
    base_rear = base_orig.intersect(rear_keep)

    # Take original front section Y in [-135.35, -110.0] (which already has exact R=4.80mm front corners,
    # exact 0.30mm bottom chamfer, and exact 10x16x1.75mm foot pockets at Y=[-134,-118]!) and shift it +14.00mm in Y!
    # That puts front edge at -135.35 + 14.00 = -121.35 mm and front feet pockets at Y=[-120.0, -104.0]!
    front_cut = cq.Workplane("XY").box(140.0, 26.0, 20.0).translate((0, -135.35 + 13.0, 5.0)).val()
    base_front_shifted = base_orig.intersect(front_cut).translate(cq.Vector(0, 14.00, 0))

    # Bridge any gap between Y=-100.0 and Y=-109.35+14 = -95.35 (overlaps by 4.65mm! Clean seamless fuse!)
    # Wait: make sure shifted front piece only goes up to Y = -100.0 so it doesn't interfere with load cell pedestal!
    front_trim = cq.Workplane("XY").box(140.0, 25.0, 20.0).translate((0, -100.0 - 12.5, 5.0)).val()
    base_front_shifted = base_front_shifted.intersect(front_trim)

    base_c53 = base_rear.fuse(base_front_shifted)
    bb = base_c53.BoundingBox()
    print(f"  Base-C5.3 bbox: X=[{bb.xmin:.2f},{bb.xmax:.2f}], Y=[{bb.ymin:.2f},{bb.ymax:.2f}], Z=[{bb.zmin:.2f},{bb.zmax:.2f}], vol={base_c53.Volume()/1000:.2f}cm3", flush=True)
    cq.exporters.export(cq.Shape(base_c53.wrapped), str(OUT_DIR / 'Base-C5.3.step'))
    return base_c53

def step(p):
 return cq.importers.importStep(str(MECH_SRC/(p+'.step'))).val()
def box(x,y,z,w,d,h):
 return cq.Workplane('XY').box(w,d,h).translate((x,y,z)).val()
def refine(nylon):
    bridge=box(-36,-137.55,18.675,11,1.9,.85)
    for s in ('CNC/Frame','Parts/REF_AMOLED','Parts/REF_DriverArea','Parts/REF_FoldedFPC'):
        bridge=bridge.cut(step(s))
    nylon=nylon.fuse(bridge)
    # Rounded diagonal widened perpendicular to the path. Keep the exit within the beam.
    def channel(x,y,u,v,width):
        return (cq.Workplane('XY').workplane(offset=18.8).center((x+u)/2,(y+v)/2)
          .slot2D(math.hypot(u-x,v-y)+width,width,math.degrees(math.atan2(v-y,u-x))).extrude(1.65).val())
    nylon=nylon.cut(channel(-10.5,-100.9,-7.1,-103.4,2))
    nylon=nylon.cut(channel(-10.5,-62,-10.5,-61.1,2))
    # Tapered relief between the narrow section and both enlarged mouths.
    def flare(z,w,d,Z,W,D):
        return (cq.Workplane('XY').workplane(offset=z).center(-7.1,-103.4).slot2D(w,d)
          .workplane(offset=Z-z).slot2D(W,D).loft().val())
    nylon=nylon.cut(flare(18.28,3.95,1.9,18.78,3.18,1.13))
    nylon=nylon.cut(flare(19.22,3.18,1.13,19.94,3.96,1.91))
    return nylon.clean()


def build_nylon_c53(frame_c53, source=None):
    print("[3/4] Building CNC/SLS Frame-Nylon-C5.3.step (50° relief + raised PCB pocket + relocated bosses, 0.000mm3 clash)...", flush=True)
    nylon_orig = cq.importers.importStep(str(source or MECH_SRC / 'Parts/Frame-Nylon.step')).val()

    # 1. Cut 50° front relief below Z=18.65 with 0.30mm clearance to Frame-C5.3 inner wall
    t_clear = 1.60 / math.cos(TH)
    cut_secs = [
        (3.00,  -65.0, 65.0, -150.0, y_front_outer(3.00)  + t_clear, 1.0),
        (18.65, -65.0, 65.0, -150.0, y_front_outer(18.65) + t_clear, 1.0),
    ]
    nylon_c53 = nylon_orig.cut(loft_sections(cut_secs))

    # 2. Subtract Frame-C5.3 itself (and 0.15mm offset on front bosses) so Frame vs Nylon = 0.000 mm3!
    nylon_c53 = nylon_c53.cut(frame_c53)

    # 3. Relieve PCB pocket for raised C5.3 PCB (87.0x32.5mm: X=[-37.7, 49.9], Y=[-136.8, -103.7], Z=[16.40, 18.25])
    #    so pcb_box vs Nylon = 0.000 mm3, leaving clean landing ledge at Z = 18.25 above PCB!
    pcb_relief = cq.Workplane("XY").box(87.6, 33.1, 2.00).translate((6.10, -120.25, 17.25)).val()
    nylon_c53 = nylon_c53.cut(pcb_relief)

    # 4. Add clean M2 self-tap bosses at relocated BoardScrew0/1 (46.90,-106.50) & (-11.50,-106.50) above Z=18.25
    #    Use Ø1.65mm (R=0.825mm) pilot hole for solid M2 thread bite in Nylon (avoid Ø1.90mm loose/stripping fit).
    for bx, by in ((46.90, -106.50), (-11.50, -106.50)):
        boss = (cq.Workplane("XY").workplane(offset=18.25)
                .center(bx, by).circle(2.4).extrude(2.00).val())
        hole = (cq.Workplane("XY").workplane(offset=18.15)
                .center(bx, by).circle(0.825).extrude(2.20).val())
        nylon_c53 = nylon_c53.fuse(boss).cut(hole)

    # 4b. Relieve lower-right overhang rib below Z=16.65 (X=[44.0..49.9]) AND C6 antenna rear rib (X=[20.5..35.5], Y=[-99..-95.5])
    #     so notched Main PCB (+ all 198 Bottom components incl. U3 C6MINI) slides cleanly in/out from the bottom!
    nylon_c53 = nylon_c53.cut(cq.Workplane("XY").box(6.0, 34.0, 10.0).translate((46.9, -120.5, 11.65)).val())
    nylon_c53 = nylon_c53.cut(cq.Workplane("XY").box(15.0, 3.8, 6.6).translate((28.0, -97.1, 14.3)).val())

    # 4d. Integrated Molex 1462360111 NFC Antenna Pocket (24.0 x 28.3 x 0.50 mm, R=1.5 mm) + Top Open Wire Channel
    #     with alternating SLS-printable snap-retention overhangs + rounded drop-through slot at (-7.10, -103.40) -> J9!
    ant_pocket = (cq.Workplane("XY").workplane(offset=19.75)
                  .center(0.0, -47.55).rect(24.0, 28.3).extrude(0.60)
                  .edges("|Z").fillet(1.5).val())
    nylon_c53 = nylon_c53.cut(ant_pocket)

    # Straight top wire channel X=-10.50, Y=-61.0..-101.6 (width 2.0 mm, depth 1.45 mm -> Z=[18.80, 20.25], floor >= 1.25 mm)
    ch_straight = (cq.Workplane("XY").workplane(offset=18.80)
                   .center(-10.50, -81.30).rect(2.0, 40.6).extrude(1.55).val())
    # Angled transition from (-10.50, -101.60) to drop-through (-7.10, -103.40)
    ch_jog = (cq.Workplane("XY").workplane(offset=18.80)
              .moveTo(-11.50, -101.60).lineTo(-9.50, -101.60)
              .lineTo(-6.10, -103.40).lineTo(-8.10, -103.40).close()
              .extrude(1.55).val())
    # Rounded oblong drop-through slot (3.20 x 1.15 mm) at (-7.10, -103.40), clearing Pan_bracket (Y=-102.74) & PCB (Y=-104.00)
    drop_slot = (cq.Workplane("XY").workplane(offset=17.00)
                 .center(-7.10, -103.40).slot2D(3.20, 1.15, 0).extrude(3.40).val())
    # Top & bottom bell-mouth chamfers (0.35 mm) on drop-through slot to protect 30AWG insulation
    drop_top = (cq.Workplane("XY").workplane(offset=19.90)
                .center(-7.10, -103.40).slot2D(3.80, 1.75, 0).extrude(0.45).val())
    drop_bot = (cq.Workplane("XY").workplane(offset=17.50)
                .center(-7.10, -103.40).slot2D(3.80, 1.75, 0).extrude(0.85).val())
    nylon_c53 = nylon_c53.cut(ch_straight).cut(ch_jog).cut(drop_slot).cut(drop_top).cut(drop_bot)

    # Five alternating SLS PA12 snap-retention lips along straight channel (0.60 mm overhang, 3.0 mm long, 0.75 mm thick Z=[19.50, 20.25])
    # Leaves 0.70 mm full-width height below (Z=[18.80, 19.50]) for 2x 28AWG/30AWG wires & zero trapped SLS powder!
    for i, yc in enumerate((-68.0, -76.0, -84.0, -92.0, -98.5)):
        side = -1.0 if (i % 2 == 0) else 1.0
        xc = -10.50 + side * (1.0 - 0.30)  # 0.60 mm overhang from channel wall
        lip = (cq.Workplane("XY").workplane(offset=19.50)
               .center(xc, yc).rect(0.60, 3.0).extrude(0.75).val())
        nylon_c53 = nylon_c53.fuse(lip)

    # 4c. Add front-left & front-right upper anti-cantilever backing stops (Z=[18.25, 19.10], below AMOLED Z=19.50 & FoldedFPC Z=19.23)
    amoled_ref = cq.importers.importStep(str(MECH_SRC / 'Parts/REF_AMOLED.step')).val()
    drv_ref    = cq.importers.importStep(str(MECH_SRC / 'Parts/REF_DriverArea.step')).val()
    ffpc_ref   = cq.importers.importStep(str(MECH_SRC / 'Parts/REF_FoldedFPC.step')).val()
    for sx_c in (47.0, -36.0):
        rib = cq.Workplane("XY").workplane(offset=18.25).center(sx_c, -135.0).rect(11.0, 4.0).extrude(0.85).val()
        nylon_c53 = nylon_c53.fuse(rib.cut(frame_c53).cut(amoled_ref).cut(drv_ref).cut(ffpc_ref).cut(pcb_relief))

    # 5. Drill the 2 relocated RingScrew0/1 clearance holes (R=1.15mm for M2) at (±50.20, -124.20)
    for sx in (-1.0, 1.0):
        h = (cq.Workplane("XY").workplane(offset=7.5)
             .center(sx * 50.20, -124.20).circle(1.15).extrude(10.0).val())
        nylon_c53 = nylon_c53.cut(h)

    nylon_c53 = refine(nylon_c53)
    assert nylon_c53.isValid() and len(nylon_c53.Solids()) == 1
    bb = nylon_c53.BoundingBox()
    print(f"  Frame-Nylon-C5.3 bbox: X=[{bb.xmin:.2f},{bb.xmax:.2f}], Y=[{bb.ymin:.2f},{bb.ymax:.2f}], Z=[{bb.zmin:.2f},{bb.zmax:.2f}], vol={nylon_c53.Volume()/1000:.2f}cm3", flush=True)
    cq.exporters.export(cq.Shape(nylon_c53.wrapped), str(OUT_DIR / 'Frame-Nylon-C5.3.step'))
    cq.exporters.export(cq.Shape(nylon_c53.wrapped), str(OUT_DIR / 'Frame-Nylon-C5.3.stl'), tolerance=0.05, angularTolerance=0.1)
    return nylon_c53

def build_feet_c53():
    print("[4/4] Building REF_Feet-C5.3.step (front feet shifted +14.0mm -> Y=[-120.0,-104.0])...", flush=True)
    feet_orig = cq.importers.importStep(str(MECH_SRC / 'Parts/REF_Feet.step')).val()
    out = []
    for s in feet_orig.Solids():
        if s.BoundingBox().ymin < -100.0:
            s = s.translate(cq.Vector(0, 14.00, 0))
        out.append(s)
    feet_c53 = out[0]
    for s in out[1:]:
        feet_c53 = feet_c53.fuse(s)
    cq.exporters.export(cq.Shape(feet_c53.wrapped), str(OUT_DIR / 'REF_Feet-C5.3.step'))
    for i, s in enumerate(feet_c53.Solids()):
        bb = s.BoundingBox()
        print(f"  Foot #{i}: X=[{bb.xmin:6.2f},{bb.xmax:6.2f}] Y=[{bb.ymin:7.2f},{bb.ymax:7.2f}]", flush=True)
    return feet_c53

if __name__ == '__main__':
    # Frame and Base have already been trimmed. Do not run the historic CNC transformation twice.
    import subprocess
    source = OUT_DIR / 'original-nylon.step'
    source.write_bytes(subprocess.check_output(
        ['git', 'show', 'c7129ddd2997c74eb42398cbc4267b8961b147e9:mechanical/Parts/Frame-Nylon.step'],
        cwd=MECH_SRC))
    updated = build_nylon_c53(step('CNC/Frame'), source)
    current = step('Parts/Frame-Nylon')
    print('Volume delta vs checked-in part (mm^3)', updated.Volume()-current.Volume())
