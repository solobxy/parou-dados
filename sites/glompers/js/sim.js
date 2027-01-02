// The rules of the game. No drawing here, so a whole round can be tested without a screen.
import {TYPES} from './types.js';
import {TI,makeWorld,height,coast,GN,cl,rng} from './world.js';
export const STICK=.55,EAT=1.05,BEAT=1.14,TINY=.32,START=.5,MAXD=18,SPD=5.6; // stick things up to 55% of your width; people eat anyone 5% smaller, bots need 14%
export const POW={
  magnet:{name:'Magnet',t:[7,9,11],txt:'Pulls in everything you can stick'},
  rocket:{name:'Rocket',t:[3.5,4.3,5],txt:'Huge speed and smashes bigger things'},
  giant:{name:'Giant gum',t:[8,10,12],txt:'You count as 35% bigger'},
  shield:{name:'Bubble',t:[8,10,12],txt:'Nobody can eat you'},
  freeze:{name:'Freeze',t:[4,5,6],txt:'Slows every rival near you'},
  double:{name:'Double glue',t:[10,13,16],txt:'You grow twice as fast'}};
const hyp=Math.hypot,min=Math.min,max=Math.max,cos=Math.cos,sin=Math.sin,PI=Math.PI;
const clamp=(v,a,b)=>v<a?a:v>b?b:v;
export {spin};
export const points=s=>Math.round(5+5*Math.sqrt(s));
export const NAMES=['Mika','Turbo','Jelly','Nugget','Pixel','Waffle','Zuzu','Rocco','Bubbles','Tofu','Maple','Kiwi','Sprout','Dash','Momo','Pepper','Ziggy','Olive','Biscoff','Juno'];

// quaternion helpers on plain objects {qx,qy,qz,qw}
function spin(o,ax,ay,az,ang){const s=sin(ang/2),w=cos(ang/2),x=ax*s,y=ay*s,z=az*s,{qx,qy,qz,qw}=o;
  o.qx=w*qx+x*qw+y*qz-z*qy;o.qy=w*qy-x*qz+y*qw+z*qx;o.qz=w*qz+x*qy-y*qx+z*qw;o.qw=w*qw-x*qx-y*qy-z*qz;
  const l=1/hyp(o.qx,o.qy,o.qz,o.qw);o.qx*=l;o.qy*=l;o.qz*=l;o.qw*=l}
export function rot(q,x,y,z,o,inv){const s=inv?-1:1,a=q.qx*s,b=q.qy*s,c=q.qz*s,w=q.qw,tx=2*(b*z-c*y),ty=2*(c*x-a*z),tz=2*(a*y-b*x);o[0]=x+w*tx+b*tz-c*ty;o[1]=y+w*ty+c*tx-a*tz;o[2]=z+w*tz+a*ty-b*tx;return o}
let seedR=Date.now()%1e9;export const setSeed=v=>{seedR=v};
const V=[0,0,0],U=[0,0,0];

export class Sim{
  constructor(seed=7){this.seed=seed;this.reset()}
  reset(){this.w=makeWorld(this.seed);this.items=this.w.items;this.balls=[];this.loose=[];this.ev=[];this.t=0;this.time=600;this.phase='menu';this.stamp=new Int32Array(this.items.length);this.sn=0;this.rush=false;this.growK=1;this.R=rng(seedR++);this.net=null;this.lid=0;this.src=-1}
  emit(k,o){if(this.ev.length<400)this.ev.push(Object.assign({k},o))}
  addBall(o){const b=Object.assign({i:this.balls.length,bot:true,name:'Bot',x:0,y:0,z:0,vx:0,vy:0,vz:0,D:START,R:START/2,qx:0,qy:0,qz:0,qw:1,ix:0,iz:0,ground:true,score:0,best:0,flow:0,flowT:0,combo:0,dashT:0,dashCd:0,jumpCd:0,lift:0,lump:0,ox:0,oz:0,stuck:[],alive:true,dead:0,prot:0,boost:0,lostD:0,pow:null,powT:0,slot:null,slow:0,eats:0,deaths:0,picked:0,stealCd:0,ai:null,hist:null,own:['magnet','rocket','giant'],lvl:{},face:0,squash:0,maxD:START},o);
    b.face=this.R()*6.28;if(b.bot)b.ai={t:0,tx:0,tz:0,tar:null,mode:'loot',skill:.55+this.R()*.45,nerve:this.R(),stuck:0,av:0,turn:0};this.balls.push(b);this.spawn(b,START);return b}
  start(opts){ // opts: player {name,char,cap,trail,own,lvl}, bots, minutes, looks(i)
    this.reset();this.time=opts.minutes*60;this.total=this.time;this.growK=opts.minutes<=5?1.55:opts.minutes<=3?2:1;this.phase='count';this.count=3.2;
    this.me=opts.player?this.addBall(Object.assign({bot:false},opts.player)):null;const n=[...NAMES].sort(()=>this.R()-.5);
    if(this.me){const m=this.me,F=['donut','apple','can','cupcake','orange','burger','fries','coffee'];for(let i=0;i<14;i++){const q=2+i*.85,a=m.face+Math.sin(i*.3)*.05,x=m.x+sin(a)*q,z=m.z+cos(a)*q;if(coast(x,z)<-4&&!this.solid(x,z)){this.drop(TI[F[i%8]],x,height(x,z)+.3+i*.12,z,0,0,0);this.loose[this.loose.length-1].life=40}}}
    for(let i=0;i<opts.bots;i++)this.addBall(Object.assign({name:n[i%n.length]},opts.looks?opts.looks(i):{}))}
  setD(b,D){b.D=clamp(D,START*.8,MAXD);b.R=b.D/2;if(b.D>b.maxD)b.maxD=b.D}
  spawn(b,D){let best=null,bs=-1;for(let k=0;k<26;k++){const s=[[0,10,20],[0,-62,24],[0,62,24],[-60,0,16],[62,0,14],[-60,-58,16],[62,-60,16],[-62,62,18],[62,62,16]][this.R()*9|0],a=this.R()*6.28,q=Math.sqrt(this.R())*s[2],x=s[0]+cos(a)*q,z=s[1]+sin(a)*q;let d=60;for(const o of this.balls)if(o!==b&&o.alive)d=min(d,hyp(o.x-x,o.z-z)-o.D*2);if(this.hit(x,z,D))d-=80;let n=0;this.near(x,z,6,it=>{if(it.s<D*STICK&&it.par==null&&hyp(it.x-x,it.z-z)<7)n++});d=min(d,32)+min(26,n)*(b.bot?.5:1.6);if(d>bs){bs=d;best=[x,z]}}
    if(b.up)D+=.02*(b.up.start||0);this.setD(b,D);b.x=best[0];b.z=best[1];let nd=1e9;this.near(b.x,b.z,8,it=>{if(it.s<D*STICK&&it.par==null){const q=hyp(it.x-b.x,it.z-b.z);if(q<nd&&q>1){nd=q;b.face=Math.atan2(it.x-b.x,it.z-b.z)}}});b.y=height(b.x,b.z)+b.R+1.2;b.vx=b.vy=b.vz=0;b.alive=true;b.prot=b.bot?2:3.5;b.stuck.length=0;this.net&&this.net.push([6,b.i]);b.flow=0;b.combo=0;b.lift=b.lump=0;b.pow=null;b.slow=0}
  hit(x,z,D){let h=false;this.near(x,z,D,it=>{const t=TYPES[it.t];if(it.s>D*.4&&hyp(it.x-x,it.z-z)<max(it.hx,it.hz)+D)h=true});return h}
  near(x,z,r,f){const n=++this.sn,g=this.w.grid,x0=cl(x-r),x1=cl(x+r),z0=cl(z-r),z1=cl(z+r);for(let j=z0;j<=z1;j++)for(let i=x0;i<=x1;i++){const c=g[j*GN+i];for(let k=0;k<c.length;k++){const id=c[k];if(this.stamp[id]===n)continue;this.stamp[id]=n;const it=this.items[id];if(it.alive)f(it)}}}
  eff(b){return b.D*(b.pow==='giant'?1.35:1)}
  ratio(b){return (b.dashT>0?.76:b.pow==='rocket'?.95:STICK)*(b.pow==='giant'?1.35:1)}

