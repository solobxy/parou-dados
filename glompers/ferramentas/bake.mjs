import {NodeIO} from '@gltf-transform/core';import {ALL_EXTENSIONS} from '@gltf-transform/extensions';
import {MeshoptSimplifier as S} from 'meshoptimizer';import sharp from 'sharp';import fs from 'fs';import * as THREE from 'three';
import cat from './catalog.mjs';import {MeshBVH} from 'three-mesh-bvh';
const KIT='/root/assets/ichthys2k_brett-und-blatt-kenney/kits/';
await S.ready;
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS),A='/root/assets/mintdotgg_free-low-poly-models/glb/';
const lin2s=c=>c<=.0031308?c*12.92:1.055*Math.pow(c,1/2.4)-.055;
const hsl=new THREE.Color();
function grade(r,g,b,o){ // r,g,b sRGB 0..1
  hsl.setRGB(r,g,b,THREE.LinearSRGBColorSpace);const h={};hsl.getHSL(h);
  let H=h.h*360,Sx=h.s,L=h.l;
  if(o.hue){const[f,t]=o.hue;let d=((H-f+540)%360)-180;if(Math.abs(d)<38&&Sx>.14){H=(t+d*.35+360)%360;Sx=Math.min(1,Sx*1.15+.06)}}
  if(o.wall&&L>.8&&Sx<.5){const w=new THREE.Color(o.wall);const q=new THREE.Color().setHex(parseInt(o.wall.slice(1),16),THREE.LinearSRGBColorSpace);return[q.r*(.55+.45*L),q.g*(.55+.45*L),q.b*(.55+.45*L)]}
  if(H>8&&H<44&&Sx>.3){Sx*=L>.62?.80:.84;if(L>.6)L=Math.min(.93,L*1.035)}           // skin, sand and wood: less orange
  else if(o.mat==='leaf'&&H>75&&H<175){H=H>140?132+(H-140)*.25:92+(H-75)*.45;Sx=Math.min(.62,Sx*.95);L*=.98} // leaves: one family of greens
  else if(Sx>.2)Sx=Math.min(1,Sx*1.10);
  hsl.setHSL(H/360,Sx,L,THREE.LinearSRGBColorSpace);return[hsl.r,hsl.g,hsl.b]}
