import sys;sys.path.insert(0,'/home/claude/blend')
from kit import *
SK=['#ffd9bd','#f2bd95','#c98a5e','#8a5638']
def sh(c,k):return np.clip(hexc(c)*k,0,1)
def face(m,y,z,skin,eye=.03,sp=.088,smile=True,brow=None,lash=False,cheek=True,nose=True):
    for s in(1,-1):
        m.sph((sp*s,y,z),(eye,eye*1.5,.02),'#241c2b',PA,5,n=10)
        if m.q==0:m.sph((sp*s+.011,y+.018,z+.017),(.010,.012,.007),'#ffffff',PA,5,n=7)
        if cheek and m.q==0:m.sph((sp*1.62*s,y-.055,z-.028),(.036,.024,.016),sh(skin,.98)*np.array([1,.74,.74]),VI,5,n=8,rot=rotm(0,.5*s,0))
        if brow is not None and m.q==0:m.cap((sp*.6*s,y+.078,z-.004),(sp*1.4*s,y+.084,z-.022),.011,brow,FB,limb=5,n=6)
        if lash and m.q==0:m.cap((sp*1.2*s,y+.03,z-.002),(sp*1.62*s,y+.048,z-.022),.007,'#241c2b',FB,limb=5,n=5)
    if nose:m.sph((0,y-.032,z+.022),(.024,.019,.022),sh(skin,.94),VI,5,n=8)
    if smile and m.q==0:m.tor((0,y-.052,z+.004),.040,.0075,'#7a3038',PA,n=10,m=5,rot=rotm(pi/2,0,0),arc=(pi*1.18-pi,pi*.82),limb=5)
def person(skin,top,legs,shoe,hair,style,extra=(),long=False,skirt=False,girl=False):
    def f(m):
        m.limbs=[None,[.085,.34,0],[-.085,.34,0],[.15,.50,0],[-.15,.50,0],[0,.60,0]]
        for s,l in((1,1),(-1,2)):
            m.cap((.085*s,.32,0),(.088*s,.10,0),.078,skin if skirt else legs,VI if skirt else FB,r2=.066,limb=l,n=12);m.sph((.09*s,.052,.028),(.076,.056,.115),shoe,PL,l,n=12);m.box((.09*s,.014,.028),(.07,.014,.108),'#ffffff',RB,.012,limb=l)
        # body, a soft pear
        b=[(0,.255),(.12,.262),(.165,.31),(.168,.37),(.15,.46),(.118,.53),(.07,.565),(0,.57)]
        m.lathe(b,top,FB,n=18,rot=np.diag([1,1,.84]))
        if skirt:m.lathe([(.12,.38),(.172,.375),(.225,.245),(.215,.235),(.10,.26)],legs,FB,n=20,rot=np.diag([1,1,.9]))
        else:m.lathe([(0,.25),(.125,.255),(.170,.31),(.172,.352),(.166,.362),(.1,.36)],legs,FB,n=18,rot=np.diag([1,1,.85]))
        # arms stretched out, the game lets them hang and swing
        for s,l in((1,3),(-1,4)):
            m.cap((.11*s,.50,0),(.30*s,.50,0),.058,top,FB,r2=.050,limb=l,n=12)
            if not long:m.cap((.24*s,.50,0),(.33*s,.50,0),.044,skin,VI,limb=l,n=10)
            m.sph((.375*s,.50,.004),(.056,.050,.054),skin,VI,l,n=12)
        # head
        m.cap((0,.55,0),(0,.62,0),.06,skin,VI,limb=5,n=10);m.sph((0,.795,0),(.232,.215,.215),skin,VI,5,n=20)
        for s in(1,-1):m.sph((.228*s,.775,-.005),(.032,.048,.036),sh(skin,.97),VI,5,n=8)
        face(m,.785,.196,skin,lash=girl,brow=sh(hair,.8) if hair else None)
        H=hair
        def shell(r=1.0,low=.5,back=.62,tilt=-.42):m.sph((0,.805,-.006),(.246*r,.232*r,.232*r),H,FB,5,n=20,bot=pi*low,rot=rotm(tilt,0,0))
        if style=='short':
            shell(low=.50,tilt=-.5)
            for a,y,z,r in((-.13,.985,.10,.075),(-.02,1.01,.115,.085),(.10,.99,.10,.075),(.17,.94,.06,.06)):m.sph((a,y,z),(r,r*.62,r*.8),H,FB,5,n=10,rot=rotm(.3,0,-a*1.5))
        if style=='spiky':
            shell(low=.48,tilt=-.5)
            for i in range(9):a=i*.7;m.cap((math.cos(a)*.1,.96,math.sin(a)*.09-.02),(math.cos(a)*.19,1.06-.02*(i%3),math.sin(a)*.17-.02),.06,H,FB,r2=.012,limb=5,n=8)
        if style in('long','pony','bun','pig'):
            shell(1.02,.54,tilt=-.48);m.sph((.085,.965,.125),(.125,.06,.075),H,FB,5,n=12,rot=rotm(.5,.2,-.5));m.sph((-.10,.96,.12),(.11,.055,.07),H,FB,5,n=12,rot=rotm(.5,-.2,.55))
        if style=='long':
            m.sph((0,.69,-.12),(.225,.25,.125),H,FB,5,n=16)
            for s in(1,-1):m.cap((.20*s,.84,.02),(.205*s,.60,.005),.062,H,FB,r2=.045,limb=5,n=10)
        if style=='pony':m.sph((0,.95,-.235),(.06,.06,.06),extra[0] if extra else '#ff6fae',FB,5,n=10);m.tube([(0,.95,-.25),(0,.93,-.34),(.01,.80,-.37),(.02,.66,-.33)],[.05,.085,.075,.02],H,FB,10,5)
        if style=='bun':m.sph((0,1.045,-.07),(.095,.085,.095),H,FB,5,n=14)
        if style=='pig':
            for s in(1,-1):m.sph((.245*s,.90,-.03),(.03,.03,.03),extra[0],FB,5,n=8);m.sph((.30*s,.84,-.04),(.07,.11,.07),H,FB,5,n=12,rot=rotm(0,0,.3*s))
        if style=='bald':pass
        for e in extra:
            if callable(e):e(m,skin,H)
    return f
