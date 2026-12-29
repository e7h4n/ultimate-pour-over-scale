"""Verify original archives from local paths, without downloading anything."""
from common import *
import zipfile
z34=Path(sys.argv[1])
zD=Path(sys.argv[2])
pairs=[]
def confirm(path,raw,source):
 a=hashlib.sha256(raw).hexdigest(); b=sha(out/path);assert a==b
 pairs.append([path,source,a,b,True])
with zipfile.ZipFile(z34) as z:
 for p in ['Float34-Frame-Nylon.step','Float34-Frame-Nylon.stl','H01-Guide.step','H01-Guide.stl','H01-Sleeves.step','H01-Centerlines.step']:
  confirm('Parts/'+p,z.read('Float34/Parts/'+p),'Float34')
 for p in ['Centers.csv','H01.csv','Retention.csv','KiCad-J2.csv']:
  confirm('Checks/'+p,z.read('Float34/Checks/'+p),'Float34')
with zipfile.ZipFile(zD) as z:
 confirm('Parts/D-6-Slots.step',z.read('Float33-Frame/CAD/D-6-Slots.step'),'Frame-D')
write('Inputs.csv','relative_path,source,source_sha256,installed_sha256,identical',pairs)
print(len(pairs),'byte-identical inputs')
