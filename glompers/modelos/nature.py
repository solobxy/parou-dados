import sys;sys.path.insert(0,'/home/claude/blend')
from kit import *
import random
BK='#8a5a3c'
def trunk(m,h,r0,r1,lean=.06,col=BK,roots=4,forks=()):
    pts=[(0,0,0),(lean*.2,h*.25,0),(lean,h*.6,lean*.5),(lean*.7,h,lean*.6)];m.tube(pts,[r0*1.5,r0,(r0+r1)/2,r1],col,WD,10)
    if m.q==0:
        for i in range(roots):
            a=i*6.283/roots+.5;m.tube([(math.cos(a)*r0*.5,h*.14,math.sin(a)*r0*.5),(math.cos(a)*r0*1.5,h*.03,math.sin(a)*r0*1.5),(math.cos(a)*r0*2.4,-h*.01,math.sin(a)*r0*2.4)],[r0*.6,r0*.42,r0*.12],col,WD,6)
        for a,y,l,up in forks:m.tube([(lean*.6,h*y,lean*.3),(math.cos(a)*l*.5,h*y+up*.45,math.sin(a)*l*.5),(math.cos(a)*l,h*y+up,math.sin(a)*l)],[r1*.9,r1*.7,r1*.35],col,WD,6)
def puffs(rg,n,R,y,ry,r):
    o=[(0,y,0,r*1.25)]
    for i in range(n):
        a=i*2.399+rg.random()*.5;v=1-2*(i+.5)/n;k=math.sqrt(1-v*v);o.append((math.cos(a)*R*k,y+v*ry,math.sin(a)*R*k,r*(.82+.36*rg.random())))
    return o
def round_(seed,col,h,R,ry,r,tr,lv,tris,y):
    def f(m):
        rg=random.Random(seed);trunk(m,h,tr,tr*.62,.12,forks=[(.6,.7,R*.55,.55),(2.8,.62,R*.6,.5),(4.6,.75,R*.5,.6)]);m.crown(puffs(rg,11,R,y,ry,r),col,.15,tris=tris,leaves=lv,leaf=.34,seed=seed,noise=.10)
    return f
save('treer',round_(3,'#5fae45',2.0,1.12,.85,.82,.19,230,1100,3.15),5.2)
save('treeo',round_(8,'#4f9a3e',2.7,1.75,1.15,1.16,.30,330,1500,4.6),7.2)
def tall(m):
    rg=random.Random(5);trunk(m,1.5,.15,.1,.05);P=[(math.sin(i*2.1)*.07,1.3+i*.42,math.cos(i*2.1)*.07,.66*(1-.085*i)+.04) for i in range(8)];m.crown(P,'#3f9a55',.11,tris=800,leaves=200,leaf=.26,seed=5,noise=.1)
save('treeg',tall,5.2)
def small(m):
    trunk(m,1.1,.1,.07,.04);P=[(0,1.55,0,.55),(.2,1.95,.1,.42),(-.22,1.85,-.12,.42),(.02,2.35,0,.33)];m.crown(P,'#6fbf4b',.09,tris=600,leaves=130,leaf=.2,seed=6,noise=.1)
save('garden',small,3.0)
def pine(m): # drooping tiers of needles with snipped edges
    m.tube([(0,0,0),(0,1.4,0),(0,4.8,0)],[.24,.17,.05],'#7a5138',WD,9);n=7 if m.q==0 else 4
    for i in range(n):
        u=i/(n-1);y=1.15+u*3.7;R=1.5*(1-u)**.85+.22;h=1.35*(1-u*.45);k=9+i%2;W=lambda p,yy,R=R,y=y,h=h,k=k,i=i:1+(.13*math.cos(p*k+i*1.3)+.05*math.sin(p*k*2.3)) *max(0,min(1,(y+h*.45-yy)/(h*.55)))
        pr=[(0.02,y+h),(R*.22,y+h*.72),(R*.55,y+h*.34),(R*.9,y+h*.02),(R,y-.10*h),(R*.86,y-.13*h),(R*.35,y+.06*h),(0.02,y+.1*h)];m.lathe(pr[::-1],'#2f7d4f',LF,n=34 if m.q==0 else 18,ang=75,wave=W,grad=lambda T,y=y,h=h:.66+.5*np.clip((T[...,1]-y+.15*h)/(h*1.1),0,1),rot=rotm(0,i*.9,0))
