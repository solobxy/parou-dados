// The compact language that the game and its server speak. Both use this same file.
import {TYPES} from './types.js';
export const PV=3,STEP=1/60,SNAP=3,MAXP=20; // protocol version, step length, steps between updates, people per town
export const POWS=['magnet','rocket','giant','shield','freeze','double'];
const clamp=(v,a,b)=>v<a?a:v>b?b:v;
export class W{constructor(n=4096){this.b=new ArrayBuffer(n);this.v=new DataView(this.b);this.o=0}
  need(n){if(this.o+n<=this.b.byteLength)return;const a=new Uint8Array(Math.max(this.b.byteLength*2,this.o+n));a.set(new Uint8Array(this.b));this.b=a.buffer;this.v=new DataView(this.b)}
  u8(x){this.need(1);this.v.setUint8(this.o++,x);return this}i8(x){this.need(1);this.v.setInt8(this.o++,clamp(Math.round(x),-127,127));return this}
  u16(x){this.need(2);this.v.setUint16(this.o,x);this.o+=2;return this}i16(x){this.need(2);this.v.setInt16(this.o,clamp(Math.round(x),-32767,32767));this.o+=2;return this}
  u32(x){this.need(4);this.v.setUint32(this.o,x);this.o+=4;return this}f32(x){this.need(4);this.v.setFloat32(this.o,x);this.o+=4;return this}
  raw(u){this.need(u.length);new Uint8Array(this.b).set(u,this.o);this.o+=u.length;return this}
  out(){return new Uint8Array(this.b,0,this.o)}}
export class Rd{constructor(b){this.v=b instanceof ArrayBuffer?new DataView(b):new DataView(b.buffer,b.byteOffset,b.byteLength);this.o=0}
  get left(){return this.v.byteLength-this.o}
  u8(){return this.v.getUint8(this.o++)}i8(){return this.v.getInt8(this.o++)}u16(){const x=this.v.getUint16(this.o);this.o+=2;return x}i16(){const x=this.v.getInt16(this.o);this.o+=2;return x}u32(){const x=this.v.getUint32(this.o);this.o+=4;return x}f32(){const x=this.v.getFloat32(this.o);this.o+=4;return x}}
// what changed in the world: 1 taken, 2 glued to a ball, 3 loose piece flies, 4 loose piece gone, 5 came off a ball, 6 ball is bare, 7 grew back, 8 box opened, 9 box is back
export function putOp(w,a){const k=a[0];w.u8(k);
  if(k===1||k===7)w.u16(a[1]);else if(k===4)w.u16(a[1]);else if(k===5)w.u8(a[1]).u16(a[2]);else if(k===6||k===8||k===9)w.u8(a[1]);
  else if(k===2){const q=a[2];w.u8(a[1]).u16(q.id).u16(a[3]<0?65535:a[3]).u8(q.t).i8(q.dx*127).i8(q.dy*127).i8(q.dz*127).i8(q.qx*127).i8(q.qy*127).i8(q.qz*127).i8(q.qw*127).u8(clamp(q.er*20,0,255)).u8(clamp((q.up||0)*25,0,255))}
  else if(k===3){const o=a[1];w.u16(o.id).u8(o.t).i16(o.x*100).i16(o.y*100).i16(o.z*100).i16(o.vx*100).i16(o.vy*100).i16(o.vz*100).i8(Math.atan2(Math.sin(o.yaw),Math.cos(o.yaw))*40).i8(o.sp*10).u8(o.to?o.to.i:255).u8(Math.min(255,Math.max(0,(o.life||16)-o.a)*6)).u16(o.src>=0?o.src:65535)}}
export function getOp(r){const k=r.u8();if(k===1||k===7||k===4)return[k,r.u16()];if(k===5)return[k,r.u8(),r.u16()];if(k===6||k===8||k===9)return[k,r.u8()];
  if(k===2){const b=r.u8(),id=r.u16(),it=r.u16(),t=r.u8(),q={id,t,s:TYPES[t].s,dx:r.i8()/127,dy:r.i8()/127,dz:r.i8()/127,qx:r.i8()/127,qy:r.i8()/127,qz:r.i8()/127,qw:r.i8()/127,er:r.u8()/20,up:r.u8()/25,age:0,die:0};const l=1/(Math.hypot(q.qx,q.qy,q.qz,q.qw)||1);q.qx*=l;q.qy*=l;q.qz*=l;q.qw*=l;return[k,b,q,it===65535?-1:it]}
  if(k===3){const o={id:r.u16(),t:r.u8(),x:r.i16()/100,y:r.i16()/100,z:r.i16()/100,vx:r.i16()/100,vy:r.i16()/100,vz:r.i16()/100,yaw:r.i8()/40,sp:r.i8()/10,to:r.u8(),life:r.u8()/6,src:r.u16(),a:0};o.s=TYPES[o.t].s;return[k,o]}
  throw Error('op '+k)}
// a rival: 20 bytes
export function putBall(w,b){w.u8(b.i).u8((b.ground?1:0)|(b.prot>0?2:0)|(b.slow>0?4:0)|(b.mega>0?8:0)|(b.dashT>0?16:0)|(b.pow?32:0)).u8(b.pow?POWS.indexOf(b.pow):0).i16(b.x*100).i16(b.y*100).i16(b.z*100).i16(b.vx*100).i16(b.vy*100).i16(b.vz*100).u16(b.D*3000).i8(b.qx*127).i8(b.qy*127).i8(b.qz*127).i8(b.qw*127)}
export function getBall(r){const i=r.u8(),f=r.u8(),p=r.u8();return{i,ground:!!(f&1),prot:f&2?.3:0,slow:f&4?.3:0,mega:f&8?1:0,dashT:f&16?.1:0,pow:f&32?POWS[p]:null,x:r.i16()/100,y:r.i16()/100,z:r.i16()/100,vx:r.i16()/100,vy:r.i16()/100,vz:r.i16()/100,D:r.u16()/3000,qx:r.i8()/127,qy:r.i8()/127,qz:r.i8()/127,qw:r.i8()/127}}
// your own ball, exact
const F=['x','y','z','vx','vy','vz','D','qx','qy','qz','qw','dashT','dashCd','jumpCd','flow','lift','lump','powT','boost','prot','slow','lostD','dead','mega'];
export function putMe(w,b){for(const k of F)w.f32(b[k]||0);w.u32(Math.max(0,b.score)).u8((b.alive?1:0)|(b.ground?2:0)).u8(b.pow?POWS.indexOf(b.pow)+1:0).u8(b.slot?POWS.indexOf(b.slot)+1:0)}
export function getMe(r){const o={};for(const k of F)o[k]=r.f32();o.score=r.u32();const f=r.u8();o.alive=!!(f&1);o.ground=!!(f&2);const p=r.u8(),s=r.u8();o.pow=p?POWS[p-1]:null;o.slot=s?POWS[s-1]:null;return o}
