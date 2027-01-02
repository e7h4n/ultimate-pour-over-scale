"""Run against the delivered C1 (requires lib3mf, cadquery, numpy, lxml, trimesh, manifold3d)."""
from pathlib import Path
from build import *
import zipfile
import xml.etree.ElementTree as ET
import manifold3d as mm
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def same(a,b): assert np.allclose(a,b,atol=.0001,rtol=0), (a,b)
def block(x,y,z,w,d,h):
    return cq.Solid.makeBox(w,d,h,cq.Vector(x,y,z))
if __name__=='__main__':
    pr=OUT/'Print'/(STEM+'.3mf')
    out={'source':{'kind':'generated_from_brief','design':'C1, 110 x 25 mm. Fixed stops, matching steel straightedge, replaceable notched pad.'},'sha256_3mf':sha(pr)}
    with zipfile.ZipFile(pr) as z:
        members=z.namelist()
        assert z.testzip() is None and len(members)==len(set(members))
        assert all(not p.startswith(('/','\\')) and '..' not in Path(p).parts for p in members)
        for p in members:
            if p.endswith(('.rels','.model','.xml')): ET.fromstring(z.read(p))
        rel=ET.fromstring(z.read('_rels/.rels'))
        tgt=[r.attrib['Target'].lstrip('/') for r in rel if r.attrib['Type'].endswith('/3dmodel')]
        assert len(tgt)==1 and tgt[0] in members
        root=ET.fromstring(z.read(tgt[0]))
        assert root.get('unit','millimeter')=='millimeter'
        assert len(root.findall('.//{*}item'))==1 and len(root.findall('.//{*}mesh'))==1
        out['opc_members']=members
    w=lm.get_wrapper();model=w.CreateModel();r=model.QueryReader('3mf');r.SetStrictModeActive(True)
    r.ReadFromFile(str(pr));assert r.GetWarningCount()==0
    it=model.GetBuildItems();assert it.MoveNext()
    obj=it.GetCurrent().GetObjectResource();assert obj.IsValid() and not it.MoveNext()
    assert model.GetMeshObjectByID(obj.GetResourceID()).IsManifoldAndOriented()
    assert model.GetUnit()==lm.ModelUnit.MilliMeter
    gid,cid,has=obj.GetObjectLevelProperty();assert has
    c=model.GetBaseMaterialGroupByID(gid).GetDisplayColor(cid)
    assert (c.Red,c.Green,c.Blue,c.Alpha)==TINT
    out.update(status='MODEL_GENERATED',lib3mf_version=w.GetLibraryVersion(),strict_read_warnings=0,base_color_rgba=TINT,
      scope='Design only. No Bambu Studio native import validation, slicing, device or physical cut checks.',
      plate_mm=[180,180],print_orientation='flat, numbered stops up',unit='mm',parts=1)
    st=cq.importers.importStep(str(OUT/'CAD'/(STEM+'.step')))
    assert len(st.solids().vals())==1
    s=st.solids().val();assert s.isValid()
    t=tm.load(pr,force='scene').to_geometry()
    same(t.bounds,[[11,8,0],[169,172,7.2]])
    out['3mf_plate_min_max']=t.bounds.tolist()
    t.apply_translation((-90,-17,0))
    stl=tm.load(OUT/'Print'/(STEM+'.stl'))
    for nm,q in [('3mf',t),('stl',stl)]:
        same(q.bounds,[[-79,-9,0],[79,155,7.2]])
        assert q.is_volume and q.body_count==1 and q.euler_number==2 and q.is_winding_consistent
        assert np.isfinite(q.vertices).all() and q.faces.min()>=0 and q.faces.max()<len(q.vertices) and np.min(q.area_faces)>1e-7
        sol=mm.Manifold(mm.Mesh(q.vertices.astype('f'),q.faces.astype('uint32')))
        assert sol.status()==mm.Error.NoError and sol.genus()==0
        assert abs(q.volume-s.Volume())/s.Volume()<1e-5
        out[nm]={'triangles':len(q.faces),'vertices':len(q.vertices),'closed':True,'oriented':True,'volume_mm3':round(q.volume,3),'manifold3d':'pass'}
    from scipy.spatial import cKDTree
    err,remap=cKDTree(stl.vertices).query(t.vertices)
    assert err.max()<.00003 and len(set(remap))==len(t.vertices)==len(stl.vertices)
    assert set(map(tuple,np.sort(remap[t.faces],axis=1)))==set(map(tuple,np.sort(stl.faces,axis=1)))
    out['3mf_vs_stl']={'faces_identical':True,'max_vertex_error_mm':float(err.max())}
    # Probe the as-exported STEP solid, not just procedural constants.
    def hits(p,d):
        loc=s.facesIntersectedByLine(cq.Vector(*p),cq.Vector(*d),direction='AlongAxis')
        return [round((f.Center()-cq.Vector(*p)).dot(cq.Vector(*d)),5) for f in loc if f.geomType()=='PLANE' and abs(f.normalAt().dot(cq.Vector(*d)))>.99]
    for x in [-72,72]:
        r=hits((x,0,5),(0,1,0))
        same(r,[25,33,110,118,142,150])
    for x in [-53,-34,45]:same(hits((x,10,5),(0,-1,0))[0],10)
    for y in [36,60,80]:same(hits((0,y,5),(-1,0,0))[0],56.5)
    out['step_dimensions']={'solid_volume_mm3':round(s.Volume(),4),'stop_rows_from_datum_mm':[25,110,142],'rail_face_x':-56.5,'bed':BASE,'raised_height':LIFT}
    # Externally supplied accessories at representative heights. Card 0.6, stock with liners 0.45, rule 1.
    pad=block(-65,0,BASE,130,154,.6).cut(block(-66,33,BASE-.1,10,52,1))
    assert pad.isValid()
    def clear(test,what):
        vol=s.intersect(test).Volume()
        assert abs(vol)<1e-6,(what,vol)
    clear(pad,'pad')
    out['clearance_checks']=[]
    for i,(x,y,wid,h,d,x0,x1) in enumerate([(-56.5,0,113,240,25,-61.5,61.5),(-56.5,30.5,25,113,142,-61.5,-26.5),(-56.5,0,25,111.5,110,-61.5,-26.5)],start=1):
        stock=block(x,y,4.2,wid,h,.45)
        rule=block(-75,d-20,4.65,150,20,1)
        # Envelope along the face of a straightedge, with 5mm travel before and after film.
        tool=block(x0,d,3.9,x1-x0,1,9)
        for nm,b in [('stock',stock),('ruler',rule),('edge corridor',tool)]:clear(b,nm)
        assert abs(pad.intersect(stock).Volume())<1e-6 and abs(rule.intersect(stock).Volume())<1e-6
        assert abs(tool.intersect(pad).Volume()-(x1-x0)*.3)<1e-6
        stops=s.Faces()
        contacts=[f for f in stops if f.geomType()=='PLANE' and abs(f.Center().y-d)<1e-5 and f.normalAt().y<-.999]
        assert len(contacts)==2
        contact=[min(f.BoundingBox().xmax,75)-max(f.BoundingBox().xmin,-75) for f in contacts]
        assert min(contact)>6.5
        out['clearance_checks'].append({'step':i,'stock_mm':[wid,h],'rule_mm':[150,20,1],'stop_contact_mm':contact,'blade_x_mm':[x0,x1],'cut_y_mm':d,'device_solid_interference_mm3':0,'nominal_knife_envelope_mm':[1,9],'overtravel_mm':5})
    out.update(card_mm=[130,154,0.6],notch_from_lower_left_mm=[0,33,9,52],stock_with_liners_mm_example=.45,
        nominal_only='No user blade offset, material compression, bending, or printed shrinkage included. Trial cut required.')
    (OUT/'QA'/'validation.json').write_text(json.dumps(out,indent=2,ensure_ascii=False))
    print('PASS',out['step_dimensions'],out['clearance_checks'])