def beard(c):
    def g(m,s,h):m.sph((0,.70,.075),(.20,.125,.155),c,FB,5,n=16);m.cap((-.07,.735,.212),(.07,.735,.212),.024,c,FB,limb=5,n=8)
    return g
def mus(c):
    def g(m,s,h):
        for k in(1,-1):m.cap((.008*k,.728,.222),(.082*k,.712,.196),.024,c,FB,r2=.008,limb=5,n=8)
    return g
def glasses(c='#2a2352'):
    def g(m,s,h):
        for k in(1,-1):m.tor((.09*k,.787,.222),.058,.0095,c,PL,n=16,m=6,rot=rotm(pi/2,0,0),limb=5);m.cap((.148*k,.79,.215),(.225*k,.79,.02),.007,c,PL,limb=5,n=5)
        m.cap((-.03,.79,.226),(.03,.79,.226),.008,c,PL,limb=5,n=5)
    return g
def hard(c):
    def g(m,s,h):m.sph((0,.865,-.005),(.262,.215,.252),c,PL,5,n=20,bot=pi*.5);m.turn([(.20,.855),(.285,.852),(.285,.872),(.24,.885)],c,PL,b=.006,n=22,limb=5);m.cap((0,1.06,-.16),(0,1.085,.14),.03,c,PL,limb=5,n=8);m.sph((0,.858,.17),(.17,.016,.15),c,PL,5,n=14)
    return g
def capn(c,c2=None):
    def g(m,s,h):m.sph((0,.855,-.005),(.256,.20,.246),c,FB,5,n=20,bot=pi*.5);m.sph((0,.868,.235),(.165,.018,.135),c2 or c,FB,5,n=14,rot=rotm(.12,0,0));m.sph((0,1.055,-.005),(.022,.014,.022),c2 or c,FB,5,n=8)
    return g
def police(m,s,h):m.turn([(.19,.84),(.248,.85),(.25,.91),(.30,.985),(.28,1.02),(0,1.03)],'#2f4fb0',FB,b=.02,n=20,limb=5);m.sph((0,.865,.225),(.16,.016,.10),'#1d2136',PL,5,n=14,rot=rotm(.2,0,0));m.sph((0,.935,.262),(.034,.04,.015),'#ffc928',ME,5,n=8);m.sph((.085,.47,.118),(.024,.03,.012),'#ffc928',ME,0,n=8)
def farmhat(m,s,h):m.turn([(.18,.875),(.37,.885),(.385,.905),(.2,.915),(.185,1.05),(.14,1.085),(0,1.07)],'#dfb36a',FB,b=.02,n=22,limb=5);m.lathe([(.196,.905),(.2,.935),(.192,.95)],'#b6503a',FB,n=20,limb=5)
def straps(c):
    def g(m,s,h):
        for k in(1,-1):m.tube([(.085*k,.36,.138),(.09*k,.46,.130),(.082*k,.545,.07),(.07*k,.55,-.05),(.085*k,.40,-.138)],.019,c,FB,7)
        m.sph((0,.385,.122),(.105,.07,.026),c,FB,0,n=12)
    return g
