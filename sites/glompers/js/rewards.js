// Everything you earn between rounds: levels, daily quests, the daily gift and the drops that you tap open.
// All of it comes from playing. Nothing here can be bought with real money.
import {TYPES} from './types.js';import {TI} from './world.js';import {POW} from './sim.js';
import {S,save,CHARS,TRAILS,CAPS,RAR,PR,UPS,UPMAX,upCost,owns,give,gems,PCOST} from './data.js';
import {ICON} from './icons.js';import * as THREE from 'three';
const R=Math.random,pick=a=>a[R()*a.length|0],today=()=>new Date().toLocaleDateString('sv');
export const need=l=>120+l*60; // points of experience for the next level
// ---------- levels
export function addXp(n){S.xp+=n;let up=0;while(S.xp>=need(S.lvl)){S.xp-=need(S.lvl);S.lvl++;S.drops++;up++;if(S.lvl%5===0)S.gems+=25}return up}
// ---------- daily quests
const Q={stick:{t:n=>`Stick ${n} things`,n:[120,200,320],i:'magnet'},ppl:{t:n=>`Stick ${n} people`,n:[3,6,10],i:'ppl'},food:{t:n=>`Stick ${n} snacks`,n:[40,70,110],i:'eatic'},car:{t:n=>`Stick ${n} cars`,n:[1,2,4],i:'target'},eat:{t:n=>`Eat ${n} rivals`,n:[2,4,6],i:'eatic'},rip:{t:n=>`Dash and rip ${n} bigger balls`,n:[1,2,3],i:'dash'},pow:{t:n=>`Use ${n} power-ups`,n:[3,5,8],i:'star'},coin:{t:n=>`Find ${n} coins in town`,n:[10,18,30],i:'hand'},size:{t:n=>`Grow to ${n} m`,n:[3,5,8],i:'giant',max:1},rounds:{t:n=>`Finish ${n} rounds`,n:[1,2,3],i:'clock'},top:{t:n=>`Finish in the top ${[8,5,3][n-1]}`,n:[1,2,3],i:'trophy',max:1}};
export function quests(){const d=today();if(!S.quests||S.quests.d!==d){const k=Object.keys(Q).sort(()=>R()-.5).slice(0,3);S.quests={d,bonus:false,l:k.map((k,i)=>({k,g:i,n:Q[k].n[i],h:0,c:false}))};save()}return S.quests}
const PAY=[{coins:60,xp:40},{coins:110,xp:70},{coins:180,xp:110}];
export const qText=q=>Q[q.k].t(q.n),qIcon=q=>Q[q.k].i,qPay=q=>PAY[q.g],qDone=q=>q.h>=q.n;
let fresh=[];
export function count(k,n=1){const o=quests();for(const q of o.l)if(q.k===k&&!q.c&&q.h<q.n){q.h=Q[k].max?Math.max(q.h,n):q.h+n;if(q.h>=q.n){q.h=q.n;fresh.push(q)}S.dirty=true}}
export const news=()=>{const f=fresh;fresh=[];return f};
const CARS=/^(sedan|taxi|police|hatch|wagoncar|compact|carp|carg|van|ambulance|firetruck|garbage|pickup|monster|bus|schoolbus)$/,FOOD=/^(apple|banana|orange|tomato|donut|cupcake|burger|hotdog|fries|lolly|carrot|pineapple|watermelon|pumpkin|pizza|cake|egg|mushroom|milk|coffee|can|bottle|ketchup)$/;
export function stuck(t){const T=TYPES[t];count('stick');if(T.mat==='human')count('ppl');else if(CARS.test(T.id))count('car');else if(FOOD.test(T.id))count('food')}
export const due=()=>{const o=quests();return o.l.filter(q=>qDone(q)&&!q.c).length+(o.l.every(q=>q.c)&&!o.bonus?1:0)};
export const giftDue=()=>S.gift!==today();
// ---------- what is inside a drop
export const ODDS=[0,50,29,15,6];
const all=r=>[...CHARS.map(o=>({k:'ch',o})),...CAPS.map(o=>({k:'cap',o})),...TRAILS.map(o=>({k:'tr',o}))].filter(x=>x.o.r===r);
export function roll(){let q=R()*100,r=1;for(;r<4&&(q-=ODDS[r])>0;r++);S.opened++;if(S.opened%12===0&&r<3)r=3; // at least one legendary in every twelve
  const A=all(r),nw=A.filter(x=>!owns(x.o)),p=R();
  if(nw.length&&p<[0,.42,.5,.62,.8][r])return{r,...pick(nw),fresh:true};
  const lk=Object.keys(POW).filter(k=>PR[k]===r&&(S.pow[k]||0)<3);if(lk.length&&p<[0,.6,.72,.8,0][r]){const k=pick(lk);return{r,k:'pow',p:k,to:(S.pow[k]||0)+1}}
  if(p<.8&&r<4)return{r,k:'coins',n:[0,70,170,420][r]+(R()*[0,50,80,160][r]|0)};return{r,k:'gems',n:[0,5,12,35,90][r]+(R()*[0,4,8,15,30][r]|0)}}
