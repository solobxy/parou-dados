// The player's things on this device, and the catalogue with what the screen needs to draw it.
import {TI} from './world.js';import {TYPES} from './types.js';import {STICK} from './sim.js';
import {RAR,CHARS,CAPS,TRAILS,AURAS,BITES,ALL,KN,SETS,PR,PCOST,UPS,UPMAX,upCost,find} from './items.js';
const hx=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255);
for(const c of CHARS)c.t=TI[c.m];for(const t of TRAILS){t.a=hx(t.ca);t.b=hx(t.cb)}
export {RAR,CHARS,CAPS,TRAILS,AURAS,BITES,ALL,KN,SETS,PR,PCOST,UPS,UPMAX,upCost,find};
// what you can start to stick as you grow
export const STEPS=[['apple','snacks'],['cat','cats'],['chair','chairs'],['sheep','sheep'],['p1','people'],['stallr','stalls'],['sedan','cars'],['treep','trees'],['bus','buses'],['housed','houses'],['qbox','MAX']].map(([t,n])=>[t==='qbox'?18:Math.max(.5,TYPES[TI[t]].s/STICK),t,n]).filter(s=>s[0]<=18).sort((a,b)=>a[0]-b[0]);
const KEY='stickaroll1',DEF={name:'Player'+(100+Math.random()*900|0),coins:150,ch:'cat',cap:'mint',tr:'mint',au:'none',bt:'pop',own:{},pow:{magnet:1,rocket:1,giant:1},seen:{},albumPaid:0,best:0,wins:0,games:0,music:true,sound:true,vib:false,calm:false,q:'auto',tips:0};
export let S=JSON.parse(JSON.stringify(DEF));
try{const j=JSON.parse(localStorage.getItem(KEY)||'null');if(j){S=Object.assign(S,j);if(S.name==='You')S.name=DEF.name}}catch(e){}
export const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}};
const ok=o=>o.id+(o.k==='ch'?'':o.k==='cap'?'*':o.k==='tr'?'~':o.k==='au'?'@':'!');
export const owns=o=>o.r===0||!!S.own[ok(o)];
export const give=o=>{S.own[ok(o)]=1};
