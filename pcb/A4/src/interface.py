from loom import *
g,fixed,B,parts,allow,lines=allparts()
# C6 antenna keep-out proxy is the complete module overhang, not just the copper strip of the obsolete placeholder.
ant=box(28.15,-102.875,14.5,13.2,4.85,2.5)
D={k:g[k] for k in ['Plate','Ring','Bar0','Bar1','B01_Beam','C01_PanBracket','K_pins','AMOLED','FoldedFPC','E_cell']+['BoardScrew'+str(k) for k in range(4)]+['RingScrew'+str(k) for k in (0,1,5,6,7,8)]}
D.update({k:m for k,m in parts.items() if k.startswith('H02')})
D.update({k:m for k,m in parts.items() if k.startswith(('H01','H03','H04','H05','H06'))})
D.update({k:v for k,v in B.items() if k.startswith(('P','Sleeve'))})
rf=[]
for k,m in D.items():
 c=manager({k:m})
 v,points=c.min_distance_single(ant,return_data=True)
 rf.append([k,round(v,4),int(v<15),*np.round(points.point(k),4)])
table(base/'Checks'/'radio.csv',[['obstacle','distance_mm','within15','near_x','near_y','near_z']]+sorted(rf,key=lambda v:v[1]))
print('RF',sorted(rf,key=lambda v:v[1])[:4],flush=True)
# Supplied flex is a placement envelope, not an unfolded net shape.
pairs=[]
for k,h in [('M_J1','PanelBTB'),('R_J1','I_usb'),('R_SW1','I_sw')]:
 a,b=B[k],g[h];pairs.append([k,h,*np.round(a.bounds.mean(0),4),*np.round(b.bounds.mean(0),4),round(manager({h:b}).min_distance_single(a),5)])
table(base/'Checks'/'datum.csv',[['source','mate','cx','cy','cz','mate_x','mate_y','mate_z','surface_gap']]+pairs)
# Components must not interpenetrate on the same PCB, except switch pins and the intentional card seated in socket.
solids={k:m for k,m in B.items() if not k.endswith('pcb') and not k.startswith('R_pin')}
pairs=manager(solids).in_collision_internal(return_names=True)[1]
table(base/'Checks'/'internal.csv',[['a','b','allowed_mate']]+[[a,b,int(set([a,b]) in [{'M_J8','M_TF_loaded'},{'M_J4','P3'},{'M_J5','P4'}])] for a,b in pairs])
print('internal hits',pairs,flush=True)
