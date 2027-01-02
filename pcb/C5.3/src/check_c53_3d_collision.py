#!/usr/bin/env python3
"""C5.8 assembly with C5.8 boards. Static checks. Run check_drop.py separately for preassembly and insertion.
The plate, screws, harnesses, plugs and flex are not part of the moving PCBA.
Dimensions are in mm. A collision between samples or on tolerance remains possible.
"""
import json, math, sys
from pathlib import Path
import cadquery as cq

REPO = Path(__file__).resolve().parents[3]
PRJ  = REPO / "pcb/C5.3"
MECH = REPO / "mechanical"

def is_physical(ref, d):
    return not ref.startswith(("TP", "NT")) and d.get("pkg") not in ("Probe", "Tie")

TH = math.radians(50.0)
def y_frame_inner(z):
    y_out = (-142.00 + max(0.0, 20.65 - z) * 0.25) if z >= 18.65 else (-141.50 + (18.65 - z) * math.tan(TH))
    t_h = 1.25 / math.cos(TH)
    return y_out + t_h

def main():
    lay = json.loads((PRJ / "Main/layout.json").read_text())
    frame = cq.importers.importStep(str(MECH / "CNC/Frame.step")).val()
    base  = cq.importers.importStep(str(MECH / "CNC/Base.step")).val()
    nylon = cq.importers.importStep(str(MECH / "Parts/Frame-Nylon.step")).val()
    pcb_s = cq.importers.importStep(str(MECH / "PCB-C5.3/Main-PCB.step")).val()

    bodies_dir = PRJ / "Main/Bodies"
    comp_solids = []
    worst_margins = []
    n_phys = 0
    for ref, d in sorted(lay["parts"].items()):
        if not is_physical(ref, d):
            continue
        n_phys += 1
        sp = bodies_dir / f"{ref}_{d['pkg']}.step"
        if sp.exists():
            s = cq.importers.importStep(str(sp)).val()
            bb = s.BoundingBox()
            bx = max(d.get("w", 0.5), bb.xlen)
            by = max(d.get("h", 0.5), bb.ylen)
            hz = max(d["z"], 0.3, bb.zlen)
        else:
            raise FileNotFoundError(sp)

        xm = -37.40 + d["x"]
        ym = -104.00 - d["y"]
        assert d["side"] == "B", f"Unexpected F-side physical part {ref}!"
        z_bot = 16.65 - hz
        ym_front = ym - by / 2.0
        y_wall = y_frame_inner(z_bot)
        margin_wall = ym_front - y_wall
        worst_margins.append((margin_wall, ref, d["pkg"], round(xm,2), round(ym_front,2), round(z_bot,2), round(hz,2), round(y_wall,2)))

        box = cq.Workplane("XY").box(bx, by, hz).translate((xm, ym, 16.65 - hz / 2.0)).val()
        comp_solids.append((ref, box))

    worst_margins.sort()
    print(f"Audited {n_phys} physical Bottom components against 50-deg Frame inner wall:")
    for m, ref, pkg, xm, ymf, zb, hz, yw in worst_margins[:12]:
        print(f"  {ref:5s} ({pkg:10s}) X={xm:6.2f} Y_front={ymf:7.2f} Z_bot={zb:5.2f} (h={hz:4.2f}) | Wall={yw:7.2f} -> gap = {m:+6.2f} mm")

    # 1. Static component boolean intersection
    clashes = []
    screws = [cq.importers.importStep(str(MECH / f"Parts/BoardScrew{i}.step")).val() for i in (0, 1)]
    # Test all component envelopes in one operation per obstacle. Narrow
    # down individual offenders only when a positive volume is found.
    envelopes = cq.Compound.makeCompound([solid for _, solid in comp_solids])
    for lbl, mech in (("Frame", frame), ("Base", base), ("Frame-Nylon", nylon), ("S0", screws[0]), ("S1", screws[1])):
        volume = envelopes.intersect(mech).Volume()
        print(lbl, "total overlap mm3", round(volume, 6), flush=True)
        if volume > 0.001:
            for ref, solid in comp_solids:
                v = solid.intersect(mech).Volume()
                if v > 0.001:
                    clashes.append((ref, lbl, round(v, 4)))

    print(f"\nStatic {n_phys}-component 3D clash count: {len(clashes)}")
    assert len(clashes) == 0, f"Found static component clashes: {clashes}"

    assert n_phys == 198
    if "--legacy-removal" not in sys.argv:
        print("For the current installation sequence see Module-fit.txt and Seats.txt.")
        return

    # Historical C5.4 removal experiment, for comparison only. Never a build step.
    # 2. Fourteen key poses, maximum 15 deg rear-down tilt. Insert in reverse order.
    pcba = cq.Compound.makeCompound([pcb_s] + [b for _, b in comp_solids])
    piv = cq.Vector(6.0, -135.0, 17.45)
    ax1 = cq.Vector(7.0, -135.0, 17.45)
    steps = [
        (0.0,   0.0,  0.0,   0.0),
        (0.0,  -2.5,  0.0,  -0.2),
        (0.0,  -5.0,  0.4,  -0.5),
        (0.0,  -8.0,  0.9,  -0.60),
        (0.0, -13.0,  1.80, -0.83),
        (0.0, -15.0,  3.8,  -2.05),
        (0.0, -14.0,  6.5,  -3.8),
        (0.0, -14.0,  9.2,  -5.6),
        (0.0, -12.0, 12.2,  -7.6),
        (0.0, -10.0, 15.0,  -9.6),
        (0.0,  -7.0, 18.0, -11.8),
        (0.0,  -4.0, 20.5, -13.6),
        (0.0,   0.0, 23.0, -15.4),
        (0.0,   0.0, 25.5, -17.0),
    ]
    import fcl, numpy as np
    def model(shape):
        mesh=fcl.BVHModel()
        v,t=[],[]
        for part in shape:
            a,b=part.tessellate(.01,.065)
            t.extend(np.array(b)+len(v));v.extend([p.toTuple()for p in a])
        mesh.beginModel(len(t),len(v))
        mesh.addSubModel(np.array(v,dtype='float64'),np.array(t,dtype='int32'))
        mesh.endModel()
        return fcl.CollisionObject(mesh)
    mov=model([pcb_s]+[s for r,s in comp_solids])
    # A disconnected tail is held in the slot, plug pointing toward +X.
    # Bound the 0.2 mm film, 0.3 mm plug and alignment with a 0.7 mm wide upright proxy.
    # The upper 0.8 radius is represented by a thick arc with the exit at X=15.55.
    x=15.55
    arc=[(x-.8+r*math.sin(i*math.pi/80),18.29+r*math.cos(i*math.pi/80))
         for r,indices in [(.9,range(41)),(.7,range(40,-1,-1))] for i in indices]
    bend=cq.Workplane("XZ",origin=(0,-126.60,0)).polyline(arc).close().extrude(5.10).val()
    upright=cq.Workplane("XY").box(.7,7.15,10).translate((15.70,-130.15,13.29)).val()
    objects=[model([frame]),model([nylon]),model([bend,upright])]

    def clearance(rx,dy,dz,details=False):
        a=np.radians(rx)
        rot=np.array([[1.,0,0],[0,np.cos(a),-np.sin(a)],[0,np.sin(a),np.cos(a)]])
        offset=np.array(piv.toTuple())
        mov.setTransform(fcl.Transform(rot,offset-rot@offset+np.array([0,dy,dz])))
        m=[]
        for ob in objects:
            d=fcl.DistanceResult()
            m.append(fcl.distance(mov,ob,fcl.DistanceRequest(enable_nearest_points=True),d))
            if details:print(np.round(d.nearest_points,3))
        return np.array(m)
    # Probe each rigid segment at 100 equal intervals, keeping the start contact on the ledges.
    dense=[tuple(x+(y-x)*i/100 for x,y in zip(a,b))
           for a,b in zip(steps,steps[1:]) for i in range(100)]+[steps[-1]]
    gaps=np.array([clearance(r,y,z) for _,r,y,z in dense])
    print("Mesh clearance (mm), frame / nylon / upright FPC proxy, %d poses" % len(gaps))
    print("Minimum including seated contact",gaps.min(axis=0))
    print("Minimum after first tilt",gaps[100:].min(axis=0))
    print("Samples with mesh contact after leaving support",sum(gaps[1:].min(axis=1)<=0))
    assert gaps[1:].min()>0, (np.where(gaps[1:].min(axis=1)<=0)[0]+1)
    import csv
    with (PRJ/"Assembly/Main-removal.csv").open("w") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["X","Rx deg","Y","Z","Frame gap mm","Nylon gap mm","Upright flex gap mm"])
        for pose,gap in zip(steps,gaps[::100]):
            w.writerow([*pose,*np.round(gap,5)])
    # Four intervals between successive key poses. Check removal in that order.
    steps = [tuple(x+(y-x)*i/4 for x,y in zip(a,b))
             for a,b in zip(steps,steps[1:]) for i in range(4)] + [steps[-1]]
    print(f"\nBottom-up removal samples ({len(steps)} steps, {n_phys} components + PCB):")
    for idx, (dx, rx_deg, dy, dz) in enumerate(steps):
        moved = pcba.rotate(piv, ax1, rx_deg).translate(cq.Vector(dx, dy, dz))
        vf = moved.intersect(frame).Volume()
        vn = moved.intersect(nylon).Volume()
        zmax = moved.BoundingBox().zmax
        print(f"  step {idx:2d}: rx={rx_deg:4.1f} deg dy={dy:+5.1f} dz={dz:+5.1f} | zmax={zmax:5.2f} | Frame={vf:.4f} Nylon={vn:.4f} mm3")
        assert vf < 0.001 and vn < 0.001, f"Sweep collision at step {idx}: Frame={vf}, Nylon={vn}"
    print("All sampled overlaps below 0.001 mm3. Plugs, leads and FPC excluded.")

if __name__ == "__main__":
    main()