  step(dt){
    if(this.phase==='over')return;for(const b of this.balls){b.X=b.x;b.Y=b.y;b.Z=b.z;b.A=b.qx;b.B=b.qy;b.C=b.qz;b.E=b.qw}for(const m of this.w.movers){m.px=m.x;m.pz=m.z;m.pw=m.yaw}this.t+=dt;
    if(this.phase==='count'){const c=Math.ceil(this.count);this.count-=dt;if(Math.ceil(this.count)!==c&&c<=4&&c>1)this.emit('count',{n:c-1});if(this.count<=.2){this.phase='play';this.emit('go')}}
    if(this.phase==='play'){this.time-=dt;if(!this.rush&&this.time<=60&&this.total>90){this.rush=true;this.emit('rush')}if(this.time<=0){this.time=0;this.phase='over';this.emit('over');return}}
    const go=this.phase==='play';
    this.move(dt);
    if(go){this.rank();for(const b of this.balls){if(!b.alive){b.dead-=dt;if(b.dead<=0&&(b.bot||b.away))this.respawn(b);continue}if(b.bot||b.away)this.think(b,dt)}}
    for(const b of this.balls)if(b.alive)this.roll(b,dt,go);
    if(go){this.meet();this.boxes(dt);for(const b of this.balls)if(b.alive)this.mega(b,dt)}
    this.fly(dt);this.regrow()}

  rank(){const a=this.balls.filter(b=>b.alive).map(b=>b.D).sort((x,y)=>y-x);this.med=a[a.length>>1]||START;this.top=a[0]||START;this.sec=a[1]||START;let l=null,s1=0,s2=0;for(const b of this.balls){if(b.alive&&(!l||b.D>l.D))l=b;if(b.score>s1){s2=s1;s1=b.score}else if(b.score>s2)s2=b.score}this.lead=l;this.s2=s2}
  // far ahead in points: each thing is worth less, so the others can still catch up
  fair(b){const m=1.5*(this.s2||0)+600;return b.score>m?max(.2,Math.pow(m/b.score,1.5)):1}

