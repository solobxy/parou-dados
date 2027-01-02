// Runs the game: loading, menus, controls, the round, and everything that reacts to what happens in it.
import {Sim,POW,STICK,START,points} from './sim.js';
import {TYPES} from './types.js';
import {TI,height,ground,coast} from './world.js';
import {View,loadModels,CAPS,TIERS} from './render.js';
import {S,save,CHARS,TRAILS,AURAS,BITES,RAR,STEPS,PCOST,owns,give,find} from './data.js';
import {ICON} from './icons.js';
import * as A from './audio.js';
import {Net} from './net.js';
import {POWS} from './wire.js';
import {ENV} from './env.js';
const $=i=>document.getElementById(i),el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
const clamp=(v,a,b)=>v<a?a:v>b?b:v,fmt=n=>Math.round(n).toLocaleString('en-US'),len=d=>d<1?Math.round(d*100)+' cm':d.toFixed(1)+' m';
const thumb=(e,t,s)=>{e.style.width=e.style.height=s+'px';e.style.backgroundSize=s*16+'px auto';e.style.backgroundPosition=-(t%16)*s+'px '+-(t/16|0)*s+'px';return e};
const PC={magnet:'#ff4f6b',rocket:'#ff8a1f',giant:'#0fa37d',shield:'#2f9bff',freeze:'#22b8d9',double:'#8b3dff'};
let swapped=false;let local=null,net=null,joining=false;let view,sim,state='load',show,acc=0,lastT=0,panel=null,pv={ch:null,cap:null,tr:null},mc=null,coinsGot=0,auto=true;
const look=()=>({char:CHARS.find(c=>c.id===(pv.ch||S.ch)).t,cap:CAPS.find(c=>c.id===(pv.cap||S.cap)),trail:TRAILS.find(c=>c.id===(pv.tr||S.tr)),aura:find('au',pv.au||S.au)||AURAS[0],bite:find('bt',pv.bt||S.bt)||BITES[0]});
const buzz=p=>{if(S.vib&&navigator.vibrate)try{navigator.vibrate(p)}catch(e){}};
const click=()=>A.play('click',{v:.7});

// ---------- one landscape stage for every screen
// A phone held upright gets the whole game turned 90 degrees, so it is always played sideways, even with rotation locked.
// The buttons and texts are laid out on a virtual screen about 400 to 800 points high and scaled up, so they are the right size everywhere.
const ST={w:844,h:390,s:1,rot:false,touch:true};
const hasTouch=()=>matchMedia('(pointer:coarse)').matches||!matchMedia('(hover:hover)').matches&&navigator.maxTouchPoints>0;
function stage(){const a=document.activeElement;if(a&&a.tagName==='INPUT'&&ST.touch&&ST.done)return;const W=innerWidth,H=innerHeight,A=$('app'),U=$('ui');if(!W||!H)return;const rot=H>W&&ST.touch;let w=rot?H:W,h=rot?W:H,x=0,y=0;if(!rot&&h>w*.8){h=w*.5625;y=(H-h)/2}
  ST.rot=rot;ST.w=w;ST.h=h;ST.ox=x;ST.oy=y;ST.W=W;ST.s=Math.min(h<480?h/400:1.2+(h-480)*.0006,w/690);ST.done=true;A.style.width=w+'px';A.style.height=h+'px';A.style.transform=rot?`translate(${W}px,0) rotate(90deg)`:y?`translate(0,${y}px)`:'';A.classList.toggle('rot',rot);U.style.width=w/ST.s+'px';U.style.height=h/ST.s+'px';U.style.transform=`scale(${ST.s})`;A.classList.toggle('short',h/ST.s<500);if(view)view.size()}
function touchMode(on){if(ST.touch===on&&ST.done)return;ST.touch=on;$('app').classList.toggle('touch',on);stage();if(view)keyHints()}
// where a finger or the mouse is, in virtual points
const at=e=>{const x=ST.rot?e.clientY:e.clientX-ST.ox,y=ST.rot?ST.W-e.clientX:e.clientY-ST.oy;return[x/ST.s,y/ST.s]};
const vw=()=>ST.w/ST.s,vh=()=>ST.h/ST.s;
const proj=(x,y,z,o)=>{view.project(x,y,z,o);o.x/=ST.s;o.y/=ST.s;return o};
// fills the screen and keeps it sideways where the browser allows it
async function wide(){if(!ST.touch||self.top!==self)return;try{const d=document.documentElement;if(!document.fullscreenElement&&d.requestFullscreen)await d.requestFullscreen({navigationUI:'hide'});await screen.orientation.lock('landscape')}catch(e){}}
function keyHints(){$('bPow').dataset.k='E';$('bJump').dataset.k='Space';$('bDash').dataset.k='Shift'}

// ---------- start
async function boot(){
  ST.touch=!hasTouch();touchMode(hasTouch());keyHints();addEventListener('resize',stage);addEventListener('orientationchange',()=>setTimeout(stage,250));if(self.visualViewport)visualViewport.addEventListener('resize',stage);document.addEventListener('focusout',()=>setTimeout(stage,300));
  const gl=document.createElement('canvas').getContext('webgl2');if(!gl){$('lmsg').textContent='This browser cannot show 3D. Try Chrome or Safari.';return}
  let t=2;try{const x=gl.getExtension('WEBGL_debug_renderer_info'),n=x?gl.getParameter(x.UNMASKED_RENDERER_WEBGL):'';if(/Mali-(G5[12]|G3|T)|PowerVR|Adreno \(TM\) [3-5]\d\d|Adreno \(TM\) 61/i.test(n))t=1;else if(/Adreno \(TM\) [7-9]|Apple|Mali-G7[1-9]\d|Immortalis|RTX|Radeon/i.test(n))t=3}catch(e){}gl.getExtension('WEBGL_lose_context')?.loseContext();
  auto=S.q==='auto';if(!auto)t=+S.q;
  try{await loadModels(p=>{$('lbar').style.width=3+p*92+'%'})}catch(e){$('lmsg').textContent='The town did not load. Check your connection and open it again.';return}
  $('lmsg').textContent='Putting everything in its place';await new Promise(r=>setTimeout(r,30));
  view=new View($('cv'),t);view.calm=S.calm;sim=local=new Sim(7);view.town(sim);mkShow();ui();
  menu();requestAnimationFrame(frame);$('load').style.opacity=0;setTimeout(()=>$('load').remove(),520)}
function mkShow(){const D=2.2;show={i:0,x:0,z:16.4,D,R:D/2,vx:0,vy:0,vz:0,qx:0,qy:0,qz:0,qw:1,ix:0,iz:0,ground:true,stuck:[],alive:true,spd:0,face:0,squash:0,flow:0,prot:0,slow:0,dashT:0,trail:null,...look()};show.y=height(0,16.4)+show.R;show.trail=null;
  const R=()=>Math.random();[['chair',-.8,.1,-.5],['cone',.75,-.2,-.55],['watermelon',.85,.35,.15],['books',-.85,-.35,.2],['gift',.2,.9,-.35],['flowerr',-.35,.85,-.2],['skateboard',-.1,-.1,-1],['donut',.62,.7,.1],['pineapple',-.72,.62,.1],['toycar',.5,-.78,.2],['bottle',-.45,-.8,.25],['cat',.35,.3,-.9],['hydrant',.9,.1,-.35]].forEach(([t,x,y,z])=>{const a=R()*6.28;sim.glue(show,TI[t],x,y,z,{qx:Math.sin(a/2)*.6,qy:Math.sin(a/2)*.8,qz:0,qw:Math.cos(a/2)})});show.stuck.forEach(k=>k.age=9)}

