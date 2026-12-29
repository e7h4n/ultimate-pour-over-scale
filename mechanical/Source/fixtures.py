"""Reuse closed polyhedra for reference hardware where native STEP was unavailable."""
from common import *
def from_facets(m):
 def conv(g):
  # Sewing requires a closed, oriented input.
  fs=[cq.Face.makeFromWires(cq.Wire.makePolygon([cq.Vector(*p) for p in t],close=True)) for t in g.triangles]
  sh=cq.Shell.makeShell(fs)
  q=cq.Solid.makeSolid(sh)
  if not q.isValid() or q.Volume()<=0:raise ValueError('shell')
  t=q.clean()
  return t if t.isValid() and abs(q.Volume()-t.Volume())<.0001 else q
 objects=[conv(g) for g in m.split()]
 q=cq.Compound.makeCompound(objects) if len(objects)>1 else objects[0]
 assert q.isValid() and abs(q.Volume()/m.volume-1)<.00001
 return q
extras=list(upper)+['Feet','E_cell','E_terminal','E_wrap','E_foam','AMOLED','DisplayBond','PanelBTB','FlexNeck','DriverArea','FoldedFPC','K_pins','K_screws','A03_Center','A04_Center','R_J1','R_SW1','Btn']
if __name__=='__main__':
 d=loadmeshes()
 for k in extras:
  m=d[k];f=parts/('REF_'+k+'.step')
  try:
   g=from_facets(m);g.exportStep(str(f));t=read(f)
   assert t.isValid() and abs(t.Volume()/m.volume-1)<.00001
   print(k,len(t.Solids()),len(t.Faces()),f.stat().st_size,flush=True)
  except Exception as e:raise RuntimeError(k) from e
