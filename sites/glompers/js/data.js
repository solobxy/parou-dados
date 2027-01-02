// What players can unlock. Everything is earned by playing.
import {TI} from './world.js';import {TYPES} from './types.js';import {STICK} from './sim.js';import {CAPS} from './render.js';
export const RAR=[{n:'Starter',c:'#8b93b8'},{n:'Rare',c:'#2f9bff'},{n:'Epic',c:'#9a4dff'},{n:'Legendary',c:'#ff8a1f'},{n:'Mythic',c:'#ff2f76'}];
const ch=(id,r,cost,say)=>({id,t:TI['c_'+id],r,cost,say});
export const CHARS=[ch('cat',0,0,'Hates water. Loves pizza.'),ch('dog',0,0,'Good boy, bad driver.'),ch('chick',0,0,'Just hatched, already rolling.'),ch('pig',1,300,'Will roll for snacks.'),ch('bunny',1,300,'Hops even inside a ball.'),ch('cow',1,350,'Seen spinning. No comment.'),ch('monkey',1,350,'Stole the capsule.'),ch('parrot',1,400,'Repeats every bump.'),ch('robot',2,800,'Battery: 3%.'),ch('eleph',2,800,'Never forgets who ate him.'),ch('pirate',2,900,'Looking for the golden coin.'),ch('skel',2,900,'You can hear him rattle.'),ch('tiger',2,950,'Stripes make you faster.'),ch('knight',3,1700,'Dressed for the wrong job.'),ch('alien',3,1800,'Calls this a small ship.'),ch('ghost',3,1900,'Could leave. Stays for fun.'),ch('vamp',3,2000,'Only rolls in daylight.'),ch('lion',4,3600,'King of the roll.'),ch('astro',4,4000,'One small roll.')];
const hx=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255);
export const TRAILS=[['milk','Milk','#ffffff','#dff6ff',0,0],['mint','Mint','#2fe0b0','#ffffff',0,0],['sun','Sunbeam','#ffc928','#fff3c4',1,250],['berry','Berry','#5b7bff','#d9e0ff',1,250],['candy','Candy','#ff6fae','#ffe3ef',1,300],['fire','Fire','#ff5a1f','#ffd23d',2,800],['toxic','Slime','#7dff3a','#0fb36b',2,800],['night','Midnight','#3b1fa8','#ff7ad9',3,1500],['rain','Rainbow','#ff5f5f','#5f8bff',4,3200]].map(([id,name,a,b,r,cost])=>({id,name,ca:a,cb:b,a:hx(a),b:hx(b),r,cost,rain:id==='rain'}));
export {CAPS};
export const PCOST={magnet:[0,300,700],rocket:[0,300,700],giant:[0,300,700],shield:[400,350,800],freeze:[500,400,800],double:[700,450,900]};
// what you can start to stick as you grow
export const STEPS=[['apple','snacks'],['cat','cats'],['chair','chairs'],['sheep','sheep'],['p1','people'],['stallr','stalls'],['sedan','cars'],['treep','trees'],['bus','buses'],['housed','houses'],['qbox','MEGA']].map(([t,n])=>[t==='qbox'?18:Math.max(.5,TYPES[TI[t]].s/STICK),t,n]).filter(s=>s[0]<=18).sort((a,b)=>a[0]-b[0]);
// small, permanent ball upgrades. Kept small on purpose, so a new player can still win
export const UPS={speed:{name:'Engine',txt:'Top speed',ic:'speed',per:1,unit:'%',c:'#ff8a1f'},start:{name:'Big start',txt:'Size when you appear',ic:'giant',per:2,unit:' cm',c:'#0fa37d'},dash:{name:'Dash charger',txt:'Faster dash',ic:'dash',per:3,unit:'%',c:'#ff5f6d'}};
export const UPMAX=8,upCost=l=>120+l*l*60+l*80;
export const PR={magnet:1,rocket:1,giant:1,shield:2,freeze:2,double:3}; // rarity of each power-up
export const gems=c=>Math.max(8,Math.ceil(c/14)); // what something costs in gems
const KEY='stickaroll1',DEF={gems:20,xp:0,lvl:1,drops:1,opened:0,up:{speed:0,start:0,dash:0},quests:null,gift:'',stats:{},name:'Player'+(100+Math.random()*900|0),coins:150,ch:'cat',cap:'mint',tr:'mint',own:{},pow:{magnet:1,rocket:1,giant:1},seen:{},albumPaid:0,best:0,wins:0,games:0,music:true,sound:true,vib:false,calm:false,q:'auto',mins:10,tips:0};
export let S=JSON.parse(JSON.stringify(DEF));
try{const j=JSON.parse(localStorage.getItem(KEY)||'null');if(j){S=Object.assign(S,j);if(S.name==='You')S.name=DEF.name}}catch(e){}
export const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}};
export const owns=o=>o.cost===0||!!S.own[o.id+(o.t!=null?'':o.p!=null?'*':'~')];
export const give=o=>{S.own[o.id+(o.t!=null?'':o.p!=null?'*':'~')]=1};
