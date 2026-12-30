"""Audit the paired sensor connectors in the delivered assembly.

Same Python requirements as envelopes.py. Millimetres, nominal
cable mesh only. Excludes the intentional contacts listed below.
"""
import csv
import json
from pathlib import Path
import numpy as np
import trimesh as tm
from scipy.spatial.distance import cdist
from trimesh.collision import CollisionManager

pcb = Path(__file__).resolve().parents[1]
root = pcb.parents[1]
parts = json.loads((pcb / 'Main/layout.json').read_text())['parts']
scene = tm.load_scene(root / 'mechanical/PCB-A5-R3/Assembly.glb')
objects = {}
names = ('M_J4', 'M_J5', 'P3', 'P4', 'Sleeve', 'H03', 'H04')
mating = [
    {'M_J4', 'M_pcb'}, {'M_J5', 'M_pcb'},
    {'P3', 'M_J4'}, {'P4', 'M_J5'},
    {'P3', 'H03'}, {'P4', 'H04'}, {'Sleeve', 'H03'},
]
fixed = CollisionManager()
for n in scene.graph.nodes_geometry:
    t, mesh = scene.graph[n]
    obj = scene.geometry[mesh].copy().apply_transform(t)
    obj.apply_transform(tm.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    obj.apply_scale(1000)
    objects[n] = obj
    if n not in names + ('M_pcb',):
        fixed.add_object(n, obj)


def csv_rows(path):
    with path.open(encoding='utf-8-sig') as stream:
        return list(csv.reader(stream))[1:]


harness = {a[0]: float(a[5]) for a in csv_rows(root / 'bom/A5-R3/Harness.csv') if a[0] in ('H03', 'H04')}
for i in range(2):
    jack, chip = 'J'+str(4+i), 'U'+str(13+i)
    plug, lead = 'P'+str(3+i), 'H0'+str(3+i)
    d = parts[jack]
    assert d['y'] == parts[chip]['y']
    assert d['side'] == parts[chip]['side'] == 'B'
    c = [d['x']-37.4, -105.3-d['y'], 15.75-d['z']/2]
    assert np.allclose(objects['M_'+jack].bounds.mean(0), c, atol=.001, rtol=0)
    p = objects[plug].bounds
    assert abs(p.mean(0)[1]-c[1]) < .001
    assert abs(objects['M_'+jack].bounds[0, 0]-p[1, 0]) < .001
    # The existing OEM lead models use 14 vertices per section.
    rings = objects[lead].vertices.reshape(-1, 14, 3)
    center = rings.mean(axis=1)
    assert np.max(np.abs(np.linalg.norm(rings-center[:, None], axis=2)-1)) < .001
    assert np.allclose(center[-1], [p[0,0], c[1], p.mean(0)[2]], atol=.001, rtol=0)
    ds = np.diff(center, axis=0)
    steps = np.linalg.norm(ds, axis=1)
    dist = np.r_[0., steps.cumsum()]
    assert abs(dist[-1] - harness[lead]) < .001
    sep = np.min(cdist(center,center)[np.abs(np.subtract.outer(dist,dist)) > 7])
    assert sep > 2
    radius = (steps[:-1]*steps[1:]*np.linalg.norm(ds[:-1]+ds[1:], axis=1)
              / (2*np.linalg.norm(np.cross(ds[:-1],ds[1:]), axis=1) + 1e-12))
    print(jack, chip, 'Y', d['y'], lead, 'length', round(dist[-1],3), 'minimum sampled bend radius', round(min(radius),3))

assert abs(parts['J5']['y'] - parts['J4']['y'] - 12.40) < 1e-8
result = [['body', 'nearest', 'nominal gap mm']]
for n in names:
    body = objects[n]
    others = CollisionManager()
    for other in names + ('M_pcb',):
        if n != other and {n, other} not in mating:
            others.add_object(other, objects[other])
    distances = []
    for cm in (fixed, others):
        hit, touching = cm.in_collision_single(body, return_names=True)
        assert not hit, (n, touching)
        distances.append(cm.min_distance_single(body, return_name=True))
    gap, near = min(distances)
    assert gap > 0
    print(n, 'closest', near, 'gap', round(gap,5))
    result.append([n,near,round(gap,5)])

with (pcb/'Checks/sensor-fit.csv').open('w',encoding='utf-8-sig',newline='') as f:
    csv.writer(f,lineterminator='\n').writerows(result)
