import sys;sys.path.insert(0,'/home/claude/blend')
from kit import *
W='#fbf6ec';DK='#2a2f45';GR='#5b6478';LG='#aab4c8';GC='#4a7fb5'
def sh(c,k):return np.clip(hexc(c)*k,0,1)
# ---------- vehicles: soft toy cars, nose towards +z, built in metres
def wheel(m,x,z,r=.40,w=.26,hub='#e8edf6',big=1):
    R=rotm(0,0,pi/2);s=1 if x>0 else -1
    if m.q:
        m.lathe([(0,-w/2),(r,-w/2),(r,w/2),(0,w/2)],'#2b2d38',RB,n=22,rot=R,at=(x,r,z));m.lathe([(r*.58,0),(0,.02)],hub,ME,n=18,rot=R@np.diag([1,-s,1]),at=(x+s*w*.5,r,z));return
    m.lathe([(r*.6,-w/2),(r*.92,-w/2),(r,-w*.30),(r,w*.30),(r*.92,w/2),(r*.6,w/2)],'#2b2d38',RB,n=19,rot=R,at=(x,r,z),ang=50)
    m.lathe([(r*.62,w*.47),(r*.52,w*.28),(r*.2,w*.34),(0,w*.46)],hub,ME,n=15,rot=R@np.diag([1,-s,1]),at=(x,r,z),ang=30)
    for i in range(5):a=i*1.257;m.box((x+s*w*.33,r+math.sin(a)*r*.36,z+math.cos(a)*r*.36),(.02,r*.11,r*.09),sh(hub,.5),ME,.01,rot=rotm(-a,0,0),flat=True)
def arch(m,x,z,r,col):
    if m.q==0:m.tube([(x,r+math.sin(t)*r*1.16,z+math.cos(t)*r*1.16) for t in np.linspace(-.12,pi+.12,9)],.085,col,PA,7)
def lights(m,y,z0,z1,x=.68,yl='#fff3c4'):
    for s in(1,-1):
        m.sph((x*s,y,z1),(.17,.13,.07),'#dfe6f2',ME,n=12);m.sph((x*s,y,z1+.03),(.135,.10,.065),yl,PA,n=12);m.sph((x*s,y+.02,z0),(.14,.10,.05),'#ff3f4e',PA,n=10)
def car(c,roof=None,L=4.5,w=.92,cab=(-1.35,.62),h=1.62,hood=.98,trunk=1.0,ex=(),glass=GC,trim=GR,low=.40):
    def f(m):
        H=L/2;a,b=cab;R=roof or c
        m.loft([(.26,0,0,w-.16,H-.20,.25),(.34,0,0,w-.03,H-.05,.34),(.52,0,0,w,H,.38),(.74,0,0,w,H-.02,.40),(.88,0,-.02,w-.04,H-.10,.42),(.985,0,-.04,w-.17,H-.28,.45)],c,PA,cn=3,ang=60)
        m.loft([(.22,0,0,w-.02,H+.03,.30),(.28,0,0,w+.035,H+.075,.36),(.42,0,0,w+.035,H+.075,.36),(.47,0,0,w-.02,H+.03,.34)],trim,PL,cn=3,ang=50)
        cz=(a+b)/2;hz=(b-a)/2
        m.loft([(.90,0,cz-.02,w-.13,hz+.20,.30),(1.02,0,cz-.02,w-.13,hz+.14,.30),(h-.17,0,cz-.10,w-.25,hz-.20,.26),(h-.10,0,cz-.10,w-.30,hz-.26,.26)],glass,GL,cn=3,ang=60)
        m.loft([(h-.20,0,cz-.10,w-.24,hz-.17,.26),(h-.12,0,cz-.10,w-.225,hz-.15,.27),(h-.03,0,cz-.10,w-.27,hz-.20,.27),(h,0,cz-.10,w-.40,hz-.34,.25)],R,PA,cn=3,ang=60)
        for s in(1,-1):
            for z0,z1 in((b+.12,b-.28),(a-.16,a+.08)):m.tube([((w-.15)*s,.95,z0),((w-.20)*s,(h+.95)/2,(z0+z1)/2),((w-.28)*s,h-.14,z1)],.055,R,PA,7)
            m.tube([((w-.125)*s,.95,cz-.02),((w-.17)*s,1.25,cz-.05),((w-.25)*s,h-.14,cz-.10)],.05,R,PA,7)
            m.sph(((w+.09)*s,1.06,b-.02),(.115,.085,.06),c,PA,n=10);m.cap(((w-.005)*s,.80,cz+.30),((w-.005)*s,.80,cz+.48),.022,LG,ME,n=6);m.cap(((w-.005)*s,.80,cz-.52),((w-.005)*s,.80,cz-.34),.022,LG,ME,n=6)
            for z in(-H*.60,H*.62):wheel(m,(w-.10)*s,z,low);arch(m,(w-.03)*s,z,low,c)
        lights(m,.70,-H+.005,H-.045,w-.27);m.box((0,.60,H-.01),(.34,.085,.05),DK,PL,.03);m.box((0,.345,H+.065),(.20,.06,.02),'#ffffff',PL,.012);m.box((0,.345,-H-.065),(.20,.06,.02),'#ffffff',PL,.012)
        for e in ex:e(m,w,H,h,a,b,c)
    return f