def suit(m,s,h):
    m.sph((0,.475,.108),(.045,.085,.022),'#ffffff',FB,0,n=10);m.cap((0,.535,.098),(0,.42,.138),.016,'#e8413f',FB,r2=.022,n=7);m.cap((-.06,.555,.07),(-.012,.40,.14),.018,'#20263f',FB,n=7);m.cap((.06,.555,.07),(.012,.40,.14),.018,'#20263f',FB,n=7)
def coat(m,s,h):m.lathe([(.12,.50),(.172,.40),(.20,.25),(.19,.20),(.12,.22)],'#ffffff',FB,n=20,rot=np.diag([1,1,.9]));m.cap((0,.55,.085),(0,.22,.178),.010,'#cfd6e6',FB,n=5)
def apron(c):
    def g(m,s,h):m.sph((0,.36,.095),(.125,.15,.068),c,FB,0,n=14);m.sph((0,.35,.158),(.05,.032,.012),'#ffffff',FB,0,n=8)
    return g
def stripe(c):
    def g(m,s,h):
        for y,r in((.40,.166),(.465,.152)):m.lathe([(r-.012,y-.016),(r+.003,y-.012),(r+.001,y+.012),(r-.014,y+.016)],c,FB,n=18,rot=np.diag([1,1,.84]))
    return g
P=[('p1',person(SK[0],'#ff8fb3','#5a7bd8','#ffffff','#ffcf5a','long',girl=True)),
('p2',person(SK[2],'#ff9a2b','#3b63b8','#7a5138','#3a2a24','short',(hard('#ffd23d'),stripe('#ffe98a')))),
('p3',person(SK[1],'#2b3357','#2b3357','#1d1a24','#7a4a2c','short',(suit,),long=True)),
('p4',person(SK[1],'#d8503f','#4b5a78','#6b4630','#a5552a','short',(beard('#a5552a'),stripe('#a83328')),long=True)),
('p5',person(SK[3],'#2fb08a','#e2c98f','#ffffff','#2a1f1d','short',(glasses(),))),
('p6',person(SK[1],'#4a72d6','#2b3357','#1d1a24','#5b3a26','short',(police,mus('#5b3a26')))),
('p7',person(SK[0],'#e9eef7','#5b6a86','#3c4257','#c9c4cf','spiky',(coat,glasses('#4b5a78')),long=True)),
('p8',person(SK[2],'#ffd23d','#7a4dff','#ff5f6d','#8b4dff','bun',(stripe('#ff9a2b'),),girl=True)),
('p9',person(SK[0],'#35c0a0','#ffffff','#ff5f6d','#e2582e','pony',('#ffd23d',),skirt=True,girl=True)),
('p10',person(SK[1],'#7bd44a','#3b4a7a','#ff5f6d','#6b4028','short',(capn('#ff5f6d','#ffffff'),))),
('p11',person(SK[3],'#ffffff','#ff7ab8','#2fe0b0','#2a1f1d','pig',('#ffc928',stripe('#ff7ab8')),girl=True)),
('p12',person(SK[2],'#ffffff','#4b5a78','#ffffff','#3a2a24','bun',(apron('#1fa97a'),),girl=True)),
('p13',person(SK[1],'#e0603c','#3f6fc0','#7a5138','#c98a3c','short',(farmhat,straps('#3f6fc0'),mus('#c98a3c'))))]
for i,f in P:save(i,f,1.9 if i not in('p13','p2') else 1.95)
# ---------- who rides inside the capsules
def pet(body,belly,paw=None,ears=None,tail=None,ex=(),snout=None,eye='#ffffff',w=.40,h=.38):
    def f(m):
        m.limbs=[None,[.16,.16,.02],[-.16,.16,.02],[.34,.42,.06],[-.34,.42,.06],[0,.5,0]];pw=paw or sh(body,.84)
        m.sph((0,.50,0),(w,h,w*.93),body,VI,0,n=24)
        if belly:m.sph((0,.40,.075),(w*.70,h*.70,w*.80),belly,VI,0,n=18)
        for s,l in((1,1),(-1,2)):m.sph((.165*s,.10,.05),(.105,.10,.14),pw,VI,l,n=14)
        for s,l in((1,3),(-1,4)):m.sph((.43*s,.42,.06),(.115,.075,.085),pw,VI,l,n=12)
        for s in(1,-1):
            m.sph((.145*s,.595,w*.80),(.098,.112,.05),eye,PA,0,n=14,rot=rotm(0,.33*s,0));m.sph((.137*s,.585,w*.80+.040),(.054,.070,.026),'#221a2c',PA,0,n=12,rot=rotm(0,.28*s,0))
            if m.q==0:m.sph((.137*s+.022,.617,w*.80+.064),(.018,.021,.010),'#ffffff',PA,0,n=7);m.sph((.245*s,.475,w*.735),(.05,.032,.02),np.array([1,.55,.55])*.5+hexc(body)*.5,VI,0,n=8,rot=rotm(0,.6*s,0))
        if snout:snout(m)
        for e in(ears,tail,*ex):
            if e:e(m)
    return f
