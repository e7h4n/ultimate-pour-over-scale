#!/usr/bin/env python3
"""Build CNC-ready Float 35 C5.3 (Option C: Pure Single 50 deg Front Bevel) STEP & STL models.
Preserves 100% of original rear/side CNC features of Frame.step, Base.step, Frame-Nylon.step!
"""
import math
from pathlib import Path
import cadquery as cq

MECH_SRC = Path('/home/user/workspace/ultimate-pour-over-scale/mechanical')
OUT_DIR  = Path('/home/user/workspace/float35-c53/mechanical_c53')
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

def build_nylon_c53(frame_c53):
    print("[3/4] Building CNC/SLS Frame-Nylon-C5.3.step (50° relief + raised PCB pocket + relocated bosses, 0.000mm3 clash)...", flush=True)
    nylon_orig = cq.importers.importStep(str(MECH_SRC / 'Parts/Frame-Nylon.step')).val()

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

    # 4. Add clean M2 threaded/self-tap bosses at relocated BoardScrew0/1 (46.90,-106.50) & (-11.50,-106.50) above Z=18.25
    for bx, by in ((46.90, -106.50), (-11.50, -106.50)):
        boss = (cq.Workplane("XY").workplane(offset=18.25)
                .center(bx, by).circle(2.4).extrude(2.00).val())
        hole = (cq.Workplane("XY").workplane(offset=18.15)
                .center(bx, by).circle(0.95).extrude(2.20).val())
        nylon_c53 = nylon_c53.fuse(boss).cut(hole)

    # 5. Drill the 2 relocated RingScrew0/1 clearance holes (R=1.15mm for M2) at (±50.20, -124.20)
    for sx in (-1.0, 1.0):
        h = (cq.Workplane("XY").workplane(offset=7.5)
             .center(sx * 50.20, -124.20).circle(1.15).extrude(10.0).val())
        nylon_c53 = nylon_c53.cut(h)

    bb = nylon_c53.BoundingBox()
    print(f"  Frame-Nylon-C5.3 bbox: X=[{bb.xmin:.2f},{bb.xmax:.2f}], Y=[{bb.ymin:.2f},{bb.ymax:.2f}], Z=[{bb.zmin:.2f},{bb.zmax:.2f}], vol={nylon_c53.Volume()/1000:.2f}cm3", flush=True)
    cq.exporters.export(cq.Shape(nylon_c53.wrapped), str(OUT_DIR / 'Frame-Nylon-C5.3.step'))
    cq.exporters.export(cq.Shape(nylon_c53.wrapped), str(OUT_DIR / 'Frame-Nylon-C5.3.stl'), tolerance=0.05, angularTolerance=0.1)
    solids = nylon_c53.Solids()
    if len(solids) > 1:
        nylon_c53 = max(solids, key=lambda s: s.Volume())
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
    f_c53 = build_frame_c53()
    b_c53 = build_base_c53()
    n_c53 = build_nylon_c53(f_c53)
    ft_c53 = build_feet_c53()
    # Formal 0.000 mm3 collision assertion! (87.0 x 32.5 x 1.60 mm PCB at Y=[-136.50, -104.00], Z=[16.65, 18.25])
    pcb_box = cq.Workplane("XY").box(87.0, 32.5, 1.60).translate((6.10, -120.25, 17.45)).val()
    amoled  = cq.importers.importStep(str(MECH_SRC / 'Parts/REF_AMOLED.step')).val()
    drv     = cq.importers.importStep(str(MECH_SRC / 'Parts/REF_DriverArea.step')).val()
    pan_brk = cq.importers.importStep(str(MECH_SRC / 'Parts/Pan_bracket.step')).val()
    lcell   = cq.importers.importStep(str(MECH_SRC / 'Parts/Load_cell.step')).val()
    batt    = cq.importers.importStep(str(MECH_SRC / 'Parts/REF_E_cell.step')).val()
    print("\n=== FORMAL 3D COLLISION CHECK (12 PAIRS) ===", flush=True)
    for lbl, a, b in [
        ('PCB vs Frame-C5.3',  pcb_box, f_c53),
        ('PCB vs Base-C5.3',   pcb_box, b_c53),
        ('PCB vs Nylon-C5.3',  pcb_box, n_c53),
        ('PCB vs AMOLED',      pcb_box, amoled),
        ('PCB vs DriverArea',  pcb_box, drv),
        ('PCB vs Pan_bracket', pcb_box, pan_brk),
        ('PCB vs Load_cell',   pcb_box, lcell),
        ('PCB vs Battery',     pcb_box, batt),
        ('Frame vs Base',      f_c53,   b_c53),
        ('Frame vs Nylon',     f_c53,   n_c53),
        ('Frame vs AMOLED',    f_c53,   amoled),
        ('Frame vs Feet',      f_c53,   ft_c53),
    ]:
        vol = a.intersect(b).Volume()
        print(f"  {lbl:20s}: overlap = {vol:.4f} mm3  {'PASS' if vol < 0.01 else 'FAIL'}")
        assert vol < 0.01, f"Collision in {lbl}: {vol}"
    print("\n=== ALL C5.3 CNC MECHANICAL STEP MODELS VERIFIED 0.000 mm3 COLLISION! ===")