def taxi(m,w,H,h,a,b,c):
    m.box((0,h+.10,-.45),(.30,.10,.13),'#fff3c4',PA,.05);m.box((0,h+.10,-.45),(.20,.045,.137),DK,PL,.01)
    for s in(1,-1):
        for i in range(12 if m.q==0 else 0):m.box(((w+.003)*s,.665+.055*(i%2),-.95+i*.11),(.006,.027,.055),DK,PL,.001)
def cop(m,w,H,h,a,b,c):
    for s in(1,-1):m.box((.24*s,h+.07,-.42),(.20,.075,.12),'#3c7dff' if s>0 else '#ff3f4e',PA,.05);m.box(((w+.0)*s,.68,-.38),(.012,.15,.82),'#ffffff',PA,.01)
    m.box((0,h+.02,-.42),(.46,.03,.10),DK,PL,.015);m.sph((w+.01,.70,-.40),(.012,.085,.085),'#ffc928',ME,n=10);m.sph((-w-.01,.70,-.40),(.012,.085,.085),'#ffc928',ME,n=10)
def rack(m,w,H,h,a,b,c):
    for s in(1,-1):m.cap(((w-.36)*s,h+.05,a+.25),((w-.36)*s,h+.05,b-.55),.028,DK,ME,n=6)
    m.box((.05,h+.17,-.75),(.36,.12,.42),'#b5623c',FB,.06);m.box((-.1,h+.14,-.05),(.30,.09,.24),'#3f8f6a',FB,.05)
def stripe2(c2):
    def g(m,w,H,h,a,b,c):
        for x in(.20,-.20):m.sph((x,.985,H*.60),(.085,.012,H*.28),c2,PA,n=12);m.sph((x,h-.002,(a+b)/2-.1),(.085,.012,.40),c2,PA,n=12)
    return g
save('sedan',car('#f0523f'),4.7,2);save('taxi',car('#ffc53a',ex=(taxi,)),4.7,2);save('police',car('#2b3350','#ffffff',ex=(cop,)),4.7,2)
save('hatch',car('#ff6f91',L=3.9,cab=(-1.45,.50),h=1.68),4.2,2);save('wagoncar',car('#3f8fa8',L=4.6,cab=(-1.85,.60),h=1.72,ex=(rack,)),4.7,2)
save('compact',car('#4fc3f7','#ffffff',L=3.5,w=.86,cab=(-1.15,.62),h=1.70),3.7,2);save('carp',car('#9b6bff',ex=(stripe2('#ffffff'),)),4.7,2);save('carg',car('#4fcf7f','#f7fff8'),4.7,2)
def truckcab(m,c,z,w=1.0,top=2.0,L=1.5,glass=GC,trim=GR):
    m.loft([(.42,0,z,w-.10,L/2-.05,.2),(.52,0,z,w,L/2,.28),(1.12,0,z,w,L/2,.30),(1.22,0,z,w-.03,L/2-.03,.30)],c,PA,cn=3,ang=55)
    m.loft([(1.16,0,z-.02,w-.07,L/2-.07,.26),(top-.16,0,z-.10,w-.13,L/2-.20,.24)],glass,GL,cn=3,ang=55);m.loft([(top-.20,0,z-.10,w-.10,L/2-.15,.26),(top-.10,0,z-.10,w-.08,L/2-.13,.28),(top,0,z-.10,w-.20,L/2-.26,.28)],c,PA,cn=3,ang=60)
    for s in(1,-1):
        for z0,z1 in((z+L/2-.10,z+L/2-.30),(z-L/2+.08,z-L/2+.06)):m.tube([((w-.09)*s,1.16,z0),((w-.13)*s,top-.14,z1)],.06,c,PA,7)
        m.sph(((w+.12)*s,1.42,z+L/2-.28),(.07,.16,.06),trim,PL,n=10);m.cap(((w)*s,.98,z-.28),((w)*s,.98,z-.10),.024,LG,ME,n=6)
