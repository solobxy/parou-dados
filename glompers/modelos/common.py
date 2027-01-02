# Shared Blender helpers: smooth organic shapes from distance fields, rounded edges, clean export with colours.
import bpy,numpy as np,math
from skimage.measure import marching_cubes
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def hexc(h):
    h=h.lstrip('#');return np.array([int(h[i:i+2],16)/255 for i in(0,2,4)])
def rotm(rx=0,ry=0,rz=0):
    cx,sx,cy,sy,cz,sz=math.cos(rx),math.sin(rx),math.cos(ry),math.sin(ry),math.cos(rz),math.sin(rz)
    return np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])@np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])@np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])
# every part: (distance function, colour, limb, blend)
def ell(c,r,rot=None):
    c=np.array(c,float);r=np.array(r if hasattr(r,'__len__') else[r]*3,float)
    def f(P):
        q=P-c
        if rot is not None:q=q@rot
        k0=np.linalg.norm(q/r,axis=1);k1=np.linalg.norm(q/(r*r),axis=1);return np.where(k1>1e-9,k0*(k0-1)/np.maximum(k1,1e-9),-r.min())
    f.b=(c-r.max(),c+r.max());return f
def cap(a,b,r1,r2=None):
    a=np.array(a,float);b=np.array(b,float);r2=r1 if r2 is None else r2
    def f(P):
        ab=b-a;t=np.clip(((P-a)@ab)/(ab@ab),0,1);return np.linalg.norm(P-a-t[:,None]*ab,axis=1)-(r1+(r2-r1)*t)
    m=max(r1,r2);f.b=(np.minimum(a,b)-m,np.maximum(a,b)+m);return f
def rbox(c,h,r,rot=None):
    c=np.array(c,float);h=np.array(h,float)
    def f(P):
        q=P-c
        if rot is not None:q=q@rot
        q=np.abs(q)-(h-r);return np.linalg.norm(np.maximum(q,0),axis=1)+np.minimum(q.max(axis=1),0)-r
    m=np.linalg.norm(h);f.b=(c-m,c+m);return f
def cyl(c,r,h,rd=.02,rot=None):
    c=np.array(c,float)
    def f(P):
        q=P-c
        if rot is not None:q=q@rot
        d=np.stack([np.hypot(q[:,0],q[:,2])-(r-rd),np.abs(q[:,1])-(h-rd)],1);return np.minimum(d.max(axis=1),0)+np.linalg.norm(np.maximum(d,0),axis=1)-rd
    m=math.hypot(r,h);f.b=(c-m,c+m);return f
def tor(c,R,r,rot=None,flat=1):
    c=np.array(c,float)
    def f(P):
        q=P-c
        if rot is not None:q=q@rot
        return np.hypot(np.hypot(q[:,0],q[:,2])-R,q[:,1]*flat)-r
    m=R+r;f.b=(c-m,c+m);return f
def inter(f,g):
    h=lambda P:np.maximum(f(P),g(P));h.b=f.b;return h
def sub(f,g):
    h=lambda P:np.maximum(f(P),-g(P));h.b=f.b;return h
def smin(a,b,k):
    if k<=0:return np.minimum(a,b)
    h=np.clip(.5+.5*(b-a)/k,0,1);return b+(a-b)*h-k*h*(1-h)
def mesh(groups,res):
    """groups: list of lists of parts; the parts of a group melt together, groups stay separate shells. Returns V,F,C,L"""
    VV,FF,CC,LL=[],[],[],[];n=0
    for parts in groups:
        lo=np.min([p[0].b[0] for p in parts],axis=0)-res*3;hi=np.max([p[0].b[1] for p in parts],axis=0)+res*3
        ax=[np.arange(lo[i],hi[i]+res,res) for i in range(3)];G=np.stack(np.meshgrid(*ax,indexing='ij'),-1);S=G.shape[:3];P=G.reshape(-1,3)
        d=None
        for f,c,l,k in parts:
            v=f(P);d=v if d is None else smin(d,v,k)
        d=d.reshape(S)
        if d.min()>0 or d.max()<0:continue
        V,F,_,_=marching_cubes(d,0,spacing=(res,)*3);V=V+lo
        # colour and limb of the nearest part, with a crisp border
        D=np.stack([f(V) for f,*_ in parts],1);i=D.argmin(1);C=np.array([p[1] for p in parts])[i];L=np.array([p[2] for p in parts])[i]
        VV.append(V);FF.append(F[:,::-1]+n);CC.append(C);LL.append(L);n+=len(V)
    return np.concatenate(VV),np.concatenate(FF),np.concatenate(CC),np.concatenate(LL)
def obj(name,V,F,C,L,mat=None):
    me=bpy.data.meshes.new(name);me.from_pydata(V.tolist(),[],F.tolist());me.update()
    a=me.color_attributes.new('Col','FLOAT_COLOR','POINT');a.data.foreach_set('color',np.concatenate([C,np.ones((len(C),1))],1).astype(np.float32).ravel())
    b=me.attributes.new('limb','INT','POINT');b.data.foreach_set('value',L.astype(np.int32))
    o=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(o);return o
def decimate(o,tris):
    me=o.data;n=sum(len(p.vertices)-2 for p in me.polygons)
    if n<=tris:return
    m=o.modifiers.new('d','DECIMATE');m.ratio=tris/n;bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.modifier_apply(modifier='d')