export function take(g){if(g.o)give(g.o);else if(g.k==='pow')S.pow[g.p]=g.to;else if(g.k==='coins')S.coins+=g.n;else S.gems+=g.n;save()}

// ---------- the screens. X holds what the game lends us: view, sounds, little helpers
let X=null;export const use=x=>{X=x};
const C=h=>new THREE.Color(h),SKY=[null,['#2f9bff','#06265c'],['#a04bff','#2a0a5e'],['#ffa21f','#6b1f05'],['#ff2f86','#4a0650']];
const SHELL=[null,{a:'#2f9bff',b:'#dcefff',p:0},{a:'#9a4dff',b:'#eddcff',p:3},{a:'#ffa21f',b:'#fff0b8',p:7},{a:'#ff2f86',b:'#7af7ff',p:8}];
let D=null; // the drop being opened
export const opening=()=>D;
export function openDrop(){if(D||S.drops<1)return;const{$,A,el}=X;S.drops--;const g=roll();take(g);
  const up=g.r-1,taps=4,at=[1,2,3].sort(()=>R()-.5).slice(0,up).sort((a,b)=>a-b);
  const b=D={g,r:1,tap:0,taps,at,t:0,ph:'in',sh:0,sp:1,ball:{i:0,x:0,y:60,z:0,D:2.2,R:1.1,vx:0,vy:0,vz:0,qx:0,qy:0,qz:0,qw:1,ix:0,iz:0,ground:true,stuck:[],alive:true,spd:0,face:0,squash:0,flow:0,prot:0,slow:0,dashT:0,trail:null,char:TI.qbox,cap:SHELL[1]},item:null};
  X.view.stage={a:C(SKY[1][0]),b:C(SKY[1][1]),k:.1,y:.06};const O=$('drop');O.hidden=false;O.className='in';O.textContent='';O.style.setProperty('--c',RAR[1].c);
  const pips=el('div','pips');for(let i=0;i<taps;i++)pips.append(el('i'));O.append(el('div','flash'),el('b','rar',''),el('p','tapme','Tap to open'),pips,el('div','won'));A.play('open');A.play('spring',{v:.5,at:.1});
  O.onpointerdown=e=>{e.preventDefault();e.stopPropagation();tapDrop()};return true}
