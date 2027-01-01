"""Float 35 / R4E / C4. Main service marks on F.Fab and B.Fab only. Single ink, original lettering, no system fonts.
All values are millimetres as viewed from the mounting face. Coordinates are
mirrored just once on writing B.SilkS. Artwork is separate from copper and mask.
"""
import math
from eda import pt,f

def arc(x,y,r,a,b,n=None):
    n = n or max(3,math.ceil(abs(b-a)/11))
    return [(x+r*math.cos(t), y+r*math.sin(t)) for t in
            (math.radians(a+(b-a)*i/n) for i in range(n+1))]

def bez(a,b,c,d,n=10):
    def sample(t):
        return tuple(x*(1-t)**3+3*y*t*(1-t)**2+3*z*t*t*(1-t)+k*t**3 for x,y,z,k in zip(a,b,c,d))
    return [sample(i/n) for i in range(n+1)]

# Proportional technical alphabet. Heights refer to stroke centre lines.
def glyphs():
    left=arc(.34,.34,.34,180,270)
    foot=arc(.34,.66,.34,90,180)
    right=arc(.34,.34,.34,-90,0)
    end=arc(.34,.66,.34,0,90)
    d={' ':(.23,),
       'A':(.8,[(0,1),(.37,0),(.43,0),(.80,1)],[(.14,.66),(.66,.66)]),
       'B':(.65,[(0,1),(0,0),*arc(.36,.24,.24,-90,90),(0,.48)],[(.32,.48),*arc(.39,.74,.26,-90,90),(0,1)]),
       'C':(.66,[*arc(.34,.34,.34,-21,-180),*arc(.34,.66,.34,180,21)]),
       'D':(.68,[(0,1),(0,0),*right,*end,(0,1)]),
       'E':(.59,[(.59,0),(0,0),(0,1),(.59,1)],[(0,.485),(.49,.485)]),
       'F':(.58,[(0,1),(0,0),(.58,0)],[(0,.49),(.48,.49)]),
       'G':(.68,[*arc(.34,.34,.34,-24,-180),*arc(.34,.66,.34,180,0),(.68,.56),(.39,.56)]),
       'H':(.68,[(0,0),(0,1)],[(0,.5),(.68,.5)],[(.68,0),(.68,1)]),
       'I':(0,[(0,0),(0,1)]),
       'K':(.67,[(0,0),(0,1)],[(0,.62),(.63,0)],[(.29,.34),(.67,1)]),
       'L':(.54,[(0,0),(0,1),(.54,1)]),
       'M':(.88,[(0,1),(0,0),(.04,0),(.44,.65),(.84,0),(.88,0),(.88,1)]),
       'N':(.7,[(0,1),(0,0),(.04,0),(.66,1),(.7,1),(.7,0)]),
       'O':(.68,[*left,*right[1:],*end,*foot[1:],(0,.34)]),
       'P':(.63,[(0,1),(0,0),*arc(.35,.28,.28,-90,90),(0,.56)]),
       'R':(.65,[(0,1),(0,0),*arc(.355,.27,.27,-90,90),(0,.54)],[(.32,.54),(.65,1)]),
       'S':(.625,[*bez((.58,.11),(.43,-.07),(.016,-.03),(.016,.24)),
                  *bez((.016,.24),(.016,.55),(.62,.394),(.62,.739))[1:],
                  *bez((.62,.739),(.62,1.04),(.20,1.07),(0,.873))[1:]]),
       'T':(.71,[(0,0),(.71,0)],[(.355,0),(.355,1)]),
       'U':(.68,[(0,0),*arc(.34,.66,.34,180,0),(.68,0)]),
       'V':(.76,[(0,0),(.35,1),(.41,1),(.76,0)]),
       'X':(.68,[(0,0),(.68,1)],[(.68,0),(0,1)]),
       '1':(.39,[(0,.21),(.29,0),(.29,1)]),
       '2':(.62,[*bez((.006,.235),(.056,-.09),(.58,-.08),(.58,.246)),
                 *bez((.58,.246),(.58,.46),(.35,.57),(0,.965))[1:],(0,1),(.62,1)]),
       '3':(.62,[(.035,0),(.56,0),(.287,.401),*arc(.306,.7,.30,-93,156,26)]),
       '4':(.71,[(.442,0),(0,.695),(0,.73),(.71,.73)],[(.515,.38),(.515,1)]),
       '5':(.62,[(.54,0),(.075,0),(.037,.447),
                 *bez((.037,.447),(.23,.326),(.61,.348),(.61,.677))[1:],
                 *bez((.61,.677),(.61,1.05),(.18,1.086),(0,.885))[1:]]),
       '6':(.61,[*arc(.30,.70,.30,180,-180,32),*bez((0,.70),(0,.11),(.118,-.11),(.54,.05))[1:]]),
       '0':(.60,[*arc(.3,.3,.30,180,360),*arc(.3,.7,.30,0,180),(0,.3)]),
       '+':(.78,[(0,.50),(.78,.50)],[(.39,.11),(.39,.89)]),
       '-':(.78,[(0,.5),(.78,.5)]),
       '/':(.39,[(0,1),(.39,0)])}
    return d