def under(m,L,w,c=GR,y=.46):m.box((0,y,0),(w,.13,L/2),c,PL,.10)
def van(c,bodyc,L=5.4,ex=(),box=True,top=2.55):
    def f(m):
        H=L/2;under(m,L,.98);truckcab(m,c,H-.80,.98,2.15,1.55)
        if box:m.box((0,(top+.58)/2+.02,-.70),(1.04,(top-.58)/2,H-.72),bodyc,PA,.16)
        for s in(1,-1):
            for z in(-H*.52,H*.62):wheel(m,.90*s,z,.43,.28);arch(m,.97*s,z,.43,c if z>0 else (bodyc if box else c))
        lights(m,.82,-H-.01,H-.03,.72);m.box((0,.44,H+.02),(1.0,.13,.10),GR,PL,.07);m.box((0,.44,-H-.0),(1.0,.13,.10),GR,PL,.07)
        for e in ex:e(m,H,top)
    return f
def parcel(m,H,top):
    for s in(1,-1):m.box((1.045*s,1.62,-.75),(.012,.42,.80),'#ffffff',PA,.01);m.box((1.06*s,1.62,-.75),(.012,.25,.25),'#ff8a1f',PA,.03);m.box((1.07*s,1.62,-.75),(.012,.25,.045),'#ffe0b0',PA,.01)
def amb(m,H,top):
    for s in(1,-1):m.box((1.045*s,1.20,-.70),(.012,.12,1.9),'#ff3f4e',PA,.01);m.box((1.05*s,1.86,-.70),(.014,.30,.10),'#ff3f4e',PA,.01);m.box((1.05*s,1.86,-.70),(.014,.10,.30),'#ff3f4e',PA,.01);m.box((.55*s,top+.06,.95),(.24,.08,.12),'#3c7dff' if s>0 else '#ff3f4e',PA,.05)
save('van',van('#35a77c','#35a77c',ex=(parcel,)),5.9,2);save('ambulance',van('#ffffff','#ffffff',ex=(amb,)),5.9,2)
def pick(m,H,top):
    m.box((0,.70,-.85),(.98,.10,H-.80),'#d98f35',PA,.05)
    for s in(1,-1):m.box((.92*s,.95,-.85),(.07,.24,H-.80),'#d98f35',PA,.06)
    m.box((0,.95,-H+.04),(.94,.24,.07),'#d98f35',PA,.05)
    for i in range(3):m.box((-.45+.45*i,1.02,-.8-.2*(i%2)),(.20,.20,.24),'#c79055',WD,.03)
save('pickup',van('#f2a33c','#f2a33c',ex=(pick,),box=False),5.4,2)
def fire(m,H,top):
    for s in(1,-1):
        m.box((1.045*s,1.02,-.70),(.012,.09,2.3),'#ffffff',PA,.01)
        for i in range(3):m.box((1.045*s,1.62,-2.1+i*1.25),(.014,.34,.50),LG,ME,.03)
        for k in(1,-1):m.cap((.34*k,top+.28,-H+.35),(.34*k,top+.28,1.0),.045,'#e8edf6',ME,n=7)
        m.box((.5*s,2.26,H-.85),(.22,.08,.12),'#3c7dff' if s>0 else '#ff3f4e',PA,.05)
    for i in range(9 if m.q==0 else 4):m.cap((-.34,top+.28,-H+.5+i*(.47 if m.q==0 else 1.05)),(.34,top+.28,-H+.5+i*(.47 if m.q==0 else 1.05)),.032,'#e8edf6',ME,n=6)
    m.box((0,top+.13,-.9),(.5,.10,.5),GR,ME,.04)