  // ---- rolling
  roll(b,dt,go){
    const D=b.D,f=b.flow,rk=b.pow==='rocket';
    b.dashCd=max(0,b.dashCd-dt);b.jumpCd=max(0,b.jumpCd-dt);b.prot=max(0,b.prot-dt);b.stealCd=max(0,b.stealCd-dt);b.slow=max(0,b.slow-dt);b.boost=max(0,b.boost-dt);b.squash*=Math.exp(-dt*9);b.ghost=max(0,(b.ghost||0)-dt);if(b.rt)b.rt*=Math.exp(-dt);
    if(b.pow&&(b.powT-=dt)<=0){this.emit('powend',{b,p:b.pow});b.pow=null}
    if(b.pow==='freeze')for(const o of this.balls)if(o!==b&&o.alive&&hyp(o.x-b.x,o.z-b.z)<b.D*4+12)o.slow=.4;
    b.flowT-=dt;if(b.flowT<0){b.flow=max(0,f-dt*.3);if(b.flowT<-1.2)b.combo=0}
    const heavy=1-min(.28,b.lump*.5);let vm=SPD*Math.pow(D,.42)*(.8+.5*f)*heavy*(rk?1.75:1)*(b.slow>0?.45:1);if(b.bot)vm*=.9+.1*b.ai.skill;if(b.up)vm*=1+.01*(b.up.speed||0);
    let il=hyp(b.ix,b.iz),ix=b.ix,iz=b.iz;if(!go||!il&&!rk){ix=iz=0}else{if(il>1){ix/=il;iz/=il;il=1}if(rk&&il<.3){ix=sin(b.face);iz=cos(b.face)}}
    if(b.dashT>0){b.dashT-=dt;const k=vm*2.2;b.vx+=(b.dx*k-b.vx)*min(1,dt*14);b.vz+=(b.dz*k-b.vz)*min(1,dt*14)}
    else{const ac=vm*(ix||iz?3.3/(1+.07*D):.85)*(b.ground?1:.45)*heavy*dt;let ex=ix*vm-b.vx,ez=iz*vm-b.vz;const e=hyp(ex,ez);if(e>ac){ex*=ac/e;ez*=ac/e}b.vx+=ex;b.vz+=ez}
    // hills pull you down, lumps pull you sideways
    const g=22+1.4*D;if(b.ground){const q=max(.6,b.R*.5),sx=(height(b.x+q,b.z)-height(b.x-q,b.z))/(2*q),sz=(height(b.x,b.z+q)-height(b.x,b.z-q))/(2*q);b.vx-=sx*g*.55*dt;b.vz-=sz*g*.55*dt;b.vx+=b.ox*vm*.9*dt;b.vz+=b.oz*vm*.9*dt}
    const px=b.x,pz=b.z;b.x+=b.vx*dt;b.z+=b.vz*dt;
    // the shore pushes back
    const c=coast(b.x,b.z)+b.R*.4;if(c>-2.5){const e=.5,gx=(coast(b.x+e,b.z)-coast(b.x-e,b.z)),gz=(coast(b.x,b.z+e)-coast(b.x,b.z-e)),l=hyp(gx,gz)||1,p=c+2.5;b.x-=gx/l*p;b.z-=gz/l*p;const vn=(b.vx*gx+b.vz*gz)/l;if(vn>0){b.vx-=gx/l*vn*1.4;b.vz-=gz/l*vn*1.4}}
    // up and down
    b.vy-=g*(b.dashT>0&&b.vy<1?.3:1)*dt;b.y+=b.vy*dt;let gr=height(b.x,b.z);if(b.R>2){const q=b.R*.5;gr=max(gr,(height(b.x+q,b.z)+height(b.x-q,b.z)+height(b.x,b.z+q)+height(b.x,b.z-q))/4)}
    this.lumps(b,dt);const was=b.ground,fl=gr+b.R*.985+b.lift;b.ground=false;
    if(b.y<fl){if(b.vy<-4-.5*D){this.emit('land',{b,v:-b.vy});b.squash=min(.3,-b.vy*.014);b.vy*=-.24}else b.vy=max(b.vy,was?-.5:0);b.y=fl;b.ground=true}else if(was&&b.y-fl<.06*D+.05&&b.vy<=0){b.y=fl;b.vy=-.5;b.ground=true}
    b.air=b.ground?0:(b.air||0)+dt;if(b.jb>0){b.jb-=dt;if(this.canJump(b))this.hop(b)}if(b.db>0){b.db-=dt;if(b.dashCd<=0)this.dash(b)}
    for(const p of this.w.pads)if(b.ground&&hyp(b.x-p.x,b.z-p.z)<.9+b.R&&b.D<9){b.vy=Math.sqrt(2*g*(2.6+D*1.3)*p.p);b.ground=false;this.emit('pad',{b})}
    if(b.cn&&b.cn[2]>0)b.cn[2]--;const w0=b.wed||0;
    if(go)this.touch(b,dt);
    // squeezed between two things, or pushing against something without moving: pop up and over it, never get stuck
    if((b.wed||0)>w0)b.jam=(b.jam||0)+dt*2.2;else if((ix||iz)&&b.cn&&b.cn[2]>0&&hyp(b.x-px,b.z-pz)<vm*dt*.12)b.jam=(b.jam||0)+dt;else b.jam=max(0,(b.jam||0)-dt*3);
    if(b.jam>.75){b.jam=0;b.ghost=.55;b.vy=max(b.vy,Math.sqrt(2*g*(.55*D+.35)));b.ground=false;if(ix||iz){b.vx=ix*vm*.7;b.vz=iz*vm*.7}this.emit('pop',{b})}
    const dx=b.x-px,dz=b.z-pz,d=hyp(dx,dz);if(d>1e-5){spin(b,dz/d,0,-dx/d,d/b.R);const a=Math.atan2(b.vx,b.vz);let t=a-b.face;t=((t+PI)%(2*PI)+2*PI)%(2*PI)-PI;b.face+=t*min(1,dt*8)}
    b.spd=d/dt}
  // things that stick out make the ball hop and wobble
  lumps(b,dt){const s=b.stuck,n=s.length;let m=0,wx=0,wz=0,tot=0;if(b.bot&&b.R<1)return void(b.lift*=.9);rot(b,0,-1,0,V,true);const dx=V[0],dy=V[1],dz=V[2];
    for(let i=0;i<n;i++){const k=s[i],dt_=k.dx*dx+k.dy*dy+k.dz*dz;if(dt_>.25){const e=dt_*k.r+k.er*.8*dt_*dt_-b.R;if(e>m)m=e}const w=k.s*k.s;tot+=w;if(!b.bot){rot(b,k.dx*w,k.dy*w,k.dz*w,U);wx+=U[0];wz+=U[2]}}
    m=min(m,b.R*.42)*.62;b.lift+=(m-b.lift)*min(1,dt*(m>b.lift?17:9));let l=0;for(let i=0;i<n;i++)l=max(l,s[i].out);b.lump+=(clamp(l/b.R,0,1)-b.lump)*min(1,dt*3);
    const q=b.R*b.R*9+tot;b.ox=wx/q*.55;b.oz=wz/q*.55}
  // push a ball out of a box (o has x,y,z centre or floor, half sizes, yaw and maybe pitch)
  box(b,o,ramp,hx=o.hx,hy=o.hy,hz=o.hz,cy=o.y){
    const cw=cos(o.yaw),sw=sin(o.yaw);let x=b.x-o.x,y=b.y-cy,z=b.z-o.z,lx=x*cw-z*sw,lz=x*sw+z*cw,ly=y;
    if(ramp){const cp=cos(o.pitch),sp=sin(o.pitch),a=ly*cp+lz*sp,c=-ly*sp+lz*cp;ly=a;lz=c}
    const qx=clamp(lx,-hx,hx),qy=clamp(ly,-hy,hy),qz=clamp(lz,-hz,hz);let nx=lx-qx,ny=ly-qy,nz=lz-qz,d=hyp(nx,ny,nz);if(d>=b.R)return 0;
    if(d<1e-5){nx=lx/hx;nz=lz/hz;ny=0;if(Math.abs(nx)>Math.abs(nz)){nz=0;nx=Math.sign(nx)||1;d=-(hx-Math.abs(lx))}else{nx=0;nz=Math.sign(nz)||1;d=-(hz-Math.abs(lz))}}else{nx/=d;ny/=d;nz/=d}
    const pen=b.R-d;if(ramp){const cp=cos(o.pitch),sp=sin(o.pitch),a=ny*cp-nz*sp,c=ny*sp+nz*cp;ny=a;nz=c}
    const wx=nx*cw+nz*sw,wz=-nx*sw+nz*cw;b.x+=wx*pen;b.y+=ny*pen;b.z+=wz*pen;const vn=b.vx*wx+b.vy*ny+b.vz*wz;
    if(ny<.45&&pen>.0005){const o=b.cn||(b.cn=[0,0,0]);if(o[2]>0&&o[0]*wx+o[1]*wz<-.35)b.wed=(b.wed||0)+1;o[0]=wx;o[1]=wz;o[2]=2}
    if(vn<0){const k=ny>.45?1:vn<-1.6?1.35:1;b.vx-=wx*vn*k;b.vy-=ny*vn*(ny>.45?1:1);b.vz-=wz*vn*k}if(ny>.45)b.ground=true;return ny>.45?.001:max(.001,-vn)}

