"""Coordinates on the second sheet are exact millimetres, B face up. Do not print scaled."""
from eda import *
import pymupdf as pdf
import io
from fontTools.ttLib import TTFont
from fontTools import subset
from substrate import shape
from pathlib import Path
from subprocess import check_output
def font(b):
 file,idx=check_output(['fc-match','-f','%{file}|%{index}','Noto Sans CJK SC'+(':weight=bold' if b else '')],text=True).split('|')
 f=TTFont(file,fontNumber=int(idx));s=subset.Subsetter()
 s.populate(text=Path(__file__).read_text()+''.join(map(chr,range(32,127))))
 s.subset(f)
 # Embed a compact TrueType glyph set to keep character codes consistent across PDF readers.
 from fontTools.pens.cu2quPen import Cu2QuPen
 from fontTools.pens.ttGlyphPen import TTGlyphPen
 from fontTools.fontBuilder import FontBuilder
 gs=f.getGlyphSet();order=f.getGlyphOrder();glyphs={}
 for name in order:
  pen=TTGlyphPen(None);gs[name].draw(Cu2QuPen(pen,.55,reverse_direction=True));glyphs[name]=pen.glyph()
 builder=FontBuilder(f['head'].unitsPerEm,isTTF=True)
 builder.setupGlyphOrder(order);builder.setupCharacterMap(f.getBestCmap());builder.setupGlyf(glyphs)
 builder.setupHorizontalMetrics(f['hmtx'].metrics);builder.setupHorizontalHeader(ascent=1160,descent=-288)
 style='Bold' if b else 'Regular'
 builder.setupNameTable(dict(familyName='Float Draw SC',styleName=style,psName='FloatDrawSC-'+style,fullName='Float Draw SC '+style))
 builder.setupOS2(sTypoAscender=900,sTypoDescender=-200,usWinAscent=1160,usWinDescent=288,usWeightClass=700 if b else 400)
 builder.setupPost();builder.setupMaxp();x=io.BytesIO();builder.save(x);return x.getvalue()
fonts=[font(False),font(True)]
mm=72/25.4
def C(h):return tuple(int(h[n:n+2],16)/255 for n in (0,2,4))
d=pdf.open();ink='172E32';green='086C60';gray='50666C';rule='D2DBD9';orange='B95816';violet='7142A3'
def page():
 global p
 p=d.new_page(width=297*mm,height=210*mm)
 for b in [0,1]:p.insert_font(fontname='N'+str(b),fontbuffer=fonts[b])
def word(x,y,t,size=10,c=ink,b=0):
 p.insert_text((x*mm,y*mm),t,fontsize=size,fontname='N'+str(b),color=C(c))
def line(x,y,u,v,c=rule,w=.65):p.draw_line((x*mm,y*mm),(u*mm,v*mm),color=C(c),width=w)
def picture(name,x,y,w,h):p.insert_image(pdf.Rect(x*mm,y*mm,(x+w)*mm,(y+h)*mm),filename=str(base/'View'/name))
def spot(x,y,r,c):p.draw_circle((x*mm,y*mm),mm*r,fill=C(c),color=None)
def box(x,y,w,h,c,fill=None):
 p.draw_rect(pdf.Rect(x*mm,y*mm,(x+w)*mm,(y+h)*mm),color=C(c),fill=C(fill) if fill else None,width=.55)
def header(t,r):
 word(12,12,'FLOAT 35     /     PCB A4',9,green,1);word(267,12,r,9,gray,1)
 word(12,24,t,21,ink,1);line(12,29,285,29)
page();header('两路称重线直插主板','01   /   02')
picture('Open.png',12,34,103,155.36)
word(12,198,'底面朝上   ·   已移除底板、脚垫和立柱   ·   线色仅作区分',9,gray)
word(125,40,'主板与线束',13,ink,1);word(217,40,'取消 Sense 转接板和 8 根板间跳线',10,green,1)
picture('Direct.png',125,45,160,89.49)
for i,(c,t) in enumerate([(orange,'J4  /  原线 1'),(violet,'J5  /  原线 2'),('138591','后板 4 线'),('2767B9','喇叭双线')]):
 x=127+41*i;spot(x,142,1.32,c);word(x+3.4,143.3,t,9.5,ink,1)
line(125,150,285,150)
for y,n,t in [(160,'01','两只插座相距 12 mm。原厂插头和引线保留，称重 ADC 紧靠插座。'),(171,'02','后板保留 USB-C 和开关。喇叭线沿电池侧接入主板左端。'),(182,'03','先侧退 5.3 mm，再向底部开口移出。直拉 6.5 mm 会碰尼龙中框。')]:
 word(125,y,n,10,green,1);word(135,y,t,10)