save('firetruck',van('#ee3a33','#ee3a33',L=6.8,ex=(fire,),top=2.45),7.3,2)
def garb(m,H,top):
    m.sph((0,1.55,-H+.25),(1.0,.98,.55),'#2f9a5f',PA,n=18)
    for s in(1,-1):
        for i in range(5):m.box((1.045*s,1.55,-1.9+i*.72),(.03,.85,.05),'#257a4c',PA,.02)
save('garbage',van('#ffffff','#39b06f',L=6.2,ex=(garb,),top=2.75),6.9,2)
def bus(c,c2,school=False,L=8.6):
    def f(m):
        H=L/2;m.box((0,.92,0),(1.22,.52,H),c,PA,.22);m.box((0,1.86,0),(1.15,.56,H-.10),GC,GL,.20);m.box((0,2.56,-.02),(1.24,.24,H-.02),c2,PA,.20);m.box((0,.42,0),(1.2,.10,H-.1),DK,PL,.06)
        for s in(1,-1):
            n=7
            for i in range(n+1):z=-H+.22+i*(2*H-.44)/n;m.box((1.16*s,1.86,z),(.05,.55,.10),c,PA,.04)
            for z in(-H*.60,H*.58):wheel(m,1.10*s,z,.50,.32);arch(m,1.19*s,z,.50,c)
            m.box((1.225*s,1.12,0),(.012,.07,H-.3),DK if school else '#ffffff',PA,.01);m.sph((1.36*s,1.95,H-.12),(.07,.22,.08),DK,PL,n=10)
        lights(m,.85,-H-.01,H-.0,.86);m.box((0,2.50,H-.01),(.62,.12,.03),DK,PL,.03);m.box((0,2.50,H+.02),(.40,.05,.012),'#ffd23d',PA,.005);m.box((0,.48,H+.05),(1.16,.13,.10),GR,PL,.07)
        if school:
            for s in(1,-1):
                for k in(1,-1):m.sph((.75*s,2.72,(H-.12)*k),(.11,.11,.07),'#ff3f4e',PA,n=10)
    return f
save('bus',bus('#2f9bd8','#ffffff'),8.9,2);save('schoolbus',bus('#ffb92e','#ffcf5a',True),8.6,2)
def monster(m):
    for s in(1,-1):
        for z in(-1.25,1.25):
            wheel(m,1.10*s,z,.86,.66,'#ffd23d')
            for i in range(14 if m.q==0 else 0):a=i*.449;m.box((1.10*s,.86+math.sin(a)*.85,z+math.cos(a)*.85),(.33,.05,.075),'#20222b',RB,.02,rot=rotm(-a+pi/2,0,0))
    for z in(-1.25,1.25):m.cap((-.9,.86,z),(.9,.86,z),.10,GR,ME);m.tube([(0,.9,z),(.35,1.35,z*.8)],.05,'#ff3f4e',ME,6);m.tube([(0,.9,z),(-.35,1.35,z*.8)],.05,'#ff3f4e',ME,6)
    t=M(m.q);car('#8b4dff','#8b4dff',ex=(stripe2('#2fe0b0'),))(t);tt=np.concatenate(t.T)
    for T,N,C,K in zip(t.T,t.N,t.C,t.K):
        if not(T[...,1].max()<.85 and abs(T[...,0]).min()>.55):m.T.append(T*[1,1,.92]+[0,.95,0]);m.N.append(N);m.C.append(C);m.K.append(K)