  // ---- sticking
  touch(b,dt){const E=b.D*this.ratio(b),R=b.R;const mag=b.pow==='magnet'?b.D*1.6+2.2:0;
    const go=it=>{const t=TYPES[it.t];if(t.col==='n')return;const c=cos(it.yaw),s=sin(it.yaw),x=b.x-it.x,y=b.y-it.y,z=b.z-it.z,lx=x*c-z*s,lz=x*s+z*c;
      const d=hyp(lx-clamp(lx,-it.hx,it.hx),y-clamp(y,0,it.hy*2),lz-clamp(lz,-it.hz,it.hz));
      if(it.s<=E){if(d<R*1.04+(b.bot?0:min(.2,.1+.05*b.D)))return this.stick(b,it);if(d<mag)return this.pull(b,it);return}
      if(d>=R)return;let v=0;
      if(b.ghost>0&&it.s<max(4,b.D*3))return;
      if(t.col==='r'){const c=cos(it.yaw),s=sin(it.yaw),L=it.hz,h=it.hy*2,a=Math.atan2(h,L),W={yaw:it.yaw,pitch:-a},q=.4,cx=L/2-sin(a)*q,cyy=h/2-cos(a)*q;W.x=it.x+cx*s;W.z=it.z+cx*c;W.y=it.y+cyy;const v1=this.box(b,W,true,it.hx,q,hyp(L,h)/2);W.x=it.x-L/2*s;W.z=it.z-L/2*c;W.pitch=0;W.y=it.y+h/2;v=max(v1,this.box(b,W,false,it.hx,h/2,L/2));if(v===v1)return}
      else if(t.col==='t')v=this.box(b,it,false,t.tr,it.hy,t.tr,it.y+it.hy);else if(t.col==='u')v=this.box(b,it,false,it.hx,it.hy*.3,it.hz,it.y+it.hy*1.7);else v=this.box(b,it,false,it.hx,it.hy,it.hz,it.y+it.hy);
      if(v>1.2+b.D*.5){if(!(it.wob>.35))it.wob=1;b.flow*=.55;this.emit('bump',{b,it,v:min(1,v/8)});}};
    this.near(b.x,b.z,R+.3+mag,go);for(const m of this.w.movers)if(m.alive&&Math.abs(m.x-b.x)<R+mag+6&&Math.abs(m.z-b.z)<R+mag+6)go(m)}
  take(it){it.alive=false;this.net&&this.net.push([1,it.i]);it.back=this.t+26+min(50,it.s*7)+this.R()*14;if(it.kids)for(const k of it.kids){const q=this.items[k];if(q.alive&&q.par===it.i){q.alive=false;q.back=it.back+.5;this.drop(q.t,q.x,q.y+.1,q.z,(this.R()-.5)*3,3,(this.R()-.5)*3)}}}
  pull(b,it){this.take(it);this.drop(it.t,it.x,it.y+it.hy,it.z,0,2,0,b)}
  drop(t,x,y,z,vx,vy,vz,to){if(this.loose.length>150){const o=this.loose.shift();this.net&&this.net.push([4,o.id])}const o={id:this.lid=this.lid+1&65535,t,s:TYPES[t].s,x,y,z,vx,vy,vz,yaw:this.R()*6.28,sp:(this.R()-.5)*9,a:0,to:to||null};this.loose.push(o);this.net&&this.net.push([3,o]);return o}
  stick(b,it){this.take(it);this.src=it.i;const c=cos(it.yaw/2),s=sin(it.yaw/2);this.glue(b,it.t,it.x-b.x,it.y+it.hy-b.y,it.z-b.z,{qx:0,qy:s,qz:0,qw:c});this.src=-1;
    this.gain(b,it.s,it.t)}
  glue(b,t,x,y,z,q){const T=TYPES[t],l=hyp(x,y,z)||1;x/=l;y/=l;z/=l;rot(b,x,y,z,V,true);
    const a=-b.qx,d=-b.qy,e=-b.qz,w=b.qw,k={t,s:T.s,dx:V[0],dy:V[1],dz:V[2],age:0,die:0,
      qx:w*q.qx+a*q.qw+d*q.qz-e*q.qy,qy:w*q.qy-a*q.qz+d*q.qw+e*q.qx,qz:w*q.qz+a*q.qy-d*q.qx+e*q.qw,qw:w*q.qw-a*q.qx-d*q.qy-e*q.qz};
    // how thick the thing is in the direction it sticks out
    rot(k,1,0,0,U);let er=Math.abs(U[0]*V[0]+U[1]*V[1]+U[2]*V[2])*T.d[0]/2;rot(k,0,1,0,U);er+=Math.abs(U[0]*V[0]+U[1]*V[1]+U[2]*V[2])*T.d[1]/2;rot(k,0,0,1,U);er+=Math.abs(U[0]*V[0]+U[1]*V[1]+U[2]*V[2])*T.d[2]/2;
    k.er=er;let up=0;const R=b.R;for(const o of b.stuck){const c=o.dx*k.dx+o.dy*k.dy+o.dz*k.dz;if(c<.5)continue;const reach=(o.s+k.s)*.34/(o.r||R),an=Math.acos(min(1,c));if(an<reach)up=max(up,(o.up||0)+o.er*1.05*(1-an/reach))}k.up=min(up,.42*R);b.stuck.push(k);this.seat(b,k);k.id=b.kid=(b.kid||0)+1&65535;this.net&&this.net.push([2,b.i,k,this.src]);const mx=b.bot?26:110;
    if(b.stuck.length>mx){let w=1e9,wi=0;for(let i=0;i<b.stuck.length-8;i++){const o=b.stuck[i],v=o.s*(o.die?0:1);if(v<w){w=v;wi=i}}const o=b.stuck.splice(wi,1)[0];this.net&&this.net.push([5,b.i,o.id])}return k}
  seat(b,k){const u=min(k.up||0,.3*b.R),e=k.er*.8;k.r=b.R+e*.3+u-b.R*.02;k.out=e*1.3+u} // things sit pressed into the shell and a bit smaller, so the ball always looks like the big one
  gain(b,s,t,mul=1){const pr=b.D;let g=.25*s*s*this.growK*mul;if(b.bot)g*=.5+.42*b.ai.skill;g*=1+1.7*max(0,1-b.D/3);if(b.boost>0)g*=2.4;if(b.pow==='double')g*=2;
    g/=1+Math.pow(b.D/7,1.4); // giants need far more stuff for the same jump in size
    if(this.lead===b&&b.D>1.3*this.sec&&b.D>1.5)g*=max(.28,Math.pow(1.3*this.sec/b.D,1.3)); // the leader slows down when far ahead
    this.setD(b,Math.sqrt(b.D*b.D+g));for(const k of b.stuck)this.seat(b,k);
    b.combo++;b.flow=min(1,b.flow+.035+.3*s/b.D); // b.rt: a giant sweeping up a hundred things a second earns less for each
    b.flowT=1.25;b.picked++;b.rt=(b.rt||0)+1;const p=max(1,Math.round(points(s)*clamp(s/b.D/.3,.05,1)*(1+b.flow)*(this.rush?2:1)*this.fair(b)/(1+.3*b.rt)));b.score+=p;b.best=max(b.best,b.score);
    if(!b.bot||b.D>1)this.emit('stick',{b,t,s,p,x:b.x,y:b.y,z:b.z});
    if(!b.bot&&t===TI.coin)this.emit('coin',{b});
    if(b.boost>0&&b.D>=b.lostD*.85){b.boost=0;if(!b.bot)this.emit('caught',{b})}}
  shed(b,n,loss){for(let i=0;i<n&&b.stuck.length;i++){const k=b.stuck.splice(max(0,b.stuck.length-1-(this.R()*12|0)),1)[0];if(!k)break;this.net&&this.net.push([5,b.i,k.id]);rot(b,k.dx,k.dy,k.dz,V);const sp=3+b.D*.8;this.drop(k.t,b.x+V[0]*k.r,b.y+V[1]*k.r,b.z+V[2]*k.r,V[0]*sp+b.vx*.3,4+b.D*.5,V[2]*sp+b.vz*.3)}if(loss)this.setD(b,b.D*(1-loss))}
  // loose pieces fly, bounce, and can be picked up by anyone
  fly(dt){const L=this.loose;for(let i=L.length-1;i>=0;i--){const o=L[i],T=TYPES[o.t];o.a+=dt;let got=false;
      if(o.to){const b=o.to;if(!b.alive){o.to=null;continue}const dx=b.x-o.x,dy=b.y-o.y,dz=b.z-o.z,d=hyp(dx,dy,dz)||1,v=(9+b.D*4)*min(1.6,.5+o.a*2.5);o.vx=dx/d*v+b.vx;o.vy=dy/d*v;o.vz=dz/d*v+b.vz;if(d<b.R+T.d[1]*.5+v*dt){got=b}}
      else{if(o.a>.45)for(const b of this.balls)if(b.alive&&o.s<=b.D*this.ratio(b)&&hyp(b.x-o.x,b.y-o.y-T.d[1]/2,b.z-o.z)<b.R+max(T.d[0],T.d[1])*.45+(b.bot?0:.15)){got=b;break}}
      this.fall(o,T,dt);
      if(got){L.splice(i,1);this.net&&this.net.push([4,o.id]);this.glue(got,o.t,o.x-got.x,o.y+T.d[1]/2-got.y,o.z-got.z,{qx:0,qy:sin(o.yaw/2),qz:0,qw:cos(o.yaw/2)});this.gain(got,o.s,o.t,o.to?1:.8)}else if(o.a>(o.life||16))L.splice(i,1)}}
  fall(o,T,dt){if(!o.to)o.vy-=24*dt;o.x+=o.vx*dt;o.y+=o.vy*dt;o.z+=o.vz*dt;o.yaw+=o.sp*dt;if(o.to)return;const g=height(o.x,o.z);o.rest=false;
    if(o.y<=g&&o.vy<=0){const v=-o.vy;o.y=g;if(v>2.2){o.vy=v*.34;o.vx*=.7;o.vz*=.7;o.sp*=.5}else{o.vy=0;o.rest=true;const k=Math.exp(-dt*9);o.vx*=k;o.vz*=k;o.sp*=k}}
    if(o.s>.7&&o.y-g<2)this.near(o.x,o.z,o.s*.5,it=>{const t=TYPES[it.t];if(it.s<.9||it.hy<.35||t.col==='n'||t.col==='r'||o.y>it.y+it.hy*1.6)return;const c=cos(it.yaw),s=sin(it.yaw),x=o.x-it.x,z=o.z-it.z,k=t.col==='t',hx=k?t.tr:it.hx,hz=k?t.tr:it.hz,m=min(T.d[0],T.d[2])*.5,lx=x*c-z*s,lz=x*s+z*c,px=hx+m-Math.abs(lx),pz=hz+m-Math.abs(lz);if(px<=0||pz<=0)return;let ax=0,az=0;if(px<pz)ax=(lx<0?-1:1)*min(px,dt*5);else az=(lz<0?-1:1)*min(pz,dt*5);o.x+=ax*c+az*s;o.z+=-ax*s+az*c})}
  regrow(){if((this._rg=(this._rg||0)+1)%20)return;for(const it of this.items)if(!it.alive&&it.back<this.t){if(it.par!=null&&!this.items[it.par].alive){it.back=this.t+2;continue}let ok=true;for(const b of this.balls)if(b.alive&&hyp(b.x-it.x,b.z-it.z)<b.D*(b.bot?1.2:3.2)+max(it.hx,it.hz)+(b.bot?3:9)){ok=false;break}
      if(ok){it.alive=true;it.born=this.t;if(it.mv&&it.mv.kind!=='car'){it.x=it.mv.hx;it.z=it.mv.hz;it.y=height(it.x,it.z)}this.net&&this.net.push([7,it.i])}else it.back=this.t+2}}