def nose(c,mouth=True,y=.475,z=.405):
    def g(m):
        m.sph((0,y+.03,z),(.034,.026,.022),c,PL,0,n=9)
        if mouth and m.q==0:
            for s in(1,-1):m.tor((.033*s,y-.004,z-.012),.033,.007,'#3a2430',PA,n=8,m=5,rot=rotm(pi/2,0,0),arc=(.15,pi-.15))
    return g
def muzzle(c,n,z=.36,y=.445,r=(.125,.085,.075)):
    def g(m):m.sph((0,y,z),r,c,VI,0,n=14);nose(n,True,y+.02,z+r[2])(m)
    return g
def pointy(c,ci,x=.235,r=.13,h=.27,t=.35):
    def g(m):
        for s in(1,-1):
            R=rotm(0,0,-t*s);m.lathe([(0,-.05),(r,-.03),(r*.86,h*.38),(r*.42,h*.8),(.018,h),(0,h*1.01)],c,VI,n=14,rot=R@np.diag([1,1,.6]),at=(x*s,.80,0),ang=80);m.lathe([(0,0),(r*.62,.0),(r*.5,h*.36),(r*.2,h*.7),(0,h*.78)],ci,VI,n=10,rot=R@np.diag([1,1,.5]),at=(x*s,.805,.035),ang=80)
    return g
def roundear(c,ci,x=.27,y=.83,r=.115):
    def g(m):
        for s in(1,-1):m.sph((x*s,y,0),(r,r,r*.5),c,VI,0,n=14);m.sph((x*s,y,r*.3),(r*.62,r*.62,r*.34),ci,VI,0,n=10)
    return g
def longear(c,ci):
    def g(m):
        for s in(1,-1):m.cap((.125*s,.82,-.02),(.17*s,1.17,-.05),.07,c,VI,r2=.082,n=12);m.cap((.128*s,.86,.03),(.168*s,1.15,.018),.036,ci,VI,r2=.046,n=8)
    return g
def flop(c):
    def g(m):
        for s in(1,-1):m.sph((.34*s,.68,.03),(.085,.17,.12),c,VI,0,n=14,rot=rotm(0,0,.35*s))
    return g
def tailc(c,c2=None):
    def g(m):m.tube([(0,.30,-.34),(.02,.34,-.50),(.06,.50,-.58),(.09,.68,-.54)],[.055,.06,.058,.045],c,VI,9);m.sph((.095,.70,-.53),(.055,.06,.055),c2 or c,VI,0,n=10)
    return g
def puff(c):return lambda m:m.sph((0,.34,-.39),(.10,.10,.09),c,FB,0,n=12)
def stripes(c):
    def g(m):
        if m.q:return
        for s in(1,-1):
            for y,a,l in((.66,1.25,.16),(.54,1.42,.18),(.42,1.35,.15)):
                p=[];
                for k in range(5):t=a+k*.11;r_=math.sqrt(max(0,1-((y-.5)/.38)**2));p.append((s*math.sin(t)*.402*r_,y-.01*k,math.cos(t)*.374*r_))
                m.tube(p,[.006,.022,.026,.022,.006],c,VI,6)
        for x in(-.07,0,.07):m.tube([(x,.872,.06),(x*1.05,.835,.19),(x*1.1,.775,.26)],[.006,.024,.006],c,VI,6)
    return g
def patches(c):
    def g(m):
        for x,y,z,r in((.24,.68,.20,.15),(-.30,.52,-.08,.17),(.15,.45,-.30,.17),(-.10,.78,-.14,.14)):
            d=np.array([x/.40,(y-.5)/.38,z/.372]);d/=np.linalg.norm(d);p=d*[.386,.366,.358]+[0,.5,0];m.sph(p,(r*.9,r*.9,r*.9) if m.q else (r,r,r),c,VI,0,n=14) if False else m.sph(d*[.33,.31,.305]+[0,.5,0],(r*.62,r*.62,r*.62),c,VI,0,n=14)
    return g
def horns(m):
    for s in(1,-1):m.tube([(.19*s,.82,0),(.26*s,.90,.01),(.27*s,.98,.03)],[.045,.035,.01],'#f1e2c4',VI,8)
