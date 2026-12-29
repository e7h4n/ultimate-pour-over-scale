from common import *
from nfc import layers,trialmesh
from PIL import ImageColor
from trimesh.visual.material import PBRMaterial
def color(k):
 if k.startswith('NFC_'):return {'NFC_REF_Ferrite':'#384346','NFC_REF_Bond':'#CBAC68','NFC_REF_PSA':'#F0AE49'}.get(k,'#E58728')
 if k.startswith('RingScrew'):return '#E7AB50'
 if k.startswith('BoardScrew'):return '#B2BABF'
 if k.startswith('Glue') or k=='DisplayBond':return '#BAD1CE'
 if k=='G_cover':return '#1D2C34'
 if k in ['Bar0','Bar1']:return '#6E7A88'
 if k in ['Plate','Feet','R_cushion']:return '#282F34'
 if k in upper:return '#535F65'
 if k=='Spk_Mesh':return '#1A2024'
 if k=='Guide_PSA':return '#9FF1CC'
 if k=='Loop2':return '#E25486'
 if k=='E_cell':return '#778C9E'
 if k.startswith('H01'):return ['#FFB32C','#22BACE','#895AFF','#ED5740'][nms.index(k)]
 if k.startswith('H05'):return '#167DE1'
 if k.startswith('H02'):return '#BD6E48'
 if k.startswith('H06'):return '#526E91'
 if k.startswith('Loop'):return '#DB548F'
 if k.startswith('Plug'):return '#FFF6F4'
 if k=='Deck':return '#E8E9E3'
 if k=='Ring':return '#414D53'
 if k=='Guide':return '#59A894'
 if k in ['M_pcb','R_pcb']:return '#167465'
 if k.startswith(('M_U','R_U','M_L','R_SW')):return '#243335'
 if k.startswith(('M_J2','R_J2')):return '#D99739'
 if k.startswith(('M_R','M_C')):return '#C6B496'
 if k.startswith(('M_','R_')):return '#889C9C'
 if k.startswith(('E_','A0','B0','C0')):return '#A3B0B3'
 if k in ('AMOLED','G_cover','Sleeve1'):return '#19232A'
 return '#798589'
def save(file,items,pose,label):
 scene=tm.Scene()
 for k,m in items.items():
  g=m.copy();col=color(k)
  g.apply_transform(pose).apply_scale(.001)
  alpha={'NFC_REF_PSA':70,'G_cover':208,'DisplayBond':130}.get(k,255)
  if k.startswith('Glue'):alpha=88
  g.visual=tm.visual.TextureVisuals(material=PBRMaterial(name=k,baseColorFactor=list(ImageColor.getrgb(col))+[alpha],metallicFactor=(.5 if k.startswith(('Ring','R_post','Bar','BoardScrew')) else .07),roughnessFactor=.44,alphaMode='BLEND' if alpha<255 else 'OPAQUE'))
  scene.add_geometry(g,node_name=k,geom_name=k)
 scene.metadata.update(description=label)
 scene.export(file)
 back=tm.load(file,force='scene',process=False);keys=set(back.graph.nodes_geometry)
 assert keys==set(items) and len(back.geometry)==len(items)
 if len(keys)>300:check_screws(keys)
 maxerr=0.
 for n in keys:
  T,k=back.graph[n]
  g=back.geometry[k].copy().apply_transform(T).apply_scale(1000).apply_transform(np.linalg.inv(pose))
  assert g.is_volume,n
  maxerr=max(maxerr,np.abs(g.bounds-items[n].bounds).max())
 assert maxerr<.0001
 print(file.name,len(keys),np.round(maxerr,7),flush=True)
 return [file.name,len(keys),round(maxerr,7),label]
def run():
 d=world()
 d.update({k:mesh(q) for k,q in layers().items()})
 base={k:v for k,v in d.items() if k not in upper}
 opened={k:v for k,v in base.items() if not k.startswith(('Feet','Plate','A03','A04','N_Pad'))}
 inside={k:v for k,v in d.items() if k in ['Ring','Spk_Mesh']+rs}
 opt=trialmesh(d)
 t=tm.transformations.rotation_matrix(-np.pi/2,[1,0,0])
 u=np.array([[-1,0,0,0],[0,1,0,64],[0,0,-1,11],[0,0,0,1]],float)
 front=np.eye(4);front[:3,3]=[0,64,-12]
 a=[save(out/'Float35.glb',d,t,'Assembly in metres Y-up. NFC_REF is an optional envelope; Plug1/2 are unmated.'),
    save(view/'Float35-Open.glb',opened,u,'Open underside, post side up.'),
    save(view/'Float35-Frame.glb',inside,u,'Six retaining screws shown in brass. Nylon-mounted mesh shown in position.'),
    save(view/'Float35-NFC.glb',opt,front,'Top study only, glass hidden. Slotted adhesive, proposed tail without reader.')]
 write('GLB.csv','file,nodes,max_bounds_roundtrip_mm,notes',a)
if __name__=='__main__':run()