save('treep',pine,7.4)
def palm(m):
    pts=[(0,0,0),(.22,1.3,0),(.35,2.7,.05),(.3,4.1,.12),(.2,5.1,.16)];r=[.34,.25,.21,.18,.2]
    P=[];RR=[]
    N=13 if m.q==0 else 5
    for i in range(N*2+1):
        u=i/(N*2)*(len(pts)-1);j=min(int(u),len(pts)-2);f=u-j;P.append(tuple(np.array(pts[j])*(1-f)+np.array(pts[j+1])*f));RR.append((r[j]*(1-f)+r[j+1]*f)*(1.1 if i%2 and m.q==0 else .96))
    m.tube(P,RR,'#b07c50',WD,11);t=np.array(pts[-1])
    for i in range(4 if m.q==0 else 2):a=i*1.57+.4;m.sph(t+[math.cos(a)*.24,-.12,math.sin(a)*.24],.17,'#7b4a2a',WD,n=10)
    nf=10
    for i in range(nf):
        a=i*6.283/nf+(.25 if i%2 else 0);L=2.5 if i%2 else 2.2;dr=1.25 if i%2 else .55;d=np.array([math.cos(a),0,math.sin(a)]);s=np.array([-math.sin(a),0,math.cos(a)]);S=9 if m.q==0 else 4;V=[];F=[]
        for k in range(S+1):
            u=k/S;c=t+d*L*u+np.array([0,.55*math.sin(u*2.1)-dr*u*u*1.5,0]);w=.74*math.sin(min(1,u*1.25+.12)*pi)**.7*(1-.35*u)+.015;notch=(.78 if k%2 else 1.05) if m.q==0 else 1;V+=[c+s*w*notch-[0,.3*w/.74,0],c+[0,.05,0],c-s*w*notch-[0,.3*w/.74,0]]
        for k in range(S):
            b=k*3;F+=[[b,b+3,b+1],[b+1,b+3,b+4],[b+1,b+4,b+2],[b+2,b+4,b+5]]
        V=np.array(V);F=np.array(F);F2=np.concatenate([F[:,::-1],F]);m.add(V,F[:,::-1],'#3fa052' if i%2 else '#55b85a',LF,ang=80,grad=lambda T:.8+.35*np.clip((T[...,1]-3.6)/2.2,0,1));m.add(V-[0,.015,0],F,'#2f7d40',LF,ang=80)
save('palm',palm,6.8)
def bush(m):
    P=[(0,.34,0,.42),(.38,.28,.1,.32),(-.36,.27,.16,.33),(.08,.27,-.36,.34),(-.1,.5,.06,.33)];m.crown(P,'#58a944',.07,tris=520,leaves=120,leaf=.17,seed=9,noise=.12)
save('bush',bush,.85)
def leafblade(m,a,L,w,tilt,col,y0=0,bend=.5,z0=0,S=5):
    S=S if m.q==0 else 2;d=np.array([math.cos(a),0,math.sin(a)]);s=np.array([-math.sin(a),0,math.cos(a)]);V=[]
    for k in range(S+1):
        u=k/S;c=d*(z0+L*math.sin(tilt)*(u+bend*u*u*.5))+np.array([0,y0+L*math.cos(tilt)*(u-bend*.45*u*u),0]);ww=w*math.sin(min(1,.15+u*.9)*pi)**.8+.002;V+=[c+s*ww,c-d*ww*.35,c-s*ww]
    F=[]
    for k in range(S):b=k*3;F+=[[b,b+3,b+1],[b+1,b+3,b+4],[b+1,b+4,b+2],[b+2,b+4,b+5]]
    V=np.array(V);F=np.array(F);m.add(V,F,col,LF,ang=80);m.add(V,F[:,::-1],col,LF,ang=80)