save('c_cat',pet('#6f7690','#c9cfe0',ears=pointy('#6f7690','#ffb3bd'),tail=tailc('#6f7690','#c9cfe0'),snout=nose('#ff8b9c'),ex=(stripes('#4c526b'),),eye='#ffe27a'),.80)
save('c_dog',pet('#d99a5b','#ffe9cc',ears=flop('#8a5532'),tail=tailc('#d99a5b'),snout=muzzle('#ffe9cc','#3a2430'),ex=(lambda m:m.sph((.16,.62,.25),(.155,.16,.12),'#8a5532',VI,0,n=14),)),.74)
save('c_chick',pet('#ffd63f','#fff0a8',paw='#ff9b2f',ears=lambda m:[m.tube([(0,.85,0),(.03*k,.93,-.01),(.07*k,.98+.02*(k==0),-.03)],[.035,.03,.008],'#ffb52e',FB,7) for k in(-1,0,1)],snout=lambda m:(m.lathe([(0,0),(.075,0),(.06,.05),(.02,.105),(0,.11)],'#ff8a1f',PL,n=12,rot=rotm(pi/2+.1,0,0)@np.diag([1.2,1,.7]),at=(0,.48,.34),ang=80))),.66)
save('c_pig',pet('#ff9fb8','#ffc3d2',ears=pointy('#ff9fb8','#f2708f',x=.24,r=.12,h=.18,t=.6),tail=lambda m:m.tube([(.0+.05*math.cos(i*1.3),.42+.05*math.sin(i*1.3),-.36-.022*i) for i in range(9)],.02,'#f2708f',VI,7),snout=lambda m:(m.turn([(0,0),(.118,0),(.112,.075),(0,.08)],'#f98aa6',VI,b=.03,n=18,rot=rotm(pi/2,0,0)@np.diag([1,1,.76]),at=(0,.465,.335)),[m.sph((.042*s,.468,.412),(.018,.028,.01),'#b8486a',VI,0,n=8) for s in(1,-1)])),.72)
save('c_bunny',pet('#f4ece4','#ffffff',ears=longear('#f4ece4','#ffb3bd'),tail=puff('#ffffff'),snout=lambda m:(nose('#ff8b9c')(m),m.box((0,.415,.392),(.028,.030,.010),'#ffffff',PA,.006))),.95)
save('c_cow',pet('#fbf7f2','#ffe3dd',paw='#4a3f48',ears=flop('#fbf7f2'),tail=tailc('#fbf7f2','#4a3f48'),snout=lambda m:(m.sph((0,.43,.34),(.165,.105,.09),'#ffb9b0',VI,0,n=16),[m.sph((.055*s,.445,.425),(.018,.026,.01),'#b8646a',VI,0,n=8) for s in(1,-1)]),ex=(patches('#4a3f48'),horns)),.80)
save('c_monkey',pet('#9a6238','#f5cfa3',ears=roundear('#9a6238','#f5cfa3',x=.40,y=.56,r=.125),tail=tailc('#9a6238'),snout=lambda m:(m.sph((0,.585,.10),(.27,.18,.285),'#f5cfa3',VI,0,n=18),muzzle('#f5cfa3','#6b3f26',z=.37,y=.44,r=(.15,.095,.06))(m)),ex=(lambda m:[m.sph((.05*k,.90,.0),(.05,.07,.05),'#9a6238',FB,0,n=8) for k in(-1,0,1)],)),.74)
save('c_parrot',pet('#f04a3e','#ffd23d',paw='#3c8dff',ears=lambda m:[m.tube([(0,.84,-.02),(0,.97+.03*k,-.03-.06*k),(0,1.02+.02*k,-.1-.07*k)],[.045,.04,.01],['#ffd23d','#f04a3e','#3c8dff'][k],FB,8) for k in range(3)],tail=lambda m:[m.cap((.05*k,.28,-.32),(.09*k,.16,-.60),.05,['#3c8dff','#2fb08a','#3c8dff'][k+1],FB,r2=.03,n=8) for k in(-1,0,1)],snout=lambda m:(m.sph((0,.50,.37),(.085,.085,.085),'#2f2a3a',PL,0,n=14),m.tube([(0,.50,.42),(0,.47,.475),(0,.40,.47)],[.06,.045,.01],'#2f2a3a',PL,9))),.78)
save('c_eleph',pet('#8fa3c7','#b5c4de',ears=lambda m:[(m.sph((.44*s,.60,-.03),(.19,.22,.05),'#8fa3c7',VI,0,n=18,rot=rotm(0,-.35*s,0)),m.sph((.445*s,.60,-.002),(.135,.16,.04),'#ffb9c6',VI,0,n=14,rot=rotm(0,-.35*s,0))) for s in(1,-1)],snout=lambda m:(m.tube([(0,.50,.34),(0,.43,.44),(0,.31,.49),(0,.22,.55),(0,.22,.62)],[.085,.078,.066,.056,.06],'#8fa3c7',VI,11),[m.tube([(.10*s,.42,.35),(.115*s,.37,.43),(.11*s,.385,.50)],[.03,.026,.008],'#fff6e6',VI,8) for s in(1,-1)])),.72)
save('c_tiger',pet('#ff9a3c','#fff1dc',ears=roundear('#ff9a3c','#fff1dc'),tail=tailc('#ff9a3c','#3a2a2e'),snout=muzzle('#fff1dc','#ff7a86'),ex=(stripes('#3a2a2e'),)),.74)
save('c_lion',pet('#f6b94e','#ffe7b0',ears=roundear('#f6b94e','#ffe7b0',y=.90,x=.29),tail=tailc('#f6b94e','#9a4f22'),snout=muzzle('#ffe7b0','#6b3422'),ex=(lambda m:[m.sph((math.cos(a)*.37,.56+math.sin(a)*.36,.0),(.135,.135,.17),'#b5622a' if i%2 else '#9a4f22',FB,0,n=12) for i,a in enumerate(np.linspace(0,2*pi,13,endpoint=False))],)),.84)
def doll(skin,top,legs,shoe,hair,style,extra,h):return person(skin,top,legs,shoe,hair,style,extra,long=True),h
def robot(m):
    m.limbs=[None,[.10,.30,0],[-.10,.30,0],[.19,.48,0],[-.19,.48,0],[0,.6,0]];c='#a9b8d6'
    for s,l in((1,1),(-1,2)):m.cap((.10*s,.30,0),(.10*s,.10,0),.045,'#5b6a86',ME,limb=l);m.box((.10*s,.05,.03),(.075,.05,.11),c,ME,.035,limb=l)
    m.box((0,.43,0),(.19,.16,.14),c,ME,.07);m.box((0,.45,.135),(.11,.075,.015),'#2b3357',GL,.012);[m.sph((-.06+.06*i,.45,.153),(.017,.017,.008),['#ff5f6d','#ffd23d','#2fe0b0'][i],PA,0,n=8) for i in range(3)]
    for s,l in((1,3),(-1,4)):m.cap((.19*s,.50,0),(.32*s,.50,0),.04,'#5b6a86',ME,limb=l);m.sph((.20*s,.50,0),(.06,.06,.06),c,ME,l,n=10);m.sph((.37*s,.50,0),(.065,.06,.06),c,ME,l,n=12)
    m.box((0,.79,0),(.25,.19,.19),c,ME,.10,limb=5);m.box((0,.79,.165),(.195,.125,.04),'#20284a',GL,.05,limb=5)
    for s in(1,-1):m.sph((.085*s,.80,.20),(.038,.052,.012),'#5dffe0',PA,5,n=12);m.sph((.262*s,.79,0),(.03,.065,.065),'#ff8a1f',PL,5,n=12)
    if m.q==0:m.tor((0,.775,.205),.045,.009,'#5dffe0',PA,n=10,m=5,rot=rotm(pi/2,0,0),arc=(.3,pi-.3),limb=5)
    m.cap((0,.97,0),(0,1.07,0),.014,'#5b6a86',ME,limb=5);m.sph((0,1.10,0),(.045,.045,.045),'#ff5f6d',PA,5,n=12)