save('monster',monster,5.0,2)
# ---------- houses: plaster walls with rounded corners, tiled roofs, real windows
def win(m,x,y,z,w,h,ry=0,fr='#ffffff',sh_=None,box_=None):
    R=rotm(0,ry,0);p=lambda a,b,c:np.array([x,y,z])+R@np.array([a,b,c]);m.box(p(0,0,0),(w+.09,h+.09,.07),fr,PL,.035,rot=R);m.box(p(0,0,.04),(w,h,.04),GC,GL,.02,rot=R,flat=True)
    if m.q==0:m.box(p(0,0,.08),(.025,h,.015),fr,PL,.008,rot=R,flat=True);m.box(p(0,.05,.08),(w,.025,.015),fr,PL,.008,rot=R,flat=True);m.box(p(0,-h-.12,.10),(w+.15,.045,.11),fr,PL,.03,rot=R,flat=True)
    if sh_:
        for s in(1,-1):m.box(p(s*(w+.24),0,.02),(.15,h+.06,.045),sh_,WD,.03,rot=R)
    if box_ and m.q==0:
        m.box(p(0,-h-.25,.20),(w+.10,.11,.12),'#9a6238',WD,.03,rot=R)
        for i in range(3):q=p(-w+.14+i*(w-.14),-h-.10,.21);m.sph(q,(w*.34,.11,.11),'#58a944',LF,n=5);m.sph(q+[0,.09,0]+R@np.array([0,0,.03]),(.09,.07,.07),box_[i%len(box_)],FB,n=5)
def door(m,x,y,z,c,ry=0,w=.48,h=1.0):
    R=rotm(0,ry,0);p=lambda a,b,d:np.array([x,y,z])+R@np.array([a,b,d]);m.box(p(0,h,0),(w+.10,h+.10,.08),'#ffffff',PL,.04,rot=R);m.box(p(0,h-.02,.05),(w,h,.055),c,WD,.05,rot=R);m.box(p(0,h*1.42,.095),(w*.6,h*.30,.03),GC,GL,.03,rot=R);m.sph(p(w*.68,h*.92,.13),(.05,.05,.05),'#ffc928',ME,n=8);m.box(p(0,.06,.34),(w+.30,.09,.36),'#d8d2c6',ST,.04,rot=R)
def roof(m,cx,cz,hx,hz,y,rise,c,over=.45,ridge=None,th=.13,gable=W): # ridge runs along x
    ov=over;ln=math.hypot(hz+ov,rise*(hz+ov)/hz);an=math.atan2(rise,hz)
    G=np.array([[cx-hx,y,cz-hz],[cx-hx,y,cz+hz],[cx-hx,y+rise,cz],[cx+hx,y,cz-hz],[cx+hx,y,cz+hz],[cx+hx,y+rise,cz]]);m.add(G,[[0,1,2],[3,5,4],[0,2,5],[0,5,3],[1,4,5],[1,5,2],[0,3,4],[0,4,1]],gable,ST,ang=20,fix=True)
    for s in(1,-1):
        R=rotm(an*s,0,0);mid=np.array([cx,y+rise-(rise/hz)*(hz+ov)/2+th*.9,cz+s*(hz+ov)/2]);m.box(mid,(hx+ov,th*.55,ln/2+.05),sh(c,.80),WD,.05,rot=R)
        n=5 if m.q==0 else 1;l=ln/n
        for i in range(n): # rows of tiles that overlap
            q=mid+R@np.array([0,th*.55+.035,s*(-ln/2+(i+.5)*l)]);m.box(q,(hx+ov+.04,.055,l*.56),sh(c,1.0 if i%2 else .93),ST,.05,rot=R@rotm(.055*s,0,0))
    m.cap((cx-hx-ov-.02,y+rise+th*1.5,cz),(cx+hx+ov+.02,y+rise+th*1.5,cz),.13,sh(c,.86),ST,n=10)
