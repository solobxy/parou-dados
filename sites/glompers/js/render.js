// Everything you see: town, balls, capsules, characters, water, trails, particles and the camera.
import * as THREE from 'three';
import {PACK} from './pack.js';
import {ENV} from './env.js';
import {TYPES} from './types.js';
import {TI,H,HN,HS,HO,height,coast,grassy} from './world.js';
import {uni,objMat,groundMat,skyMat,waterMat,capMat,blobMat,partMat,trailMat,Grass,Post,beam,stageMat} from './fx.js';
import {rot,SPD} from './sim.js';
import {CAPS} from './items.js';
import {Fx} from './vfx.js';
const V=new THREE.Vector3(),Q=new THREE.Quaternion(),Q2=new THREE.Quaternion(),Y=new THREE.Vector3(0,1,0),T3=[0,0,0];
const clamp=(v,a,b)=>v<a?a:v>b?b:v,lerp=(a,b,t)=>a+(b-a)*t;
// what each quality level draws: fx 0 plain, 1 reflections, 2 reflections and surface relief
export const TIERS=[{pr:1,shadow:0,fx:0,env:0,grass:0,cull:.011,lod:.2,stuck:60,far:180},{pr:1.3,shadow:1024,sr:.8,half:true,fx:1,env:64,grass:900,cull:.009,lod:.15,stuck:84,far:230},{pr:1.6,shadow:1536,sr:1,fx:2,env:128,grass:1300,cull:.0065,lod:.13,stuck:110,far:310},{pr:2,shadow:2048,sr:1.15,fx:2,env:128,grass:2600,post:true,cull:.005,lod:.09,stuck:110,far:380}];