// ---------- menu and panels
function ui(){
  const ic=(b,k)=>{b.innerHTML=ICON[k]};ic($('pauseB'),'pause');ic($('setB'),'gear');ic($('backB'),'left');ic($('bDash'),'dash');ic($('bJump'),'jump');ic($('bPow'),'star');
  for(const c of document.querySelectorAll('.coin'))thumb(c,TI.coin,30);

  [['brush','Skins',()=>open('skins')],['bolt','Powers',()=>open('pow')],['album','Album',()=>open('album')],['dice','Machine',()=>open('machine')]].forEach(([i,n,f])=>{const b=el('button');b.innerHTML=ICON[i];b.append(el('span','',n));b.dataset.n=n;b.onclick=()=>{click();f()};$('nav').append(b)});
  $('playB').onclick=()=>{wide();A.init();A.play('confirm');play()};$('setB').onclick=()=>{click();open('set')};$('backB').onclick=()=>{A.play('close');closeP()};$('pauseB').onclick=()=>{click();pause()};
  addEventListener('pointerdown',()=>{A.opt.music=S.music;A.opt.sound=S.sound;A.init()},{capture:true});
  controls();drags()}
// turned sideways, browsers disagree about which way a list scrolls, so lists follow the finger themselves
function drags(){let d=null,v=0,raf=0;const box=t=>t.closest&&t.closest('#pB,.card,.veil');const run=()=>{if(!d&&Math.abs(v)>.2&&drags.b){drags.b.scrollTop-=v;v*=.94;raf=requestAnimationFrame(run)}};
  document.addEventListener('pointerdown',e=>{if(!ST.rot||e.target.tagName==='INPUT')return;const b=box(e.target);if(!b)return;cancelAnimationFrame(raf);d={b,y:at(e)[1],m:0,id:e.pointerId};drags.b=b;v=0},{capture:true});
  document.addEventListener('pointermove',e=>{if(!d||e.pointerId!==d.id)return;const y=at(e)[1],k=y-d.y;d.y=y;d.m+=Math.abs(k);if(d.m>7){d.b.scrollTop-=k;v=v*.4+k*.6}},{capture:true});
  const up=e=>{if(!d||e.pointerId!==d.id)return;drags.stop=d.m>7;d=null;raf=requestAnimationFrame(run);setTimeout(()=>{drags.stop=false},60)};document.addEventListener('pointerup',up,{capture:true});document.addEventListener('pointercancel',up,{capture:true});
  document.addEventListener('click',e=>{if(drags.stop){e.stopPropagation();e.preventDefault()}},{capture:true})}
function coins(){for(const b of document.querySelectorAll('.coins'))b.textContent=fmt(S.coins);const n=albumDue(),q=$('nav').querySelector('[data-n=Album]');let i=q.querySelector('i');if(n&&!i)q.append(i=el('i'));if(i){if(n)i.textContent=n;else i.remove()}}
function menu(){if(net){net.say(['bye']);net.close();net=null}clearInterval(nextT);sim=local;state='menu';live();sim.reset();for(const i of sim.items)if(Math.abs(i.x)<4.6&&i.z>9.4&&i.z<27){i.alive=false;i.back=1e9}for(const b of sim.w.boxes)b.on=false;view.town(sim);sim.phase='menu';$('hud').hidden=true;$('over').hidden=true;$('panel').hidden=true;$('menu').hidden=false;pv={};mc=null;dress();coins();A.music('menu');A.rolling(0,1,'road',false)}
function dress(){const l=look();show.char=l.char;show.cap=l.cap;const c=CHARS.find(c=>c.id===(pv.ch||S.ch));$('whoN').textContent=TYPES[c.t].name;$('whoS').textContent=c.say}
function open(k){panel=k;A.play('open');$('menu').hidden=true;$('panel').hidden=false;$('panel').classList.toggle('full',k==='album'||k==='set'||k==='pow');$('pB').scrollTop=0;coins();({skins,pow,album,machine,set})[k]()}
function closeP(){panel=null;pv={};mc=null;$('panel').hidden=true;if(state==='paused'){$('over').hidden=false;return}$('menu').hidden=false;dress();coins()}
let tab='ch';
function skins(){$('pT').textContent='Skins';const B=$('pB');B.textContent='';const T=el('div','tabs');for(const[k,n]of[['ch','Characters'],['cap','Capsules'],['tr','Trails']]){const b=el('button',tab===k?'on':'',n);b.onclick=()=>{tab=k;click();skins()};T.append(b)}B.append(T);
  const L={ch:CHARS,cap:CAPS,tr:TRAILS}[tab],key={ch:'ch',cap:'cap',tr:'tr'}[tab],G=el('div','grid');const cur=pv[key]||S[key];
  for(const o of L){const b=el('button','sk'+(o.id===cur?' on':''));b.style.setProperty('--c',RAR[o.r].c);const p=el('div','pic');if(tab==='ch')p.append(thumb(el('span','th'),o.t,66));else if(tab==='cap'){const c=el('div','capp');c.style.background=`linear-gradient(${o.b} 48%,${o.a} 52%)`;p.append(c)}else{const c=el('div','trp');c.style.background=o.rain?'linear-gradient(90deg,#ff5f5f,#ffc928,#2fe0b0,#5f8bff,#c05bff)':`linear-gradient(90deg,${o.ca},${o.cb})`;p.append(c)}
    b.append(p,el('span','',tab==='ch'?TYPES[o.t].name:o.name),el('small','',RAR[o.r].n));if(S[key]===o.id){const t=el('div','tag ok');t.innerHTML=ICON.check;b.append(t)}else if(!owns(o)){const t=el('div','tag');t.innerHTML=ICON.lock;b.append(t)}
    b.onclick=()=>{click();pv[key]=o.id;if(owns(o)){S[key]=o.id;save()}dress();show.squash=.25;const y=B.scrollTop;skins();B.scrollTop=y};G.append(b)}B.append(G);
  const o=L.find(o=>o.id===cur);if(!owns(o)){const w=el('div','buy'),b=el('button','cta sm');b.disabled=S.coins<o.c;b.append(price(b.disabled?'Need ':'Unlock for ',o.c));b.onclick=()=>{S.coins-=o.c;give(o);S[key]=o.id;save();A.play('up');coins();dress();skins();spark()};w.append(b);B.append(w)}}
const price=(a,n)=>{const s=el('span','price');s.append(el('span','',a+fmt(n)),thumb(el('span','th'),TI.coin,26));return s};
const spark=()=>view.burst(show.x,show.y,show.z,30,5,.3,['#ffc928','#ff5f6d','#2fe0b0','#ffffff'],.9,1,.5);
function pow(){$('pT').textContent='Power-ups';const B=$('pB');B.textContent='';B.append(el('p','cr','Unlocked ones can drop from the purple boxes in town. Upgrades make them last longer.'));
  for(const k in POW){const P=POW[k],l=S.pow[k]||0,d=el('div','pw'),i=el('div','i');i.style.background=PC[k];i.innerHTML=ICON[k];const x=el('div','x');x.append(el('b','',P.name),el('p','',P.txt+(l?', '+P.t[l-1]+' s':'')));const e=el('em');for(let n=0;n<3;n++)e.append(el('i',n<l?'on':''));x.append(e);d.append(i,x);
    if(l<3){const c=PCOST[k][l],b=el('button','cta sm');b.disabled=S.coins<c;b.append(price('',c));b.setAttribute('aria-label',(l?'Upgrade ':'Unlock ')+P.name+' for '+c+' coins');b.onclick=()=>{S.coins-=c;S.pow[k]=l+1;save();A.play('power');coins();pow()};d.append(b)}else d.append(el('b','','Max'));B.append(d)}}
