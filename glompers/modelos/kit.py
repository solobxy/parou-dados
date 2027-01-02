# A small modelling kit: rounded boxes, turned shapes, tubes, lofts and leafy crowns with exact smooth normals, in two levels of detail.
import numpy as np,math,json
from common import hexc,rotm,smin,ell as sdell
from skimage.measure import marching_cubes
pi=math.pi
PL,WD,PA,GL,ST,LF,FB,RB,ME,VI=range(10) # plastic wood paint glass stone leaf fabric rubber metal vinyl
def norm(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
class M:
    def __init__(s,q):s.q=q;s.T=[];s.C=[];s.K=[];s.N=[];s.limbs=None
    def seg(s,n,lo=5):return max(lo+2,int(round(n*.86))) if s.q==0 else max(lo-1,int(n*.34))
    def add(s,V,F,col,k,limb=0,ang=46,rot=None,at=None,grad=None,N=None,fix=False):
        V=np.asarray(V,float)
        if fix:
            F=np.asarray(F,int);T=V[F]-V.mean(0)
            if np.einsum('ij,ij->i',T[:,0],np.cross(T[:,1],T[:,2])).sum()<0:F=F[:,::-1]
        if rot is not None:V=V@np.asarray(rot).T;N=None if N is None else N@np.asarray(rot).T
        if at is not None:V=V+np.asarray(at,float)
        F=np.asarray(F,int);T=V[F];fn=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);ar=np.linalg.norm(fn,axis=1);ok=ar>1e-12;F=F[ok];T=T[ok];fn=fn[ok];u=norm(fn)
        if N is None: # smooth over soft edges, keep hard ones, big faces win so flat sides stay flat
            n=np.zeros_like(T);ca=math.cos(math.radians(ang));inc=[[] for _ in range(len(V))]
            for i,f in enumerate(F):
                for a in f:inc[a].append(i)
            for i,f in enumerate(F):
                for j,a in enumerate(f):
                    I=np.array(inc[a]);m=u[I]@u[i]>=ca;n[i,j]=fn[I[m]].sum(0)
            n=norm(n)
        else:n=N[F]
        c=hexc(col) if isinstance(col,str) else np.asarray(col);C=np.broadcast_to(c,(len(F),3,3)).copy()
        if grad is not None:C*=grad(T)[...,None]
        s.T.append(T);s.N.append(n);s.C.append(np.clip(C,0,1));s.K.append(np.full((len(F),3),limb+16*(k+1)));return s
    # --- shapes
    def grid(s,P,cu,cv): # P[u][v] points, cu cv closed flags
        P=np.asarray(P);a,b=P.shape[:2];V=P.reshape(-1,3);F=[]
        for i in range(a if cu else a-1):
            for j in range(b if cv else b-1):
                p,q,r,t=i*b+j,((i+1)%a)*b+j,((i+1)%a)*b+(j+1)%b,i*b+(j+1)%b;F+=[[p,q,r],[p,r,t]]
        return V,F
    def sph(s,c,r,col,k=PL,limb=0,n=14,rot=None,grad=None,top=None,bot=None):
        r=np.array(r if hasattr(r,'__len__') else [r]*3,float);n=s.seg(n,6);m=max(3 if s.q==0 else 2+(n>6),n//2+(s.q==0));t0=0 if top is None else top;t1=pi if bot is None else bot;th=np.linspace(t0,t1,m+1);ph=np.linspace(0,2*pi,n,endpoint=False)
        U=np.array([[[math.sin(t)*math.cos(p),math.cos(t),math.sin(t)*math.sin(p)] for p in ph] for t in th]);V,F=s.grid(U,False,True);N=norm(V/r);return s.add(V*r,[f[::-1] for f in F],col,k,limb,rot=rot,at=c,grad=grad,N=N)
    def lathe(s,prof,col,k=PL,n=18,limb=0,rot=None,at=(0,0,0),ang=40,grad=None,wave=None): # prof: list of (radius,height)
        n=s.seg(n,7);ph=np.linspace(0,2*pi,n,endpoint=False);P=[[[r*math.cos(p)*(1 if wave is None else wave(p,y)),y,r*math.sin(p)*(1 if wave is None else wave(p,y))] for p in ph] for r,y in prof];V,F=s.grid(P,False,True);return s.add(V,F,col,k,limb,ang,rot,at,grad,fix=True)
    def turn(s,prof,col,k=PL,b=.02,**o): # like lathe, but the corners get a small rounding
        Q=[];p=[np.array(x,float) for x in prof]
        for i,x in enumerate(p):
            if 0<i<len(p)-1 and x[0]>1e-6:
                a,c=p[i-1]-x,p[i+1]-x;la,lc=np.linalg.norm(a),np.linalg.norm(c)
                if la>1e-9 and lc>1e-9 and (a/la)@(c/lc)>-.86:
                    e=min(b,la*.4,lc*.4);Q+=[x+a/la*e]+([x+(a/la+c/lc)*e*.29] if s.q==0 else [])+[x+c/lc*e];continue
            Q.append(x)
        return s.lathe([tuple(x) for x in Q],col,k,**o)
    def cap(s,a,b,r1,col,k=PL,r2=None,limb=0,n=12):
        a=np.array(a,float);b=np.array(b,float);r2=r1 if r2 is None else r2;d=b-a;L=np.linalg.norm(d);d=d/L;x=norm(np.cross(d,[0,0,1] if abs(d[2])<.9 else [1,0,0]));z=np.cross(x,d);R=np.stack([x,d,z],1);m=3 if s.q==0 else 2
        P=[(r1*math.sin(t),-r1*math.cos(t)) for t in np.linspace(0,pi/2,m+1)]+[(r2*math.cos(t),L+r2*math.sin(t)) for t in np.linspace(0,pi/2,m+1)];return s.lathe(P,col,k,n,limb,R,a,80)
    def tube(s,pts,r,col,k=PL,n=8,limb=0,caps=True):
        p=[np.array(x,float) for x in pts];n=s.seg(n,5);R=r if hasattr(r,'__len__') else [r]*len(p);rings=[];x=None
        for i in range(len(p)):
            d=norm(p[min(i+1,len(p)-1)]-p[max(i-1,0)]);x=norm(np.cross(d,[0,0,1] if abs(d[2])<.9 else [1,0,0])) if x is None else norm(x-d*(x@d));z=np.cross(x,d);rings.append([p[i]+(x*math.cos(t)+z*math.sin(t))*R[i] for t in np.linspace(0,2*pi,n,endpoint=False)])
        if caps:rings=[[p[0]]*n]+rings+[[p[-1]]*n]
        V,F=s.grid(rings,False,True);return s.add(V,F,col,k,limb,50)
    def tor(s,c,R,r,col,k=PL,n=18,m=8,rot=None,arc=(0,2*pi),limb=0):
        n=s.seg(n,9);m=s.seg(m,6);full=arc[1]-arc[0]>6.28;T=np.linspace(*arc,n,endpoint=not full);P=[[[math.cos(t)*(R+r*math.cos(u)),r*math.sin(u),math.sin(t)*(R+r*math.cos(u))] for u in np.linspace(0,2*pi,m,endpoint=False)] for t in T];V,F=s.grid(P,full,True);return s.add(V,F,col,k,limb,70,rot,c)
    def loft(s,rings,col,k=PL,limb=0,rot=None,at=(0,0,0),ang=40,cn=2,grad=None): # rings: (y,cx,cz,hx,hz,corner radius)
        cn=cn if s.q==0 else 1;G=[]
        def ring(y,cx,cz,hx,hz,r):
            r=min(r,hx*.999,hz*.999);o=[]
            for sx,sz,t0 in((1,1,0),(-1,1,pi/2),(-1,-1,pi),(1,-1,1.5*pi)):
                for t in np.linspace(t0,t0+pi/2,cn+1):o.append([cx+sx*(hx-r)+r*math.cos(t),y,cz+sz*(hz-r)+r*math.sin(t)])
            return o
        for q in rings:G.append(ring(*q))
        n=len(G[0]);a=[[rings[0][1],rings[0][0],rings[0][2]]]*n;b=[[rings[-1][1],rings[-1][0],rings[-1][2]]]*n;V,F=s.grid([a]+G+[b],False,True);return s.add(V,F,col,k,limb,ang,rot,at,grad,fix=True)
    def box(s,c,h,col,k=PL,r=.04,limb=0,rot=None,grad=None,soft=False,flat=False): # c centre, h half sizes
        x,y,z=h;r=min(r,x*.9,y*.9,z*.9)
        if flat or s.q or r<.42*min(x,z) or max(h)<.5 and r<.11 and not soft: # light version: flat sides, one rounded edge
            if flat or s.q and r<.3*min(h):
                V=[];F=[];N=[]
                for a in range(3):
                    for g in(1,-1):
                        n=np.zeros(3);n[a]=g;u=np.roll([1,0,0],a+1).astype(float);v=np.cross(n,u);b=len(V)
                        for p,q in((-1,-1),(1,-1),(1,1),(-1,1)):V.append((n+u*p+v*q)*[x,y,z]);N.append(n)
                        F+=[[b,b+1,b+2],[b,b+2,b+3]]
                return s.add(V,F,col,k,limb,rot=rot,at=c,grad=grad,N=np.array(N))
            H=np.array([x,y,z]);b=r*.72;V=[];N=[];ix={}
            for sx in(1,-1):
                for sy in(1,-1):
                    for sz in(1,-1):
                        for a in range(3):
                            q=(H-b)*[sx,sy,sz];q[a]=H[a]*[sx,sy,sz][a];n=np.array([sx,sy,sz],float)*.10;n[a]=[sx,sy,sz][a];ix[sx,sy,sz,a]=len(V);V.append(q);N.append(norm(n))
            F=[]
            def quad(a,b,c,d):F.extend([[a,b,c],[a,c,d]])
            for g in(1,-1):
                quad(*[ix[g,p,q,0] for p,q in((1,1),(1,-1),(-1,-1),(-1,1))]);quad(*[ix[p,g,q,1] for p,q in((1,1),(1,-1),(-1,-1),(-1,1))]);quad(*[ix[p,q,g,2] for p,q in((1,1),(1,-1),(-1,-1),(-1,1))])
                for w in(1,-1):
                    quad(ix[g,w,1,0],ix[g,w,-1,0],ix[g,w,-1,1],ix[g,w,1,1]);quad(ix[g,1,w,0],ix[g,-1,w,0],ix[g,-1,w,2],ix[g,1,w,2]);quad(ix[1,g,w,1],ix[-1,g,w,1],ix[-1,g,w,2],ix[1,g,w,2])
                    for t in(1,-1):F.append([ix[g,w,t,0],ix[g,w,t,1],ix[g,w,t,2]])
            V=np.array(V);N=np.array(N);F=np.array(F);T=V[F];bad=np.einsum('ij,ij->i',np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),N[F].sum(1))<0;F[bad]=F[bad][:,::-1]
            return s.add(V,F,col,k,limb,rot=rot,at=c,grad=grad,N=N)
        e=r*.3;R=[(-y,0,0,x-r,z-r,r*.6),(-y+e,0,0,x-e,z-e,r),(-y+r,0,0,x,z,r),(y-r,0,0,x,z,r),(y-e,0,0,x-e,z-e,r),(y,0,0,x-r,z-r,r*.6)]
        if s.q:R=[(-y,0,0,x-r*.6,z-r*.6,r*.5),(-y+r*.6,0,0,x,z,r),(y-r*.6,0,0,x,z,r),(y,0,0,x-r*.6,z-r*.6,r*.5)]
        return s.loft(R,col,k,limb,rot,c,grad=grad)
    def crown(s,puffs,col,res,k=LF,tris=900,leaves=160,leaf=.16,seed=1,noise=.05,melt=.12,lo=.72,hi=1.12):
        """leafy crown: melted puffs with a bumpy skin, lighter on top, and loose leaves sticking out of it"""
        import bpy
        from common import obj,decimate,reset
        rg=np.random.default_rng(seed);P0=np.array([p[:3] for p in puffs]);R0=np.array([p[3] for p in puffs]);mn=(P0-R0[:,None]).min(0)-res*3;mx=(P0+R0[:,None]).max(0)+res*3;res_=res*(1 if s.q==0 else 1.6)
        ax=[np.arange(mn[i],mx[i]+res_,res_) for i in range(3)];G=np.stack(np.meshgrid(*ax,indexing='ij'),-1);X=G.reshape(-1,3);d=None;f=6.28/max(R0.mean(),1e-3)
        for c,r in zip(P0,R0):
            v=np.linalg.norm((X-c)*[1,1.12,1],axis=1)-r;d=v if d is None else smin(d,v,melt*r)
        d-=noise*R0.mean()*(np.sin(X[:,0]*f*.9+1)*np.sin(X[:,1]*f*1.1+2)*np.sin(X[:,2]*f+.5)+.5*np.sin(X[:,0]*f*2.1)*np.sin(X[:,1]*f*1.9+1)*np.sin(X[:,2]*f*2.3))
        V,F,_,_=marching_cubes(d.reshape(G.shape[:3]),0,spacing=(res_,)*3);V=V+mn;F=F[:,::-1];reset();o=obj('c',V,F,np.ones((len(V),3)),np.zeros(len(V)));decimate(o,tris if s.q==0 else max(90,tris//6));me=o.data;me.calc_loop_triangles();V=np.array([v.co[:] for v in me.vertices]);F=np.array([t.vertices[:] for t in me.loop_triangles])
        T=V[F];
        if ((np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])*(T.mean(1)-V.mean(0))).sum(1)>0).mean()<.5:F=F[:,::-1]
        y0,y1=V[:,1].min(),V[:,1].max();gr=lambda T:lo+(hi-lo)*np.clip((T[...,1]-y0)/(y1-y0),0,1)**.9
        s.add(V,F,col,k,0,120,grad=gr)
        if s.q==0 and leaves:
            T=V[F];n=norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]));ar=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1);I=rg.choice(len(F),leaves,p=ar/ar.sum());w=rg.dirichlet([1,1,1],leaves);c=(T[I]*w[...,None]).sum(1);N=n[I];LV=[];LFc=[];LN=[];cc=[]
            for i in range(leaves):
                t=norm(np.cross(N[i],rg.normal(size=3)));b=np.cross(N[i],t);a=norm(t*.8+N[i]*rg.uniform(.25,.8));l=leaf*rg.uniform(.7,1.25);p=c[i]-N[i]*leaf*.12;m=p+a*l*.5+N[i]*l*.06;j=len(LV);LV+=[p,m+b*l*.27,p+a*l,m-b*l*.27];LN+=[N[i]]*4;LFc+=[[j,j+1,j+2],[j,j+2,j+3]]
            jit=rg.uniform(.86,1.22,leaves).repeat(2);g2=lambda T:gr(T)*np.repeat(jit[:,None],3,1);V2=np.array(LV);F2=np.array(LFc);s.add(V2,np.concatenate([F2]),col,k,0,N=np.array(LN),grad=g2)
        return s
    def out(s):
        T=np.concatenate(s.T);return {'P':np.round(T,5).ravel().tolist(),'N':np.round(np.concatenate(s.N),3).ravel().tolist(),'C':np.round(np.concatenate(s.C),3).ravel().tolist(),'L':np.concatenate(s.K).ravel().tolist()},len(T)
def save(id,fn,fit,axis=1,limbs=None):
    """fit: real size in metres along axis"""
    o={'id':id};n=[]
    for q,k in((0,'l0'),(1,'l1')):
        m=M(q);fn(m);T=np.concatenate(m.T);sc=fit/(T[...,axis].max()-T[...,axis].min()) if q==0 else sc;m.T=[t*sc for t in m.T];o[k],c=m.out();n.append(c);L=m.limbs or limbs
    if L:o['limbs']=[None if l is None else [round(x*sc,4) for x in l] for l in L]
    json.dump(o,open(f'/root/new/{id}.json','w'));print(id,n,flush=True)