def chimney(m,x,y,z,h):m.box((x,y+h/2,z),(.30,h/2,.30),'#c9785a',ST,.05);m.box((x,y+h,z),(.37,.09,.37),'#e8ddcc',ST,.04);m.cap((x,y+h,z),(x,y+h+.22,z),.13,'#8a4f3a',ST,n=10)
def base(m,hx,hz,cx=0,cz=0):m.box((cx,.16,cz),(hx+.10,.18,hz+.10),'#b9b2a8',ST,.06)
def shrub(m,x,z,r=.5,c='#58a944'):m.sph((x,r*.62,z),(r,r*.78,r),c,LF,n=12);m.sph((x+r*.55,r*.45,z+r*.1),(r*.66,r*.55,r*.66),sh(c,1.08),LF,n=10);m.sph((x-r*.5,r*.42,z+r*.15),(r*.6,r*.5,r*.6),sh(c,.92),LF,n=10)
FL=['#ff6f91','#ffd23d','#ffffff','#b48cf5']
def porch(m,x,z,w,c,d=1.0):
    for s in(1,-1):m.turn([(.10,0),(.10,.12),(.065,.16),(.06,2.0),(.10,2.08),(.10,2.2)],'#ffffff',PL,b=.02,n=12,at=(x+s*w,.25,z+d))
    m.box((x,2.50,z+d*.5),(w+.25,.09,d*.5+.28),c,ST,.05,rot=rotm(.14,0,0));m.box((x,.13,z+d*.5),(w+.2,.14,d*.5+.15),'#d8d2c6',ST,.05)
def house(wall,rf,doorc,hx,hz,floors,rise,sx=None,shut=None,gar=False,wing=False,chim=1):
    def f(m):
        H=2.75*floors;base(m,hx,hz);m.box((0,H/2+.1,0),(hx,H/2,hz),wall,ST,.14);roof(m,0,0,hx,hz,H+.06,rise,rf,gable=wall)
        for fl in range(floors):
            y=1.65+2.75*fl
            for x in((-hx*.56,hx*.56) if fl==0 else (-hx*.56,0,hx*.56)):win(m,x,y,hz+.02,.52,.58,sh_=shut,box_=FL if fl==0 or floors==1 else None)
            for x in(-hx*.5,hx*.5):win(m,x,y,-hz-.02,.5,.55,pi)
            for s in(1,-1):win(m,hx*s+.02*s,y,0,.5,.55,pi/2*s)
        if floors>1:m.box((0,2.86,0),(hx+.06,.07,hz+.06),'#ffffff',PL,.03)
        for s in(1,-1):win(m,hx*s+.015*s,H+rise*.36,0,.30,.30,pi/2*s)
        door(m,0,.22,hz+.02,doorc);porch(m,0,hz,.95,rf)
        if chim:chimney(m,hx*.5,H+rise*.35,-hz*.35,rise*.9)
        if wing:
            wx=hx+1.55;base(m,1.6,hz*.78,wx,.15);m.box((wx,1.35,.15),(1.6,1.28,hz*.78),sh(wall,.97),ST,.12);roof(m,wx,.15,1.6,hz*.78,2.62,rise*.72,rf,.35,gable=sh(wall,.97))
            if gar:m.box((wx,1.12,.15+hz*.78+.03),(1.15,1.0,.07),'#ffffff',PL,.05);[m.box((wx,.45+.42*i,.15+hz*.78+.09),(1.05,.17,.03),'#e6ebf3',PL,.02) for i in range(4)]
            else:win(m,wx,1.5,.15+hz*.78+.02,.75,.6,sh_=shut,box_=FL)
        for x,r in((-hx*.62,.55),(hx*.62,.5),(-hx*.95,.42)):shrub(m,x,hz+.55,r)
    return f