def tulip(c1,c2):
    def f(m):
        m.tube([(0,0,0),(.012,.16,0),(0,.34,0)],.013,'#4f9a3e',LF,6)
        for a in(.4,2.5,4.5):leafblade(m,a,.27,.034,.35,'#5bab47')
        for i in range(6 if m.q==0 else 0):
            a=i*1.047;o=.034 if i%2 else .028;m.sph((math.cos(a)*o,.40+(.006 if i%2 else 0),math.sin(a)*o),(.030,.075,.040),c1 if i%2 else c2,FB,n=9,rot=rotm(0,-a,0)@rotm(0,0,-.12))
        if m.q:m.sph((0,.40,0),(.062,.078,.062),c1,FB,n=12)
    return f
save('flowerp',tulip('#9a6be8','#b48cf5'),.5);save('flowerr',tulip('#ee4656','#ff6a70'),.5);save('flowery',tulip('#ffbd2e','#ffd45c'),.5)
def pot(m,r,h,c='#c9784e'):
    m.turn([(0,0),(r*.68,0),(r*.92,h*.78),(r*1.06,h*.78),(r*1.08,h),(r*.9,h),(r*.86,h*.86),(0,h*.86)],c,ST,b=.012,n=18)
def plant(m):
    pot(m,.2,.34);m.sph((0,.29,0),(.17,.03,.17),'#5b3d2c',ST,n=10)
    for i in range(9 if m.q==0 else 6):leafblade(m,i*2.399,.95-.05*i,.075,.10+.075*i,'#4f9f49' if i%2 else '#66b857',.28)
save('plant',plant,1.25)
def succ(m):
    pot(m,.1,.13,'#e9e2d4')
    for i in range(14 if m.q==0 else 7):a=i*2.399;t=.25+.07*i;m.sph((math.cos(a)*(.02+.006*i),.19-.005*i,math.sin(a)*(.02+.006*i)),(.022,.055,.014),'#7cc28c' if i%3 else '#a5d8a0',LF,n=7,rot=rotm(0,-a+pi/2,0)@rotm(t*.9,0,0))
save('succulent',succ,.3)
def rock(m):
    m.crown([(0,.35,0,.55),(.5,.25,.15,.42),(-.45,.22,-.1,.4),(.05,.2,.45,.36)],'#9a9aa6',.1,k=ST,tris=420,leaves=0,seed=4,noise=.28,melt=.3,lo=.78,hi=1.1);m.sph((-.05,.72,0),(.42,.14,.36),'#79b452',LF,n=12)
save('rock',rock,.95)
def stump(m):
    w=lambda p,y:1+.07*math.cos(p*5)+.03*math.sin(p*9);m.turn([(0,0),(.58,0),(.44,.14),(.40,.5),(.36,.54)],'#8a5a3c',WD,b=.05,n=22,wave=w);m.turn([(.37,.53),(.35,.56),(0,.56)],'#e2b886',WD,b=.01,n=22,wave=w)
    for r in(.12,.22,.3):m.tor((0,.562,0),r,.006,'#c4935f',WD,n=20,m=4)
save('stump',stump,.75)
def mush(m):
    m.turn([(0,0),(.05,0),(.042,.06),(.045,.12)],'#fff3df',FB,b=.01,n=12);m.lathe([(0,.10),(.085,.095),(.112,.108),(.105,.15),(.07,.195),(.03,.213),(0,.216)],'#e8413f',FB,n=16)
    for a,b,r in((0,.5,.02),(1.3,.9,.016),(2.5,.55,.02),(3.7,.95,.018),(4.9,.6,.019),(0,.05,.018)):m.sph((math.sin(b)*.112*math.cos(a),.11+math.cos(b)*.107,math.sin(b)*.112*math.sin(a)),(r,r*.5,r),'#fff8ee',FB,n=8,rot=rotm(0,-a,0)@rotm(0,0,-b))
save('mushroom',mush,.22)