  // ---- rivals
  // who can eat whom: people only need to be a little bigger, bots clearly bigger, and bots leave crumbs alone
  canEat(a,b){const q=this.eff(a)/this.eff(b),h=!a.bot||a.person;return q>=(h?EAT:BEAT)&&(h||q<1/TINY)}
  safe(b){return b.prot>0||b.pow==='shield'}
  meet(){const B=this.balls;for(let i=0;i<B.length;i++){const a=B[i];if(!a.alive)continue;for(let j=i+1;j<B.length;j++){const b=B[j];if(!b.alive||!a.alive)continue;const d=hyp(b.x-a.x,b.y-a.y,b.z-a.z);if(d<=a.R+b.R)this.contact(a,b)}}}
  mugs(s,b){if(!(s.dashT>0&&b.dashT<=0&&s.stealCd<=0)||this.eff(b)>4*this.eff(s))return false;const x=b.x-s.x,z=b.z-s.z;return s.vx*x+s.vz*z>-(b.vx*x+b.vz*z)} // the smaller one dashed into the bigger one, and not the other way round
  contact(a,b){const big=this.eff(a)>this.eff(b)?a:b,sml=big===a?b:a,can=this.canEat(big,sml);
    // dash into someone bigger: you rip pieces off them and bounce away
    if(this.mugs(sml,big)&&this.eff(big)>this.eff(sml)*1.02){sml.stealCd=1.6;if(!sml.bot)sml.prot=max(sml.prot,.9);const n=min(7,big.stuck.length);this.shed(big,n,.045);this.setD(sml,Math.sqrt(sml.D*sml.D+min(.03*big.D*big.D,.12*sml.D*sml.D)));const p=Math.round(big.score*.03)+10;big.score=max(0,big.score-p);sml.score+=p;this.emit('steal',{b:sml,o:big,p});this.part(sml,big,1.5);return}
    if(can&&!this.safe(sml)){this.eat(big,sml);return}
    if(!can&&this.eff(big)*TINY>=this.eff(sml))return; // crumbs slip under giant bots
    const v=hyp(a.vx-b.vx,a.vz-b.vz),g=can&&this.safe(sml);this.part(a,b,1);if(g){if(!(big.gT>this.t)){big.gT=this.t+.4;this.emit('guard',{b:big,o:sml})}}else if(v>3){this.emit('clash',{b:a,o:b,v});if(!this.safe(sml)){const l=hyp(a.vx,a.vz)<hyp(b.vx,b.vz)?a:b;this.shed(l,2,.01)}}}
  part(a,b,k){let dx=a.x-b.x,dz=a.z-b.z;const d=hyp(dx,dz)||1;dx/=d;dz/=d;const ma=a.D*a.D,mb=b.D*b.D,o=max(0,a.R+b.R-d)+.02,v=(4+.5*min(a.D,b.D)*2)*k,wa=mb/(ma+mb),wb=ma/(ma+mb);a.x+=dx*o*wa;a.z+=dz*o*wa;b.x-=dx*o*wb;b.z-=dz*o*wb;a.vx+=dx*v*wa*2;a.vz+=dz*v*wa*2;b.vx-=dx*v*wb*2;b.vz-=dz*v*wb*2;a.dashT=min(a.dashT,.02)}
  eat(a,b){const king=this.lead===b&&b.D>1.5,p=Math.round((b.score*.15+20*b.D)*(king?2:1)*this.fair(a)),n=min(9,b.stuck.length);
    for(let i=0;i<n;i++){const k=b.stuck[b.stuck.length-1-i];rot(b,k.dx,k.dy,k.dz,V);const q={};if(k.s<a.D*.8&&i%2)this.glue(a,k.t,b.x-a.x+V[0]*b.R,b.y-a.y+V[1]*b.R,b.z-a.z+V[2]*b.R,{qx:0,qy:0,qz:0,qw:1});else this.drop(k.t,b.x+V[0]*b.R,b.y+V[1]*b.R,b.z+V[2]*b.R,V[0]*6,6+b.D*.4,V[2]*6)}
    let g=min(.45*b.D*b.D,.4*a.D*a.D)*(a.boost>0?1.4:1);if(this.lead===a&&a.D>1.3*this.sec)g*=max(.15,Math.pow(1.3*this.sec/a.D,1.6));this.setD(a,Math.sqrt(a.D*a.D+g));for(const k of a.stuck)this.seat(a,k);a.score+=p;a.best=max(a.best,a.score);a.eats++;a.flow=1;a.flowT=2;a.squash=.25;if(a.pow!=='shield')a.prot=0;
    b.alive=false;b.mega=0;b.deaths++;b.lostD=b.D;b.by=a;b.dead=b.bot?3+this.R()*3:0;const keep=Math.round(b.score*.4);b.lostS=b.score-keep;b.score=keep;this.emit('eat',{b:a,o:b,p,king})}
  // comeback: keep 40% of the score, start with a bit of your old size and grow twice as fast until you catch up
  respawn(b){const D=clamp(max(this.floor(),b.lostD*.35),START,max(START,this.top*.45));this.spawn(b,D);b.boost=75;b.lostD=max(b.lostD,D*1.8);this.emit('spawn',{b})}