box(125,188,160,13,'F6F0E7','F6F0E7');word(129,196.5,'无电试装版。原厂插头尺寸、卡扣和针序待实测，选配电阻全部留空。',10,'8B4B1D',1)
page();header('底面试装纸样  /  1∶1','02   /   02')
word(12,38,'按实际大小 100% 打印，关闭自动适配。先量下方标尺，再核对插座、板边与安装孔。尺寸单位为 mm。',10,gray)
x0=16;top=56
def board(n,x0,top,W):
 def pos(u,v):return ((x0+W-u)*mm,(top+v)*mm)
 S=shape(n)
 for ring in [S.exterior,*S.interiors]:
  p.draw_polyline([pos(u,v) for u,v in ring.coords],color=C(ink),width=.52)
 for k,q in json.load(open(base/n/'layout.json'))['parts'].items():
  if q['side']!='B' or q['pkg']=='Tie':continue
  x=x0+W-q['x'];y=top+q['y'];w=q['w'];h=q['h']
  if k in ('U1','U3','U13','U14','J4','J5','J8','U15'):
   box(x-w/2,y-h/2,w,h,green,'E4F3EF')
  for num,u,v,a,b,_ in q['p']:
   if num:box(x-u-a/2,y+v-b/2,a,b,'ABB8B5','CED8D5')
  if k in ('J4','J5','U3','U1','J8'):
   word(x-1.18,y+.6,k,5.3,ink,1)
word(x0,49,'主板   87 × 32.5',10,green,1)
board('Main',x0,top,87)
for i,c in enumerate([orange,violet]):
 y=top+9.4+i*12;box(x0+87.25,y-3.8,6.55,7.6,c);line(x0+93.8,y,120,y,c)
 spot(x0+87-4.75,y+1.875,.3,c)
line(118,top+9.4,118,top+21.4,ink);word(120,top+16.4,'12',8)
word(16,98,'右侧细框为插头外形假设，圆点表示 Pin 1。',9,gray)
word(16,112,'后板   24.8 × 16.6',10,green,1)
board('Rear',16,117,24.8)
word(16,151,'校验标尺    100 mm',10,green,1)
line(16,161,116,161,ink)
for i in range(101):
 h=4 if i%10==0 else 2.5 if i%5==0 else 1.45
 line(16+i,161-h,16+i,161,ink,.42)
 if i%10==0:word(15+i,166,str(i),7,gray)
line(137,45,137,184)
word(146,50,'插头拆卸路径',13,ink,1)
for i,t in enumerate(['断电，拆下底板及脚垫，先释放线尾余量。','解锁后沿插座轴线向右退 5.3，再朝底部开口移 2。','继续向右到总行程 6.5，再从底部移出。','若卡扣未脱开，立即停手。模型未包含真实锁扣或工具。']):
 word(146,60+i*8,str(i+1)+'    '+t,9.75)
word(146,102,'原厂插座候选针序',13,ink,1)
for y,l in [(112,'A     E+   /   E−   /   S+   /   S−      选 1、2、4、6'),(121,'B     E+   /   S+   /   E−   /   S−      选 1、3、5、6'),(132,'J4 对应 R121–R126，J5 对应 R131–R136。'),(140,'末位数字表示选配位。两路分别实测，不能按线色推断。'),(148,'不符合任一针序时停止装配。焊位出厂默认全开。')]:word(146,y,l,9.6,gray if y>122 else ink,1 if y<122 else 0)
word(146,165,'已知边界',12,ink,1)
word(146,174,'刚体路径最小间隙 0.25，受载估算称重线到底板最小 0.60。',9.6)
word(146,182,'两项均为名义尺寸，公差、引线刚度、胶厚与实物插拔力待测。',9.6)
line(12,191,285,191);word(12,200,'FLOAT 35    /    A4     •     仅用于无电核对。图纸不作为加工或投板依据。',9,gray,1)
target=base/'View'/'Float35-A4.pdf'
d.save(target,garbage=4,deflate=True)
d=pdf.open(target);assert len(d)==2 and '两路称重线直插主板' in d[0].get_text()
for i,p in enumerate(d):
 assert abs(p.rect.width/mm-297)<.001
 p.get_pixmap(matrix=pdf.Matrix(2.4,2.4) if i==0 else pdf.Matrix(1.1,1.1)).save(base/'View'/('Overview.png' if i==0 else 'Sheet.png'))
 assert max(w[2] for w in p.get_text('words'))<p.rect.width-8*mm
paths=d[1].get_drawings()
assert any(abs(a['rect'].width/mm-100)<.001 and a['rect'].height<.001 for a in paths)
for w,h in [(87,32.5),(24.8,16.6)]:assert any(abs(a['rect'].width/mm-w)<.001 and abs(a['rect'].height/mm-h)<.001 for a in paths)