function word(t,c){const{$}=X,w=$('drop').querySelector('.rar');w.textContent=t;$('drop').style.setProperty('--c',c);w.classList.remove('on');void w.offsetWidth;w.classList.add('on')}
const flash=()=>{const f=X.$('drop').querySelector('.flash');f.classList.remove('on');void f.offsetWidth;f.classList.add('on')};
function tapDrop(){const{$,A,view,buzz}=X,d=D;if(!d)return;if(d.ph==='show'){if(d.t>.9)closeDrop();return}if(d.ph!=='in'||d.t<.35)return;const b=d.ball;d.tap++;$('drop').querySelectorAll('.pips i').forEach((e,i)=>e.classList.toggle('on',i<d.tap));$('drop').querySelector('.tapme').style.opacity=0;
  d.sh=1;d.sp+=5+d.tap*2;b.squash=.3;A.play('shake',{r:.9+.12*d.tap,v:.7,gap:0});A.play('pop'+(1+d.tap%4),{r:.8+.14*d.tap,v:.9,gap:0});buzz(14+d.tap*6);
  if(d.at.includes(d.tap)){d.r++;const c=RAR[d.r].c;b.cap=SHELL[d.r];view.stage.a=C(SKY[d.r][0]);view.stage.b=C(SKY[d.r][1]);view.stage.k=.12+.14*d.r;flash();word(RAR[d.r].n,c);view.burst(b.x,b.y,b.z,34+d.r*10,5+d.r,.24,[c,'#ffffff',SHELL[d.r].b],.9,1,.3);view.part(b.x,b.y,b.z,0,0,0,6,.5,c,2,0);A.play(d.r>3?'up':d.r>2?'power':'up2',{r:.85+.1*d.r,at:.02});A.play('glass'+(d.r%3),{v:.6});buzz([20,20,40])}
  else{view.burst(b.x,b.y,b.z,14,4,.18,[RAR[d.r].c,'#ffffff'],.6,1,.3);if(d.tap===1)word(RAR[d.r].n,RAR[d.r].c)}
  if(d.tap>=d.taps){d.ph='boom';d.t=0;A.play('whoosh',{r:1.3,v:.8})}d.t=0}
function reveal(){const{$,A,el,view,buzz,thumb,look}=X,d=D,g=d.g,b=d.ball,c=RAR[g.r].c,O=$('drop');d.ph='show';d.t=0;flash();O.className='show';view.stage.k=1;view.stage.y=.10;
  view.burst(b.x,b.y,b.z,90,9,.34,[c,'#ffffff','#ffc928',SHELL[g.r].b],1.3,1,.5);view.part(b.x,b.y,b.z,0,0,0,9,.6,'#ffffff',2,0);view.part(b.x,b.y,b.z,0,0,0,6,.8,c,2,0);A.play('burst');A.play(g.r>2?'up':'confirm',{at:.1});if(g.r>3)A.play('vwin',{at:.5});buzz(g.r>2?[40,30,80]:50);
  const l=look();d.item=null;b.squash=0;d.sp=.7;b.alive=true;
  if(g.k==='ch'){b.char=g.o.t;b.cap=l.cap}else if(g.k==='cap'){b.char=l.char;b.cap=g.o}else if(g.k==='tr'){b.char=l.char;b.cap=l.cap}else{b.alive=false;d.item=g.k==='coins'?{t:TI.coin,k:8}:g.k==='gems'?{t:TI.gem,k:4}:null}
  const w=O.querySelector('.won');w.textContent='';w.append(el('span','rb2',RAR[g.r].n+(g.k==='ch'?' character':g.k==='cap'?' capsule':g.k==='tr'?' trail':g.k==='pow'?' power-up':'')));
  const h=el('h3','');w.append(h);if(g.k==='pow'){const i=el('div','powc');i.style.background=c;i.innerHTML=ICON[g.p];O.querySelector('.rar').before(i);i.className='powc on';h.textContent=POW[g.p].name;w.append(el('p','',g.to>1?'Upgraded to level '+g.to+': '+POW[g.p].t[g.to-1]+' seconds':'Unlocked: '+POW[g.p].txt.toLowerCase()))}
  else if(g.n){h.textContent='+0';w.append(el('p','',g.k));const t0=performance.now();const f=()=>{const u=Math.min(1,(performance.now()-t0)/900);h.textContent='+'+Math.round(g.n*(1-Math.pow(1-u,3)));if(u<1&&D===d){A.play('coin',{v:.25,r:.9+u*.6,gap:.06});requestAnimationFrame(f)}};f()}
  else{h.textContent=g.k==='ch'?TYPES[g.o.t].name:g.o.name;w.append(el('p','',g.k==='ch'?g.o.say:g.k==='cap'?'A new shell for your ball':'Leaves colour behind you'));if(g.k==='tr'){const q=el('div','trp big');q.style.background=g.o.rain?'linear-gradient(90deg,#ff5f5f,#ffc928,#2fe0b0,#5f8bff,#c05bff)':`linear-gradient(90deg,${g.o.ca},${g.o.cb})`;w.append(q)}
    const u=el('button','cta sm','Use it');u.onpointerdown=e=>{e.stopPropagation()};u.onclick=e=>{e.stopPropagation();A.play('confirm');S[g.k]=g.o.id;save();closeDrop()};w.append(u)}
  w.append(el('small','go',S.drops>0?'Tap for the next one. '+S.drops+' left':'Tap to close'))}
