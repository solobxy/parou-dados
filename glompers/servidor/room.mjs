// One town that never closes: a round runs, people walk in and out of it, bots keep the empty places warm.
import {Sim,NAMES,setSeed,START} from './game/sim.js';
import {TYPES} from './game/types.js';import {CHARS,CAPS,TRAILS,AURAS,BITES} from './game/items.js';import {TI} from './game/world.js';
import {W,putOp,putBall,putMe,STEP,SNAP,MAXP,POWS} from './game/wire.js';
export const BOTS=12,MIN=10,BREAK=14;
const NC=CHARS.length,NK=CAPS.length,NT=TRAILS.length,NA=AURAS.length,NB=BITES.length,ri=n=>Math.random()*n|0;
const PV_KINDS=new Set(['count','go','rush','eat','steal','clash','guard','box','power','powend','mega','burst','caught','coin','scare','pad','knock','dash','land','jump','pop','spawn']);
const SIG=TYPES.map(t=>t.id).join();
export class Room{
  constructor(id=1,minutes=MIN,bots=BOTS){this.id=id;this.min=minutes;this.bots=bots;this.C=new Map();this.tick=0;this.round=0;this.open()}
  open(){setSeed(Date.now()%1e9+this.id);const s=this.s=this.s||new Sim(7);s.reset();s.net=null;this.round++;s.time=s.total=this.min*60;s.growK=1;s.phase='count';s.count=3.2;s.me=null;this.rest=0;
    const people=[...this.C.values()].filter(c=>c.p);this.names=[...NAMES].sort(()=>Math.random()-.5);for(const c of people){const b=s.addBall({bot:false,...this.look(c.p)});b.c=c;c.i=b.i;c.fresh=true}
    while(s.balls.length<this.bots)this.bot(s.balls.length);s.net=[];this.meta=null}
  look(p){return{name:p.name,ch:p.ch,ck:p.cap,ct:p.tr,ca:p.au,cb:p.bt,own:p.own,lvl:p.lvl,up:p.up}}
  bot(i){const s=this.s,used=new Set(s.balls.filter(Boolean).map(b=>b.name)),name=this.names.find(n=>!used.has(n))||'Bot '+i;return this.put(i,{bot:true,name,ch:ri(NC),ck:ri(NK),ct:ri(NT),ca:Math.random()<.35?ri(NA):0,cb:Math.random()<.5?ri(NB):0,own:POWS,lvl:{}})}
  put(i,o){const s=this.s;if(i>=s.balls.length)return s.addBall(o);const b=s.addBall(o);s.balls.pop();b.i=i;s.balls[i]=b;return b}
  // the server restarts when the game is updated: the round, every ball and everything stuck to it is kept
  save(){const s=this.s,num=b=>{const o={};for(const k in b)if(typeof b[k]==='number'||typeof b[k]==='boolean'||typeof b[k]==='string'||b[k]===null)o[k]=b[k];o.c=undefined;return o};if(s.phase==='over'||!this.humans)return null;return{v:SIG,at:Date.now(),t:s.t,time:s.time,total:s.total,phase:s.phase,count:s.count,rush:s.rush,round:this.round,names:this.names,gone:s.items.filter(i=>!i.alive).map(i=>[i.i,i.back]),boxes:s.w.boxes.map(q=>[q.on?1:0,q.back]),balls:s.balls.map(b=>({...num(b),own:b.own,lvl:b.lvl,up:b.up,man:!b.bot,tok:b.tok||null,p:b.c&&b.c.p||null,stuck:b.stuck}))}}
  load(d){if(!d||Date.now()-d.at>120000)return false;const s=this.s,same=d.v===SIG;s.reset();s.t=d.t;s.time=d.time;s.total=d.total;s.phase=d.phase;s.count=d.count;s.rush=d.rush;s.me=null;this.round=d.round;this.names=d.names;this.C.clear();
    if(same){for(const[i,b]of d.gone){s.items[i].alive=false;s.items[i].back=b}d.boxes.forEach(([on,b],i)=>{const q=s.w.boxes[i];if(q){q.on=!!on;q.back=b}})}
    for(const o of d.balls){const{man,p,stuck,...f}=o,b=s.addBall({bot:true});Object.assign(b,f,{stuck:same?stuck:[],bot:!man,c:null,out:null,ai:null});b.i=s.balls.length-1;if(b.D)s.setD(b,b.D);this.brain(b);if(man&&p){b.away=true;const c={id:'r'+b.i,tok:b.tok,p,q:[],n:0,gone:Date.now(),i:b.i,send(){},buf:()=>0};b.c=c;this.C.set(c.id,c)}else b.tok=null}
    s.ev.length=0;s.net=[];return true}
  get humans(){let n=0;for(const c of this.C.values())if(c.p)n++;return n}
  // ---- people
  join(c,p){const s=this.s;c.p=p;c.q=[];c.n=0;c.warm=false;c.seen=Date.now();let i=-1,w=1e9;
    const old=p.tok&&s.balls.find(b=>b.tok===p.tok&&(!b.c||b.c.gone));
    if(old){if(old.c)this.C.delete(old.c.id);i=old.i;old.c=c;old.bot=false;old.away=false;old.ai=null;old.tok=c.tok=p.tok}
    else{for(const b of s.balls)if(b.bot&&!b.tok&&b.score<w){w=b.score;i=b.i}if(i<0)i=s.balls.length;const b=this.put(i,{bot:false,...this.look(p)});b.c=c;b.tok=c.tok;if(s.phase==='play'){s.setD(b,Math.min(Math.max(s.floor(),START),Math.max(START,(s.top||START)*.4)));b.y+=b.R;b.lostD=Math.max(b.D*1.8,(s.med||1)*.95);b.boost=60}}
    c.i=i;c.fresh=true;this.C.set(c.id,c);this.tell(['p',this.card(s.balls[i])],c);return true}
  leave(c,keep){const s=this.s,b=s.balls[c.i];if(!this.C.has(c.id))return;if(keep&&b&&b.c===c){c.gone=Date.now();b.away=true;this.brain(b);return}
    this.C.delete(c.id);if(b&&b.c===c){b.c=null;b.tok=null;b.away=false;b.bot=true;this.brain(b);b.name=this.names.find(n=>!s.balls.some(o=>o.name===n))||b.name;this.tell(['p',this.card(b)])}}
  brain(b){if(!b.ai)b.ai={t:0,tx:b.x,tz:b.z,tar:null,mode:'loot',skill:.55+Math.random()*.4,nerve:Math.random(),stuck:0,av:0,turn:0}}
  card(b){return[b.i,b.name,b.ch|0,b.ck|0,b.ct|0,b.bot?1:0,b.ca|0,b.cb|0]}
  tell(m,not){const t=JSON.stringify(m);for(const c of this.C.values())if(c!==not&&!c.gone&&c.p)c.send(t)}
  input(c,r){const last=r.u32(),n=r.u8();c.seen=Date.now();const b=this.s.balls[c.i];if(b&&b.away){b.away=false;if(!b.bot)b.ai=null}for(let k=0;k<n;k++){const a=last-n+1+k,x=r.i8()/127,z=r.i8()/127,t=r.u8();if(a>c.n&&(!c.q.length||a>c.q[c.q.length-1].n)&&c.q.length<40)c.q.push({n:a,x,z,t})}}
  back(c){const b=this.s.balls[c.i];if(b&&!b.alive&&this.s.phase==='play'&&b.dead<=0){this.s.respawn(b);c.hard=true}}
  // a player saw the bite on their own screen: what they saw counts, as long as it can be true
  chomp(c,i){const s=this.s,a=s.balls[c.i],b=s.balls[i];let ok=false;if(a&&b&&a!==b&&s.phase==='play'&&a.alive&&b.alive&&!a.away&&s.eff(a)>=s.eff(b)*1.02&&!s.safe(b)){const d=Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z),v=Math.hypot(a.vx-b.vx,a.vz-b.vz);if(d<(a.R+b.R)*1.1+Math.min(1.2+a.D*.8,v*.3)+.25)ok=true}
    if(ok){s.eat(a,b);this.stats_=(this.stats_||0)+1}else if(b&&b.alive)c.send(JSON.stringify(['miss',i]))}
  // ---- one step of the town, 60 times a second
  step(){const s=this.s,now=Date.now();this.tick++;
    if(s.phase==='over'){this.rest-=STEP;if(this.rest<=0){this.open();for(const c of this.C.values())if(c.p&&!c.gone)c.fresh=true}}
    else{for(const c of this.C.values()){if(!c.p)continue;if(c.gone){if(now-c.gone>45000)this.leave(c);continue}const b=s.balls[c.i];if(!b)continue;if(now-c.seen>2600&&!b.away){b.away=true;this.brain(b);c.q.length=0;c.warm=false}if(b.away)continue;
        if(!c.warm){if(c.q.length<3){b.ix=b.iz=0;if(c.n)c.n++;continue}c.warm=true}
        const take=q=>{c.n=q.n;b.ix=q.x;b.iz=q.z;if(q.t&2)s.jump(b);if(q.t&1)s.dash(b);if(q.t&4)s.use(b)};
        if(c.q.length)take(c.q.shift());else c.n++;
        // a short hiccup on the phone network: catch up gently instead of staying behind for ever
        if(c.q.length>9){const q=c.q.shift();take(q)}}
      for(const b of s.balls)if(!b.alive&&!b.bot&&!b.away&&b.dead<=0){b.wait=(b.wait||0)+STEP;if(b.wait>9){b.wait=0;s.respawn(b);if(b.c)b.c.hard=true}}else b.wait=0;
      s.step(STEP);this.events();if(s.phase==='over')this.rest=BREAK}
    if(this.tick%SNAP===0)this.snap();if(this.tick%60===0)this.scores()}
  events(){const s=this.s;for(const e of s.ev){const k=e.k;if(k==='over'){this.tell(['over',s.balls.map(b=>[b.score,b.eats,Math.round(b.maxD*100)/100,b.deaths])]);continue}if(!PV_KINDS.has(k))continue;
      const own=e.b&&e.b.c;const m=['e',k,e.b?e.b.i:-1];
      if(k==='count')m.push(e.n);else if(k==='eat')m.push(e.o.i,e.p,e.king?1:0,Math.round((e.g||0)*1000)/1000);else if(k==='steal')m.push(e.o.i,e.p);else if(k==='clash'||k==='guard')m.push(e.o.i);else if(k==='box')m.push(s.w.boxes.indexOf(e.q),POWS.indexOf(e.p));else if(k==='power'||k==='powend')m.push(POWS.indexOf(e.p));else if(k==='burst'||k==='mega')m.push(e.p);else if(k==='scare')m.push(e.it.i);else if(k==='knock')m.push(e.t,Math.round(e.x*10)/10,Math.round(e.y*10)/10,Math.round(e.z*10)/10);else if(k==='land')m.push(Math.round(e.v*10)/10);
      if(k==='coin'||k==='caught'){if(own)own.send(JSON.stringify(m));continue}
      const predicted=k==='land'||k==='jump'||k==='pop'||k==='pad'||k==='dash'||k==='power'||k==='powend'||k==='knock',t=JSON.stringify(m);
      if(k==='eat'&&e.o.c)e.o.c.hard=true;if(k==='burst'&&own)own.hard=true;
      for(const c of this.C.values()){if(!c.p||c.gone)continue;if(predicted&&own===c)continue;const a=s.balls[c.i];if((predicted||k==='scare'||k==='clash'||k==='guard')&&a){const o=e.b||e.it;if(Math.hypot(o.x-a.x,o.z-a.z)>a.D*5+18||e.b&&e.b.D<a.D*.15)continue}c.send(t)}}
    s.ev.length=0}
  scores(){const s=this.s;this.tell(['s',Math.round(s.time),s.balls.map(b=>b.score),this.humans])}
  // ---- what each screen needs to know, 20 times a second
  snap(){const s=this.s,ops=new W(2048);let no=0;for(const a of s.net){putOp(ops,a);no++}s.net.length=0;const O=ops.out(),M=s.w.movers,sn=this.tick/SNAP|0;
    for(const c of this.C.values()){if(!c.p||c.gone)continue;if(c.buf&&c.buf()>90000){c.skip=(c.skip||0)+1;if(c.skip>40)c.fresh=true;if(c.skip)c.lag=true}
      if(c.lag){if(c.buf()<4000){c.lag=false;c.skip=0;c.fresh=true}else continue}
      const b=s.balls[c.i];if(!b)continue;if(c.fresh){c.fresh=false;c.hard=false;c.send(JSON.stringify(this.hello(c)));c.send(this.full());c.n=c.n||0}
      const w=new W(900+O.length);w.u8(1).u32(this.tick).f32(s.time).u32(c.n).u8((c.hard?1:0)|(s.phase==='count'?2:0)).u8(Math.min(255,c.q.length));c.hard=false;putMe(w,b);
      let at=w.o,n=0;w.u8(0);for(const o of s.balls){if(o===b||!o.alive)continue;const d=Math.hypot(o.x-b.x,o.z-b.z);if(d>34+b.D*5+o.D*4&&(sn+o.i)%5)continue;putBall(w,o);n++}w.v.setUint8(at,n);
      at=w.o;n=0;w.u8(0);for(let i=sn%5;i<M.length;i+=5){const m=M[i];if(!m.alive)continue;if(Math.hypot(m.x-b.x,m.z-b.z)>55+b.D*4&&((sn/5|0)+i)%4)continue;w.u8(i).i16(m.x*250).i16(m.z*250).i8(Math.atan2(Math.sin(m.yaw),Math.cos(m.yaw))*40).u8(Math.min(255,(m.mv.kind==='car'?this.carSp(m):m.mv.go||0)*25));n++}w.v.setUint8(at,n);
      w.u16(no).raw(O);c.send(w.out())}}
  carSp(m){const d=m.px==null?0:Math.hypot(m.x-m.px,m.z-m.pz)/STEP;return Math.min(8,d)}
  hello(c){const s=this.s;return['in',{i:c.i,tok:c.tok,r:this.round,ph:s.phase,time:s.time,total:s.total,rush:s.rush?1:0,cnt:s.count,rest:this.rest,b:s.balls.map(b=>[...this.card(b),b.score,b.eats,b.maxD,b.alive?1:0]),n:this.humans}]}
  full(){const s=this.s,w=new W(16384);w.u8(3).u32(this.tick);const at=w.o;w.u32(0);let n=0;const op=a=>{putOp(w,a);n++};for(const it of s.items)if(!it.alive)op([1,it.i]);s.w.boxes.forEach((q,i)=>{if(!q.on)op([8,i])});for(const b of s.balls)if(b.alive)for(const k of b.stuck)op([2,b.i,k,-1]);for(const o of s.loose)op([3,o]);w.v.setUint32(at,n);
    const B=s.balls.filter(b=>b.alive);w.u8(B.length);for(const b of B)putBall(w,b);const M=s.w.movers;w.u8(M.length);M.forEach((m,i)=>w.u8(i).i16(m.x*250).i16(m.z*250).i8(Math.atan2(Math.sin(m.yaw),Math.cos(m.yaw))*40).u8(Math.min(255,(m.mv.go||0)*25)));return w.out()}}