const ALB=TYPES.filter(t=>t.col!=='n'&&t.id!=='towera'&&t.id!=='towerb').sort((a,b)=>a.s-b.s);
const seen=()=>ALB.filter(t=>S.seen[t.id]).length,albumDue=()=>Math.floor(seen()/10)-S.albumPaid;
function album(){$('pT').textContent='Album';const B=$('pB');B.textContent='';const n=seen(),p=el('div','prog');p.append(el('div','',n+' of '+ALB.length+' things stuck. Every 10 new ones pay 50 coins.'));const b=el('div','bar'),i=el('i');i.style.width=n/ALB.length*100+'%';b.append(i);p.append(b);const d=albumDue();if(d>0){const c=el('button','cta sm');c.style.marginTop='12px';c.append(price('Collect ',d*50));c.onclick=()=>{S.coins+=d*50;S.albumPaid+=d;save();A.play('coins');coins();album()};p.append(c)}B.append(p);
  const G=el('div','alb');for(const t of ALB){const k=S.seen[t.id],e=el('div',k?'':'no');e.append(thumb(el('span','th'),t.i,52),el('span','',k?t.name:len(t.s/STICK)));G.append(e)}B.append(G)}
function set(){$('pT').textContent='Settings';const B=$('pB');B.textContent='';const nm=el('label','set');nm.append(el('span','','Your name'));const I=el('input');I.type='text';I.id='nameI';I.maxLength=12;I.value=S.name;I.oninput=()=>{S.name=I.value.trim()||'You';save()};nm.append(I);B.append(nm);
  const sw=(n,k,f)=>{const r=el('div','set');r.append(el('span','',n));const b=el('button','sw'+(S[k]?' on':''));b.setAttribute('role','switch');b.setAttribute('aria-checked',!!S[k]);b.setAttribute('aria-label',n);b.onclick=()=>{S[k]=!S[k];b.classList.toggle('on',S[k]);b.setAttribute('aria-checked',!!S[k]);save();f&&f();click()};r.append(b);B.append(r)};
  sw('Music','music',()=>{A.opt.music=S.music;A.levels()});sw('Sounds','sound',()=>{A.opt.sound=S.sound;A.levels()});sw('Vibration','vib');sw('Steady camera','calm',()=>{view.calm=S.calm});
  const g=el('div','set');g.append(el('span','','Graphics'));const s=el('div','seg');s.style.flex='1';s.style.maxWidth='300px';for(const[k,n]of[['auto','Auto'],['0','Low'],['1','Mid'],['3','High']]){const b=el('button',S.q===k?'on':'',n);b.onclick=()=>{S.q=k;auto=k==='auto';if(!auto)view.setTier(+k);save();click();set()};s.append(b)}g.append(s);B.append(g);
  const c=el('p','cr');c.append('3D models by Kenney, Quaternius and Kay Lousberg. Music by MintoDog, iamoneabe and Archonic. Sounds by Kenney, rubberduck, TokyoGeisha, Vehicle, SketchMan3 and bart. All free to use (CC0). Icons by Phosphor (MIT).');B.append(c)}
// capsule machine: everything in it can also be bought, and it only takes coins earned by playing
const MP=200,ODDS=[0,55,29,12,4];
function machine(){$('pT').textContent='Capsule machine';if(!mc)mc={t:-1,got:null};const B=$('pB');B.textContent='';
  if(mc.got){const g=mc.got,d=el('div','got');d.style.setProperty('--c',RAR[g.o.r].c);d.append(el('span','rb2',RAR[g.o.r].n),el('h3','',g.k==='ch'?TYPES[g.o.t].name:g.o.name),el('p','',g.dup?'You already had this one, so you get '+g.dup+' coins back.':g.k==='ch'?g.o.say:g.k==='cap'?'New capsule':'New trail'));const r=el('div','row');const a=el('button','cta sm alt',g.dup?'OK':'Wear it');a.onclick=()=>{click();if(!g.dup){S[g.k]=g.o.id;save()}mc={t:-1,got:null};pv={};dress();machine()};const b=el('button','cta sm');b.disabled=S.coins<MP;b.append(price('Again ',MP));b.onclick=()=>{mc={t:-1,got:null};pull()};r.append(a,b);d.append(r);B.append(d);return}
  const b=el('button','cta');b.style.width='100%';b.disabled=S.coins<MP||mc.t>=0;b.append(price(S.coins<MP?'Need ':'Turn ',MP));b.onclick=pull;B.append(b);const o=el('div','odds');for(let r=1;r<5;r++){const x=el('div');x.style.setProperty('--c',RAR[r].c);x.append(el('b','',RAR[r].n),el('span','',ODDS[r]+'%'));o.append(x)}B.append(o,el('p','cr','Characters, capsules and trails. It only takes coins you earn by playing, never real money.'))}
function pull(){if(S.coins<MP)return;S.coins-=MP;let q=Math.random()*100,r=1;for(;r<4&&(q-=ODDS[r])>0;r++);const all=[...CHARS.map(o=>({k:'ch',o})),...CAPS.map(o=>({k:'cap',o})),...TRAILS.map(o=>({k:'tr',o}))].filter(x=>x.o.r===r),nw=all.filter(x=>!owns(x.o)),pool=nw.length&&Math.random()<.75?nw:all,g={...pool[Math.random()*pool.length|0]};if(owns(g.o)){g.dup=[0,60,120,250,500][r];S.coins+=g.dup}else give(g.o);save();coins();mc={t:0,got:null,res:g,s:0};machine();A.play('shake')}
function machineStep(dt){if(!mc||mc.t<0)return;mc.t+=dt;const t=mc.t;if(mc.s===0&&t>.55){mc.s=1;A.play('shake',{r:1.15})}if(mc.s===1&&t>1.05){mc.s=2;A.play('drop')}if(mc.s===2&&t>1.9){mc.s=3;A.play('burst',{v:.5});const g=mc.res,c=RAR[g.o.r].c;if(g.k==='ch')pv={ch:g.o.id};else if(g.k==='cap')pv={cap:g.o.id};else pv={};dress();show.vr=.05;view.burst(show.x,show.y,show.z,50,7,.36,[c,'#ffffff','#ffc928'],1.1,1,.6);view.part(show.x,show.y,show.z,0,0,0,5,.6,c,2,0);A.play(g.o.r>2?'up':'up2');buzz(40);mc.got=g;mc.t=-1;machine()}}