  floor(){const u=1-this.time/this.total;return START+3.2*Math.pow(u,1.4)} // later in the round you come back bigger
  mega(b,dt){if(!b.mega&&b.D>=MAXD-.01){b.mega=9;this.emit('mega',{b})}
    if(b.mega>0&&(b.mega-=dt)<=0){b.mega=0;const p=Math.round(1500*(this.rush?2:1)*this.fair(b));b.score+=p;const n=b.stuck.length;for(let i=0;i<n;i++){const k=b.stuck[i];rot(b,k.dx,k.dy,k.dz,V);const v=8+this.R()*16;this.drop(k.t,b.x+V[0]*b.R,b.y+Math.abs(V[1])*b.R,b.z+V[2]*b.R,V[0]*v,10+this.R()*12,V[2]*v)}
      b.stuck.length=0;this.net&&this.net.push([6,b.i]);this.setD(b,5);b.y+=4;b.vy=14;b.prot=4;b.bursts=(b.bursts||0)+1;this.emit('burst',{b,p})}}
  // ---- abilities
  // both remember a press that came a moment too early, and they work together: dash in the air, or jump out of a dash for a long leap
  dash(b){if(!b.alive||this.phase!=='play')return false;if(b.dashCd>0){if(b.dashCd<.18)b.db=.2;return b.db>0}b.db=0;let x=b.ix,z=b.iz,l=hyp(x,z);if(l<.2){x=sin(b.face);z=cos(b.face);l=1}b.dx=x/l;b.dz=z/l;b.dashT=.42+.014*b.D;b.dashCd=3.2*(1-.03*(b.up?b.up.dash||0:0));if(!b.ground)b.vy=max(b.vy*.5,1.2+.5*b.D);this.emit('dash',{b,air:!b.ground});return true}
  canJump(b){return b.jumpCd<=0&&(b.ground||(b.air||0)<.13&&b.vy<2)}
  jump(b){if(!b.alive||this.phase!=='play')return false;if(!this.canJump(b)){b.jb=.17;return true}this.hop(b);return true}
  hop(b){const g=22+1.4*b.D,leap=b.dashT>0;b.jb=0;b.vy=Math.sqrt(2*g*(.95*b.D+.55)*(leap?1.2:1));if(leap)b.dashT+=.12;b.ground=false;b.air=1;b.jumpCd=.75;this.emit('jump',{b,leap})}
  use(b){if(!b.slot||!b.alive||this.phase!=='play')return false;const p=b.slot;b.slot=null;b.pow=p;b.powT=POW[p].t[(b.lvl[p]||1)-1];if(p==='rocket')b.prot=max(b.prot,.3);this.emit('power',{b,p});return true}
  boxes(dt){for(const q of this.w.boxes){if(!q.on){if(q.back<this.t){q.on=true;this.net&&this.net.push([9,this.w.boxes.indexOf(q)])}continue}for(const b of this.balls)if(b.alive&&!b.slot&&hyp(b.x-q.x,b.z-q.z)<b.R+.7&&b.y-b.R<q.y+1.9){q.on=false;this.net&&this.net.push([8,this.w.boxes.indexOf(q)]);q.back=this.t+18;b.slot=b.own[this.R()*b.own.length|0];this.emit('box',{b,q,p:b.slot});break}}
    // a giant far ahead of everyone slowly crumbles while it is not collecting
    const l=this.lead;if(l&&l.D>3&&l.D>1.45*this.sec){this.setD(l,l.D*(1-(l.flow<.3?.014:.005)*dt));if(this.R()<dt*.7)this.shed(l,1,0)}}