save('housea',house('#fff3dc','#e8604c','#3f8fa8',3.1,2.7,1,1.9,shut='#3f8fa8',wing=True,gar=True),9.6,0)
save('houseb',house('#e9f4ff','#3f8fd6','#ff8a4c',2.9,2.7,2,1.9,shut='#3f8fd6'),8.6,1)
save('housec',house('#fff0e0','#f0913f','#2fa37a',3.3,2.8,1,2.1,shut='#2fa37a',wing=True),9.9,0)
save('housed',house('#ffeef3','#e0527e','#ffffff',3.6,2.9,1,2.3,shut='#b93c64'),8.9,0)
save('housee',house('#f4edff','#7a5cd6','#ffc53a',3.5,2.9,2,2.2,shut='#7a5cd6'),9.3,1)
save('housef',house('#fff8dc','#e9b43c','#c8503f',3.2,2.8,2,2.0,shut='#c8503f',wing=True,gar=True),10.4,0)
# ---------- town buildings
def awning(m,x,y,z,w,d,c,c2='#ffffff'):
    n=8 if m.q==0 else 3
    for i in range(n):
        q=-w+(i+.5)*2*w/n;cc=c if i%2 else c2;m.box((x+q,y,z+d/2),(w/n*1.0,.045,d/2*1.12),cc,FB,.012,rot=rotm(.42,0,0));m.q==0 and m.sph((x+q,y-d*.24-.10,z+d+.02),(w/n*.98,.15,.05),cc,FB,n=7)
def building(wall,trim,hx,hz,floors,ground,sign,style='brick',fh=2.9,top='flat',cols=3,win_='#ffffff',aw=True):
    def f(m):
        g=3.3;H=g+fh*floors;m.box((0,.14,0),(hx+.12,.16,hz+.12),'#b9b2a8',ST,.05);m.box((0,g/2+.1,0),(hx,g/2,hz),ground,ST,.12);m.box((0,g+fh*floors/2+.05,0),(hx-.05,fh*floors/2,hz-.05),wall,ST,.14)
        m.box((0,g+.06,0),(hx+.14,.15,hz+.14),trim,ST,.07)
        for fl in range(floors):
            y=g+fh*(fl+.54)
            if fl:m.box((0,g+fh*fl+.02,0),(hx+.03,.06,hz+.03),trim,ST,.03)
            for side in range(4):
                h_=hx if side%2==0 else hz;o=hz if side%2==0 else hx;n=cols if side%2==0 else max(2,cols-1);a=side*pi/2
                for i in range(n):
                    u=(i-(n-1)/2)*(2*h_/n);c,s=math.cos(a),math.sin(a);x=u*c+(o-.03)*s;z=-u*s+(o-.03)*c
                    if m.q and side==2:continue
                    win(m,x,y,z,min(.62,h_/n*.52),.78,a,fr=win_,box_=FL if side==0 and fl==0 else None)
        # street level: big shop windows, door, awning, sign
        for s in(1,-1):m.box((hx*.52*s,1.55,hz+.02),(hx*.34,1.05,.07),trim,PL,.05);m.box((hx*.52*s,1.55,hz+.07),(hx*.34-.10,.95,.05),GC,GL,.03)
        door(m,0,.24,hz+.03,sign,w=.52,h=1.08)
        if aw:
            for s in(1,-1):awning(m,hx*.52*s,2.92,hz+.05,hx*.38,.85,sign)
        for a in(pi/2,-pi/2):
            for u in(-hz*.45,hz*.45):win(m,(hx+.01)*math.sin(a),1.6,u,.6,.75,a,fr=trim)
        m.box((0,H+.14,0),(hx+.16,.17,hz+.16),trim,ST,.08)
        for x,z,w_,d in((0,hz,hx+.05,.12),(0,-hz,hx+.05,.12),(hx,0,.12,hz+.05),(-hx,0,.12,hz+.05)):m.box((x,H+.45,z),(w_,.24,d),wall,ST,.06)
        m.box((0,H+.28,0),(hx-.08,.03,hz-.08),'#9aa3b5',ST,.01);m.box((hx*.4,H+.62,-hz*.3),(.55,.36,.45),LG,ME,.06);m.turn([(.30,0),(.30,.14),(.24,.16),(0,.17)],GR,ME,b=.02,n=14,at=(hx*.4,H+.98,-hz*.3));m.box((-hx*.42,H+.75,-hz*.25),(.7,.55,.7),sh(wall,.93),ST,.08)
        if top=='tank':
            for a in range(4):m.cap((-hx*.1+.5*math.cos(a*1.57+.78),H+.3,.3+.5*math.sin(a*1.57+.78)),(-hx*.1+.5*math.cos(a*1.57+.78),H+1.1,.3+.5*math.sin(a*1.57+.78)),.05,GR,ME,n=6)
            m.turn([(0,1.1),(.72,1.1),(.72,2.2),(.80,2.22),(0,2.8)],'#a56a42',WD,b=.04,n=18,at=(-hx*.1,H,.3))
    return f