def artwork(board):
    items=[]
    letters=glyphs()
    side='F'
    def add(key,w,*p):
        items.append((side,key,w,p))
    def label(key,x,y,text,h=.80,w=.155,track=.425):
        span=sum(letters[t][0] for t in text)+track*(len(text)-1)
        u=x-h*span/2
        for ch in text:
            width,*lines=letters[ch]
            for line in lines:
                add(key,w,*[(u+h*a,y+h*(b-.5))for a,b in line])
            u+=h*(width+track)
    def triangle(key,x,y,k=.55):
        add(key,0,(x-.5*k,y-.50*k),(x+.48*k,y),(x-.50*k,y+.5*k))
    def point(key,x,y,r=.17):
        add(key,0,*arc(x,y,r,0,360,24)[:-1])
    def arrow(key,x,y,w=.185):
        add(key,w,(x-.46,y-.46),(x-1.0,y),(x-.46,y+.46))
        add(key,w,(x-1.0,y),(x+1,y))
    def lettermark(x,y,h):
        # A fluted coffee filter with a liquid surface, a floating drop beneath.
        def patch(pts):
            add('Filter',0,*[(x+h*i,y+h*j) for i,j in pts])
        patch([*bez((.04,.14),(.38,-.10),(.60,.28),(.955,.068),22),
               (.837,.285),*bez((.837,.285),(.52,.45),(.40,.13),(.135,.32),18)[1:]])
        patch([*bez((.19,.411),(.40,.23),(.54,.55),(.77,.395),20),
               (.626,.629),*bez((.626,.629),(.56,.68),(.42,.53),(.304,.603),14)[1:]])
        patch([*arc(.49,.889,.119,-30,210,30),(.49,.685)])
    def reset(x,y):
        # Counterclockwise return arrow.
        a=arc(x,y+.108,.68,-96,166,38)
        add('Restart',.198,*a)
        u,v=a[0]
        add('Restart',.198,(u+.242,v-.385),(u-.168,v+.015),(u+.242,v+.402))
    def boot(x,y):
        add('Download',.198,(x,y-.7),(x,y+.262))
        add('Download',.198,(x-.402,y-.109),(x,y+.296),(x+.402,y-.109))
        add('Download',.198,(x-.65,y+.723),(x+.65,y+.723))
    def channel(x,y,n):
        label('Channel '+n,x-.46,y,'CH',.76,.15,.41)
        label('Channel '+n,x+1.038,y,n,.91,.19)
    def speaker(x,y):
        add('Audio',0,(x-.92,y-.31),(x-.56,y-.31),(x-.06,y-.70),(x-.06,y+.70),(x-.56,y+.31),(x-.92,y+.31))
        for r in (.515,.88):add('Audio',.157,*arc(x-.04,y,r,-45,45))
    def nfc(x,y):
        point('Radio',x-.72,y,.128)
        for r in (.48,.86):add('Radio',.156,*arc(x-.72,y,r,-50,50))
        label('NFC',x+1.92,y,'NFC')
    if board.main:
        # Main front: assembly instructions only, no white ink.
        for i,y in enumerate((4.60,16.60)):
            channel(3.1,y,str(i+1))
        label('Open',5.70,30.64,'LINKS OPEN',.75,.15,.41)
        label('USB',10.25,1.9,'USB')
        label('NTC',16.9,1.9,'NTC')
        for x,t in zip((76.05,78.05,80.05),('+','T','-')):label('Battery '+t,x,9.34,t,.80,.18)
        label('Battery',78.05,13.08,'BAT')
        point('Pin one',58.73,22.98,.21)
        arrow('Flex',53.84,22.80)
        label('Flex',57,22.80,'FPC')
        label('Touch',68.30,22.80,'TOUCH')
        side='B'
        # B: identification at points of use. No channel-to-sensor assumptions.
        triangle('Serial one',.946,5.5)
        label('C6 serial',2.22,14.19,'DBG')
        speaker(6.25,21.36)
        for x,t in ((12.5,'GND'),(15.2,'+'),(21.3,'-'),(24,'S')):label('Bias '+t,x,31.52,t,.76,.157)
        nfc(52.73,3.24)
        point('J9 one',58.10,10,.173)
        reset(60.70,20.68)
        boot(67.30,20.68)
        for x,t in zip((59.05,62.35,65.65,68.95),('RST','GND','3V3','BOOT')):
            label('P4 '+t,x,30.20,t,.75,.15,.41)
        for i,y in enumerate((17.05,29.45)):
            add('Socket '+str(i+1),0,(82.44,y+.185),(83.08,y+.185),(82.76,y-.34))
            channel(84.985,y,str(i+1))
    else:
        # Rear daughterboard.
        label('Rear',4.70,14.71,'F35  A5',.79,.155)
        label('Data',9.39,5.36,'USB FS',.76,.15)
        triangle('Pin one',9.01,11.45,.58)
        label('Rear cable',20.95,11.45,'H01 6P',.755,.15)
        side='B'
        label('Lock',20.10,6.34,'LOCK')
        lettermark(18.71,12.62,2.8)
    return items

def legend(board):
    result=[]
    for face,tag,w,points in artwork(board):
        layer=f'(layer "{face}.Fab")' if board.main else f'(layer "{face}.SilkS")'
        ps=[pt(x if face=='F' else board.W-x,y) for x,y in points]
        if w:
            for a,b in zip(ps,ps[1:]):
                if a==b:continue
                result.append(f'(gr_line(start {a})(end {b})(stroke(width {f(w)})(type default)){layer})')
        else:
            shape=''.join('(xy '+a+')'for a in ps)
            result.append(f'(gr_poly(pts{shape})(stroke(width 0)(type default))(fill solid){layer})')
    return '\n'.join(result)+'\n'