  // ---- bots
  think(b,dt){const a=b.ai;a.t-=dt;a.hunt=(a.hunt||0)-dt;a.mug=(a.mug||0)-dt;a.rest=(a.rest||0)-dt;
    if(a.t<=0){a.t=.18+.3*(1-a.skill)+this.R()*.12;let fx=0,fz=0,fl=0,prey=null,pv=0;
      for(const o of this.balls){if(o===b||!o.alive)continue;const dx=o.x-b.x,dz=o.z-b.z,d=hyp(dx,dz)-o.R-b.R;
        if(this.canEat(o,b)&&b.pow!=='shield'){const s=3+o.D*1.5+4*a.skill;if(d<2.5+b.D*1.5&&b.dashCd<=0&&o.D<b.D*3&&o.dashT<=0&&a.nerve>.45&&b.stealCd<=0&&this.R()<(o.bot?.5:.16)*a.skill){b.ix=dx/(d+o.R+b.R);b.iz=dz/(d+o.R+b.R);if(d<1.2+b.D*.9)this.dash(b);a.mug=.7}if(d<s&&!(a.mug>0)){const w=(1-d/s);fx-=dx/(d+o.R+b.R)*w;fz-=dz/(d+o.R+b.R)*w;fl=max(fl,w)}}
        else if(this.eff(b)>this.eff(o)*BEAT*1.03&&o.D>b.D*TINY&&!this.safe(o)){const s=(3+b.D*2.3)*(.3+.8*a.nerve);if(d<s&&a.rest<=0){const v=o.D/b.D*(1-d/s)*(this.lead===o?1.5:1)*(o.bot?1:.6);if(v>pv){pv=v;prey=o}}}}
      if(fl>.12){a.mode='flee';const l=hyp(fx,fz)||1;a.tx=b.x+fx/l*14;a.tz=b.z+fz/l*14;const c=coast(a.tx,a.tz);if(c>-6){a.tx*=.5;a.tz*=.5}if(fl>.55&&this.R()<.5*a.skill)this.dash(b)}
      else if(prey&&(a.hunt>0||this.R()<.1+.5*a.nerve)){if(!(a.hunt>0)){a.hunt=1.6+2*a.nerve;a.chase=0}if(++a.chase>9+10*a.nerve){a.rest=5+this.R()*6;a.hunt=0}a.mode='hunt';const k=.35;a.tx=prey.x+prey.vx*k;a.tz=prey.z+prey.vz*k;if(hyp(prey.x-b.x,prey.z-b.z)<b.D*2+2&&this.R()<.25*a.skill)this.dash(b)}
      else{a.mode='loot';if(!a.tar||!a.tar.alive||this.R()<.12)a.tar=this.seek(b);if(a.tar){a.tx=a.tar.x;a.tz=a.tar.z}else if(hyp(a.tx-b.x,a.tz-b.z)<3+b.D||this.R()<.04){const s=[[0,0],[0,-62],[0,62],[-62,0],[62,0],[-60,-60],[60,-60],[-62,62],[62,62]][this.R()*9|0];a.tx=s[0]+(this.R()-.5)*30;a.tz=s[1]+(this.R()-.5)*30}}
      if(b.slot&&(this.R()<.1||a.mode==='flee'&&(b.slot==='shield'||b.slot==='rocket')||a.mode==='hunt'))this.use(b);
      if(a.mode==='loot'&&b.dashCd<=0&&this.R()<.03)this.dash(b)}
    const dx=a.tx-b.x,dz=a.tz-b.z,l=hyp(dx,dz)||1;let x=dx/l,z=dz/l;
    if((b.spd||0)<.9*Math.pow(b.D,.4)&&l>1)a.stuck+=dt;else a.stuck=max(0,a.stuck-dt*2);if(a.stuck>.6){(a.bad||=[]).push(a.tar);if(a.bad.length>6)a.bad.shift();a.av=.8+this.R()*1.1;a.turn=(this.R()<.5?1:-1)*(1.3+this.R());a.stuck=0;a.tar=null;if(this.R()<.5)this.jump(b)}
    if(a.av>0){a.av-=dt;const c=cos(a.turn),s=sin(a.turn),t=x*c-z*s;z=x*s+z*c;x=t}
    const k=min(1,dt*(3+5*a.skill));b.ix+=(x-b.ix)*k;b.iz+=(z-b.iz)*k}
  seek(b){const E=b.D*STICK*.97;let best=null,bv=0;const r=min(75,5+b.D*6.5);const f=it=>{if(it.s>E||it.s<b.D*.05||it.par!=null&&b.D<1.6||b.ai.bad&&b.ai.bad.includes(it))return;const d=hyp(it.x-b.x,it.z-b.z);if(d>r||TYPES[it.t].col==='n')return;const v=it.s*it.s/(d+b.D*.9+.4)*(.6+this.R()*.8);if(v>bv&&coast(it.x,it.z)+b.R*.4<-2){bv=v;best=it}};
    this.near(b.x,b.z,min(r,14+b.D*3),f);if(!best&&r>14)this.near(b.x,b.z,r,f);if(b.D>1.8)for(const m of this.w.movers)if(m.alive)f(m);return best}