function closeDrop(){const{$,view,A}=X;D=null;if(S.drops>0){openDrop();return}view.stage=null;$('drop').hidden=true;A.play('close');X.done()}
// one frame of the opening
export function frame(dt){const{view,sim,height}=X,d=D,b=d.ball;d.t+=dt;d.sh=Math.max(0,d.sh-dt*2.6);d.sp+=((d.ph==='show'?.55:.9)-d.sp)*Math.min(1,dt*2.2);
  const a=dt*d.sp,s=Math.sin(a/2),c=Math.cos(a/2);const{qx,qy,qz,qw}=b;b.qx=c*qx+s*qz;b.qy=c*qy+s*qw;b.qz=c*qz-s*qx;b.qw=c*qw-s*qy;
  let k=1,jx=0,jy=0;if(d.ph==='in'){const u=Math.min(1,d.tap?1:d.t/.55);k=d.tap?1+.10*d.sh*Math.sin(d.sh*9):1-Math.pow(1-u,3)*Math.cos(u*8);jx=Math.sin(d.t*58)*.10*d.sh;jy=Math.abs(Math.sin(d.t*2.1))*.06}
  else if(d.ph==='boom'){const u=Math.min(1,d.t/.7);k=1+.22*u;jx=Math.sin(d.t*90)*.10*u;jy=Math.cos(d.t*77)*.07*u;view.stage.k=.4+.6*u;if(u>=1){reveal();k=.01}}
  else{const u=Math.min(1,d.t/.65);k=1-Math.pow(1-u,3)*Math.cos(u*9);jy=.05*Math.sin(d.t*2)}
  const B=2.2*Math.max(.02,k);b.D=B;b.R=B/2;b.x=jx;b.y=60+jy;b.face=d.ph==='show'?Math.sin(d.t*.7)*.35:d.t*2;const cam=view.cam;cam.fov=34;cam.near=.1;cam.far=200;cam.position.set(0,60.25,d.ph==='show'?8.4:7.6);cam.lookAt(0,d.ph==='show'?59.55:59.95,0);cam.updateProjectionMatrix();view.cD=2;view.yaw=Math.PI;view.al=null;
  const e=d.item?[{t:d.item.t,x:0,y:60-.5*d.item.k*TYPES[d.item.t].d[1]*k,z:0,yaw:d.t*2.2,k:d.item.k*Math.max(.02,k),ns:1}]:[];if(d.ph==='show'&&R()<dt*16){const q=R()*6.28,o=1.5+R()*1.6;view.part(Math.cos(q)*o,60+Math.sin(q)*o,-.5,0,.5,0,.16+R()*.14,.9,['#ffffff',RAR[d.g.r].c][R()*2|0],1,0)}
  view.draw(X.empty,dt,null,{balls:[b],at:b,nohole:true,extra:e})}