save('c_robot',robot,.80)
def alien(m):
    m.limbs=[None,[.085,.28,0],[-.085,.28,0],[.14,.46,0],[-.14,.46,0],[0,.55,0]];c='#9a6bff';d='#7a48e8'
    for s,l in((1,1),(-1,2)):m.cap((.085*s,.28,0),(.09*s,.09,0),.06,c,VI,limb=l);m.sph((.095*s,.05,.03),(.075,.05,.11),d,VI,l,n=12)
    m.lathe([(0,.22),(.13,.23),(.16,.30),(.12,.46),(.07,.52),(0,.53)],c,VI,n=18);m.sph((0,.33,.07),(.11,.12,.09),'#c9b0ff',VI,0,n=14)
    for s,l in((1,3),(-1,4)):m.cap((.10*s,.46,0),(.31*s,.46,0),.042,c,VI,limb=l);m.sph((.35*s,.46,0),(.05,.05,.05),d,VI,l,n=10)
    m.sph((0,.80,0),(.285,.25,.235),c,VI,5,n=22);m.sph((0,.83,.185),(.125,.125,.075),'#ffffff',PA,5,n=18);m.sph((0,.825,.24),(.068,.075,.035),'#1d1630',PA,5,n=14);m.sph((.025,.86,.27),(.02,.022,.012),'#ffffff',PA,5,n=7)
    if m.q==0:m.tor((0,.675,.205),.055,.010,'#3a1f7a',PA,n=10,m=5,rot=rotm(pi/2,0,0),arc=(.2,pi-.2),limb=5)
    for s in(1,-1):m.tube([(.12*s,1.0,0),(.17*s,1.10,.01),(.20*s,1.16,.04)],[.022,.016,.014],c,VI,7,5);m.sph((.205*s,1.18,.05),(.045,.045,.045),'#2fe0b0',PA,5,n=10)