// ---------- a round
const ix=(L,id)=>Math.max(0,L.findIndex(o=>o.id===id));
function play(){if(joining)return;if(!ENV.online){offline();return}joining=true;const B=$('playB');B.textContent='Joining';B.classList.add('busy');if(net)net.close();
  const n=new Net((a,b,c,d,e)=>({char:CHARS[a%CHARS.length].t,cap:CAPS[b%CAPS.length],trail:TRAILS[c%TRAILS.length],aura:AURAS[d%AURAS.length]||AURAS[0],bite:BITES[e%BITES.length]||BITES[0]}));n.on={round:()=>{if(net===n&&(state==='over'||state==='play'||state==='dead'||state==='paused'))begin()},lost:x=>{if(net===n&&state!=='menu'){if(x)tip('Connection lost. Getting you back in',99);else tip(null)}},dead:()=>{if(net===n){menu();note('The connection was lost')}},old:()=>{tip('New version. One second',9);setTimeout(()=>location.reload(),1200)}};
  try{const k=JSON.parse(sessionStorage.getItem('glomp')||'null');if(k&&Date.now()-k[1]<9e5)n.tok=k[0]}catch(e){}
  const own=Object.keys(S.pow).filter(k=>S.pow[k]>0);const done=()=>{joining=false;B.textContent='PLAY';B.classList.remove('busy')};
  n.connect(ENV.ws,{name:S.name,ch:ix(CHARS,S.ch),cap:ix(CAPS,S.cap),tr:ix(TRAILS,S.tr),au:ix(AURAS,S.au),bt:ix(BITES,S.bt),own,lvl:S.pow}).then(()=>{done();if(state!=='menu'&&state!=='over'){n.close();return}net=n;sim=n;begin()}).catch(e=>{done();n.close();if(e.message==='version'){let k=0;try{k=+sessionStorage.getItem('glompv')||0;sessionStorage.setItem('glompv',k+1)}catch(x){}if(k<4){note('New version. One second');setTimeout(()=>location.reload(),900+k*4000);return}}offline();note(e.message==='full'?'Every town is full. You play against bots until a place opens':'The server did not answer. You play against bots for now')})}
const note=t=>setTimeout(()=>tip(t,5),300);
function offline(){const own=Object.keys(S.pow).filter(k=>S.pow[k]>0),pick=a=>a[Math.random()*a.length|0];net=null;sim=local;
  sim.start({player:{name:S.name,...look(),own,lvl:S.pow},bots:11,minutes:10,looks:()=>({char:pick(CHARS).t,cap:pick(CAPS),trail:pick(TRAILS),aura:Math.random()<.35?pick(AURAS):AURAS[0],bite:pick(BITES),own:Object.keys(POW)})});begin()}
function begin(){pv={};clearTimeout(deadT);clearInterval(nextT);$('menu').hidden=true;$('over').hidden=true;$('panel').hidden=true;panel=null;$('hud').hidden=false;state='play';coinsGot=0;last.step=-1;view.town(sim);view.yaw=sim.me.face;view.pit=.42;view.zoom=1;view.occ=1;view.camera(sim.me,.016,true);$('banner').classList.remove('on');$('powbar').classList.remove('on');last.p=null;powBtn();$('feed').textContent='';$('pops').textContent='';$('labels').textContent='';$('arrows').textContent='';pops.length=0;labs.length=0;arr.length=0;
  A.music(sim.rush?'rush':'town');A.preload('rush');tip(S.tips===0?(ST.touch?'Drag anywhere on the left to roll':'Roll with W A S D or the arrow keys'):null,6);hud(true)}
let nextT=0;
function pause(){if(state!=='play'&&state!=='dead')return;const was=state;state='paused';if(!net)A.pause(true);const O=$('over');O.hidden=false;O.className='veil';O.textContent='';const c=el('div','card');c.append(el('h2','',net?'The town keeps rolling':'Paused'));const a=el('button','cta','Keep rolling'),s=el('button','cta sm alt','Settings'),q=el('button','cta sm alt','Leave round');a.onclick=()=>{O.hidden=true;state=was;A.pause(false);if(was==='dead')deadCard()};s.onclick=()=>{A.pause(false);O.hidden=true;open('set');$('menu').hidden=true};q.onclick=()=>{A.pause(false);menu()};c.append(a,s,q);O.append(c)}
function deadCard(){const b=sim.me,O=$('over');O.hidden=false;O.className='veil';O.textContent='';const c=el('div','card');c.append(el('h2','','Eaten by '+(b.by?b.by.name:'a giant')));const t=el('div','two');for(const[v,n]of[[fmt(b.score),'score kept'],['x2.4','growth until you catch up']]){const d=el('div');d.append(el('b','',v),el('span','',n));t.append(d)}c.append(t);const g=el('button','cta','Roll again');g.onclick=back;c.append(g);O.append(c);clearTimeout(deadT);deadT=setTimeout(back,7000)}
let deadT=0;function back(){clearTimeout(deadT);if(state!=='dead'||sim.phase!=='play')return;$('over').hidden=true;sim.respawn(sim.me);if(net)return;state='play';view.yaw=sim.me.face;view.occ=1;view.camera(sim.me,.016,true);A.play('spring',{v:.6});last.step=-1;hud(true)}
const nmEl=b=>{const e=el('span');nameOf(e,b);return e};
function finish(){clearTimeout(deadT);state='over';A.music('win');A.play('vover');A.rolling(0,1,'road',false);const R=sim.balls.slice().sort((a,b)=>b.score-a.score),me=sim.me,pl=R.indexOf(me)+1,best=me.score>S.best,prize=[150,100,70][pl-1]||35,sc=Math.min(200,Math.round(me.score/120)),tot=prize+sc+coinsGot;S.coins+=tot;S.best=Math.max(S.best,me.score);S.games++;if(pl===1)S.wins++;S.tips=1;save();
  $('hud').hidden=true;const O=$('over');O.hidden=false;O.className='veil end';O.textContent='';const c=el('div','card');c.append(el('h2','',pl===1?'You rolled the town!':pl<4?'You made the podium':'You finished '+pl+'th'));const t=el('div','two');for(const[v,n]of[[fmt(me.score),best?'score, a new best':'score, best '+fmt(S.best)],[len(me.maxD),'biggest size']]){const d=el('div');d.append(el('b','',v),el('span','',n));t.append(d)}c.append(t);
  const L=el('ol','res');R.slice(0,pl>4?3:4).concat(pl>4?[me]:[]).forEach(b=>{const l=el('li',b===me?'me':'');l.append(el('u','',R.indexOf(b)+1),thumb(el('span','th'),b.char,34),nmEl(b),el('small','',b.eats+' eaten'),el('b','',fmt(b.score)));l.children[1].style.flex='none';L.append(l)});c.append(L);const p=el('p');p.append(price('+',tot),el('span','',pl<4?' for the podium, score and coins found':' for playing, score and coins found'));c.append(p);
  const r=el('div','row'),a=el('button','cta sm alt','Menu'),g=el('button','cta sm',net?'Next round':'Play again');if(net){clearInterval(nextT);const f=()=>{g.textContent=net&&net.rest>0?'Next round in '+Math.ceil(net.rest):'Starting'};g.disabled=true;g.style.filter='none';g.style.opacity=1;f();nextT=setInterval(()=>{if(net&&net.rest>0)net.rest-=.25;f()},250)}a.onclick=()=>{click();menu()};g.onclick=()=>{A.play('confirm');if(!net)play()};r.append(a,g);c.append(r);O.append(c);if(pl===1)A.play('vwin',{at:1.6});
  // podium in the plaza
  for(const i of sim.items)if(Math.abs(i.x)<11&&i.z>9.4&&i.z<40)i.alive=false;for(const m of sim.w.movers)if(Math.abs(m.x)<11&&m.z>9&&m.z<40)m.alive=false;sim.loose.length=0;pod=R.slice(0,3).map((b,i)=>{const D=[3,2.4,2][i],x=[0,-3.7,3.5][i],z=17+i*.2;const o={i,x,z,D,R:D/2,y:height(x,z)+D/2+[1.1,.6,.3][i],vx:0,vy:0,vz:0,qx:b.qx,qy:b.qy,qz:b.qz,qw:b.qw,ix:0,iz:0,ground:true,stuck:b.stuck.slice(-26).filter(k=>k.s<D*.7),alive:true,spd:0,face:0,squash:0,flow:0,prot:0,slow:0,dashT:0,char:b.char,cap:b.cap,trail:null};for(const k of o.stuck)sim.seat(o,k);return o})}
