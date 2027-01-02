import * as T from 'three'
import {OrbitControls} from 'three/addons/controls/OrbitControls.js'
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js'
const $=s=>document.querySelector(s), stage=$('main'), scene=new T.Scene(), cam=new T.OrthographicCamera(-1,1,1,-1,.0001,5),renderer=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true})
stage.appendChild(renderer.domElement)
const controls=new OrbitControls(cam,renderer.domElement)
let span=.22
function draw(){renderer.render(scene,cam)}
function resize(){let {clientHeight:h,clientWidth:w}=stage,ratio=w/h,size=span/2*Math.max(index===0?.46:1,1/ratio); Object.assign(cam,{top:size,bottom:-size,left:-size*ratio,right:size*ratio});cam.updateProjectionMatrix();renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.setSize(w,h);draw()}
window.onresize=resize
controls.addEventListener('change',draw)
scene.add(new T.HemisphereLight(0xe8f5ff,0xfff6ec,2.05))
for(const [x,y,z,i] of [[-1,2,1,2.3],[1,-2,-1,2.4],[-.2,.2,-1,1.2]]){const l=new T.DirectionalLight(0xffffff,i);l.position.set(x,y,z);scene.add(l)}
const presets=[
 ['主板',[0,-1,0],[.0061,.016,.118],.098,'U116.1 主板底面。J9 出线口、横向腰孔与屏幕排线槽均来自 KiCad 板边。'],
 ['拆解',[.66,.58,.81],[0,.012,.059],.255,'玻璃与裸屏、主板、一体框、称重机构、独立底板。分层距离仅供观察。'],
 ['铝框',[.48,1,.59],[0,.012,.064],.216,'116 × 155.70 × 16.40 mm　·　前斜面延续方案 B，前沿收短 0.30 mm。'],
 ['装配底面',[.2,-1,.26],[0,.012,.058],.207,'隐去底板。检查两只金色 M2、后板、称重梁与电池的位置。'],
 ['NFC 线束',[.12,-1,.18],[-.009,.017,.08],.085,'隐藏称重托架。橙蓝两线从窗口翻到底面，沿补平的铝面接入 J9。'],
 ['左托耳',[.4,-1,.4],[-.012,.014,.103],.032,'左耳与托架柱 R1.5 连接，Ø4 工具自下装入。青色插头为 H08。'],
 ['屏幕与排线',[.34,-1,.59],[.008,.017,.123],.109,'显示模组底视。金色端部为待测包络，中间为反折排线。隐藏框体与玻璃。'],
 ['整机',[.5,.64,.79],[0,.012,.06],.223,'安装位置预览。玻璃半透明显示内部，未模拟丝印与熄屏效果。']]
let meshes=[],index=0
function select(i){index=i;const [,v,p,s,caption]=presets[i];span=s
 for(const m of meshes){
 const n=m.userData.id,k=groups[n],wire=k=='nfc',focus=wire||['Frame','M_pcb','M_J9','M_C14','M2_0','FilmL','ANT_1462360111','M_R6'].includes(n)
 m.visible=[n.startsWith('M_')&&n!=='M_plug',true,n=='Frame',k!='base',focus,focus,['glass','top'].includes(k)&&!['G_cover','ANT_1462360111','ANT_Foam'].includes(n),true][i]
 m.position.y=i===1?{glass:.057,top:.027,frame:0,nfc:0,sensor:-.044,core:-.019,base:-.072}[k]:0
 }
 controls.target.set(...p);cam.position.set(...v).normalize().multiplyScalar(.55).add(controls.target);cam.up.set(0,i===1?1:0,i===1?0:i===0?-1:v[1]<0?1:-1);cam.zoom=1;controls.update();resize()
 $('p').textContent=caption
 document.querySelectorAll('button').forEach((b,j)=>b.classList.toggle('on',i==j));document.body.dataset.view=i}
const groups=JSON.parse($('#meta').textContent)
new GLTFLoader().parse(Uint8Array.from(atob($('#asset').textContent),c=>c.charCodeAt(0)).buffer,'',({scene:root})=>{
 scene.add(root)
 root.traverse(m=>{if(!m.isMesh)return;if(!m.material.userData.converted){m.material.color.convertSRGBToLinear().multiplyScalar(1.25);m.material.userData.converted=true}let n=m.userData.name||m.name;m.userData.id=n;if(!(n in groups))console.error('missing',n);meshes.push(m)})
 presets.forEach(([label],i)=>{let b=document.createElement('button');b.textContent=label;b.onclick=()=>select(i);$('nav').appendChild(b)})
 select(0);window.select=select;stage.ondblclick=()=>select(index)
},console.error)