save('c_alien',alien,.84)
def ghost(m):
    m.limbs=[None,[.1,.1,0],[-.1,.1,0],[.28,.5,0],[-.28,.5,0],[0,.6,0]];w=lambda p,y:1+(.10*math.cos(p*7)*max(0,(.32-y)/.32));m.lathe([(0,.10),(.20,.08),(.33,.02),(.345,.10),(.33,.30),(.315,.52),(.27,.70),(.17,.84),(.07,.885),(0,.89)],'#f4f6ff',VI,n=28,ang=80,wave=w)
    for s,l in((1,3),(-1,4)):m.sph((.37*s,.46,.06),(.115,.07,.07),'#f4f6ff',VI,l,n=12)
    for s in(1,-1):m.sph((.105*s,.60,.275),(.052,.078,.03),'#2a2352',PA,0,n=12);m.sph((.105*s+.016,.635,.30),(.016,.02,.01),'#ffffff',PA,0,n=7);m.sph((.19*s,.50,.255),(.045,.03,.018),'#ffb3c8',VI,0,n=8,rot=rotm(0,.6*s,0))
    m.sph((0,.47,.30),(.045,.055,.022),'#2a2352',PA,0,n=12);m.sph((0,.45,.318),(.026,.026,.012),'#ff8b9c',VI,0,n=8)
save('c_ghost',ghost,.74)
def pirate(m,s,h):
    m.sph((0,.885,-.02),(.25,.15,.235),'#2b2f4a',FB,5,n=18,bot=pi*.55);m.add(*bicorne(),'#2b2f4a',FB,5,ang=50);m.sph((0,.965,.16),(.045,.045,.012),'#fff8ee',VI,5,n=10);m.sph((-.088,.79,.205),(.06,.062,.022),'#1d1a24',FB,5,n=12);m.tube([(-.235,.83,.02),(-.16,.86,.17),(0,.845,.222),(.17,.90,.14),(.235,.90,0)],.010,'#1d1a24',FB,6,5);m.lathe([(.155,.325),(.175,.33),(.176,.365),(.155,.37)],'#ffc928',FB,n=18,rot=np.diag([1,1,.86]))
def bicorne():
    V=[];n=13
    for i in range(n):
        u=i/(n-1)*2-1;h=.17*(1-u*u)**.6+.015;x=u*.36;z=.10-.10*u*u
        V+=[[x,.90+.05*u*u,z+.03],[x,.90+h+.05*u*u,z*.3+.01],[x,.90+.05*u*u,-z-.06]]
    F=[]
    for i in range(n-1):b=i*3;F+=[[b,b+3,b+1],[b+1,b+3,b+4],[b+1,b+4,b+2],[b+2,b+4,b+5],[b,b+2,b+3],[b+3,b+2,b+5]]
    return np.array(V),np.array(F)
save('c_pirate',person(SK[1],'#e8413f','#3b4257','#4a2f22','#2f2a3a','short',(beard('#e9e4ee'),pirate,stripe('#ffffff')),long=True),.84)
def knightx(m,s,h):
    c='#b9c6dd';m.sph((0,.80,0),(.258,.245,.245),c,ME,5,n=22);m.box((0,.785,.20),(.17,.028,.06),'#1d2136',PL,.02,limb=5);m.cap((0,.74,.246),(0,.62,.20),.012,'#8fa0bd',ME,limb=5)
    for i in range(3 if m.q==0 else 0):m.cap((-.05+.05*i,.69,.232),(-.05+.05*i,.645,.216),.009,'#1d2136',PL,limb=5,n=5)
    m.tube([(0,1.03,.03),(0,1.14,-.04),(0,1.12,-.17),(0,.98,-.27)],[.03,.075,.08,.015],'#ff5f6d',FB,10,5);m.lathe([(0,.27),(.15,.28),(.185,.36),(.16,.50),(.10,.56),(0,.57)],c,ME,n=18,rot=np.diag([1,1,.86]))
    for k,l in((1,3),(-1,4)):m.sph((.15*k,.51,0),(.085,.075,.085),c,ME,l,n=12)
save('c_knight',person(SK[1],'#8fa0bd','#6b7893','#8fa0bd',None,'bald',(knightx,),long=True),.86)
def cape(m,s,h):
    m.add(*capeg(),'#b3203a',FB,0,ang=70);m.sph((0,.49,.115),(.06,.075,.022),'#ffffff',FB,0,n=10)
    for k in(1,-1):m.cap((.03*k,.722,.218),(.03*k,.692,.214),.012,'#ffffff',PA,r2=.003,limb=5,n=6);m.tube([(.10*k,.55,.06),(.16*k,.64,.02),(.20*k,.70,-.04)],[.05,.06,.01],'#1d1a24',FB,7)
    m.cap((0,.985,.155),(0,.90,.215),.045,'#1d1a24',FB,r2=.006,limb=5,n=8)