let pod=null;

// how many people are in the town right now
async function live(){const e=$('live');if(!ENV.online){e.textContent='You against 11 bots';return}try{const d=await(await fetch('srv/saude',{cache:'no-store'})).json();if(state==='menu')e.textContent=d.players?d.players+(d.players===1?' person is':' people are')+' rolling right now':'The town is open. Be the first one in'}catch(x){e.textContent=''}}
setInterval(()=>{if(state==='menu'&&!document.hidden)live()},12000);

// ---------- what happens in the round
const last={step:-1};let comboT=0,gain=0,gainT=0,gainN=0,bigN='';
function events(){const me=sim.me;for(const e of sim.ev){if(e.b&&!e.b.trail)continue;const mine=e.b===me,near=e.b&&me?Math.hypot(e.b.x-me.x,e.b.z-me.z)<me.D*5+14:false,k=e.k;
    if(k==='stick'){if(mine){A.stick(e.t,e.s,me.D,me.combo);const T=TYPES[e.t];gain+=e.p;gainN++;view.kick=Math.min(2.4,view.kick+.25+2*Math.min(1,e.s/me.D));me.squash=Math.max(me.squash,.05);pulse=1;const c=me.trail.rain?'#ffc928':me.trail.ca;const rel=e.s/me.D;if(rel>.12)view.burst(e.x,e.y-me.R*.4,e.z,3+rel*9|0,2+me.D*1.3,.10*me.D+.03,['#ffffff',c,'#ffe9a8'],.5,1,.5);
          if(!S.seen[T.id]&&T.col!=='n'){S.seen[T.id]=1;bigN='New: '+T.name}else if(rel>.42)bigN=bigN||T.name;if(rel>.35)buzz(8);if(me.bot===false&&T.mat==='human'&&!last.ppl){last.ppl=1}}}
    else if(k==='coin'){coinsGot++;A.play('coin',{v:.6,r:1+Math.random()*.1})}
    else if(k==='bump'){if(mine){A.play((e.v>.5?'bumph':'bump')+(Math.random()*3|0),{v:.35+e.v*.5,r:.9+Math.random()*.2,gap:.12});view.shake=Math.max(view.shake,.25+e.v*.6);if(e.v>.35)buzz(12);if(TYPES[e.it.t].mat==='leaf')A.play('leaf'+(Math.random()*3|0),{v:.5})}}
    else if(k==='land'){if(mine){A.play('soft'+(Math.random()*3|0),{v:Math.min(.9,.2+e.v*.03),r:.8/Math.pow(1+me.D,.12)});dust(e.b,8);if(e.v>9)view.shake=Math.max(view.shake,.4)}else if(near&&e.b.D>2)dust(e.b,5)}
    else if(k==='pop'){if(mine)A.play('jump',{v:.45});dust(e.b,6)}
    else if(k==='jump'){if(mine)A.play(Math.random()<.5?'jump':'jump2',{v:.55,r:1.15/Math.pow(1+me.D,.1)});dust(e.b,5)}
    else if(k==='pad'){if(near)A.play('spring',{v:.8});dust(e.b,8)}
    else if(k==='dash'){if(near){view.fx.shock(e.b.x,e.b.z,1.2+e.b.D*1.7,'#ffffff',e.b.trail.ca||'#ffffff',.35)}if(mine){A.play(Math.random()<.5?'dash1':'dash2',{v:.9,r:1.1/Math.pow(1+me.D,.1)});view.kick=-3}if(near)dust(e.b,9)}
    else if(k==='box'){if(near){const c=PC[e.p];view.burst(e.q.x,e.q.y+1,e.q.z,18,5,.3,[c,'#ffffff','#b07bff'],.7,1,.7)}if(mine){A.play('confirm',{v:.9});powBtn()}}
    else if(k==='power'){if(near){view.part(e.b.x,e.b.y,e.b.z,0,0,0,e.b.D*3,.5,PC[e.p],2,0);view.fx.shock(e.b.x,e.b.z,3+e.b.D*3.2,PC[e.p],'#ffffff',.6);view.burst(e.b.x,e.b.y,e.b.z,22,5+e.b.D,.14*e.b.D+.08,[PC[e.p],'#ffffff'],.7,1,.2);e.b.gulp=1}if(mine)cut(e.p);if(mine){A.play(e.p==='freeze'?'freeze':'power',{v:.8});if(e.p==='rocket')A.play('whoosh');powBtn()}}
    else if(k==='powend'){if(mine)A.play('powerdown',{v:.4})}
    else if(k==='eat'){const o=e.o;if(e.b.alive)view.fx.bite(e.b,o,e.b.bite||BITES[0]);
        if(o===me){A.play('burst',{v:.8});A.play('down',{at:.18});view.shake=1;buzz([40,40,80]);state='dead';setTimeout(()=>{if(state==='dead')deadCard()},850)}
        else if(mine){A.play('eat'+(1+(Math.random()*2|0)),{v:1,r:.95});A.play(Math.random()<.35?'burp':'up2',{at:.24,v:.7});view.shake=.5;buzz(30);banner(o.char,e.king?'You took down the leader':'You ate '+o.name,'+'+fmt(e.p)+(e.g>.004?'  and '+Math.max(1,Math.round(e.g*100))+'% bigger':''),2.1)}
        else{if(near)A.play('burst',{v:.3});feed(e.b.name+' ate '+o.name)}}
    else if(k==='steal'){if(mine||e.o===me){A.play('woodh'+(Math.random()*3|0),{v:.8});A.play('up2',{v:mine?.6:0});view.shake=.6;big(mine?'RIPPED!':'',0);if(mine)pop('+'+e.p,me,'#8dffcb')}view.burst(e.o.x,e.o.y,e.o.z,16,6+e.o.D,.2+.05*e.o.D,['#ffffff','#ffc928'],.6,1)}
    else if(k==='guard'){const o=e.o;if(mine||o===me){A.play('glass'+(Math.random()*3|0),{v:.6});view.shake=Math.max(view.shake,.35);pop(mine?'Bubble! Wait':'Safe',mine?me:o,'#8fd8ff');view.part(o.x,o.y,o.z,0,0,0,o.D*2.6,.4,'#8fd8ff',2,0)}}
    else if(k==='knock'){if(near){const r=e.s/e.b.D,m=TYPES[e.t].mat;view.burst(e.x,e.y,e.z,6+r*8|0,3+e.b.D,.10*e.b.D+.05,m==='leaf'?['#5fbf4a','#8fe06a','#3f8f3a']:['#ffffff','#ffe9a8','#d8d2f0'],.6,0,.7);if(mine){A.play((m==='metal'?'bumph':'woodh')+(Math.random()*3|0),{v:.5+.3*r,r:1.15/Math.pow(1+e.b.D,.12),gap:.06});view.shake=Math.max(view.shake,.18+.3*r);buzz(10)}}}
    else if(k==='clash'){if(mine||e.o===me){if(mine||e.b.trail){const o=mine?e.o:e.b;view.burst((o.x+me.x)/2,(o.y+me.y)/2,(o.z+me.z)/2,12,4+me.D,.12*me.D+.06,['#ffffff','#ffd84a'],.45,1,.3);if(!sim.canEat(o,me))pop('Same size',me,'#fff',.8)}A.play('bumph'+(Math.random()*3|0),{v:.8});view.shake=.6}}
    else if(k==='scare'){const d=Math.hypot(e.it.x-me.x,e.it.z-me.z);if(d<8+me.D*2&&TYPES[e.it.t].mat==='human')A.play(Math.random()<.5?'ooh':'cute0'+(1+(Math.random()*9|0)),{v:.35*Math.max(.2,1-d/(8+me.D*2)),r:1.1+Math.random()*.3,gap:.35})}
    else if(k==='count'){A.play('v'+e.n);big(e.n,1)}
    else if(k==='go'){A.play('vgo');big('ROLL!',1)}
    else if(k==='rush'){A.music('rush');A.play('vhurry');banner(TI.trophy,'Last minute','Double points',3)}
    else if(k==='caught'){A.play('ding');banner(me.char,'Comeback done','You caught up',2)}
    else if(k==='mega'){if(mine){A.play('up');big('MAX SIZE!',1);banner(TI.qbox,'You are as big as it gets','+'+fmt(e.p||0)+' points',4)}else feed(e.b.name+' is a MEGA BALL. Keep away!')}
    else if(k==='burst'){view.burst(e.b.x,e.b.y,e.b.z,80,22,1.3,['#ffc928','#ff5f6d','#2fe0b0','#ffffff','#8b3dff'],1.6,1,.7);view.part(e.b.x,e.b.y,e.b.z,0,0,0,50,.8,'#ffffff',2,0);if(near||mine){A.play('burst');A.play('bumph1',{r:.6});view.shake=1}if(mine){A.play('up',{at:.2});big('+'+fmt(e.p),1)}else feed(e.b.name+' burst over the town')}
    else if(k==='join')feed(e.name+' rolled in')
    else if(k==='slot')powBtn()
    else if(k==='back'){if(state==='dead'){clearTimeout(deadT);$('over').hidden=true;state='play';A.play('spring',{v:.6})}view.yaw=me.face;view.occ=1;view.camera(me,.016,true);last.step=-1;hud(true);powBtn()}
    else if(k==='over')finish()}
  sim.ev.length=0}