// ---------- models
export const bytes=t=>{const s=atob(JSON.parse(t).b64),n=s.length,a=new Uint8Array(n);for(let i=0;i<n;i++)a[i]=s.charCodeAt(i);return a.buffer};
async function grab(url,tot,onp){const r=await fetch(url);if(!r.ok)throw Error(url+' '+r.status);if(!r.body||!r.body.getReader)return new Uint8Array(await r.arrayBuffer());const rd=r.body.getReader(),a=[];let n=0;for(;;){const{done,value}=await rd.read();if(done)break;a.push(value);n+=value.length;onp&&onp(Math.min(1,n/tot))}const b=new Uint8Array(n);let o=0;for(const c of a){b.set(c,o);o+=c.length}return b}
const unzip=async z=>typeof DecompressionStream==='undefined'?(await import('../lib/inflate.js')).unzlibSync(z):new Uint8Array(await new Response(new Blob([z]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer());
// the models travel packed (2 MB instead of 9): undo the differences and put every stream back where it belongs
function unpack(u){const V=PACK.verts,I=PACK.index,buf=new ArrayBuffer(PACK.full),dz=(o,n,i)=>{const k=u[o+i]|u[o+n+i]<<8;return k>>>1^-(k&1)};const oP=[0,V*2,V*4],oN=V*6,oC=oN+V*4,oI=oC+V*4;let v0=0,i0=0;
  for(const t of TYPES)for(const[vc,p,n,c,ic,ix]of[t.l0,t.l1]){const P=new Uint16Array(buf,p,vc*3),N=new Int8Array(buf,n,vc*4),C=new Uint8Array(buf,c,vc*4),X=new Uint16Array(buf,ix,ic);for(let k=0;k<3;k++){let a=0;for(let i=0;i<vc;i++){a=a+dz(oP[k],V,v0+i)&65535;P[i*3+k]=a}}for(let k=0;k<4;k++)for(let i=0;i<vc;i++){N[i*4+k]=u[oN+V*k+v0+i]<<24>>24;C[i*4+k]=u[oC+V*k+v0+i]}let a=0;for(let i=0;i<ic;i++){a=a+dz(oI,I,i0+i)&65535;X[i]=a}v0+=vc;i0+=ic}return buf}
export async function loadModels(onp,base='data/'){
  const z=ENV.bin?await grab(base+'town.bin',PACK.bin,onp):new Uint8Array(bytes(new TextDecoder().decode(await grab(base+'models.json',PACK.json,onp)))),buf=unpack(await unzip(z));
  for(const t of TYPES)t.geo=[t.l0,t.l1].map(([vc,p,n,c,ic,ix])=>{const P=new Uint16Array(buf,p,vc*3),N=new Int8Array(buf,n,vc*4),C=new Uint8Array(buf,c,vc*4),g=new THREE.BufferGeometry(),F=new Float32Array(vc*3);
    for(let i=0;i<vc;i++){F[i*3]=(P[i*3]/65535-.5)*t.d[0];F[i*3+1]=P[i*3+1]/65535*t.d[1];F[i*3+2]=(P[i*3+2]/65535-.5)*t.d[2]}
    g.setAttribute('position',new THREE.BufferAttribute(F,3));const NN=new Int8Array(vc*4);for(let i=0;i<vc*4;i++)NN[i]=i%4==3?0:N[i];g.setAttribute('normal',new THREE.BufferAttribute(NN,4,true));
    g.setAttribute('color',new THREE.BufferAttribute(new Uint8Array(C),4,true));
    if(t.limbs){const A=new Float32Array(vc*4);for(let i=0;i<vc;i++){const l=N[i*4+3],q=t.limbs[l]||[0,0,0];A[i*4]=q[0];A[i*4+1]=q[1];A[i*4+2]=q[2];A[i*4+3]=l+1}g.setAttribute('aL',new THREE.BufferAttribute(A,4))}
    g.setIndex(new THREE.BufferAttribute(new Uint16Array(buf,ix,ic),1));return g})}

class Batch{constructor(s,geo,mat,cap,sh){this.s=s;this.geo=geo;this.mat=mat;this.sh=sh;this.make(cap)}
  make(cap){const old=this.m;const g=this.geo;this.cap=cap;this.m=new THREE.InstancedMesh(g,this.mat,cap);this.fx=new THREE.InstancedBufferAttribute(new Float32Array(cap*4),4);this.fx.setUsage(35048);this.m.instanceMatrix.setUsage(35048);g.setAttribute('aFx',this.fx);this.m.frustumCulled=false;this.m.castShadow=this.m.receiveShadow=true;this.M=this.m.instanceMatrix.array;this.F=this.fx.array;
    if(old){this.M.set(old.instanceMatrix.array);this.F.set(this.oF);this.s.remove(old);old.dispose()}this.oF=this.F;this.s.add(this.m);if(this.ro)this.m.renderOrder=this.ro;this.n=this.n||0;this.m.visible=false}
  slot(){if(this.n>=this.cap)this.make(Math.ceil(this.cap*1.7)+8);return this.n++}
  end(){const m=this.m,n=this.n;m.count=n;m.visible=n>0;if(n){const a=m.instanceMatrix,b=this.fx;a.clearUpdateRanges();a.addUpdateRange(0,n*16);a.needsUpdate=true;b.clearUpdateRanges();b.addUpdateRange(0,n*4);b.needsUpdate=true}this.n=0}}

// ---------- capsules
export {CAPS};
const capGeo=new THREE.SphereGeometry(1,48,32);
export class Capsule{constructor(scene){const mk=b=>{const m=new THREE.Mesh(capGeo,capMat(b));m.renderOrder=b?3:5;scene.add(m);return m};this.b=mk(1);this.f=mk(0);this.set(CAPS[0])}
  set(c){if(this.c===c)return;this.c=c;for(const m of[this.b,this.f]){const u=m.material.uniforms;u.uA.value.set(c.a).convertLinearToSRGB();u.uB.value.set(c.b).convertLinearToSRGB();u.uP.value=c.p}}
  put(x,y,z,r,q,pr,fr,D){for(const m of[this.b,this.f]){m.visible=true;if(D){m.matrixAutoUpdate=false;mat(0,0,0,q,W17);const e=m.matrix.elements;for(let k=0;k<3;k++){const a=W17[k*4]*r,b=W17[k*4+1]*r,c=W17[k*4+2]*r;e[k*4]=D[0]*a+D[1]*b+D[2]*c;e[k*4+1]=D[1]*a+D[3]*b+D[4]*c;e[k*4+2]=D[2]*a+D[4]*b+D[5]*c;e[k*4+3]=0}e[12]=x;e[13]=y;e[14]=z;e[15]=1;m.matrixWorldNeedsUpdate=true}else{m.matrixAutoUpdate=true;m.position.set(x,y,z);m.scale.setScalar(r);m.quaternion.copy(q)}m.material.uniforms.uPr.value=pr;m.material.uniforms.uFr.value=fr}}
  hide(){this.b.visible=this.f.visible=false}}

export class View{
  constructor(canvas,tier){this.cv=canvas;this.r=new THREE.WebGLRenderer({canvas,antialias:true,powerPreference:'high-performance',stencil:false});this.r.shadowMap.type=THREE.PCFSoftShadowMap;this.r.shadowMap.autoUpdate=false;this.r.toneMapping=THREE.NeutralToneMapping;this.r.toneMappingExposure=1;this.r.info.autoReset=false;this.scene=new THREE.Scene();this.cam=new THREE.PerspectiveCamera(60,1,.05,500);
    this.scene.fog=new THREE.Fog('#c4e4f5',90,330);this.r.setClearColor('#8fd0ff');
    this.hemi=new THREE.HemisphereLight('#d6e9ff','#c79a70',2.15);this.scene.add(this.hemi);this.sun=new THREE.DirectionalLight('#ffe7c2',3.1);this.sun.position.set(-50,88,44);this.scene.add(this.sun,this.sun.target);this.sun.shadow.bias=-.0005;this.sun.shadow.normalBias=.04;this.sun.shadow.radius=2.2;
    this.yaw=0;this.pit=.42;this.man=0;this.zoom=1;this.shake=0;this.kick=0;this.cx=0;this.cy=1;this.cz=0;this.cD=1;this.time=0;this.labels=[];
    this.sky();this.ground();this.water();this.fxInit();this.batches=null;this.caps=[];this.fx=new Fx(this);this.setTier(tier)}
  setTier(t){const first=this.tier==null,o=this.q;this.tier=t;const q=this.q=TIERS[t];this.r.setPixelRatio(Math.min(self.devicePixelRatio||1,q.pr));const s=q.shadow>0;if(this.r.shadowMap.enabled!==s){this.r.shadowMap.enabled=s;this.scene.traverse(o=>{if(o.material)o.material.needsUpdate=true})}this.sun.castShadow=s;this.shH=0;if(s){const m=this.sun.shadow;if(m.map&&m.mapSize.x!==q.shadow){m.map.dispose();m.map=null}m.mapSize.set(q.shadow,q.shadow)}
    for(const m of[this.mat,this.matT,this.gm&&this.gm.material])if(m&&m.defines.FX!==q.fx){m.defines.FX=q.fx;m.needsUpdate=true}
    if(this.grass&&(!o||o.grass!==q.grass)){this.scene.remove(this.grass.m);this.grass.m.geometry.dispose();this.grass=null}if(q.grass&&!this.grass)this.grass=new Grass(this.scene,q.grass);
    if(q.post&&!this.post)this.post=new Post(this.r);if(!this.env||q.env&&this.env.width!==q.env)this.mkEnv(q.env||16);this.size()}
  // the town as seen from where you are, used for every reflection
  mkEnv(n){if(this.env)this.env.dispose();this.env=new THREE.WebGLCubeRenderTarget(n,{type:THREE.HalfFloatType,generateMipmaps:true,minFilter:THREE.LinearMipmapLinearFilter,magFilter:THREE.LinearFilter});this.cc=new THREE.CubeCamera(.3,420,this.env);uni.uEnv.value=this.env.texture;this.ex=null}
  reflect(sim,x,y,z){if(!this.q.env&&this.ex)return;this.ex=[x,z,y];const T=sim.t;for(const it of sim.items){if(!it.alive)continue;const d=Math.hypot(it.x-x,it.z-z);if(it.s<.9||d>95||it.s/Math.max(d,1)<.03||d<it.s*.75)continue;if(it.mv)this.pose(it);this.put(it.t,d<14&&it.s<4?0:1,it.m,1,0,0,it.mv&&TYPES[it.t].limbs?4:0,0)}for(const a of this.batches)for(const b of a)if(b)b.end();
    const hide=[this.bm,this.sh,this.pt,this.tr,this.grass&&this.grass.m,...this.caps.flatMap(c=>[c.b,c.f])].filter(Boolean),was=hide.map(m=>m.visible);hide.forEach(m=>{m.visible=false});const blank=uni.uEnv.value;uni.uEnv.value=this.dark||(this.dark=this.flat());const k=this.skyM.scale.x;this.skyM.position.set(x,0,z);this.skyM.scale.setScalar(.95);this.cc.position.set(x,y,z);const su=this.r.shadowMap.enabled;this.r.shadowMap.enabled=su;this.cc.update(this.r,this.scene);this.skyM.scale.setScalar(k);uni.uEnv.value=blank;hide.forEach((m,i)=>{m.visible=was[i]})}
  flat(){const c=[150,200,235,255],f=()=>{const t=new THREE.DataTexture(new Uint8Array([...c,...c,...c,...c]),2,2);return t};const t=new THREE.CubeTexture([0,1,2,3,4,5].map(f));t.format=THREE.RGBAFormat;t.needsUpdate=true;return t}
  size(){const w=this.cv.clientWidth||innerWidth,h=this.cv.clientHeight||innerHeight;if(!w||!h)return;this.r.setSize(w,h,false);this.w=w;this.h=h;const a=w/h;this.cam.aspect=a;this.baseF=clamp(64-(a-1.33)*18,44,60);this.cam.fov=this.baseF;this.cam.updateProjectionMatrix();if(this.post){const d=this.r.getPixelRatio();this.post.size(w*d|0,h*d|0)}}
  sky(){const m=new THREE.Mesh(new THREE.SphereGeometry(420,32,20),skyMat());m.renderOrder=-5;m.frustumCulled=false;this.scene.add(m);this.skyM=m}
  ground(){const n=HN+1,P=new Float32Array(n*n*3),I=new Uint32Array(HN*HN*6);let k=0;for(let j=0;j<n;j++)for(let i=0;i<n;i++){const o=j*n+i;P[o*3]=HO+i*HS;P[o*3+1]=H[o];P[o*3+2]=HO+j*HS}
    for(let j=0;j<HN;j++)for(let i=0;i<HN;i++){const x=HO+(i+.5)*HS,z=HO+(j+.5)*HS;if(coast(x,z)>14)continue;const a=j*n+i,b=a+1,c=a+n,d=c+1;I[k++]=a;I[k++]=c;I[k++]=b;I[k++]=b;I[k++]=c;I[k++]=d}
    const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(P,3));g.setIndex(new THREE.BufferAttribute(I.slice(0,k),1));g.computeVertexNormals();
    const m=groundMat(2);
    this.gm=new THREE.Mesh(g,m);this.gm.receiveShadow=true;this.scene.add(this.gm)}
  water(){const m=new THREE.Mesh(new THREE.PlaneGeometry(900,900).rotateX(-Math.PI/2),waterMat());m.position.y=-1.15;this.scene.add(m);this.wm=m;const f=new THREE.Mesh(new THREE.CircleGeometry(2.05,28).rotateX(-Math.PI/2),new THREE.MeshLambertMaterial({color:'#49c7dd',transparent:true,opacity:.86}));f.position.set(0,.5,0);this.scene.add(f);this.fw=f}

  // ---------- town
  town(sim){this.sim=sim;if(!this.batches){this.mat=objMat(this.q.fx);this.matT=objMat(this.q.fx,true);this.batches=TYPES.map(()=>[null,null,null]);this.gm.material.defines.FX=this.q.fx;this.gm.material.needsUpdate=true}for(const it of sim.items)this.pose(it);this.ex=null;const f=sim.items.find(i=>i.t===TI.fountain);this.ft=f;if(f)this.fw.position.y=f.y+f.hy*1.02}
  batch(t,l){let b=this.batches[t][l];if(!b){let g=TYPES[t].geo[l];if(l===2){const o=TYPES[t].geo[0];g=new THREE.BufferGeometry();for(const k in o.attributes)if(k!=='aFx')g.setAttribute(k,o.attributes[k]);g.setIndex(o.index)}b=this.batches[t][l]=new Batch(this.scene,g,l===2?this.matT:this.mat,l===2?4:16);if(l===2){b.ro=8;b.m.renderOrder=8}}return b}
  pose(it){const a=this.al;let yw=it.yaw,x=it.x,z=it.z;if(a!=null&&it.px!=null){x=it.px+(x-it.px)*a;z=it.pz+(z-it.pz)*a;let d=yw-it.pw;if(Math.abs(d)<1)yw=it.pw+d*a}const m=it.m||(it.m=new Float32Array(16)),c=Math.cos(yw),s=Math.sin(yw);m[0]=c;m[1]=0;m[2]=-s;m[3]=0;m[4]=0;m[5]=1;m[6]=0;m[7]=0;m[8]=s;m[9]=0;m[10]=c;m[11]=0;m[12]=x;m[13]=it.y;m[14]=z;m[15]=1}
  put(t,l,m,k,hi,ph,mode,fl){const b=this.batch(t,l),i=b.slot(),M=b.M,o=i*16;M[o]=m[0]*k;M[o+1]=m[1]*k;M[o+2]=m[2]*k;M[o+3]=0;M[o+4]=m[4]*k;M[o+5]=m[5]*k;M[o+6]=m[6]*k;M[o+7]=0;M[o+8]=m[8]*k;M[o+9]=m[9]*k;M[o+10]=m[10]*k;M[o+11]=0;M[o+12]=m[12];M[o+13]=m[13];M[o+14]=m[14];M[o+15]=1;const F=b.F,e=i*4;F[e]=hi;F[e+1]=ph;F[e+2]=mode;F[e+3]=fl}
  shadow(x,y,z,rx,rz,yaw,a){const n=this.sn;if(n>=900)return;this.sn++;const M=this.sh.instanceMatrix.array,o=n*16,c=Math.cos(yaw),s=Math.sin(yaw);M[o]=c*rx;M[o+1]=0;M[o+2]=-s*rx;M[o+3]=0;M[o+4]=0;M[o+5]=1;M[o+6]=0;M[o+7]=0;M[o+8]=s*rz;M[o+9]=0;M[o+10]=c*rz;M[o+11]=0;M[o+12]=x;M[o+13]=y;M[o+14]=z;M[o+15]=1;this.shA.array[n]=a}

  // ---------- trails, particles, contact shadows
  fxInit(){const S=this.scene;const g=new THREE.PlaneGeometry(2,2).rotateX(-Math.PI/2);this.shA=new THREE.InstancedBufferAttribute(new Float32Array(900),1);g.setAttribute('aA',this.shA);
    this.sh=new THREE.InstancedMesh(g,blobMat(),900);this.sh.frustumCulled=false;this.sh.renderOrder=1;this.sh.instanceMatrix.setUsage(35048);S.add(this.sh);
    const N=this.PN=640;this.P={x:new Float32Array(N*3),v:new Float32Array(N*3),c:new Float32Array(N*4),s:new Float32Array(N*2),l:new Float32Array(N),L:new Float32Array(N),g:new Float32Array(N),b:new Float32Array(N)};this.pi=0;const pg=new THREE.BufferGeometry();pg.setAttribute('position',new THREE.BufferAttribute(this.P.x,3));pg.setAttribute('aC',new THREE.BufferAttribute(this.P.c,4));pg.setAttribute('aS',new THREE.BufferAttribute(this.P.s,2));
    this.pt=new THREE.Points(pg,partMat());this.pt.frustumCulled=false;this.pt.renderOrder=6;S.add(this.pt);
    const B=14,G=this.TG=30;this.tp=new Float32Array(B*G*2*3);this.tc=new Float32Array(B*G*2*4);const ti=[];for(let b=0;b<B;b++)for(let i=0;i<G-1;i++){const o=(b*G+i)*2;ti.push(o,o+1,o+2,o+1,o+3,o+2)}const tg=new THREE.BufferGeometry();tg.setAttribute('position',new THREE.BufferAttribute(this.tp,3));tg.setAttribute('aC',new THREE.BufferAttribute(this.tc,4));tg.setIndex(ti);
    this.ts=new Float32Array(B*G*2);tg.setAttribute('aS',new THREE.BufferAttribute(this.ts,1));this.tl=new Float32Array(B*G*2);tg.setAttribute('aU',new THREE.BufferAttribute(this.tl,1));const te=new Float32Array(B*G*2);for(let i=0;i<te.length;i++)te[i]=i%2?1:-1;tg.setAttribute('aE',new THREE.BufferAttribute(te,1));this.tr=new THREE.Mesh(tg,trailMat());this.tr.frustumCulled=false;this.tr.renderOrder=2;S.add(this.tr)}
  part(x,y,z,vx,vy,vz,size,life,col,kind=0,grav=1,bub=0){const P=this.P,i=this.pi=(this.pi+1)%this.PN;P.x[i*3]=x;P.x[i*3+1]=y;P.x[i*3+2]=z;P.v[i*3]=vx;P.v[i*3+1]=vy;P.v[i*3+2]=vz;const c=typeof col==='string'?new THREE.Color(col).convertLinearToSRGB():col;P.c[i*4]=c.r;P.c[i*4+1]=c.g;P.c[i*4+2]=c.b;P.c[i*4+3]=1;P.s[i*2]=size;P.s[i*2+1]=kind;P.l[i]=P.L[i]=life;P.g[i]=grav;P.b[i]=size}
  burst(x,y,z,n,sp,size,cols,life=.6,kind=0,grav=1){for(let i=0;i<n;i++){const a=Math.random()*6.28,u=Math.random()*1.6-.5,c=Math.sqrt(Math.max(0,1-Math.min(1,u*u)));this.part(x,y,z,Math.cos(a)*c*sp*(.5+Math.random()*.7),(u*.6+.55)*sp,Math.sin(a)*c*sp*(.5+Math.random()*.7),size*(.5+Math.random()),life*(.6+Math.random()*.7),cols[i%cols.length],kind,grav)}}
  parts(dt){const P=this.P;for(let i=0;i<this.PN;i++){if(P.l[i]<=0){P.s[i*2]=0;continue}P.l[i]-=dt;const k=Math.max(0,P.l[i]/P.L[i]);P.v[i*3+1]-=12*P.g[i]*dt;const dr=1-dt*1.8;P.v[i*3]*=dr;P.v[i*3+2]*=dr;P.x[i*3]+=P.v[i*3]*dt;P.x[i*3+1]+=P.v[i*3+1]*dt;P.x[i*3+2]+=P.v[i*3+2]*dt;P.c[i*4+3]=Math.min(1,k*1.8);P.s[i*2]=P.s[i*2+1]>1.5?P.b[i]*(1.6-k):P.b[i]*(.4+.6*k)}
    const g=this.pt.geometry.attributes;g.position.needsUpdate=g.aC.needsUpdate=g.aS.needsUpdate=true;this.pt.material.uniforms.uH.value=this.h*this.r.getPixelRatio()/(2*Math.tan(this.cam.fov*Math.PI/360))}

  // ---------- camera
  camera(b,dt,snap){const D=b.D*(b.pow==='giant'?1.2:1);this.cD=snap?D:lerp(this.cD,D,1-Math.exp(-dt*2.4));const d=this.cD;this.man=Math.max(0,this.man-dt);
    if(!snap&&this.man<=0&&b.spd>.5&&(b.ix||b.iz)){let t=Math.atan2(b.vx,b.vz)-this.yaw;t=((t+Math.PI)%(2*Math.PI)+2*Math.PI)%(2*Math.PI)-Math.PI;const a=Math.abs(t);if(a<2.5)this.yaw+=t*Math.min(1,dt*(.5+1.5*Math.sin(Math.min(a,1.57))))}
    const port=1,sp=clamp(b.spd/(SPD*Math.pow(b.D,.42)),0,2.2),R=(1.35+d*2.55)*this.zoom*port*(1+.05*sp),p=this.pit;
    const k=snap?1:1-Math.exp(-dt*11);this.cx=lerp(this.cx,b.x,k);this.cz=lerp(this.cz,b.z,k);this.cy=lerp(this.cy,b.y,snap?1:1-Math.exp(-dt*7));
    const Rc=R,pp=p;
    let x=this.cx-Math.sin(this.yaw)*Math.cos(pp)*Rc,z=this.cz-Math.cos(this.yaw)*Math.cos(pp)*Rc,y=this.cy+Math.sin(pp)*Rc+d*.12;y=Math.max(y,height(x,z)+.25+d*.2,-.6);
    this.shake=Math.max(0,this.shake-dt*2.6);const s=this.shake*this.shake*d*.16*(this.calm?0:1);this.cam.position.set(x+(Math.random()-.5)*s,y+(Math.random()-.5)*s,z+(Math.random()-.5)*s);
    this.kick*=Math.exp(-dt*6);this.cam.fov=this.baseF*(1+(this.calm?0:.05*Math.max(0,sp-.9)))-this.kick;this.cam.near=Math.max(.04,d*.12);this.cam.far=this.q.far+d*6+60;this.cam.lookAt(this.cx,this.cy+d*(port>1?.62:.22),this.cz);this.cam.updateProjectionMatrix()}

  // does this thing stand between the camera and the ball?
  hides(it,t,b){const C=this.cam.position,c=Math.cos(it.yaw),s=Math.sin(it.yaw),k=t.col==='t'?.55:1,g=b.R*.35,ox=C.x-it.x,oy=C.y-it.y-it.hy,oz=C.z-it.z,dx=b.x-C.x,dy=b.y-C.y,dz=b.z-C.z,h=[it.hx*k+g,it.hy+g*.5,it.hz*k+g],o=[ox*c-oz*s,oy,ox*s+oz*c],v=[dx*c-dz*s,dy,dx*s+dz*c];let t0=0,t1=.93;for(let i=0;i<3;i++){if(Math.abs(v[i])<1e-6){if(Math.abs(o[i])>h[i])return false;continue}let a=(-h[i]-o[i])/v[i],e=(h[i]-o[i])/v[i];if(a>e){const q=a;a=e;e=q}if(a>t0)t0=a;if(e<t1)t1=e;if(t0>t1)return false}return true}

  // ---------- one frame
  draw(sim,dt,focus,o={}){
    this.time+=dt;uni.uT.value=this.time;this.r.info.reset();const cam=this.cam,q=this.q,C=cam.position;const fo=focus||o.at||{x:0,y:1,z:0,D:3,R:1.5};
    this.et=(this.et||0)+dt;if(!this.stage&&(!this.ex||this.et>(this.tier>1?1.1:3.5)&&Math.hypot(this.ex[0]-fo.x,this.ex[1]-fo.z)>7+fo.D*2.5)){this.et=0;this.reflect(sim,fo.x,Math.max(fo.y+fo.R*.9,height(fo.x,fo.z)+1.1),fo.z)}
    cam.updateMatrixWorld();if(this.ft)this.fw.visible=this.ft.alive;const E=cam.matrixWorldInverse.elements,tv=Math.tan(cam.fov*Math.PI/360),th=tv*cam.aspect,sv=Math.hypot(1,tv),shz=Math.hypot(1,th);this.skyM.position.set(C.x,0,C.z);this.skyM.scale.setScalar(cam.far*.92/420);this.sn=0;
    const G=this.stage;if(G&&!this.sg){this.sg=new THREE.Mesh(new THREE.PlaneGeometry(2,2),stageMat());this.sg.frustumCulled=false;this.sg.renderOrder=-20;this.scene.add(this.sg)}if(this.sg){this.sg.visible=!!G;if(G){const U=this.sg.material.uniforms,k=Math.min(1,dt*9);U.uA.value.lerp(G.a,k);U.uB.value.lerp(G.b,k);U.uK.value+=(G.k-U.uK.value)*Math.min(1,dt*7);U.uW.value=cam.aspect;U.uY.value=G.y||0}for(const m of[this.gm,this.wm,this.skyM,this.fw])m.visible=!G&&(m!==this.fw||!this.ft||this.ft.alive)}
    const fogN=Math.min(95+this.cD*5,q.far*.5);this.scene.fog.near=fogN;this.scene.fog.far=q.far+this.cD*6;
    const see=(x,y,z,r)=>{const vz=-(E[2]*x+E[6]*y+E[10]*z+E[14]);if(vz<-r)return-1;const vx=E[0]*x+E[4]*y+E[8]*z+E[12],vy=E[1]*x+E[5]*y+E[9]*z+E[13];if(Math.abs(vx)>vz*th+r*shz||Math.abs(vy)>vz*tv+r*sv)return-1;return Math.max(vz,.05)};
    const me=focus,lim=me&&sim.phase==='play'?me.D*sim.ratio(me):0,near2=me?Math.pow(6+me.D*7,2):0;let vis=0;const T=sim.t;
    const shX=q.shadow?0:1,shm=q.shadow?Math.pow((this.shH||20)*.95,2):0;
    const item=it=>{if(!it.alive&&!it.fade)return;const t=TYPES[it.t],r=it.s;let mg=0;if(shm){const a=it.x-fo.x,b=it.z-fo.z;if(a*a+b*b<shm)mg=it.hy*2.2+1}const d=see(it.x,it.y+it.hy,it.z,r+mg);if(d<0||d-r>this.scene.fog.far)return;let a=r/d;const cu=q.cull*(t.col==='n'?.5:1);if(a<cu)return;let k=Math.min(1,(a-cu)/(cu*.6));const ag=T-it.born;if(ag<.6){const u=ag/.6;k*=u<1?1-Math.pow(1-u,3)*Math.cos(u*9):1}
      if(it.mv)this.pose(it);let m=it.m;if(it.wob>0){it.wob-=dt*2.2;const w=Math.sin(it.wob*22)*Math.max(0,it.wob)*Math.min(.09,.16/(1+it.hy*2));m=W16;m.set(it.m);m[4]=w*it.m[0];m[6]=w*it.m[2];m[5]=1}
      let hi=0;if(lim&&r<=lim&&r>me.D*.06){const dx=it.x-me.x,dz=it.z-me.z,e=dx*dx+dz*dz;if(e<near2)hi=1-e/near2}
      let ph=0,mo=0;const v=it.mv;if(v&&v.kind!=='car'){ph=v.ph;if(v.kind==='hop'){if(v.go){m=W16;m.set(it.m);m[13]+=Math.abs(Math.sin(v.ph))*.22*it.hy;const w=Math.sin(v.ph)*.1;m[4]=w*it.m[0];m[6]=w*it.m[2]}}else if(v.pan>0){mo=2;ph*=1.1}else mo=v.go?1:(it.i%5==0?4:5);if(mo>3)ph=T*3+it.i}
      vis++;const lo=(r>6?q.lod*1.6:r>2.2?q.lod*1.25:q.lod)*(it.lo===0?.82:1.08);it.lo=a>lo?0:1;let fa=it.fa===undefined?1:it.fa;if(me&&r>fo.D*.16){const C=cam.position,nr=it.y+it.hy*2>C.y-fo.D*.5&&Math.hypot(C.x-it.x,C.z-it.z)<Math.max(it.hx,it.hz)+fo.D*.55,tg=nr||this.hides(it,t,fo)?(r>fo.D*.7?.16:.3):1;if(tg<1||fa<1){fa+=(tg-fa)*Math.min(1,dt*(tg<fa?11:6));it.fa=fa>.985?1:fa}}else if(fa<1)it.fa=fa=1;
      if(fa<.985)this.put(it.t,2,m,k,hi,ph,mo,3+fa);else this.put(it.t,it.lo,m,k,hi,ph,mo,0);if(a>.018&&it.y>-.5&&shX|(a>.05)){const y=height(it.x,it.z)+.012;if(it.y-y<.3)this.shadow(it.x,y,it.z,(t.col==='t'?it.hx*.8:it.hx*1.25)*k,(t.col==='t'?it.hz*.8:it.hz*1.25)*k,it.yaw,(q.shadow?.34:.5)*Math.min(1,(a-.018)*40))}};
    for(let i=0,L=sim.items,n=L.length;i<n;i++)item(L[i]);
    // loose things turn over in the air around their middle and settle flat, always resting on the ground
    for(const l of sim.loose){const t=TYPES[l.t],g=t.d,d=see(l.x,l.y+g[1]/2,l.z,t.s*1.3);if(l.ra==null){l.ra=0;const a=(l.id*2.4)%6.28;l.rx=Math.cos(a);l.rz=Math.sin(a);l.rs=(l.id&1?1:-1)*(3.2+5/(1+t.s))}
      if(!l.rest&&(l.vy||l.to))l.ra+=l.rs*dt;else{const e=Math.round(l.ra/6.28319)*6.28319;l.ra+=(e-l.ra)*(1-Math.exp(-dt*9))}
      if(d<0)continue;const k=clamp(((l.life||16)-l.a)/1.2,0,1);Q.setFromAxisAngle(Y,l.yaw).premultiply(Q2.setFromAxisAngle(V.set(l.rx,0,l.rz),l.ra));mat(0,0,0,Q,W16);const h=g[1]/2*k,up=(Math.abs(W16[1])*g[0]+Math.abs(W16[5])*g[1]+Math.abs(W16[9])*g[2])/2*k;W16[12]=l.x-W16[4]*h;W16[13]=l.y+up-W16[5]*h;W16[14]=l.z-W16[6]*h;this.put(l.t,t.s/d>q.lod?0:1,W16,k,lim&&t.s<=lim?.7:0,T*9,t.limbs?3:0,0);if(shX&&t.s/d>.02){const y=height(l.x,l.z);if(l.y-y<1)this.shadow(l.x,y+.015,l.z,g[0]*.6*k,g[2]*.6*k,l.yaw,.4)}}
    // boxes and pads
    if(!this.bm){this.bm=beam();this.scene.add(this.bm)}let bn=0;for(const b of sim.w.boxes)if(b.on&&!o.at){this.bm.instanceMatrix.array.set([1,0,0,0,0,5+(me?me.D*.8:0),0,0,0,0,1,0,b.x,b.y,b.z,1],bn++*16)}this.bm.count=bn;this.bm.visible=bn>0;this.bm.instanceMatrix.needsUpdate=true;
    for(const b of sim.w.boxes)if(b.on){const d=see(b.x,b.y+1,b.z,1);if(d<0||1/d<.008)continue;Q.setFromAxisAngle(Y,T*1.6+b.x);const k=(1+(me?me.D*.12:0)),y=b.y+.35+Math.sin(T*2.4+b.z)*.12;mat(b.x,y,b.z,Q,W16);this.put(TI.qbox,0,W16,1.5*k,.8,0,0,0);this.shadow(b.x,b.y+.02,b.z,.6*k,.6*k,0,.35)}
    for(const p of sim.w.pads){const d=see(p.x,p.y+.4,p.z,1);if(d<0||1/d<.008)continue;mat(p.x,p.y,p.z,Q.identity(),W16);this.put(TI.spring,0,W16,1,.25,0,0,0);this.shadow(p.x,p.y+.02,p.z,.8,.8,0,.4)}
    for(const e of o.extra||[]){Q.setFromAxisAngle(Y,e.yaw||0);if(e.tilt)Q.multiply(Q2.setFromAxisAngle(V.set(0,0,1),e.tilt));mat(e.x,e.y,e.z,Q,W16);this.put(e.t,0,W16,e.k||1,0,0,0,e.fl||0);if(!e.ns)this.shadow(e.x,height(e.x,e.z)+.02,e.z,e.sh||1,e.sh||1,0,.5)}
    if(!this.cl){this.cl=[];for(let i=0;i<16;i++)this.cl.push([Math.cos(i*2.4)*(150+i*11),62+(i*17%34),Math.sin(i*2.4)*(150+i*11),i,1.1+(i%4)*.4])}
    // balls
    const B0=o.balls||sim.balls,G0=this.fx.ghosts(dt),B=G0.length?[...B0,...G0]:B0;this.fx.start();while(this.caps.length<B.length)this.caps.push(new Capsule(this.scene));this.labels.length=0;
    for(let i=0;i<this.caps.length;i++){const c=this.caps[i],b=B[i];if(!b||!b.alive){c.hide();if(b){b.vr=0;b.hist=null}continue}this.ball(sim,b,c,see,dt,b===me,T)}
    this.fx.ghosts(0);this.trail(B0,dt);this.fx.end(dt,me,sim.phase==='play');this.parts(dt);
    for(const a of this.batches)for(const b of a)if(b)b.end();
    const s=this.sh;s.count=this.sn;s.visible=this.sn>0;s.instanceMatrix.clearUpdateRanges();s.instanceMatrix.addUpdateRange(0,this.sn*16);s.instanceMatrix.needsUpdate=true;this.shA.needsUpdate=true;
    if(this.grass){uni.uBall.value.set(fo.x,fo.y,fo.z,fo.R||1);this.grass.update(fo,height,grassy,!G)}
    if(q.shadow&&(!q.half||(this.sf=!this.sf)||!this.shH)){const h=clamp(7+fo.D*6.5*(q.sr||1),8,78),sh=this.sun.shadow.camera;if(!this.shH||Math.abs(this.shH-h)>h*.07){this.shH=h;sh.left=-h;sh.right=h;sh.top=h;sh.bottom=-h;sh.near=5;sh.far=260;sh.updateProjectionMatrix();this.sun.shadow.normalBias=.012+h*.0016}
      // follow the ball in whole shadow pixels, so that edges do not shimmer
      const H2=this.shH,tx=H2*2/q.shadow,L=SUN,U=this.su||(this.su=new THREE.Vector3(0,1,0).cross(L).normalize()),W=this.sw||(this.sw=new THREE.Vector3().crossVectors(L,U));V.set(fo.x+Math.sin(this.yaw)*H2*.5,0,fo.z+Math.cos(this.yaw)*H2*.5);const a=Math.round(V.dot(U)/tx)*tx,b=Math.round(V.dot(W)/tx)*tx,c=V.dot(L);V.set(0,0,0).addScaledVector(U,a).addScaledVector(W,b).addScaledVector(L,c);this.sun.target.position.copy(V);this.sun.position.copy(V).addScaledVector(L,110);this.sun.target.updateMatrixWorld();this.r.shadowMap.needsUpdate=true}
    this.vis=vis;if(q.post&&this.post){this.post.render(this.scene,cam)}else{this.r.setRenderTarget(null);this.r.render(this.scene,cam)}}

  ball(sim,b,c,see,dt,mine,T){const R0=b.R*(b.pow==='giant'?1.35:1);if(!b.vr){b.vr=R0*.2;b.vv=0;b.in=null}if(b.gulp){b.gulp=0;b.vv+=R0*5;b.swl=-.9}if(b.gh){b.vr=b.R;b.vv=0}
    b.vv+=((R0-b.vr)*260-b.vv*19)*dt;b.vr+=b.vv*dt;b.vr=clamp(b.vr,R0*.15,R0*1.5);const R=b.vr,x=b.x,z=b.z,y=b.y+(R-b.R)*(b.ground?1:0);
    const d=see(x,y,z,R*1.8);b.sd=d;const gy=height(x,z);
    if(d<0||R/d<.004){c.hide();return}
    const up=Math.max(0,y-R-gy);this.shadow(x,gy+.02+R*.01,z,R*(1.15+up*.1),R*(1.15+up*.1),0,clamp(.62-up*.12/Math.max(R,.3),.1,.62));
    Q.set(b.qx,b.qy,b.qz,b.qw);const sq=b.squash||0;c.set(b.cap||CAPS[0]);
    // rubbery: stretches along a dash, flattens when it lands, wobbles when it swallows
    let D=null;if(!b.gh){const k=b.dashT>0?.20:b.pow==='rocket'?.10:0,sp=Math.hypot(b.vx,b.vz)||1;b.st=b.st||0;b.sv=(b.sv||0)+((k-b.st)*230-(b.sv||0)*15)*dt;b.st=clamp(b.st+b.sv*dt,-.22,.32);b.ys=b.ys||0;const ty=-sq*.75+(b.ground?0:clamp((b.vy||0)*.012/Math.sqrt(b.D),-.05,.12));b.yv=(b.yv||0)+((ty-b.ys)*300-(b.yv||0)*15+(b.swl||0)*60)*dt;b.swl=0;b.ys=clamp(b.ys+b.yv*dt,-.26,.24);
      if(Math.abs(b.st)>.004||Math.abs(b.ys)>.004){const dx=sp>.5?b.vx/sp:Math.sin(b.face),dz=sp>.5?b.vz/sp:Math.cos(b.face),h=b.st,v=b.ys,sx=1-h*.42-v*.5,sy=1+v-h*.42;D=DF;D[0]=sx+h*1.42*dx*dx;D[1]=0;D[2]=h*1.42*dx*dz;D[3]=sy;D[4]=0;D[5]=sx+h*1.42*dz*dz}}
    const yc=y-(D&&b.ground?(1-D[3])*R:0);c.put(x,yc,z,R,Q,b.prot>0&&!b.mega?1:0,b.slow>0?1:0,D);this.df=D;if(!b.gh)this.fx.ball(b,x,yc,z,R,d,mine,dt,T);
    this.inside(b,dt,x,yc,z,R*(D?Math.min(1,D[3]):1),d,mine);
    // everything glued on
    const S=b.stuck,f=R/b.R,g0=Math.max(0,S.length-(mine?this.q.stuck:R/d>.05?26:12));for(let i=S.length-1;i>=g0;i--){const k=S[i];k.age+=dt;const t=TYPES[k.t];if(k.s/d<this.q.cull*1.1)continue;rot(b,k.dx,k.dy,k.dz,T3);let pop=1;if(k.age<.5)pop=1+.42*Math.exp(-k.age*8)*Math.cos(k.age*24);pop*=.8+.2*Math.exp(-k.age*5);const rel=k.s/b.D;if(rel<.07)pop*=clamp((rel-.035)/.035,0,1);if(pop<=.02){S.splice(i,1);continue}
      let r=k.r*f;if(T3[1]<-.12){const v=-T3[1],ex=k.er*.8*v+k.s*.32*(1-v),cl=y-gy;if(v*r+ex>cl)r=Math.max(R*.3,(cl-ex)/v)} // pressed flat against the ground, never through it
      Q.set(b.qx,b.qy,b.qz,b.qw).multiply(Q2.set(k.qx,k.qy,k.qz,k.qw));mat(0,0,0,Q,W16);const h=t.d[1]/2*pop;let X=T3[0]*r,Yy=T3[1]*r,Z=T3[2]*r;if(D){const a=D[0]*X+D[2]*Z,b_=D[3]*Yy,c_=D[2]*X+D[5]*Z;X=a;Yy=b_;Z=c_}W16[12]=x+X-W16[4]*h;W16[13]=yc+Yy-W16[5]*h;W16[14]=z+Z-W16[6]*h;
      let fa=1;if(mine){const C=this.cam.position,cx=C.x-x,cy=C.y-y,cz=C.z-z,cl=Math.hypot(cx,cy,cz),f=(T3[0]*cx+T3[1]*cy+T3[2]*cz)/cl;if(f>.5)fa=1-.8*Math.min(1,(f-.5)/.3)} // what sits between you and your character turns to glass
      if(fa<.97)this.put(k.t,2,W16,pop,0,T*13+i,t.limbs?3:0,3+fa);else{k.lo=k.s/d>this.q.lod*1.3*(k.lo===0?.85:1.1)?0:1;this.put(k.t,k.lo,W16,pop,k.age<.25?1.4:0,T*13+i,t.limbs?3:0,0)}}
    if(!mine&&!b.gh)this.labels.push(b)}
  // Someone is running in there. Gravity pulls them to the bottom, the rolling shell drags them up the back wall, braking throws them
  // forward, a hard hit knocks them over and they tumble until they find their feet again. In the air they float.
  inside(b,dt,x,y,z,R,dist,mine){const c=b.in||(b.in={x:0,y:-1,z:0,vx:0,vy:0,vz:0,ax:0,az:0,rx:0,rz:0,tum:0,th:0,sp:0,d:1,dv:0,ph:Math.random()*6,lx:b.vx,lz:b.vz,ly:0,sq:0,g:true});
    const vm=SPD*Math.pow(b.D,.42),iv=1/Math.max(dt,.004),rx=(b.vx-c.lx)/vm*iv,rz=(b.vz-c.lz)/vm*iv,hit=Math.hypot(b.vx-c.lx,b.vz-c.lz)/vm;c.lx=b.vx;c.lz=b.vz;const lp=Math.min(1,dt*20);c.ax+=(rx*10-c.ax)*lp;c.az+=(rz*10-c.az)*lp;
    if(hit>.5&&c.tum<=0){c.tum=.75+Math.min(.6,hit*.4);c.sp+=(Math.random()<.5?-1:1)*4}
    if(b.ground&&!c.g){c.dv+=Math.min(9,Math.abs(c.ly)*.5/Math.sqrt(b.D));c.sq=1;if(Math.abs(c.ly)>13&&c.tum<=0)c.tum=.5}c.g=b.ground;c.ly=b.vy||c.ly*.5;
    const ox=b.vx/b.R,oz=b.vz/b.R,om=Math.hypot(ox,oz),n=Math.max(1,Math.ceil(dt/.008)),h=dt/n,down=c.tum>0,rate=down?0:om>Math.hypot(c.rx,c.rz)?3.4:5.5;
    for(let i=0;i<n;i++){c.rx+=((down?0:ox)-c.rx)*Math.min(1,(down?6:rate)*h);c.rz+=((down?0:oz)-c.rz)*Math.min(1,(down?6:rate)*h);
      let dx=(c.rx-ox)*(down?3:5.2),dz=(c.rz-oz)*(down?3:5.2);const dl=Math.hypot(dx,dz),mx=down?34:30;if(dl>mx){dx*=mx/dl;dz*=mx/dl}if(!b.ground){dx*=.25;dz*=.25}
      let fx=-clamp(c.ax,-70,70)+dx,fy=b.ground?-38:-9,fz=-clamp(c.az,-70,70)+dz;const q=fx*c.x+fy*c.y+fz*c.z;c.vx+=(fx-q*c.x)*h;c.vy+=(fy-q*c.y)*h;c.vz+=(fz-q*c.z)*h;const dm=Math.exp(-(down?1.5:3.3)*h);c.vx*=dm;c.vy*=dm;c.vz*=dm;c.x+=c.vx*h;c.y+=c.vy*h;c.z+=c.vz*h;const l=1/Math.hypot(c.x,c.y,c.z);c.x*=l;c.y*=l;c.z*=l;const p=c.vx*c.x+c.vy*c.y+c.vz*c.z;c.vx-=p*c.x;c.vy-=p*c.y;c.vz-=p*c.z;
      c.dv+=((b.ground?1:.52)-c.d)*(b.ground?240:36)*h-c.dv*(b.ground?17:5)*h;c.d=clamp(c.d+c.dv*h,.2,1.12);
      if(down){c.sp+=(om*.9-c.sp)*Math.min(1,2.2*h);c.th+=c.sp*h}else{const g=Math.round(c.th/6.2832)*6.2832;c.sp+=(g-c.th)*90*h-c.sp*13*h;c.th+=c.sp*h}}
    if(c.tum>0)c.tum-=dt;else if(c.y>-.12)c.tum=.6;c.sq*=Math.exp(-dt*8);
    const t=TYPES[b.char],big=Math.max(t.d[1],t.d[0]*.95,t.d[2]*.95),sc=R*1.1/big,ht=t.d[1]*sc,run=Math.hypot(c.rx,c.rz);c.ph+=dt*Math.min(21,om<.25&&run<.3?2.2:4+run*1.25);
    // stand on the shell: up is towards the centre, facing where the ball goes
    let ux=-c.x,uy=-c.y,uz=-c.z;const sf=Math.sin(b.face),cf=Math.cos(b.face),dt_=sf*ux+cf*uz;let zx=sf-dt_*ux,zy=-dt_*uy,zz=cf-dt_*uz;let l=1/(Math.hypot(zx,zy,zz)||1);zx*=l;zy*=l;zz*=l;let xx=uy*zz-uz*zy,xy=uz*zx-ux*zz,xz=ux*zy-uy*zx;
    const lean=down?0:clamp(run*.05,0,.38)+c.th*0,a=c.th+lean,ca=Math.cos(a),sa=Math.sin(a);const Yx=ux*ca+zx*sa,Yy=uy*ca+zy*sa,Yz=uz*ca+zz*sa,Zx=zx*ca-ux*sa,Zy=zy*ca-uy*sa,Zz=zz*ca-uz*sa;
    const bob=b.ground&&!down?Math.abs(Math.sin(c.ph))*.045*Math.min(1,run):0,f=R*(.73*c.d-bob),cx=x+c.x*f+ux*ht*.5,cy=y+c.y*f+uy*ht*.5,cz=z+c.z*f+uz*ht*.5,sy=sc*(1-c.sq*.16+(down?0:Math.sin(c.ph*2)*.025*Math.min(1,run))),sw=sc*(1+c.sq*.10),H=t.d[1]*.5*sy;
    const M=W16;M[0]=xx*sw;M[1]=xy*sw;M[2]=xz*sw;M[3]=0;M[4]=Yx*sy;M[5]=Yy*sy;M[6]=Yz*sy;M[7]=0;M[8]=Zx*sw;M[9]=Zy*sw;M[10]=Zz*sw;M[11]=0;M[12]=cx-Yx*H;M[13]=cy-Yy*H;M[14]=cz-Yz*H;M[15]=1;
    this.put(b.char,R/dist>.05?0:1,M,1,0,c.ph,!b.ground||down?3:om<.3&&run<.35?(mine?4:5):1,1)}
  trail(B,dt){const G=this.TG,P=this.tp,C=this.tc;for(let i=0;i<14;i++){const b=B[i],o=i*G*2;if(!b||!b.alive||!b.trail||!b.trail.a||b.sd<0){for(let k=0;k<G*2;k++)C[(o+k)*4+3]=0;continue}
      let h=b.hist;if(!h){h=b.hist=[];b.hd=0}const gap=.16*b.D+.05,L=h[0];if(!L||Math.hypot(L[0]-b.x,L[2]-b.z)>gap){h.unshift([b.x,b.y-b.R*.86,b.z,b.ground?1:.4]);if(h.length>G-1)h.pop()}
      const str=clamp((b.flow||0)*.9+(b.dashT>0?.6:0)+(b.pow==='rocket'?.6:0)+(b.boost>0?.25:0),0,1)*.75+.06,cA=b.trail.a,cB=b.trail.b;let px=b.x,pz=b.z,L_=0;b.tL=(b.tL||0)+(Math.hypot(b.x-(b.tx??b.x),b.z-(b.tz??b.z))||0);b.tx=b.x;b.tz=b.z;if(b.tL>1e4)b.tL=0;const st=b.trail.st||0;
      for(let k=0;k<G;k++){const q=k===0?[b.x,b.y-b.R*.86,b.z]:h[Math.min(k-1,h.length-1)],n=h[Math.min(k,h.length-1)];let dx=px-n[0],dz=pz-n[2];const l=Math.hypot(dx,dz)||1;dx/=l;dz/=l;const u=k/(G-1),w=b.R*.5*(b.trail.wide||1)*(1-u*.9);if(k)L_+=l;const y=Math.max(q[1],height(q[0],q[2])+.03+b.D*.015);
        for(const s of[0,1]){const v=(o+k*2+s);const e=s?1:-1;P[v*3]=q[0]-dz*w*e;P[v*3+1]=y;P[v*3+2]=q[2]+dx*w*e;let r=lerp(cA[0],cB[0],u),g=lerp(cA[1],cB[1],u),bb=lerp(cA[2],cB[2],u);if(b.trail.rain){const c=rainbow((u*1.5+this.time*.6)%1);r=c[0];g=c[1];bb=c[2]}this.ts[v]=st;this.tl[v]=(b.tL-L_)/(b.R||1);C[v*4]=r;C[v*4+1]=g;C[v*4+2]=bb;C[v*4+3]=k>=h.length?0:str*(1-u)*(1-u*.3)}px=q[0];pz=q[2]}}
    const a=this.tr.geometry.attributes;a.position.needsUpdate=a.aC.needsUpdate=a.aS.needsUpdate=a.aU.needsUpdate=true}
  project(x,y,z,out){V.set(x,y,z).project(this.cam);out.x=(V.x*.5+.5)*this.w;out.y=(-V.y*.5+.5)*this.h;out.v=V.z<1&&Math.abs(V.x)<1.1&&Math.abs(V.y)<1.1;out.b=V.z>1;return out}
}
const W16=new Float32Array(16),W17=new Float32Array(16),SUN=new THREE.Vector3(-50,88,44).normalize();
const DF=[1,0,0,1,0,1];
const rainbow=t=>{const f=n=>{const k=(n+t*6)%6;return clamp(Math.min(k,4-k),0,1)*.75+.25};return[f(5),f(3),f(1)]};
function mat(x,y,z,q,m){const a=q.x,b=q.y,c=q.z,d=q.w,x2=a+a,y2=b+b,z2=c+c,xx=a*x2,xy=a*y2,xz=a*z2,yy=b*y2,yz=b*z2,zz=c*z2,wx=d*x2,wy=d*y2,wz=d*z2;m[0]=1-yy-zz;m[1]=xy+wz;m[2]=xz-wy;m[3]=0;m[4]=xy-wz;m[5]=1-xx-zz;m[6]=yz+wx;m[7]=0;m[8]=xz+wy;m[9]=yz-wx;m[10]=1-xx-yy;m[11]=0;m[12]=x;m[13]=y;m[14]=z;m[15]=1}
