# Takes the sharp low-poly models and gives them rounded edges and smooth curves.
import sys;sys.path.insert(0,'/home/claude/blend')
from common import *
import json,bmesh,os
def load(id):
    j=json.load(open(f'/root/raw/{id}.json'));P=np.array(j['P'],float).reshape(-1,3);C=np.array(j['C'],float).reshape(-1,3);I=np.array(j['I'],int).reshape(-1,3);L=np.array(j['L'],int);return j,P,C,I,L
HARD=('house','shop','office','tower','container','mill','billboard','fence','ramp','crate','box','books','gift','minicastle','stall','event','bench','table','fridge','washer','vending','chest')
def tris(me):return sum(len(p.vertices)-2 for p in me.polygons)
def setup(name,V,F,FC,FL,pal,key):
    me=bpy.data.meshes.new(name);me.from_pydata(V.tolist(),[],F.tolist());me.update();bm=bmesh.new();bm.from_mesh(me);bm.faces.ensure_lookup_table()
    for i,f in enumerate(bm.faces):
        k=tuple(np.round(FC[i],2))+(int(FL[i]),)
        if k not in key:key[k]=len(pal);pal.append((FC[i],int(FL[i])))
        f.material_index=key[k]
    bmesh.ops.dissolve_degenerate(bm,dist=1e-5,edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
    # keep the side that was visible in the original: thin sheets and open shells must not flip
    bmesh.ops.dissolve_limit(bm,angle_limit=math.radians(1.2),use_dissolve_boundaries=False,verts=bm.verts,edges=bm.edges,delimit={'MATERIAL'})
    an=[math.degrees(e.calc_face_angle(0)) for e in bm.edges if len(e.link_faces)==2];bnd=sum(1 for e in bm.edges if len(e.link_faces)!=2)
    bm.to_mesh(me);bm.free();o=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(o);return o,an,bnd
def grab(o,pal):
    for x in bpy.context.selected_objects:x.select_set(False)
    o.select_set(True);bpy.context.view_layer.objects.active=o;bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50));m=o.modifiers.new('w','WEIGHTED_NORMAL');m.keep_sharp=True;m.weight=80;bpy.ops.object.modifier_apply(modifier='w');me=o.data;me.calc_loop_triangles();n_=len(me.loop_triangles);li=np.empty(n_*3,int);me.loop_triangles.foreach_get('loops',li);vi=np.empty(len(me.loops),int);me.loops.foreach_get('vertex_index',vi);co=np.empty(len(me.vertices)*3);me.vertices.foreach_get('co',co);co=co.reshape(-1,3);no=np.array([c.vector for c in me.corner_normals]);mi=np.empty(n_,int);me.loop_triangles.foreach_get('material_index',mi)
    pc=np.array([p[0] for p in pal]);pl=np.array([p[1] for p in pal]);return co[vi[li]],no[li],np.repeat(pc[mi],3,0),np.repeat(pl[mi],3),n_
def pack(A):
    P,N,C,L=[np.concatenate([a[i] for a in A]) for i in range(4)];return {'P':np.round(P,5).ravel().tolist(),'N':np.round(N,3).ravel().tolist(),'C':np.round(C,3).ravel().tolist(),'L':L.tolist()},sum(a[4] for a in A)
def shells(F,n):
    p=list(range(n))
    def f(a):
        while p[a]!=a:p[a]=p[p[a]];a=p[a]
        return a
    for a,b,c in F:
        x,y,z=f(a),f(b),f(c);p[y]=x;p[f(z)]=x
    r=np.array([f(a) for a in F[:,0]]);return [np.where(r==u)[0] for u in np.unique(r)]
def run(id,cap0=0,cap1=0):
    reset();j,P,C,I,L=load(id);dm=np.array(j['d']);mx=dm.max();md=float(np.cbrt(dm.prod()));hard=id.startswith(HARD)
    cap0=cap0 or(340 if mx<.6 else 520 if mx<1.3 else 1000 if mx<3 else 1900 if mx<7 else 3200);cap1=cap1 or(110 if mx<.6 else 150 if mx<1.3 else 240 if mx<3 else 420 if mx<7 else 800)
    q=np.round(P/(mx*2e-4)).astype(np.int64);_,ix,inv=np.unique(q,axis=0,return_index=True,return_inverse=True);inv=inv.ravel();V=P[ix];F=inv[I];ok=(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])&(F[:,0]!=F[:,2]);F=F[ok];FC=C[I].mean(1)[ok];FL=L[I][ok,0]
    _,u=np.unique(np.sort(F,1),axis=0,return_index=True);u.sort();F=F[u];FC=FC[u];FL=FL[u];pal=[];key={};A0=[];A1=[];raw=len(F);obs=[]
    for si in shells(F,len(V)):
        f=F[si];uq,nf=np.unique(f,return_inverse=True);v=V[uq];nf=nf.reshape(-1,3);sz=v.max(0)-v.min(0);o,an,bnd=setup(id,v,nf,FC[si],FL[si],pal,key);an=np.array(an) if an else np.zeros(1);small=np.sort(sz)[1]
        A1.append((o.copy(),o.data.copy(),len(si)))
        curved=(not hard) and ((an>12)&(an<57)).sum()>=.28*len(an) and len(an)>=12;w=min(.09*small,.035*md+.01);vis=small/mx
        if vis>.03:
            m=o.modifiers.new('b','BEVEL');m.width=w*(1.25 if curved else 1);m.segments=2 if vis>.16 and not curved else 1;m.limit_method='ANGLE';m.angle_limit=math.radians(57 if curved else 24);m.use_clamp_overlap=True
            if curved:
                s=o.modifiers.new('s','SUBSURF');s.levels=1;s.render_levels=1
        obs.append(o)
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();res=[]
    for o in obs:
        e=bpy.data.meshes.new_from_object(o.evaluated_get(dg));o.modifiers.clear();o.data=e;res.append(tris(e))
    tot=sum(res);k=min(1,cap0/tot)
    for o,n in zip(obs,res):
        if k<1 and n>60:decimate(o,max(40,int(n*k)))
        A0.append(grab(o,pal))
    B=[];k=min(1,cap1/max(1,raw))
    for o,me,n in A1:
        o.data=me;bpy.context.scene.collection.objects.link(o)
        if k<1 and n>16:decimate(o,max(12,int(n*k)))
        B.append(grab(o,pal))
    a,n0=pack(A0);b,n1=pack(B);json.dump({'id':id,'l0':a,'l1':b},open(f'/root/round/{id}.json','w'));print(id,raw,tot,'->',n0,n1,flush=True)
if __name__=='__main__':
    L_=sys.argv[1:] if sys.argv[1]!='all' else [f[:-5] for f in sorted(os.listdir('/root/raw'))]
    for a in L_:
        try:run(a)
        except Exception as e:print('FAIL',a,repr(e)[:200])