// the power-up announces itself: a slanted band sweeps over the screen
let cutT=0;function cut(p){const c=$('cut');$('cutI').innerHTML=ICON[p];$('cutT').textContent=POW[p].name;$('cutS').textContent=POW[p].txt;c.style.setProperty('--c',PC[p]);c.classList.remove('on');void c.offsetWidth;c.classList.add('on');view.kick=-4;view.shake=Math.max(view.shake,.45)}
const dust=(b,n)=>{for(let i=0;i<n;i++){const a=Math.random()*6.28;view.part(b.x+Math.cos(a)*b.R*.5,b.y-b.R*.85,b.z+Math.sin(a)*b.R*.5,Math.cos(a)*(1+b.D*1.1),.5+b.D*.3,Math.sin(a)*(1+b.D*1.1),.16*b.D+.08,.5,'#fff4de',0,.05)}};

// ---------- on-screen display
let pulse=0,hudT=0,banT=0,tipT=0,bigT=0,pops=[],labs=[],arr=[];
function big(t,s){if(t==='')return;const b=$('big');b.textContent=t;b.style.fontSize=String(t).length>2?'64px':'';b.classList.remove('on');void b.offsetWidth;b.classList.add('on')}
function banner(t,s,m,d=2.4){thumb($('banI'),t,50);$('banS').textContent=s;$('banT').textContent=m;$('banner').classList.add('on');banT=d}
function tip(t,d=5){if(!t){$('tip').classList.remove('on');tipT=0;return}$('tip').textContent=t;$('tip').classList.add('on');tipT=d}
function feed(t){const f=$('feed'),d=el('div','',t);f.append(d);while(f.children.length>3)f.firstChild.remove();setTimeout(()=>d.remove(),4000)}
function powBtn(){const b=sim.me,p=b.slot,B=$('bPow');B.classList.toggle('has',!!p);B.innerHTML=ICON[p||'star'];B.setAttribute('aria-label',p?POW[p].name:'Power-up')}
function pop(t,b,c,s=1){let p=pops.find(p=>p.t<=0);if(!p){if(pops.length>9)return;p={e:el('b'),t:0};$('pops').append(p.e);pops.push(p)}p.t=p.T=.95;p.e.textContent=t;p.e.style.color=c||'#fff';p.s=s;p.x=(Math.random()-.5)*70;p.b=b}
const O3={};
function hud(force,dt=0){const b=sim.me;if(!b)return;pulse*=Math.exp(-dt*9);$('sizeT').style.transform=`scale(${1+pulse*.16})`;
  gainT-=dt;if(gainN&&gainT<=0){pop('+'+gain,b,'#ffd84a',Math.min(1.5,.85+gain/120));if(bigN){pop(bigN,b,bigN.startsWith('New')?'#8dffcb':'#fff',.85);bigN=''}gain=gainN=0;gainT=.24}
  for(const p of pops){if(p.t<=0)continue;p.t-=dt;const u=1-p.t/p.T;proj(p.b.x,p.b.y+p.b.R*1.15,p.b.z,O3);p.e.style.opacity=p.t<=0?0:Math.min(1,(1-u)*2.5);p.e.style.transform=`translate(${O3.x+p.x}px,${Math.max(O3.y-20,168)-u*58}px) translate(-50%,-50%) scale(${p.s*(u<.15?.6+u*3.4:1.1-.1*Math.min(1,u*2))})`}
  // names over rivals, arrows to danger off screen
  const L=view.labels.filter(o=>o.alive).map(o=>({o,d:Math.hypot(o.x-b.x,o.z-b.z)-o.R-b.R})).filter(x=>x.d<16+b.D*6+x.o.D*3).sort((p,q)=>p.d-q.d).slice(0,6);let n=0;
  if(b.alive)for(const{o}of L){proj(o.x,o.y+o.R*1.35,o.z,O3);if(!O3.v)continue;let l=labs[n];if(!l){l=labs[n]={e:el('div'),a:el('span'),s:el('small')};l.e.append(l.a,l.s);$('labels').append(l.e)}n++;l.e.style.display='';l.e.style.transform=`translate(${O3.x|0}px,${O3.y|0}px) translate(-50%,-100%)`;const c=sim.canEat(o,b)?'bad':sim.canEat(b,o)?'yum':'';if(l.c!==c)l.e.className=l.c=c;if(l.o!==o){nameOf(l.a,o);l.o=o}const t=len(o.D);if(l.t!==t)l.s.textContent=l.t=t}
  for(let i=n;i<labs.length;i++)labs[i].e.style.display='none';
  let m=0;if(b.alive&&state==='play')for(const o of sim.balls){if(o===b||!o.alive||m>2)continue;if(!sim.canEat(o,b))continue;const d=Math.hypot(o.x-b.x,o.z-b.z)-o.R;if(d>10+o.D*3.2)continue;proj(o.x,o.y,o.z,O3);if(O3.v)continue;let a=arr[m];if(!a){a=arr[m]=el('i');$('arrows').append(a)}m++;const ang=Math.atan2(o.x-b.x,o.z-b.z)-view.yaw,cx=vw()/2,cy=vh()*.52,rx=vw()*.5-40,ry=vh()*.36;a.style.display='';a.style.transform=`translate(${cx-Math.sin(ang)*rx}px,${cy-Math.cos(ang)*ry}px) rotate(${-ang}rad)`;a.style.opacity=clamp(1.3-d/(10+o.D*3.2),.3,1)}
  for(let i=m;i<arr.length;i++)arr[i].style.display='none';
  if(banT>0&&(banT-=dt)<=0)$('banner').classList.remove('on');if(tipT>0&&(tipT-=dt)<=0){$('tip').classList.remove('on');nextTip()}
  const cd=(e,v)=>{const s=v.toFixed(2);if(e._v!==s){e._v=s;e.style.setProperty('--cd',s)}};cd($('bDash'),clamp(b.dashCd/3.2,0,1));cd($('bJump'),clamp(b.jumpCd/.9,0,1));
  hudT-=dt;if(!force&&hudT>0)return;hudT=.12;
  $('sizeT').textContent=len(b.D);const st=STEPS.findIndex(s=>s[0]>b.D),i=st<0?STEPS.length-1:st,a=STEPS[i-1]?STEPS[i-1][0]:0,q=STEPS[i][0];$('ringI').style.width=clamp((b.D-a)/(q-a),0,1)*100+'%';if(last.step!==i){if(last.step>=0&&i>last.step&&b.alive){const s=STEPS[i-1];A.play('up');banner(TI[s[1]],'Now you can stick',s[2],2.6);view.part(b.x,b.y,b.z,0,0,0,b.D*4,.6,'#ffc928',2,0);buzz(25)}last.step=i;thumb($('nextI'),TI[STEPS[i][1]],26);$('nextT').textContent=STEPS[i][2]+' at '+len(STEPS[i][0])}
  const s=Math.ceil(sim.time);$('timer').textContent=(s/60|0)+':'+String(s%60).padStart(2,'0');$('timer').classList.toggle('hot',s<=60);if(s<=10&&s>0&&last.s!==s&&state!=='over'){A.play('tick',{v:.9})}last.s=s;$('score').textContent=fmt(b.score);
  const R=sim.balls.slice().sort((x,y)=>y.score-x.score),p=R.indexOf(b),show=p<4?R.slice(0,4):[...R.slice(0,3),b];const E=$('lb');while(E.children.length<show.length){const l=el('li');l.append(el('u'),el('span'),el('b'));E.append(l)}show.forEach((o,k)=>{const l=E.children[k];l.className=o===b?'me':'';l.children[0].textContent=R.indexOf(o)+1;const nm=o.name+(isBot(o)?1:0);if(l._n!==nm){l._n=nm;nameOf(l.children[1],o)}l.children[2].textContent=o.score>9999?(o.score/1000).toFixed(1)+'k':o.score});
  const P=b.pow;$('powbar').classList.toggle('on',!!P);if(P){if(last.p!==P)$('powI').innerHTML=ICON[P];$('powF').style.width=b.powT/POW[P].t[(b.lvl[P]||1)-1]*100+'%'}last.p=P;$('boost').classList.toggle('on',b.boost>0&&b.alive)}