const limbOf=n=>{n=(n||'').toLowerCase();if(/leg/.test(n)){const back=/back/.test(n);const l=/left/.test(n);return (l!==back)?1:2}if(/arm/.test(n))return /left/.test(n)?3:4;if(/head/.test(n))return 5;return 0};
const buf=[];let off=0;const put=ta=>{const b=Buffer.from(ta.buffer,ta.byteOffset,ta.byteLength);const pad=(4-b.length%4)%4;const o=off;buf.push(b,Buffer.alloc(pad));off+=b.length+pad;return o};
const out=[];let tv=0,t0=0,t1=0;
for(const c of cat){
  const opt={};for(const s of (c.opt||'').split(',')){if(s.startsWith('hue:'))opt.hue=s.slice(4).split('>').map(Number);if(s.startsWith('wall:'))opt.wall=s.slice(5);if(s.startsWith('sc:'))opt.sc=s.slice(3).split(':').map(Number)}opt.mat=c.mat;
  const doc=await io.read(c.src.startsWith('KIT:')?KIT+c.src.slice(4)+'.glb':A+c.src+'.glb');const root=doc.getRoot();
  const tex=new Map();for(const t of root.listTextures()){const{data,info}=await sharp(Buffer.from(t.getImage())).ensureAlpha().raw().toBuffer({resolveWithObject:true});tex.set(t,{data,w:info.width,h:info.height})}
  const P=[],N=[],C=[],L=[],I=[];const piv={};
  const mat=n=>new THREE.Matrix4().fromArray(n.getWorldMatrix());
  for(const n of root.listNodes()){const l=limbOf(n.getName());if(l&&!/mesh/.test(n.getName())){const p=new THREE.Vector3().setFromMatrixPosition(mat(n));(piv[l]||=[]).push(p)}}
  for(const n of root.listNodes()){const m=n.getMesh();if(!m)continue;
    let W=mat(n);const skin=n.getSkin();let jm=null,jl=null;
    if(skin){const js=skin.listJoints();const ib=skin.getInverseBindMatrices();jm=js.map((j,i)=>mat(j).multiply(new THREE.Matrix4().fromArray(ib.getElement(i,[]))));jl=js.map(j=>limbOf(j.getName()))}
    const nl=limbOf(n.getName());
    for(const p of m.listPrimitives()){
      const pos=p.getAttribute('POSITION'),nor=p.getAttribute('NORMAL'),uv=p.getAttribute('TEXCOORD_0'),ja=p.getAttribute('JOINTS_0'),wa=p.getAttribute('WEIGHTS_0'),ca=p.getAttribute('COLOR_0');
      const mt=p.getMaterial();const bf=mt?mt.getBaseColorFactor():[1,1,1,1];const bt=mt&&mt.getBaseColorTexture();const ti=bt&&tex.get(bt);
      const base=P.length/3;const v=new THREE.Vector3(),q=new THREE.Vector3(),e=[];
      const NM=new THREE.Matrix3().getNormalMatrix(W);
      for(let i=0;i<pos.getCount();i++){
        v.fromArray(pos.getElement(i,e));q.fromArray(nor?nor.getElement(i,e):[0,1,0]);let lb=nl;
        if(jm){const j=ja.getElement(i,[]),w=wa.getElement(i,[]);let b=0;for(let k=1;k<4;k++)if(w[k]>w[b])b=k;const M=jm[j[b]];v.applyMatrix4(M);q.applyMatrix3(new THREE.Matrix3().getNormalMatrix(M)).normalize();lb=jl[j[b]]}
        else{v.applyMatrix4(W);q.applyMatrix3(NM).normalize()}
        P.push(v.x,v.y,v.z);N.push(q.x,q.y,q.z);L.push(lb);
        let r=lin2s(bf[0]),g=lin2s(bf[1]),b=lin2s(bf[2]);
        if(ti&&uv){const u=uv.getElement(i,e);const x=Math.min(ti.w-1,Math.max(0,Math.floor((u[0]-Math.floor(u[0]))*ti.w))),y=Math.min(ti.h-1,Math.max(0,Math.floor((u[1]-Math.floor(u[1]))*ti.h)));const o=(y*ti.w+x)*4;r*=ti.data[o]/255;g*=ti.data[o+1]/255;b*=ti.data[o+2]/255}
        if(ca){const k=ca.getElement(i,[]);r*=lin2s(k[0]);g*=lin2s(k[1]);b*=lin2s(k[2])}
        C.push(...grade(r,g,b,opt))}
      const ix=p.getIndices();if(ix)for(let i=0;i<ix.getCount();i++)I.push(base+ix.getScalar(i));else for(let i=0;i<pos.getCount();i++)I.push(base+i);
      if(W.determinant()<0)for(let i=I.length-(ix?ix.getCount():pos.getCount());i<I.length;i+=3){const t=I[i];I[i]=I[i+1];I[i+1]=t}
    }}
  // scale, recentre x/z on bbox, floor at 0
  const mn=[1e9,1e9,1e9],mx=[-1e9,-1e9,-1e9];for(let i=0;i<P.length;i++){mn[i%3]=Math.min(mn[i%3],P[i]);mx[i%3]=Math.max(mx[i%3],P[i])}
  const ox=(mn[0]+mx[0])/2,oz=(mn[2]+mx[2])/2,oy=mn[1];
  for(let i=0;i<P.length;i+=3){P[i]=(P[i]-ox)*c.k;P[i+1]=(P[i+1]-oy)*c.k;P[i+2]=(P[i+2]-oz)*c.k}
  if(opt.sc)for(let i=0;i<P.length;i+=3){for(let a=0;a<3;a++){P[i+a]*=opt.sc[a];N[i+a]/=opt.sc[a]}const l=Math.hypot(N[i],N[i+1],N[i+2])||1;N[i]/=l;N[i+1]/=l;N[i+2]/=l}
  const dims=[0,1,2].map(i=>(mx[i]-mn[i])*c.k*(opt.sc?opt.sc[i]:1));
  const limbs=[];for(const l in piv){const a=piv[l];const p=a.reduce((s,x)=>s.add(x),new THREE.Vector3()).multiplyScalar(1/a.length);limbs[l]=[(l<3&&a.length>1?0:(p.x-ox))*c.k,(p.y-oy)*c.k,(a.length>1?0:(p.z-oz))*c.k]}
  if(process.env.RAW){fs.mkdirSync('/root/raw',{recursive:true});const f=x=>Math.round(x*1e5)/1e5;fs.writeFileSync('/root/raw/'+c.id+'.json',JSON.stringify({id:c.id,mat:c.mat,P:P.map(f),C:C.map(f),L,I,d:dims,limbs}));continue}
  let rd=null;for(const d of['/root/new/','/root/round/'])if(!rd&&!process.env.OLD&&fs.existsSync(d+c.id+'.json'))rd=JSON.parse(fs.readFileSync(d+c.id+'.json'));
  let N0=0;if(rd){for(const a of[P,N,C,L,I])a.length=0;for(const k of['l0','l1']){const q=rd[k];for(let i=0;i<q.P.length;i++){P.push(q.P[i]);N.push(q.N[i]);C.push(q.C[i])}for(const l of q.L)L.push(l);if(k==='l0')N0=q.L.length}for(let i=0;i<L.length;i++)I.push(i);if(rd.limbs){limbs.length=0;rd.limbs.forEach((l,i)=>{if(l)limbs[i]=l})}
    for(let a=0;a<3;a++){let lo=1e9,hi=-1e9;for(let i=a;i<P.length;i+=3){lo=Math.min(lo,P[i]);hi=Math.max(hi,P[i])}const k=a===1?lo:(lo+hi)/2;for(let i=a;i<P.length;i+=3)P[i]-=k;dims[a]=hi-lo;for(const l of limbs)if(l)l[a]-=k}}
  // trunk footprint for 't' colliders
  let tr=0;if(c.col=='t'){let a=[];for(let i=0;i<P.length;i+=3)if(P[i+1]<dims[1]*.22&&P[i+1]>dims[1]*.04)a.push(Math.hypot(P[i],P[i+2]));if(!a.length)for(let i=0;i<P.length;i+=3)if(P[i+1]<dims[1]*.3)a.push(Math.hypot(P[i],P[i+2]));a.sort((x,y)=>x-y);tr=a.length?a[Math.floor(a.length*.8)]:dims[0]*.15;tr=Math.min(tr,Math.min(dims[0],dims[2])*.5)}
  // weld
  const key=new Map(),rm=[],wp=[],wn=[],wc=[],wl=[];const qz=Math.max(...dims)/4096;
  for(let i=0;i<P.length/3;i++){const k=[0,1,2].map(a=>Math.round(P[i*3+a]/qz)).join()+'|'+[0,1,2].map(a=>Math.round(N[i*3+a]*(rd?40:12))).join()+'|'+[0,1,2].map(a=>Math.round(C[i*3+a]*40)).join()+'|'+L[i];
    let j=key.get(k);if(j===undefined){j=wp.length/3;key.set(k,j);for(let a=0;a<3;a++){wp.push(P[i*3+a]);wn.push(N[i*3+a]);wc.push(C[i*3+a])}wl.push(L[i])}rm.push(j)}
  const dg=x=>x.filter((v,i)=>{const t=i-i%3;return x[t]!==x[t+1]&&x[t]!==x[t+2]&&x[t+1]!==x[t+2]});const all=new Uint32Array(I.map(i=>rm[i]));let idx=dg(rd?all.subarray(0,N0):all);
  const wpF=new Float32Array(wp),attr=new Float32Array(wl.length*7);for(let i=0;i<wl.length;i++){attr.set([wn[i*3],wn[i*3+1],wn[i*3+2],wc[i*3]*2,wc[i*3+1]*2,wc[i*3+2]*2,wl[i]],i*7)}
  const big=Math.max(...dims);const isChar=/^(p\d|c_|machine)/.test(c.id);
  const goal=isChar?700:big<.6?190:big<1.3?280:big<3?420:big<7?800:1150;
  const simp=(ix,tris,err)=>{if(ix.length/3<=tris)return ix;const[r]=S.simplifyWithAttributes(ix,wpF,3,attr,7,[.35,.35,.35,2,2,2,4],null,Math.floor(tris)*3,err,[]);return r};
  let lod0=rd?idx:simp(idx,goal,.035);if(!rd&&lod0.length/3>goal*1.5){const[q]=S.simplifyWithAttributes(idx,wpF,3,attr,7,[.1,.1,.1,.5,.5,.5,2],null,Math.floor(goal*1.3)*3,.08,[]);if(q.length<lod0.length)lod0=q}
  const n0=lod0.length/3;let lod1=rd?dg(all.subarray(N0)):n0<=210?lod0:(()=>{const g=big>=7?Math.max(430,n0*.45):isChar?330:Math.max(120,n0*.4);const[r]=S.simplifyWithAttributes(lod0,wpF,3,attr,7,[.3,.3,.3,3,3,3,4],null,Math.floor(Math.min(g,n0))*3,big>=7?.03:.06,[]);if(r.length/3<n0*.7)return r;const[q]=S.simplifyWithAttributes(lod0,wpF,3,attr,7,[.06,.06,.06,.35,.35,.35,1],null,Math.floor(Math.min(g*1.1,n0))*3,.12,[]);if(q.length/3<n0*.85)return q;if(r.length/3<n0*.85)return r;if(n0<1200)return lod0;const[z]=S.simplifySloppy(lod0,wpF,3,null,Math.floor(n0*.32)*3,.08);return z.length>60?z:lod0})();
  const car=/^(sedan|taxi|police|hatch|wagoncar|compact|carp|carg|van|ambulance|firetruck|garbage|pickup|monster|bus|schoolbus|yacht)$/.test(c.id),house=/^(house|shop|office|tower)/.test(c.id);
  const cls=(r,g,b)=>{hsl.setRGB(r,g,b,THREE.LinearSRGBColorSpace);const h={};hsl.getHSL(h);const H=h.h*360,S=h.s,L=h.l,blue=H>185&&H<265;
    if(car)return L<.24?7:blue&&S<.45&&L<.72&&L>.3?(c.id==='compact'||c.id==='wagoncar'&&S>.25?2:3):S<.12&&L<.5?7:2;
    if(house)return blue&&S>.16&&L>.3&&L<.78&&!(/shopc|houseb/.test(c.id)&&S>.35)?3:4;
    switch(c.mat){case'wood':return H>8&&H<50&&S>.15?1:S<.18?8:0;case'metal':return S<.22&&L>.25?8:L<.22?7:2;case'glass':return 2;case'stone':return 4;case'leaf':return H>8&&H<46&&L<.62?1:5;case'soft':return 6;case'plastic':return L<.2?7:0;case'human':return 9;case'animal':return 9}return 0};
  // soft contact shading, traced once here so the phone does not have to
  const used=new Set([...lod0,...lod1]),AO=new Float32Array(wl.length).fill(1);{const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(wpF.slice(),3));g.setIndex(new THREE.BufferAttribute(new Uint32Array(lod0),1));const bvh=new MeshBVH(g),ray=new THREE.Ray(),n=new THREE.Vector3(),o=new THREE.Vector3(),d=new THREE.Vector3(),far=Math.min(Math.max(...dims)*.45,3.2),K=56;
    for(const i of used){n.set(wn[i*3],wn[i*3+1],wn[i*3+2]);o.set(wp[i*3],wp[i*3+1],wp[i*3+2]).addScaledVector(n,far*.012+.0005);let occ=0,w=0;for(let k=0;k<K;k++){const z=1-2*(k+.5)/K,a=k*2.39996,q=Math.sqrt(1-z*z);d.set(q*Math.cos(a),z,q*Math.sin(a));const c0=d.dot(n);if(c0<=.02)continue;w+=c0;ray.origin.copy(o);ray.direction.copy(d);const h=bvh.raycastFirst(ray,THREE.DoubleSide);let t=h?h.distance:1e9;if(d.y<-.02&&!isChar)t=Math.min(t,Math.max(0,o.y)/-d.y*1.25);if(t<far)occ+=c0*(1-t/far)}AO[i]=Math.pow(Math.max(.12,1-occ/Math.max(w,1e-3)),1.15)}}
  const pack=ix=>{const m=new Map(),v=[];const ni=new Uint16Array(ix.length);ix.forEach((i,k)=>{let j=m.get(i);if(j===undefined){j=v.length;m.set(i,j);v.push(i)}ni[k]=j});
    const p=new Uint16Array(v.length*3),n=new Int8Array(v.length*4),cc=new Uint8Array(v.length*4);
    v.forEach((i,k)=>{p[k*3]=Math.round((wp[i*3]/dims[0]+.5)*65535)||0;p[k*3+1]=Math.round(wp[i*3+1]/dims[1]*65535)||0;p[k*3+2]=Math.round((wp[i*3+2]/dims[2]+.5)*65535)||0;
      for(let a=0;a<3;a++){n[k*4+a]=Math.round(wn[i*3+a]*127);cc[k*4+a]=Math.max(0,Math.min(255,Math.round(wc[i*3+a]*255)))}n[k*4+3]=wl[i]&15;cc[k*4+3]=(wl[i]>15?(wl[i]>>4)-1:cls(wc[i*3],wc[i*3+1],wc[i*3+2]))*16+Math.round(AO[i]*15)});
    tv+=v.length;return[v.length,put(p),put(n),put(cc),ix.length,put(ni)]};
  const l0=pack(lod0),l1=pack(lod1);t0+=lod0.length/3;t1+=lod1.length/3;
  const cb=Math.cbrt(dims[0]*dims[1]*dims[2]);const s=.5*Math.max(...dims)+.5*cb;
  out.push({id:c.id,name:c.name,mat:c.mat,col:c.col,d:dims.map(x=>+x.toFixed(3)),s:+s.toFixed(3),tr:+tr.toFixed(3),limbs:limbs.length?Array.from({length:6},(_,i)=>limbs[i]?limbs[i].map(x=>+x.toFixed(3)):[0,0,0]):undefined,l0,l1});
}
if(process.env.RAW)process.exit(0);
fs.mkdirSync('/home/claude/game/data',{recursive:true});
fs.writeFileSync('/home/claude/game/data/models.bin',Buffer.concat(buf));
fs.writeFileSync('/home/claude/game/js/types.js','// Every object in the game: real size, sound material, collider and where its mesh sits in models.bin. Made by bake.mjs.\nexport const TYPES=[\n'+out.map(o=>JSON.stringify(o)).join(',\n')+'\n];\n');
console.log(out.length,'types, verts',tv,'lod0 tris',t0,'lod1 tris',t1,'bin',(off/1024).toFixed(0)+'KB');
const sr=out.filter(o=>o.col!='n').sort((a,b)=>a.s-b.s);console.log(sr.map(o=>o.id+':'+(o.s/.62).toFixed(2)).join(' '));
console.log('heavy lod1',out.filter(o=>o.l1[4]/3>260).map(o=>o.id+':'+o.l0[4]/3+'/'+o.l1[4]/3).join(' '));