save('shopa',building('#ffcf8a','#fff6e6',3.9,3.9,1,'#f2f0ea','#ff6a5c',cols=3),8.6,0)
save('shopb',building('#d9776a','#fbeee0',3.9,3.2,2,'#3f5f7a','#ffc53a',cols=3),8.3,0)
save('shopc',building('#7fb8a0','#fdf7ea',3.5,3.0,2,'#7a4f3a','#ff8fb3',cols=3,top='tank'),7.6,0)
save('shopd',building('#e9a35e','#fff3e0',4.2,3.3,3,'#4b4f6b','#35c0a0',cols=4),8.8,0)
def glassb(c,frame,hx,hz,floors,g='#ffffff',fh=1.55,crown=0,steps=()):
    def f(m):
        y=0;m.box((0,.16,0),(hx+.25,.18,hz+.25),'#c9cdd8',ST,.06);m.box((0,1.55,0),(hx,1.4,hz),g,ST,.16);m.box((0,1.45,0),(hx+.03,.95,hz+.03),GC,GL,.10);y=2.95
        for i in range(-2,3):
            for s in(1,-1):m.turn([(.12,0),(.12,2.8)],g,ST,b=.02,n=10,at=(i*hx*.48,.2,(hz+.08)*s));m.turn([(.12,0),(.12,2.8)],g,ST,b=.02,n=10,at=((hx+.08)*s,.2,i*hz*.48))
        m.box((0,2.98,hz+.55),(1.2,.08,.65),frame,PL,.05);a,b=hx,hz;k=0
        for i in range(floors):
            if k<len(steps) and i==steps[k]:a*=.80;b*=.80;k+=1;m.box((0,y+.03,0),(a/.8+.04,.07,b/.8+.04),'#b9c4d6',ST,.03)
            m.box((0,y+.17,0),(a+.03,.17,b+.03),frame,PL,.09);m.box((0,y+.34+(fh-.34)/2,0),(a-.10,(fh-.34)/2+.04,b-.10),c,GL,.10)
            if m.q==0:
                n=4
                for j in range(n if i==0 or k and i==steps[k-1] else 0):
                    for s in(1,-1):u=(j-(n-1)/2)/(n-1)*1.82;nx=([q for q in steps if q>i]+[floors])[0];hh=(nx-i)*fh/2;m.box((u*a,y+hh,(b-.03)*s),(.05,hh,.07),frame,PL,.02);m.box(((a-.03)*s,y+hh,u*b),(.07,hh,.05),frame,PL,.02)
            else:
                for sx in(1,-1):
                    for sz in(1,-1):m.box((sx*(a-.10),y+.34+(fh-.34)/2,sz*(b-.10)),(.12,(fh-.34)/2+.06,.12),frame,PL,.03)
            y+=fh
        m.box((0,y+.16,0),(a+.05,.20,b+.05),frame,PL,.09);m.box((0,y+.62,0),(a*.5,.42,b*.5),'#dfe5ef',ST,.08);m.turn([(.55,0),(.55,.4),(.48,.46),(0,.48)],LG,ME,b=.03,n=16,at=(a*.1,y+1.0,0))
        if crown:m.cap((0,y+1.2,0),(0,y+1.2+crown,0),.07,LG,ME,r2=.03,n=8);m.sph((0,y+1.25+crown,0),(.13,.13,.13),'#ff3f4e',PA,n=10)
    return f
save('officea',glassb('#4aa3d8','#ffffff',3.9,3.9,6),12.0,1);save('officeb',glassb('#e07a93','#fff4f0',3.9,3.8,6,'#fff4f0'),12.0,1)
save('towera',glassb('#7b6fd6','#f3efff',4.8,4.8,11,fh=1.6,crown=2.2,steps=(7,)),21.6,1);save('towerb',glassb('#3fb8a8','#f0fffb',4.3,4.3,17,fh=1.55,crown=2.6,steps=(8,13)),24.7,1)