const TIPS=['Things smaller than you stick. Bigger things stop you','Keep picking things up: speed builds while you do','Red names can eat you. Green names you can eat','Dash into a bigger ball to rip pieces off it'];let tipI=0;
// computer players carry a little robot next to their name
const isBot=o=>o!==sim.me&&!(net?o.person:!o.bot),nameOf=(e,o)=>{if(isBot(o)){e.innerHTML=ICON.bot;e.append(' '+o.name)}else e.textContent=o.name};
const nextTip=()=>{if(S.tips===0&&tipI<TIPS.length&&state==='play')setTimeout(()=>{if(state==='play'&&tipI<TIPS.length)tip(TIPS[tipI++],5)},1500)};

// ---------- controls
const inp={x:0,z:0,keys:{}};
function controls(){const H=$('cv'),st=$('stick'),kn=st.firstElementChild;let js=null,cam=null,pin=null;const P=new Map();
  const R=52;const mv=(x,y)=>{let dx=x-js.x,dy=y-js.y;const l=Math.hypot(dx,dy);if(l>R*1.35){js.x+=dx*(1-R*1.35/l);js.y+=dy*(1-R*1.35/l);st.style.left=js.x+'px';st.style.top=js.y+'px';dx=x-js.x;dy=y-js.y}const q=Math.hypot(dx,dy),k=q<6?0:Math.min(1,q/R);inp.x=q?dx/q*k:0;inp.z=q?-dy/q*k:0;kn.style.transform=`translate(${q?dx/q*Math.min(q,R):0}px,${q?dy/q*Math.min(q,R):0}px)`};
  H.addEventListener('pointerdown',e=>{touchMode(e.pointerType!=='mouse');if(state!=='play')return;e.preventDefault();const[x,y]=at(e);if(e.pointerType==='mouse'){cam={id:e.pointerId,x,y};return}if(!js&&(x<vw()*.5||cam)){js={id:e.pointerId,x,y};st.style.left=x+'px';st.style.top=y+'px';kn.style.transform='';st.classList.add('on')}else if(!cam)cam={id:e.pointerId,x,y};try{H.setPointerCapture(e.pointerId)}catch(_){}});
  H.addEventListener('pointermove',e=>{const J=js&&e.pointerId===js.id;if(!J&&!(cam&&e.pointerId===cam.id))return;const[x,y]=at(e);if(J)mv(x,y);else{view.yaw-=(x-cam.x)*.0062;view.pit=clamp(view.pit+(y-cam.y)*.004,.12,1.05);cam.x=x;cam.y=y;view.man=1.6}});
  const up=e=>{if(js&&e.pointerId===js.id){js=null;inp.x=inp.z=0;st.classList.remove('on')}if(cam&&e.pointerId===cam.id)cam=null};for(const k of['pointerup','pointercancel','lostpointercapture'])H.addEventListener(k,up);
  H.addEventListener('wheel',e=>{view.zoom=clamp(view.zoom*(1+e.deltaY*.0008),.7,1.5)},{passive:true});H.addEventListener('contextmenu',e=>e.preventDefault());document.addEventListener('gesturestart',e=>e.preventDefault());
  const tap=(id,f)=>$(id).addEventListener('pointerdown',e=>{e.preventDefault();e.stopPropagation();if(state==='play')f()});tap('bDash',()=>{if(!sim.dash(sim.me))A.play('tick',{v:.4})});tap('bJump',()=>sim.jump(sim.me));tap('bPow',()=>sim.use(sim.me));
  const K={KeyW:'u',ArrowUp:'u',KeyS:'d',ArrowDown:'d',KeyA:'l',ArrowLeft:'l',KeyD:'r',ArrowRight:'r'};
  addEventListener('keydown',e=>{if(e.target.tagName==='INPUT')return;if(K[e.code]||e.code==='Space'||e.code==='Enter')touchMode(false);if(K[e.code]){inp.keys[K[e.code]]=1;e.preventDefault()}if(e.repeat)return;if(state==='play'){if(e.code==='Space'){sim.jump(sim.me);e.preventDefault()}if(e.code==='ShiftLeft'||e.code==='ShiftRight')sim.dash(sim.me);if(e.code==='KeyE'||e.code==='KeyF')sim.use(sim.me)}if(e.code==='Escape'){if(!$('panel').hidden)closeP();else pause()}if(e.code==='Enter'&&state==='menu'&&!panel)$('playB').click()});
  addEventListener('keyup',e=>{if(K[e.code])inp.keys[K[e.code]]=0});addEventListener('blur',()=>{inp.keys={};inp.x=inp.z=0});document.addEventListener('visibilitychange',()=>{if(document.hidden){if(!net&&(state==='play'||state==='dead'))pause();else A.pause(true)}else if(state!=='paused'||net)A.pause(false)})}
