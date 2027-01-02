// Plays the same town as everyone else. Your own ball reacts at once (the phone runs the same physics as the server and is
// gently corrected), rivals are carried forward by the time the internet needs, so everyone meets at the same place.
import {Sim,rot,spin,STICK,START} from './sim.js';
import {TYPES} from './types.js';
import {TI,height,makeWorld} from './world.js';
import {W,Rd,PV,STEP,POWS,getOp,getBall,getMe} from './wire.js';
const hyp=Math.hypot,min=Math.min,max=Math.max,clamp=(v,a,b)=>v<a?a:v>b?b:v,V=[0,0,0];
const wrap=a=>Math.atan2(Math.sin(a),Math.cos(a));
export class Net extends Sim{
  constructor(looks){super(7);this.online=true;this.look=looks;this.w=makeWorld();this.items=this.w.items;this.stamp=new Int32Array(this.items.length);this.pend=new Map();this.kp=new Map();this.pid=0;this.hist=[];this.n=1;this.out=[];this.ack=0;this.rtt=.12;this.lead_=.1;this.btn=0;this.useN=this.dashN=-1;this.up=false;this.humans=1;this.speed=1;this.on={};this.stats={in:0,out:0,err:0,hard:0}}
  reset(){this.balls=[];this.loose=[];this.ev=[];this.t=0;this.time=600;this.phase='menu';this.sn=0;this.rush=false;this.growK=1;this.R=Math.random;this.net=null;this.src=-1;this.lid=0}
  // ---- connection
  connect(url,profile){this.url=url;this.profile=profile;this.closed=false;return new Promise((ok,no)=>{let done=false;const ws=this.ws=new WebSocket(url);ws.binaryType='arraybuffer';const t=setTimeout(()=>{if(!done){done=true;try{ws.close()}catch(e){}no(Error('slow'))}},7000);
      ws.onopen=()=>ws.send(JSON.stringify(['hi',{v:PV,...profile,tok:this.tok}]));
      ws.onmessage=e=>{if(typeof e.data==='string'){this.stats.in+=e.data.length;const m=JSON.parse(e.data);if(m[0]==='no'){done=true;clearTimeout(t);this.closed=true;ws.close();no(Error(m[1]));return}this.text(m)}else{this.stats.in+=e.data.byteLength;const first=this.bin(e.data);if(first&&!done){done=true;clearTimeout(t);this.up=true;ok(this)}}};
      ws.onclose=()=>{this.up=false;if(!done){done=true;clearTimeout(t);no(Error('closed'))}else if(!this.closed&&this.ws===ws)this.again()};ws.onerror=()=>{}})}
  again(k=0){this.on.lost&&this.on.lost(true);if(this.closed)return;if(k>9){this.on.dead&&this.on.dead();return}setTimeout(()=>{if(this.closed)return;this.connect(this.url,this.profile).then(()=>this.on.lost&&this.on.lost(false)).catch(e=>{if(e.message==='version'&&this.on.old){this.closed=true;this.keep();this.on.old();return}this.again(k+1)})},k?min(4000,700*k):150)}
  close(){this.closed=true;this.up=false;try{this.ws.close(1000)}catch(e){}}
  keep(){try{if(this.tok)sessionStorage.setItem('glomp',JSON.stringify([this.tok,Date.now()]))}catch(e){}}
  say(o){if(this.ws&&this.ws.readyState===1)this.ws.send(JSON.stringify(o))}
  // ---- what arrives
  make(a){const[i,name,ch,ck,ct,bot,ca,cb]=a,o=this.balls[i];const b=Object.assign({},this.blank(i),{name,bot:i!==this.mi,person:!bot,...this.look(ch,ck,ct,ca,cb)});if(o){b.score=0}this.balls[i]=b;if(i===this.mi){b.lvl=this.profile.lvl;b.own=this.profile.own;b.up=this.profile.up;this.me=b}return b}
  blank(i){return{i,bot:true,name:'',x:0,y:-50,z:0,vx:0,vy:0,vz:0,D:START,R:START/2,qx:0,qy:0,qz:0,qw:1,ix:0,iz:0,ground:true,score:0,best:0,flow:0,flowT:0,combo:0,dashT:0,dashCd:0,jumpCd:0,lift:0,lump:0,ox:0,oz:0,stuck:[],alive:false,dead:0,prot:0,boost:0,lostD:0,pow:null,powT:0,slot:null,slow:0,eats:0,deaths:0,picked:0,stealCd:0,ai:{skill:1},own:[],lvl:{},face:0,squash:0,maxD:START,ex:0,ey:0,ez:0}}
  text(m){const k=m[0];
    if(k==='in'){const d=m[1],same=this.round===d.r&&this.balls.length;this.tok=d.tok;this.keep();this.mi=d.i;this.round=d.r;if(!same){const keep=this.on;this.reset();this.on=keep}this.phase=d.ph==='over'?'over':d.ph;this.time=d.time;this.total=d.total;this.rush=!!d.rush;this.count=d.cnt;this.rest=d.rest;this.humans=d.n;this.balls.length=0;d.b.forEach(a=>{const b=this.make(a);b.score=a[8];b.eats=a[9];b.maxD=a[10]});this.hist.length=0;this.pend.clear();this.out.length=0;this.fresh=true;this.newRound=!same}
    else if(k==='p'){if(m[1][0]!==this.mi){const o=this.balls[m[1][0]],b=this.make(m[1]);if(o&&o.alive&&m[1][5]){Object.assign(b,{x:o.x,y:o.y,z:o.z,vx:o.vx,vy:o.vy,vz:o.vz,D:o.D,R:o.R,alive:true,stuck:o.stuck,score:o.score})}if(!m[1][5])this.emit('join',{name:b.name})}}
    else if(k==='s'){if(Math.abs(this.time-m[1])>1.5)this.time=m[1];m[2].forEach((v,i)=>{const b=this.balls[i];if(b&&i!==this.mi)b.score=v});this.humans=m[3]}
    else if(k==='miss'){const o=this.balls[m[1]];if(o)o.hold=0}
    else if(k==='over'){m[1].forEach((v,i)=>{const b=this.balls[i];if(b){b.score=v[0];b.eats=v[1];b.maxD=v[2];b.deaths=v[3]}});this.phase='over';this.time=0;this.rest=14;this.emit('over')}
    else if(k==='e'){const e=m[1],b=this.balls[m[2]],o={b};if(e==='count'){this.emit(e,{n:m[3]});return}if(e==='go'){this.phase='play';this.emit(e);return}if(e==='rush'){this.rush=true;this.emit(e);return}if(!b&&e!=='scare')return;
      if(e==='eat'){o.o=this.balls[m[3]];o.p=m[4];o.king=!!m[5];o.g=m[6]||0;if(!o.o)return;if(b===this.me&&o.o.hold){o.o.hold=0;o.o.alive=false;b.eats++;return}if(o.o!==this.me)o.o.alive=false;else{this.me.alive=false;this.me.by=b;this.me.dead=0}b.eats++;b.squash=.25}else if(e==='steal'){o.o=this.balls[m[3]];o.p=m[4]}else if(e==='clash'||e==='guard'){o.o=this.balls[m[3]];const q=b===this.me?o.o:o.o===this.me?b:null;if(q&&q.clT>this.t)return}else if(e==='box'){o.q=this.w.boxes[m[3]];o.p=POWS[m[4]]}else if(e==='power'||e==='powend')o.p=POWS[m[3]];else if(e==='burst')o.p=m[3];else if(e==='scare')o.it=this.items[m[3]];else if(e==='knock'){o.t=m[3];o.s=TYPES[m[3]].s;o.x=m[4];o.y=m[5];o.z=m[6]}else if(e==='land')o.v=m[3];else if(e==='mega'){b.mega=12;o.p=m[3]}if((e==='steal'||e==='clash'||e==='guard')&&!o.o)return;
      if(e==='burst'){b.mega=0;b.stuck.length=0}this.emit(e,o)}}
  bin(buf){const r=new Rd(buf),k=r.u8();
    if(k===3){r.u32();this.pend.clear();for(const it of this.items)it.alive=true;for(const q of this.w.boxes)q.on=true;this.loose.length=0;for(const b of this.balls){b.stuck=[];b.alive=false}let n=r.u32();while(n--)this.op(getOp(r),true);n=r.u8();while(n--){const o=getBall(r);this.rival(o,0,true)}n=r.u8();while(n--)this.mover(r,true);return false}
    if(k!==1)return false;const tick=r.u32(),time=r.f32(),ack=r.u32(),fl=r.u8(),q=r.u8(),me=getMe(r);if(!this.me)return false;this.tick=tick;if(Math.abs(time-this.time)>.35)this.time=time;
    this.q_=(this.q_??3)+(q-(this.q_??3))*.08;this.speed=ack?this.q_>5.5?.975:this.q_<2.2?1.025:1:1;
    this.mine(me,ack,!!(fl&1));const lead=clamp((this.n-1-ack)*STEP,0,.28);this.lead_+=(lead-this.lead_)*.1;
    let n=r.u8();while(n--)this.rival(getBall(r),this.fresh?0:lead);n=r.u8();while(n--)this.mover(r,this.fresh);n=r.u16();while(n--)this.op(getOp(r));const f=this.fresh;this.fresh=false;if(f&&this.newRound&&this.up){this.newRound=false;this.on.round&&this.on.round()}return f}
  // my ball: where the server says it was at step `ack`, compared with where I had it then
  mine(s,ack,hard){const b=this.me,H=this.hist;this.ack=ack;while(H.length&&H[0].n<ack)H.shift();const h=H.length&&H[0].n===ack?H[0]:null;
    let add=0;for(const p of this.pend.values())add+=p.p;b.score=s.score+add;b.boost=s.boost;b.lostD=s.lostD;b.dead=s.dead;if(Math.abs(b.prot-s.prot)>.4)b.prot=s.prot;if(Math.abs(b.slow-s.slow)>.2)b.slow=s.slow;if(!b.mega!==!s.mega)b.mega=s.mega;
    if(ack>=this.useN){if(b.slot!==s.slot){b.slot=s.slot;this.emit('slot')}if(b.pow!==s.pow){b.pow=s.pow;b.powT=s.powT}else if(Math.abs(b.powT-s.powT)>.5)b.powT=s.powT}if(ack>=this.dashN&&Math.abs(b.dashCd-s.dashCd)>.6)b.dashCd=s.dashCd;if(Math.abs(b.flow-s.flow)>.12)b.flow+=(s.flow-b.flow)*.2;
    if(!s.alive){if(b.alive&&!this.fresh){b.alive=false}return}
    const was=b.alive;if(!hard&&was&&!this.fresh&&ack<this.n&&!h)return; // still on its way: wait for an answer about a step I remember
    if(hard||!was||this.fresh||!h){const far=!was||hyp(s.x-b.x,s.z-b.z)>8+b.D*2;if(!far){b.ex+=b.x-s.x;b.ey+=b.y-s.y;b.ez+=b.z-s.z}else b.ex=b.ey=b.ez=0;for(const k of['x','y','z','vx','vy','vz','qx','qy','qz','qw','dashT','jumpCd','dashCd','flow','lift','lump'])b[k]=s[k];this.setD(b,s.D);b.ground=s.ground;b.alive=true;b.out=null;b.X=null;H.length=0;if(ack>=this.n)this.n=ack+4;if(!was){b.combo=0;b.in=null;b.face=Math.atan2(s.vx,s.vz);if(!this.fresh){b.stuck.length=0;this.pend.clear()}this.emit('back')}this.stats.hard++;return}
    let dx=s.x-h.x,dy=s.y-h.y,dz=s.z-h.z;const e=hyp(dx,dz);this.stats.err+=(e-this.stats.err)*.05;if(e<.004)dx=dz=0;if(Math.abs(dy)<.16*b.D+.12&&s.ground===h.g)dy=0;const dvx=s.vx-h.vx,dvy=dy?s.vy-h.vy:0,dvz=s.vz-h.vz,dD=s.D-h.D;
    if(dx||dz||dy){b.x+=dx;b.y+=dy;b.z+=dz;b.ex-=dx;b.ey-=dy;b.ez-=dz;if(b.X!=null){b.X+=dx;b.Y+=dy;b.Z+=dz}}b.vx+=dvx;b.vy+=dvy;b.vz+=dvz;if(Math.abs(dD)>1e-4){this.setD(b,b.D+dD);for(const k of b.stuck)this.seat(b,k)}
    const m=hyp(b.ex,b.ey,b.ez),lim=3+b.D*1.5;if(m>lim){b.ex*=lim/m;b.ey*=lim/m;b.ez*=lim/m}
    for(const o of H){o.x+=dx;o.y+=dy;o.z+=dz;o.vx+=dvx;o.vy+=dvy;o.vz+=dvz;o.D+=dD}
    // turn slowly towards the server's rotation, so that things stick in the same spot for everyone
    const ax=s.qw*-h.qx+s.qx*h.qw+s.qy*-h.qz-s.qz*-h.qy,ay=s.qw*-h.qy-s.qx*-h.qz+s.qy*h.qw+s.qz*-h.qx,az=s.qw*-h.qz+s.qx*-h.qy-s.qy*-h.qx+s.qz*h.qw,aw=s.qw*h.qw+s.qx*h.qx+s.qy*h.qy+s.qz*h.qz,sg=aw<0?-1:1,l=hyp(ax,ay,az);if(l>.01){const an=2*Math.atan2(l,aw*sg)*.12*sg;spin(b,ax/l,ay/l,az/l,an);for(const o of H)spin(o,ax/l,ay/l,az/l,an)}}
  rival(s,lead,snap){const b=this.balls[s.i];if(!b||b===this.me)return;if(b.hold){if(b.hold>this.t&&!snap)return;b.hold=0}const t=min(.3,lead);const nb=!b.alive;s.x+=s.vx*t;s.z+=s.vz*t;if(!s.ground)s.y+=s.vy*t-.5*(22+1.4*s.D)*t*t;else s.y+=height(s.x,s.z)-height(s.x-s.vx*t,s.z-s.vz*t);
    b.vx=s.vx;b.vy=s.vy;b.vz=s.vz;b.ground=s.ground;b.prot=s.prot;b.slow=s.slow;b.mega=s.mega;b.dashT=s.dashT;b.pow=s.pow;b.seenT=this.t;
    if(Math.abs(s.D-b.D)>1e-3){this.setD(b,s.D);for(const k of b.stuck)this.seat(b,k)}
    if(nb||snap||hyp(s.x-b.x,s.z-b.z)>7+s.D*1.5){b.x=s.x;b.y=s.y;b.z=s.z;b.X=null;b.ex=b.ey=b.ez=0;b.qx=s.qx;b.qy=s.qy;b.qz=s.qz;b.qw=s.qw;b.alive=true;if(nb&&!snap)b.in=null;return}
    b.ex+=b.x-s.x;b.ey+=b.y-s.y;b.ez+=b.z-s.z;b.X+=s.x-b.x;b.Y+=s.y-b.y;b.Z+=s.z-b.z;b.x=s.x;b.y=s.y;b.z=s.z;
    const g=b.qx*s.qx+b.qy*s.qy+b.qz*s.qz+b.qw*s.qw<0?-1:1,f=.07;b.qx+=(s.qx*g-b.qx)*f;b.qy+=(s.qy*g-b.qy)*f;b.qz+=(s.qz*g-b.qz)*f;b.qw+=(s.qw*g-b.qw)*f;const l=1/hyp(b.qx,b.qy,b.qz,b.qw);b.qx*=l;b.qy*=l;b.qz*=l;b.qw*=l}
  mover(r,snap){const m=this.w.movers[r.u8()],x=r.i16()/250,z=r.i16()/250,yaw=r.i8()/40,sp=r.u8()/25;if(!m)return;const L=this.lead_||.1,nx=x+Math.sin(yaw)*sp*L,nz=z+Math.cos(yaw)*sp*L;m.mv.go=sp;m.mv.ty=yaw;m.mv.ex=nx-m.x;m.mv.ez=nz-m.z;if(snap||hyp(m.mv.ex,m.mv.ez)>6){m.x=nx;m.z=nz;m.yaw=yaw;m.y=height(nx,nz);m.px=null;m.mv.ex=m.mv.ez=0}}
  op(a,full){const k=a[0];
    if(k===1){const it=this.items[a[1]];this.kp.delete(a[1]);if(it&&!this.pend.has(a[1]))it.alive=false}
    else if(k===7){const it=this.items[a[1]];if(it){it.alive=true;it.born=this.t;this.pend.delete(a[1]);if(it.mv&&it.mv.kind!=='car'){it.x=it.mv.hx;it.z=it.mv.hz;it.y=height(it.x,it.z);it.px=null}}}
    else if(k===2){const b=this.balls[a[1]],q=a[2],id=a[3];if(!b)return;const p=id>=0?this.pend.get(id):null;if(p){this.pend.delete(id);const it=this.items[id];it.alive=false;if(b===this.me){p.k.id=q.id;return}const i=this.me.stuck.indexOf(p.k);if(i>=0)this.me.stuck.splice(i,1)}
      if(b.stuck.length>130)b.stuck.shift();if(full)q.age=9;b.stuck.push(q);this.seat(b,q);if(b===this.me&&!full){rot(b,q.dx,q.dy,q.dz,V);this.emit('stick',{b,t:q.t,s:q.s,p:0,x:b.x+V[0]*b.R,y:b.y+V[1]*b.R,z:b.z+V[2]*b.R});b.combo++}}
    else if(k===3){const o=a[1];o.to=o.to===255?null:this.balls[o.to];if(full)o.a=1;if(o.src<65535){const q=this.loose.find(l=>l.src===o.src&&l.id<0);if(q){q.id=o.id;q.life=o.life;q.vx+=(o.vx-q.vx)*.5;q.vz+=(o.vz-q.vz)*.5;return}}this.loose.push(o)}
    else if(k===4){const i=this.loose.findIndex(o=>o.id===a[1]);if(i>=0)this.loose.splice(i,1)}
    else if(k===5){const b=this.balls[a[1]];if(b){const i=b.stuck.findIndex(q=>q.id===a[2]);if(i>=0)b.stuck.splice(i,1)}}
    else if(k===6){const b=this.balls[a[1]];if(b){b.stuck.length=0;if(b===this.me)this.pend.clear()}}
    else if(k===8||k===9){const q=this.w.boxes[a[1]];if(q)q.on=k===9}}
  // ---- one step on this device
  step(dt){const go=this.phase==='play',me=this.me;for(const b of this.balls){b.X=b.x;b.Y=b.y;b.Z=b.z;b.A=b.qx;b.B=b.qy;b.C=b.qz;b.E=b.qw}for(const m of this.w.movers){m.px=m.x;m.pz=m.z;m.pw=m.yaw}this.t+=dt;if(go)this.time=max(0,this.time-dt);if(this.phase==='over'){this.rest-=dt;return}
    for(const m of this.w.movers){if(!m.alive)continue;const v=m.mv,sp=v.go||0,k=1-Math.exp(-dt*7),dx=(v.ex||0)*k,dz=(v.ez||0)*k;v.ex-=dx;v.ez-=dz;m.yaw+=wrap((v.ty??m.yaw)-m.yaw)*min(1,dt*9);m.x+=Math.sin(m.yaw)*sp*dt+dx;m.z+=Math.cos(m.yaw)*sp*dt+dz;m.y=height(m.x,m.z);v.ph+=sp*dt*(v.kind==='hop'?4.2:5)}
    this.rank();const d=Math.exp(-dt*9);
    for(const b of this.balls){b.ex*=d;b.ey*=d;b.ez*=d;if(!b.alive)continue;
      if(b===me){const q=v=>Math.round(clamp(v,-1,1)*127)/127;b.ix=q(b.ix);b.iz=q(b.iz);const sent={n:this.n,x:b.ix,z:b.iz,t:this.btn};this.btn=0;this.out.push(sent);this.roll(b,dt,go);if(go)this.touchRivals(b);this.hist.push({n:this.n,x:b.x,y:b.y,z:b.z,vx:b.vx,vy:b.vy,vz:b.vz,D:b.D,g:b.ground,qx:b.qx,qy:b.qy,qz:b.qz,qw:b.qw});if(this.hist.length>150)this.hist.shift();this.n++;if(this.out.length>=2)this.flush()}
      else this.coast(b,dt)}
    if(me&&!me.alive){this.out.push({n:this.n++,x:0,z:0,t:0});if(this.out.length>=2)this.flush()}
    for(const[id,p]of this.kp)if(this.t-p.t>1+this.lead_){this.kp.delete(id);this.items[id].alive=true;const i=this.loose.indexOf(p.o);if(i>=0)this.loose.splice(i,1)}
    this.fly(dt);for(const[id,p]of this.pend)if(this.t-p.t>.9+this.lead_){this.pend.delete(id);this.items[id].alive=true;const i=me.stuck.indexOf(p.k);if(i>=0)me.stuck.splice(i,1)}}
  // what I hit, I hit now: the bite or the bounce happens on this screen at once and the town confirms it a moment later
  touchRivals(me){for(const o of this.balls){if(o===me||!o.alive||!me.alive)continue;const dx=o.x+o.ex-me.x-me.ex,dy=o.y+o.ey-me.y-me.ey,dz=o.z+o.ez-me.z-me.ez,d=hyp(dx,dy,dz),r=me.R+o.R;if(d>r)continue;
      if(this.canEat(me,o)&&!this.safe(o)&&!this.mugs(o,me)){o.hold=this.t+.9;o.alive=false;this.say(['chomp',o.i]);const king=this.lead===o&&o.D>1.5,g=Math.sqrt(1+max(.05*min(1,3*o.D/me.D),min(.6*o.D*o.D/me.D/me.D,.5))*(me.boost>0?1.4:1))-1;me.squash=.25;me.flow=1;me.flowT=2;this.emit('eat',{b:me,o,p:Math.round((o.score*.15+20*o.D)*(king?2:1)),king,g});continue}
      if(this.canEat(o,me)&&!this.safe(me)&&!this.mugs(me,o))continue; // the town decides whether I got away
      if(!this.canEat(me,o)&&!this.canEat(o,me)&&(this.eff(o)*.32>this.eff(me)))continue;
      if(hyp(o.x-me.x,o.y-me.y,o.z-me.z)>r||o.hitT>this.t)continue;o.hitT=this.t+.3;const v=hyp(o.vx-me.vx,o.vz-me.vz),rip=this.mugs(me,o);if(rip)me.stealCd=1.6;this.part(me,o,rip?1.5:1);o.clT=this.t+.8;if(!rip)this.emit(this.canEat(me,o)?'guard':'clash',{b:me,o,v})}}
  flush(){const o=this.out;if(!o.length)return;if(this.ws&&this.ws.readyState===1&&this.ws.bufferedAmount<9000){const w=new W(8+o.length*3);w.u8(2).u32(o[o.length-1].n).u8(o.length);for(const s of o)w.i8(s.x*127).i8(s.z*127).u8(s.t);const u=w.out();this.ws.send(u);this.stats.out+=u.length}o.length=0}
  coast(b,dt){const g=22+1.4*b.D,px=b.x,pz=b.z;b.x+=b.vx*dt;b.z+=b.vz*dt;if(b.ground)b.y+=height(b.x,b.z)-height(px,pz);else{b.vy-=g*dt;b.y=max(b.y+b.vy*dt,height(b.x,b.z)+b.R*.98)}
    const dx=b.x-px,dz=b.z-pz,d=hyp(dx,dz);if(d>1e-5){spin(b,dz/d,0,-dx/d,d/b.R);b.face+=wrap(Math.atan2(b.vx,b.vz)-b.face)*min(1,dt*8)}b.spd=d/dt;b.ix=b.vx;b.iz=b.vz;b.squash*=Math.exp(-dt*9);if(this.t-(b.seenT||0)>1.2){b.vx*=.97;b.vz*=.97}}
  stick(b,it){it.alive=false;const c=Math.cos(it.yaw/2),s=Math.sin(it.yaw/2),p0=b.score,k=this.glue(b,it.t,it.x-b.x,it.y+it.hy-b.y,it.z-b.z,{qx:0,qy:s,qz:0,qw:c});k.id=-1;this.gain(b,it.s,it.t);this.pend.set(it.i,{k,t:this.t,p:b.score-p0})}
  pull(){} // the magnet is the server's job
  take(it){it.alive=false}
  // what I knock over flies at once here. If the town does not agree within a second it stands up again
  knock(b,it){const o=super.knock(b,it);o.id=-(this.pid=this.pid%1e6+1);this.kp.set(it.i,{t:this.t,o});return o}
  shed(){}
  fly(dt){const L=this.loose;for(let i=L.length-1;i>=0;i--){const o=L[i],T=TYPES[o.t];o.a+=dt;
      if(o.to){const b=o.to;if(!b.alive){o.to=null;continue}const dx=b.x-o.x,dy=b.y-o.y,dz=b.z-o.z,d=hyp(dx,dy,dz)||1,v=(9+b.D*4)*min(1.6,.5+o.a*2.5);o.vx=dx/d*v+b.vx;o.vy=dy/d*v;o.vz=dz/d*v+b.vz;if(d<b.R+T.d[1]*.5){L.splice(i,1);continue}}
      this.fall(o,T,dt);if(o.a>(o.life||16)+1)L.splice(i,1)}}
  dash(b){const k=super.dash(b);if(k){this.btn|=1;this.dashN=this.n}return k}
  jump(b){const k=super.jump(b);if(k)this.btn|=2;return k}
  use(b){const k=super.use(b);if(k){this.btn|=4;this.useN=this.n}return k}
  respawn(){this.say(['back'])}
}