def capeg():
    V=[];F=[];n=11;r=7
    for j in range(r):
        v=j/(r-1)
        for i in range(n):a=pi*(1.08+.84*i/(n-1)) ;R=.15+.20*v+.018*math.cos(i*2.2)*v;V.append([math.cos(a)*R,.56-.46*v,math.sin(a)*R*.95-.01])
    for j in range(r-1):
        for i in range(n-1):a=j*n+i;F+=[[a,a+1,a+n],[a+1,a+n+1,a+n],[a,a+n,a+1],[a+1,a+n,a+n+1]]
    return np.array(V),np.array(F)
save('c_vamp',person('#dfe3f2','#2b2338','#2b2338','#17131f','#1d1a24','short',(cape,),long=True),.82)
def skel(m):
    m.limbs=[None,[.075,.28,0],[-.075,.28,0],[.13,.48,0],[-.13,.48,0],[0,.57,0]];c='#f6efdd'
    for s,l in((1,1),(-1,2)):m.cap((.075*s,.27,0),(.08*s,.09,0),.026,c,VI,limb=l);m.sph((.075*s,.18,0),(.038,.034,.038),c,VI,l,n=8);m.sph((.085*s,.045,.03),(.06,.045,.10),c,VI,l,n=12)
    m.sph((0,.27,0),(.12,.055,.07),c,VI,0,n=12);m.cap((0,.27,-.02),(0,.57,-.02),.028,c,VI)
    for i,(y,r) in enumerate(((.49,.125),(.435,.135),(.38,.12))):m.tor((0,y,0),r,.019,c,VI,n=16,m=6,rot=rotm(.18,0,0)@np.diag([1,1,.72]))
    for s,l in((1,3),(-1,4)):m.cap((.11*s,.50,0),(.30*s,.50,0),.024,c,VI,limb=l);m.sph((.21*s,.50,0),(.034,.034,.034),c,VI,l,n=8);m.sph((.35*s,.50,0),(.05,.042,.045),c,VI,l,n=10)
    m.sph((0,.82,0),(.235,.215,.215),c,VI,5,n=20);m.box((0,.655,.055),(.125,.055,.11),c,VI,.045,limb=5)
    for s in(1,-1):m.sph((.09*s,.80,.175),(.066,.072,.05),'#2a2230',PL,5,n=14);m.sph((.09*s,.795,.222),(.018,.018,.008),'#5dffe0',PA,5,n=8)
    m.sph((0,.725,.208),(.02,.026,.014),'#2a2230',PL,5,n=8)
    for i in range(5 if m.q==0 else 0):m.cap((-.06+.03*i,.69,.168),(-.06+.03*i,.655,.168),.005,'#8f8672',VI,limb=5,n=5)
save('c_skel',skel,.80)
def astro(m):
    m.limbs=[None,[.10,.30,0],[-.10,.30,0],[.17,.48,0],[-.17,.48,0],[0,.6,0]];c='#f2f5fb'
    for s,l in((1,1),(-1,2)):m.cap((.10*s,.30,0),(.10*s,.11,0),.082,c,FB,limb=l);m.tor((.10*s,.15,0),.075,.018,'#ff8a1f',PL,n=14,m=6,limb=l);m.sph((.10*s,.055,.03),(.09,.058,.125),'#5b6a86',RB,l,n=12)
    m.lathe([(0,.25),(.15,.26),(.195,.33),(.18,.48),(.12,.57),(0,.58)],c,FB,n=18);m.box((0,.43,.15),(.085,.055,.03),'#5b6a86',PL,.02);[m.sph((-.045+.045*i,.435,.182),(.014,.014,.006),['#ff5f6d','#2fe0b0','#ffd23d'][i],PA,0,n=8) for i in range(3)];m.box((0,.46,-.18),(.14,.15,.07),'#d5dcea',PL,.04)
    for s,l in((1,3),(-1,4)):m.cap((.14*s,.49,0),(.31*s,.49,0),.066,c,FB,limb=l);m.tor((.30*s,.49,0),.058,.016,'#ff8a1f',PL,n=12,m=6,rot=rotm(0,0,pi/2),limb=l);m.sph((.37*s,.49,0),(.065,.06,.06),'#5b6a86',RB,l,n=12)
    m.sph((0,.81,0),(.275,.255,.25),c,PA,5,n=24);m.sph((0,.805,.075),(.222,.185,.205),'#3a4a9a',GL,5,n=22);m.tor((0,.805,.118),.205,.020,'#ff8a1f',PL,n=24,m=6,rot=rotm(pi/2,0,0)@np.diag([1,1,.86]),limb=5);m.cap((.18,1.0,0),(.22,1.12,0),.012,'#5b6a86',ME,limb=5);m.sph((.225,1.14,0),(.03,.03,.03),'#ff5f6d',PA,5,n=8)
save('c_astro',astro,.86)