  // ---- people, animals and traffic
  move(dt){for(const it of this.w.movers){if(!it.alive)continue;const m=it.mv;
      if(m.kind==='car'){const p=m.L[m.n],dx=p[0]-it.x,dz=p[1]-it.z,d=hyp(dx,dz);if(d<4){m.n=(m.n+1)%4;continue}let sp=m.sp;for(const b of this.balls)if(b.alive&&b.D>1&&hyp(b.x-it.x-dx/d*5,b.z-it.z-dz/d*5)<b.R+3)sp=0;const a=Math.atan2(dx,dz);let t=a-it.yaw;t=((t+PI)%(2*PI)+2*PI)%(2*PI)-PI;it.yaw+=clamp(t,-dt*1.6,dt*1.6);it.x+=sin(it.yaw)*sp*dt;it.z+=cos(it.yaw)*sp*dt;it.y=height(it.x,it.z);continue}
      let thr=null,td=1e9;if(((it.i+(this._rg||0))&7)===0||m.pan>0)for(const b of this.balls)if(b.alive&&b.D*STICK>it.s*.9){const d=hyp(b.x-it.x,b.z-it.z)-b.R;if(d<3.5+b.D*.9&&d<td){td=d;thr=b}}
      if(thr){if(m.pan<=0&&!thr.bot)this.emit('scare',{it});m.pan=1.6;const dx=it.x-thr.x,dz=it.z-thr.z,l=hyp(dx,dz)||1;m.tx=it.x+dx/l*9;m.tz=it.z+dz/l*9}
      m.pan-=dt;m.w-=dt;const pan=m.pan>0,dx=m.tx-it.x,dz=m.tz-it.z,d=hyp(dx,dz);
      if(d<.4){if(m.w<=0){m.tx=m.x0+(m.x1-m.x0)*this.R();m.tz=m.z0+(m.z1-m.z0)*this.R();if(hyp(m.tx-it.x,m.tz-it.z)>22){m.tx=it.x+(m.tx-it.x)*.4;m.tz=it.z+(m.tz-it.z)*.4}m.w=this.R()*3}m.go=0;continue}
      if(!pan&&m.w>0&&d<1){m.go=0;continue}
      const sp=m.sp*(pan?2.7:1);const a=Math.atan2(dx,dz);let t=a-it.yaw;t=((t+PI)%(2*PI)+2*PI)%(2*PI)-PI;it.yaw+=clamp(t,-dt*7,dt*7);let nx=it.x+sin(it.yaw)*sp*dt,nz=it.z+cos(it.yaw)*sp*dt;
      if(coast(nx,nz)>-4||((it.i+(this._rg||0))&3)===0&&this.solid(nx,nz)){m.tx=m.hx;m.tz=m.hz;it.yaw+=2.2;m.w=0}else{it.x=nx;it.z=nz}it.y=height(it.x,it.z);m.go=sp;m.ph+=sp*dt*(m.kind==='hop'?4.2:5)}}
  solid(x,z){let h=false;this.near(x,z,.1,it=>{if(it.hy>.45&&it.s>.9){const t=TYPES[it.t],c=cos(it.yaw),s=sin(it.yaw),a=x-it.x,b=z-it.z,k=t.col==='t';if(Math.abs(a*c-b*s)<(k?t.tr:it.hx)+.2&&Math.abs(a*s+b*c)<(k?t.tr:it.hz)+.2)h=true}});return h}
}