function steer(){const b=sim.me,k=inp.keys;let x=inp.x+((k.r||0)-(k.l||0)),z=inp.z+((k.u||0)-(k.d||0));const l=Math.hypot(x,z);if(l>1){x/=l;z/=l}const s=Math.sin(view.yaw),c=Math.cos(view.yaw);b.ix=-x*c+z*s;b.iz=x*s+z*c}

// ---------- loop, with automatic graphics quality
let ft=16,fn=0,good=0,dropped=false;
function quality(dt){if(!auto||state==='load')return;ft+=(dt*1000-ft)*.04;if(++fn<110)return;if(ft>25&&view.tier>0){view.setTier(view.tier-1);dropped=true;fn=0;ft=18;good=0}else if(ft<12.4&&!dropped&&view.tier<3){if(++good>420){view.setTier(view.tier+1);fn=0;good=0}}else good=0}
function frame(now){requestAnimationFrame(frame);if(self.GAME.hold)return;let dt=(now-lastT)/1000;lastT=now;if(!(dt>0)||dt>.5)dt=.016;quality(dt);dt=Math.min(dt,.05);tick(dt)}
function tick(dt){
  if(state==='play'||state==='dead'||net&&state==='paused'){const me=sim.me;if(state==='play')steer();else me.ix=me.iz=0;acc+=dt*(net?net.speed:1);let n=0;while(acc>=1/60&&n<(net?16:4)){sim.step(1/60);acc-=1/60;n++}if(acc>.1)acc=0;events();if(state==='over'){endFrame(dt);return}
    const al=clamp(acc*60,0,1);view.al=al;for(const b of sim.balls)if(b.X!=null||net){b.sx=b.x;b.sy=b.y;b.sz=b.z;b.s0=b.qx;b.s1=b.qy;b.s2=b.qz;b.s3=b.qw;if(b.alive&&b.X!=null&&Math.abs(b.x-b.X)<3+b.D&&Math.abs(b.z-b.Z)<3+b.D){b.x=b.X+(b.x-b.X)*al;b.y=b.Y+(b.y-b.Y)*al;b.z=b.Z+(b.z-b.Z)*al;const sg=b.A*b.qx+b.B*b.qy+b.C*b.qz+b.E*b.qw<0?-1:1;let p=b.A+(b.qx*sg-b.A)*al,q=b.B+(b.qy*sg-b.B)*al,r=b.C+(b.qz*sg-b.C)*al,w=b.E+(b.qw*sg-b.E)*al;const l=1/(Math.hypot(p,q,r,w)||1);b.qx=p*l;b.qy=q*l;b.qz=r*l;b.qw=w*l}if(net){b.x+=b.ex;b.y+=b.ey;b.z+=b.ez}}
    const f=me.alive?me:me.by&&me.by.alive?me.by:me;view.camera(f,dt);view.draw(sim,dt,f,{nohole:!me.alive});hud(false,dt);
    for(const b of sim.balls)if(b.sx!=null){b.x=b.sx;b.y=b.sy;b.z=b.sz;b.qx=b.s0;b.qy=b.s1;b.qz=b.s2;b.qw=b.s3}
A.rolling(me.alive&&me.ground?me.spd||0:0,me.D,ground(me.x,me.z),state==='play'&&me.alive&&sim.phase==='play',me.pow==='rocket');return}
  if(state==='paused'&&$('panel').hidden){return}
  if(state==='over'){endFrame(dt);return}
  if(state==='menu'||state==='paused'){if(state==='menu'){sim.t+=dt;sim.move(dt);sim.regrow();sim.ev.length=0}scene(dt)}}
let ma=0,msh={x:0,y:1.1,z:16.4,d:7,s:0,a:0};
function scene(dt){view.al=null;ma+=dt;const b=show,port=view.h>view.w;b.squash*=Math.exp(-dt*7);const a=dt*.35,s=Math.sin(a/2),c=Math.cos(a/2);const{qx,qy,qz,qw}=b;b.qx=c*qx+s*qz;b.qy=c*qy+s*qw;b.qz=c*qz-s*qx;b.qw=c*qw-s*qy;
  machineStep(dt);const m=mc,ext=[];let hide=false;if(m){const sh=m.t>=0&&m.t<1.05?Math.sin(m.t*46)*.07*Math.min(1,m.t*3):0;ext.push({t:TI.machine,x:0,y:height(0,16.4),z:16.4,yaw:0,k:1.75,tilt:sh,sh:1});if(!m.got){hide=true;if(m.t>1.05){const u=(m.t-1.05)/.85;ext.push({t:TI.giftg,x:Math.sin(u*9)*.1,y:height(0,18)+.3+Math.abs(Math.sin(u*9.4))*.5*(1-u),z:17.6+u*.9,yaw:u*8,k:.6+u*1.5,sh:.5})}}else ext.length=0}
  const P=panel==='skins'||panel==='machine',tx=0,ty=b.y,d=port?(P?6.4:8.2):(P?6.2:6.6),sw=Math.sin(ma*.3)*.22;msh.d+=(d-msh.d)*Math.min(1,dt*5);const oy=port?(panel==='machine'?-1.5:P?-1.75:-.62):-.15,ox=port?0:P?1.9:1.55;msh.y+=(oy-msh.y)*Math.min(1,dt*6);msh.x+=(ox-msh.x)*Math.min(1,dt*6);
  const cam=view.cam;cam.fov=view.baseF*.72;cam.near=.1;cam.far=view.q.far+60;const X=Math.sin(sw)*msh.d,Z=Math.cos(sw)*msh.d;cam.position.set(tx+X+msh.x*Math.cos(sw),ty+.9,b.z+Z-msh.x*Math.sin(sw));cam.lookAt(tx+msh.x*Math.cos(sw),ty+msh.y,b.z-msh.x*Math.sin(sw));cam.updateProjectionMatrix();view.cD=2;view.yaw=Math.PI+sw;
  view.draw(sim,dt,null,{balls:hide?[]:[b],at:b,nohole:true,extra:ext})}
function endFrame(dt){view.al=null;ma+=dt;const port=view.h>view.w,cam=view.cam,sw=Math.sin(ma*.35)*.25,d=port?15:10.5;for(const b of pod){const a=dt*.5,s=Math.sin(a/2),c=Math.cos(a/2);const{qx,qy,qz,qw}=b;b.qx=c*qx+s*qz;b.qy=c*qy+s*qw;b.qz=c*qz-s*qx;b.qw=c*qw-s*qy}cam.fov=view.baseF*.72;cam.near=.1;cam.far=view.q.far+60;const ox=port?0:2.9;cam.position.set(Math.sin(sw)*d+ox,height(0,17)+3.4,17+Math.cos(sw)*d);cam.lookAt(ox,height(0,17)+(port?-2.1:1.7),17);cam.updateProjectionMatrix();view.cD=3;view.yaw=Math.PI+sw;if(Math.random()<dt*5)view.burst((Math.random()-.5)*9,6+Math.random()*2,15,6,2,.22,['#ffc928','#ff5f6d','#2fe0b0','#8b3dff'],1.6,1,.3);
  view.draw(sim,dt,null,{balls:pod,at:{x:0,y:1,z:17,D:3},nohole:true,extra:[[0,1.1,1.35],[-3.7,.6,1.1],[3.5,.3,1]].map(([x,h,r],i)=>({t:TI.crate,x,y:height(x,17)+h-.95,z:17+i*.2,k:r*1.9,yaw:0,sh:1.5}))})}
// for automatic tests
self.GAME={get s(){return sim},get v(){return view},get st(){return state},tick,play,menu,open,S,inp,back,save,get mc(){return mc}};
boot();
