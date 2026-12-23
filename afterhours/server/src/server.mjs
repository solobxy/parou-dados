// After Hours: who is who, who is friends with whom, who waits in which lobby, and the wire between the phones of one trip.
// The game itself runs on the phones (the owner's phone is the host); the server never trusts what they say about friends, lobbies or owners.
import {createServer} from 'node:http';import {WebSocketServer} from 'ws';import {randomBytes,randomInt,createHash} from 'node:crypto';import fs from 'node:fs';import path from 'node:path';
import {RegExpMatcher,TextCensor,asteriskCensorStrategy,englishDataset,englishRecommendedTransformers} from 'obscenity';
const PORT=+(process.env.PORT||3210),DIR=process.env.STATE_DIRECTORY||'./state',PROTO=1,AB='23456789ABCDEFGHJKMNPQRSTUVWXYZ';
const MODES=['night','line','daily','hide','flag'],SEATS={night:4,line:4,daily:4,hide:8,flag:8};
const bad=new RegExpMatcher({...englishDataset.build(),...englishRecommendedTransformers});
const censor=new TextCensor().setStrategy(asteriskCensorStrategy());
// what somebody typed: one line, 120 letters, no control signs, bad words as stars
const line=s=>{s=[...String(s||'').normalize('NFC').replace(/[\p{Cc}\p{Cf}\p{Co}\p{Cs}]/gu,' ').replace(/\s+/g,' ').trim()].slice(0,120).join('');return s?censor.applyTo(s,bad.getAllMatches(s,true)):''};
const calm=c=>{const n=Date.now();c.said=(c.said||[]).filter(t=>n-t<10000);if(c.said.length>=8)return false;c.said.push(n);return true};
const count={trips:0,beams:0,lines:0,late:0,lost:0};
fs.mkdirSync(DIR,{recursive:true});const FILE=path.join(DIR,'people.json');
let P={};try{P=JSON.parse(fs.readFileSync(FILE,'utf8'))}catch(e){try{P=JSON.parse(fs.readFileSync(FILE+'.bak','utf8'))}catch(e2){}}
// person: {id,key(hash of his secret),name,lv,look,acc,title,fr:[ids],rq:[ids who asked],bl:[ids],seen,rep:n}
const byKey=new Map(Object.values(P).map(p=>[p.key,p]));let dirty=false;
function save(){if(!dirty)return;dirty=false;const t=FILE+'.tmp';fs.writeFileSync(t,JSON.stringify(P));if(fs.existsSync(FILE))fs.copyFileSync(FILE,FILE+'.bak');fs.renameSync(t,FILE)}
setInterval(save,5000).unref();
const code=n=>Array.from({length:n},()=>AB[randomInt(AB.length)]).join('');const hash=s=>createHash('sha256').update(s).digest('hex').slice(0,40);
const on=new Map(),L=new Map();                 // id -> connection, code -> lobby
const send=(c,o)=>{if(c&&c.readyState===1)c.send(JSON.stringify(o))};
const cleanName=s=>{s=String(s||'').normalize('NFKC').replace(/[^\p{L}\p{N} _.\-]/gu,'').replace(/\s+/g,' ').trim().slice(0,14);return s.length>=3&&!bad.hasMatch(s)?s:''};
const word=(s,n=24)=>typeof s==='string'&&/^[a-z0-9_]*$/i.test(s)?s.slice(0,n):'';
function wear(p,m){p.look=word(m.look)||p.look||'dinis';p.lv=Math.max(1,Math.min(999,m.lv|0||p.lv||1));p.title=String(m.title||'').replace(/[<>\[\]{}]/g,'').slice(0,28);const a={};if(m.acc&&typeof m.acc==='object')for(const k of ['hat','face','ears','neck','back','hands','bag'])if(m.acc[k])a[k]=word(m.acc[k]);p.acc=a;dirty=true}
const card=p=>({id:p.id,name:p.name,lv:p.lv,look:p.look,acc:p.acc,title:p.title});
const where=p=>{const c=on.get(p.id);if(!c)return{on:false,where:'',code:''};const l=c.lobby;return{on:true,where:!l?'':l.phase==='trip'?'trip':'hall',code:l&&l.phase==='hall'&&l.m.length<SEATS[l.mode]?l.code:''}};
const friends=p=>p.fr.map(i=>P[i]).filter(Boolean).map(f=>({...card(f),...where(f),seen:f.seen})).sort((a,b)=>b.on-a.on||b.seen-a.seen);
const pushFriends=p=>{const c=on.get(p.id);if(c)send(c,{t:'friends',list:friends(p),req:p.rq.map(i=>P[i]).filter(Boolean).map(card),sent:Object.values(P).filter(q=>q.rq.includes(p.id)).map(q=>({id:q.id,name:q.name}))})};
const tellFriends=p=>{for(const i of p.fr)if(on.has(i)&&P[i])pushFriends(P[i])};
const lob=l=>({code:l.code,kind:l.kind,mode:l.mode,owner:l.owner,max:SEATS[l.mode],phase:l.phase,at:l.at||0,members:l.m.map(x=>({...card(P[x.id]),ready:x.ready,on:on.has(x.id),seat:x.seat}))});
const pushLobby=l=>{const o={t:'lobby',l:lob(l)};for(const x of l.m)send(on.get(x.id),o)};
function leave(c,why='left'){const l=c.lobby;if(!l)return;c.lobby=null;drop(l,c.p.id,why)}
function drop(l,id,why){const i=l.m.findIndex(x=>x.id===id);if(i<0)return;l.m.splice(i,1);if(!l.m.length){L.delete(l.code);return}
 if(l.owner===id){const n=l.m.find(x=>on.has(x.id))||l.m[0];l.owner=n.id}
 if(l.phase==='trip')nextHost(l,id);else l.host=l.owner;
 if(l.phase==='count'){l.phase='hall';l.at=0;clearTimeout(l.tm)}
 for(const x of l.m)send(on.get(x.id),{t:'gone',id,why,owner:l.owner});homeAll(l);check(l);if(P[id])tellFriends(P[id])}
// the people of the shop live on the host's phone: when his line is cut, the next one takes over at once
function nextHost(l,gone){if(l.host!==gone)return;const n=l.m.find(x=>x.id!==gone&&on.has(x.id)&&!x.home);if(!n)return;l.host=n.id;for(const x of l.m)send(on.get(x.id),{t:'host',id:n.id})}
// everybody who can be reached is back from the trip -> the hall opens again
function homeAll(l){if(l.phase!=='trip'||!l.m.some(y=>y.home)||!l.m.every(y=>y.home||!on.has(y.id)))return;l.phase='hall';l.at=0;for(const y of l.m){y.home=false;y.ready=false}}
function enter(c,l){if(c.lobby===l)return;leave(c);const used=new Set(l.m.map(x=>x.seat));let s=0;while(used.has(s))s++;l.m.push({id:c.p.id,ready:false,seat:s});c.lobby=l;if(l.chat)send(c,{t:'chats',list:l.chat.filter(o=>!c.p.bl.includes(o.id))});pushLobby(l);tellFriends(c.p)}
const goOf=(l,again)=>({t:'go',seed:l.seed,mode:l.mode,host:l.host,seats:l.seats,...(again?{again:true}:{})});
function check(l){ // everybody ready -> three seconds -> go
 const all=l.m.every(x=>x.ready&&on.has(x.id));
 if(l.phase==='hall'&&all){l.phase='count';l.at=Date.now()+3000;l.tm=setTimeout(()=>{if(l.phase!=='count')return;l.phase='trip';l.at=Date.now();l.seed=randomInt(1,2**31-1);l.host=l.owner;l.seats=l.m.map(y=>({id:y.id,seat:y.seat}));count.trips++;pushLobby(l);for(const x of l.m){x.home=false;send(on.get(x.id),goOf(l));if(P[x.id])tellFriends(P[x.id])}},3000)}
 else if(l.phase==='count'&&!all){clearTimeout(l.tm);l.phase='hall';l.at=0}
 pushLobby(l)}
const no=(c,e,m)=>send(c,{t:'no',e,m});
const ops={
 me(c,m){const p=c.p;if(m.name!==undefined){const n=cleanName(m.name);if(!n)return no(c,'name','That name does not work. 3 to 14 letters.');p.name=n}
  wear(p,m);send(c,{t:'me',me:card(p)});if(c.lobby)pushLobby(c.lobby);tellFriends(p)},
 add(c,m){const p=c.p,q=P[id(m.id)];if(!q)return no(c,'who','Nobody has this id');if(q===p)return no(c,'who','That is you');if(p.fr.includes(q.id))return no(c,'who','You are friends already');
  if(p.bl.includes(q.id))p.bl=p.bl.filter(x=>x!==q.id);if(q.bl.includes(p.id)){send(c,{t:'ok',m:'Request sent',i:'user-plus'});return}
  if(p.fr.length>=100)return no(c,'full','Your list is full');
  if(p.rq.includes(q.id))return ops.accept(c,m);if(!q.rq.includes(p.id)){if(q.rq.length>=50)return no(c,'full','They have too many requests');q.rq.push(p.id);dirty=true}
  send(c,{t:'ok',m:'Request sent to '+q.name,i:'user-plus'});pushFriends(q);pushFriends(p);send(on.get(q.id),{t:'ok',m:p.name+' wants to be friends',i:'user-plus'})},
 accept(c,m){const p=c.p,q=P[id(m.id)];if(!q||!p.rq.includes(q.id))return;p.rq=p.rq.filter(x=>x!==q.id);q.rq=q.rq.filter(x=>x!==p.id);if(!p.fr.includes(q.id))p.fr.push(q.id);if(!q.fr.includes(p.id))q.fr.push(p.id);dirty=true;pushFriends(p);pushFriends(q);send(on.get(q.id),{t:'ok',m:p.name+' is your friend now',i:'handshake'})},
 decline(c,m){c.p.rq=c.p.rq.filter(x=>x!==id(m.id));dirty=true;pushFriends(c.p);const q=P[id(m.id)];if(q)pushFriends(q)},
 remove(c,m){const p=c.p,q=P[id(m.id)];if(!q)return;p.fr=p.fr.filter(x=>x!==q.id);q.fr=q.fr.filter(x=>x!==p.id);q.rq=q.rq.filter(x=>x!==p.id);dirty=true;pushFriends(p);pushFriends(q)},
 block(c,m){const p=c.p,q=P[id(m.id)];if(!q||q===p)return;ops.remove(c,m);p.rq=p.rq.filter(x=>x!==q.id);if(!p.bl.includes(q.id))p.bl.push(q.id);dirty=true;pushFriends(p);const l=c.lobby;if(l&&l.m.some(x=>x.id===q.id)){if(l.owner===p.id)ops.kick(c,m);else leave(c)}},
 report(c,m){const q=P[id(m.id)];if(!q||q===c.p)return;const k=c.p.id+'>'+q.id;if(!reported.has(k)){reported.add(k);q.rep=(q.rep||0)+1;dirty=true;fs.appendFile(path.join(DIR,'reports.txt'),JSON.stringify({at:new Date().toISOString(),by:c.p.id,who:q.id,name:q.name,why:String(m.why||'').slice(0,80)})+'\n',()=>{})}send(c,{t:'ok',m:'Thanks. We will look at it.',i:'flag'})},
 host(c,m){leave(c);let k;do k=code(5);while(L.has(k));const l={code:k,kind:m.kind==='public'?'public':'private',mode:MODES.includes(m.mode)?m.mode:'night',owner:c.p.id,host:c.p.id,m:[],phase:'hall',at:0,out:new Set(),born:Date.now()};L.set(k,l);enter(c,l)},
 join(c,m){const l=L.get(String(m.code||'').toUpperCase());if(!l)return no(c,'code','No lobby has this code');if(c.lobby===l)return;if(l.out.has(c.p.id))return no(c,'code','The owner removed you from this lobby');if(l.phase==='trip')return no(c,'code','They are on a trip. Try again later');if(l.m.length>=SEATS[l.mode])return no(c,'code','That lobby is full');
  if(l.m.some(x=>P[x.id].bl.includes(c.p.id)))return no(c,'code','You cannot join this lobby');enter(c,l)},
 leave(c){leave(c);send(c,{t:'lobby',l:null})},
 kick(c,m){const l=c.lobby,i=id(m.id);if(!l||l.owner!==c.p.id||i===c.p.id||!l.m.some(x=>x.id===i))return;l.out.add(i);const q=on.get(i);if(q){q.lobby=null;send(q,{t:'lobby',l:null,why:'removed'})}drop(l,i,'removed')},
 kind(c,m){const l=c.lobby;if(l&&l.owner===c.p.id){l.kind=m.kind==='public'?'public':'private';pushLobby(l)}},
 mode(c,m){const l=c.lobby;if(l&&l.owner===c.p.id&&l.phase==='hall'&&MODES.includes(m.mode)&&l.m.length<=SEATS[m.mode]){l.mode=m.mode;for(const x of l.m)x.ready=false;pushLobby(l)}},
 ready(c,m){const l=c.lobby;if(!l||l.phase==='trip')return;const x=l.m.find(y=>y.id===c.p.id);x.ready=!!m.on;check(l)},
 owner(c,m){const l=c.lobby,i=id(m.id);if(l&&l.owner===c.p.id&&l.phase==='hall'&&l.m.some(x=>x.id===i)){l.owner=i;l.host=i;pushLobby(l)}},
 invite(c,m){const q=P[id(m.id)],p=c.p;if(!q||!p.fr.includes(q.id))return;if(!c.lobby)ops.host(c,{kind:'private',mode:m.mode});if(!on.has(q.id))return no(c,'off',q.name+' is not online');c.lobby.out.delete(q.id);send(on.get(q.id),{t:'invite',from:p.id,name:p.name,code:c.lobby.code,mode:c.lobby.mode});send(c,{t:'ok',m:'Invited '+q.name,i:'paper-plane-tilt'})},
 chat(c,m){const l=c.lobby,x=line(m.text);if(!l||!x)return;if(!calm(c))return no(c,'calm','Slowly. One message after the other.');const o={t:'chat',id:c.p.id,name:c.p.name,text:x,at:Date.now()};l.chat=(l.chat||[]).concat(o).slice(-30);for(const y of l.m)if(!P[y.id].bl.includes(c.p.id))send(on.get(y.id),o)},
 dm(c,m){const p=c.p,q=P[id(m.id)],x=line(m.text);if(!q||!x)return;if(!p.fr.includes(q.id))return no(c,'friend','You can only write to friends.');if(!calm(c))return no(c,'calm','Slowly. One message after the other.');const o={t:'dm',from:p.id,to:q.id,name:p.name,look:p.look,text:x,at:Date.now()};send(c,o);if(on.has(q.id))send(on.get(q.id),o);else{q.mail=(q.mail||[]).filter(z=>Date.now()-z.at<7*864e5).concat(o).slice(-40);dirty=true}},
 find(c){send(c,{t:'public',list:open(c.p).slice(0,30).map(l=>({code:l.code,mode:l.mode,n:l.m.length,max:SEATS[l.mode],owner:P[l.owner].name,lv:P[l.owner].lv}))})},
 quick(c,m){const l=open(c.p).filter(l=>!m.mode||l.mode===m.mode).sort((a,b)=>b.m.length-a.m.length)[0];if(l)enter(c,l);else ops.host(c,{kind:'public',mode:m.mode})},
 back(c){const l=c.lobby;if(!l||l.phase!=='trip')return;const x=l.m.find(y=>y.id===c.p.id);x.ready=false;x.home=true;nextHost(l,c.p.id);homeAll(l);pushLobby(l);tellFriends(c.p)},
 say(c,m){const l=c.lobby;if(!l)return;const o={t:'say',id:c.p.id,i:Math.max(0,Math.min(63,m.i|0))};for(const x of l.m)if(x.id!==c.p.id&&!P[x.id].bl.includes(c.p.id))send(on.get(x.id),o)},
 r(c,m){const l=c.lobby;if(!l)return;const x=l.m.find(y=>y.id===c.p.id);count.lines++;const o=JSON.stringify({t:'r',s:x.seat,c:m.c|0,d:m.d});for(const y of l.m){if(y===x||(m.to!==undefined&&m.to!==null&&m.to!==y.seat))continue;const q=on.get(y.id);if(q&&q.readyState===1&&q.bufferedAmount<400000)q.send(o)}},
 forget(c){const p=c.p;leave(c);for(const q of Object.values(P)){if(q.fr.includes(p.id)||q.rq.includes(p.id)||q.bl.includes(p.id)){q.fr=q.fr.filter(x=>x!==p.id);q.rq=q.rq.filter(x=>x!==p.id);q.bl=q.bl.filter(x=>x!==p.id);pushFriends(q)}}byKey.delete(p.key);delete P[p.id];on.delete(p.id);dirty=true;send(c,{t:'forgotten'});c.p=null;c.close(4004)},
 ping(c,m){send(c,{t:'pong',n:m.n,at:Date.now()})}};
const reported=new Set();const id=s=>{s=String(s||'').toUpperCase().replace(/[^A-Z0-9]/g,'');if(s.startsWith('AH'))s=s.slice(2);return 'AH-'+s.slice(0,6)};
const open=p=>[...L.values()].filter(l=>l.kind==='public'&&l.phase==='hall'&&l.m.length<SEATS[l.mode]&&!l.out.has(p.id)&&!l.m.some(x=>P[x.id].bl.includes(p.id)||p.bl.includes(x.id)));
const web=createServer((q,r)=>{if(/\/(health|saude)$/.test(q.url)){r.writeHead(200,{'content-type':'application/json'});r.end(JSON.stringify({ok:true,online:on.size,lobbies:L.size,people:Object.keys(P).length,up:process.uptime()|0,...count}))}else{r.writeHead(404);r.end()}});
const wss=new WebSocketServer({server:web,maxPayload:32768,perMessageDeflate:false});const perIp=new Map();
wss.on('connection',(c,q)=>{const ip=String(q.headers['x-forwarded-for']||q.socket.remoteAddress).split(',').pop().trim();const n=(perIp.get(ip)||0)+1;perIp.set(ip,n);c.on('close',()=>{const k=perIp.get(ip)-1;k>0?perIp.set(ip,k):perIp.delete(ip)});if(n>40){c.close(4008);return}
 c.p=null;c.ip=ip;c.alive=true;c.bytes=0;c.msgs=0;c.t0=Date.now();const wait=setTimeout(()=>{if(!c.p)c.close(4001)},8000);
 c.on('pong',()=>c.alive=true);
 c.on('message',(d,bin)=>{c.alive=true;c.bytes+=d.length;c.msgs++;const now=Date.now();if(now-c.t0>5000){c.t0=now;c.bytes=0;c.msgs=0}else if(c.bytes>700000||c.msgs>600){c.close(4009);return}
  if(bin){const l=c.lobby;if(!l||d.length<3)return;const x=l.m.find(y=>y.id===c.p.id);if(!x)return;count.beams++;const to=d[1];d[1]=x.seat;for(const y of l.m){if(y===x||(to!==255&&to!==y.seat))continue;const q=on.get(y.id);if(q&&q.readyState===1){if(q.bufferedAmount<200000)q.send(d,{binary:true});else count.late++}}return}
  let m;try{m=JSON.parse(d)}catch(e){return}
  if(!m||typeof m!=='object')return;
  if(!c.p){if(m.t!=='hello')return;clearTimeout(wait);if((m.v|0)<PROTO){send(c,{t:'old'});c.close(4002);return}
   const key=typeof m.key==='string'&&/^[A-Za-z0-9_-]{32,64}$/.test(m.key)?m.key:'';let p=key&&byKey.get(hash(key)),k=key;
   if(!p){const b=born.get(c.ip)||{n:0,t:Date.now()};if(Date.now()-b.t>3600e3){b.n=0;b.t=Date.now()}b.n++;born.set(c.ip,b);if(b.n>30){send(c,{t:'no',e:'later',m:'Too many new players from here. Try again later'});c.close(4010);return}
    k=randomBytes(30).toString('base64url');let i;do i='AH-'+code(6);while(P[i]);p={id:i,key:hash(k),name:cleanName(m.name)||'Guest '+i.slice(-3),lv:1,look:'dinis',acc:{},title:'',fr:[],rq:[],bl:[],seen:0,born:Date.now()};P[i]=p;byKey.set(p.key,p)}
   const old=on.get(p.id);if(old){c.lobby=old.lobby;old.lobby=null;old.p=null;send(old,{t:'elsewhere'});old.close(4003)}
   else if(away.has(p.id)){const a=away.get(p.id);clearTimeout(a.tm);away.delete(p.id);if(L.get(a.l.code)===a.l&&a.l.m.some(x=>x.id===p.id))c.lobby=a.l}
   wear(p,m);p.seen=Date.now();c.p=p;on.set(p.id,c);dirty=true;send(c,{t:'hi',key:k,me:card(p),at:Date.now()});pushFriends(p);tellFriends(p);if(p.mail?.length){send(c,{t:'mail',list:p.mail.filter(z=>Date.now()-z.at<7*864e5&&p.fr.includes(z.from))});p.mail=[];dirty=true}
   if(!c.lobby)send(c,{t:'lobby',l:null});else{if(c.lobby.chat)send(c,{t:'chats',list:c.lobby.chat});if(c.lobby.phase==='trip'){if(!c.lobby.m.find(x=>x.id===p.id)?.home&&Date.now()-c.lobby.at<25000)send(c,goOf(c.lobby,true));send(c,{t:'host',id:c.lobby.host})}check(c.lobby);for(const x of c.lobby.m)if(x.id!==p.id)send(on.get(x.id),{t:'back',id:p.id})}return}
  const f=Object.hasOwn(ops,m.t)?ops[m.t]:null;if(f)try{f(c,m)}catch(e){console.error(m.t,e)}});
 c.on('error',()=>{});
 c.on('close',()=>{clearTimeout(wait);const p=c.p;if(!p||on.get(p.id)!==c)return;on.delete(p.id);p.seen=Date.now();dirty=true;const l=c.lobby;
  if(l){ // a tunnel or a phone call: the place is kept for a minute
   homeAll(l);if(l.phase==='count')check(l);if(l.phase==='trip'){count.lost++;nextHost(l,p.id)}const tm=setTimeout(()=>{away.delete(p.id);drop(l,p.id,'lost')},l.phase==='trip'?60000:300000);away.set(p.id,{l,tm});pushLobby(l)}
  tellFriends(p)})});
const away=new Map(),born=new Map();
setInterval(()=>{for(const c of wss.clients){if(!c.alive){c.terminate();continue}c.alive=false;c.ping()}},20000).unref();
web.listen(PORT,process.env.HOST||'127.0.0.1',()=>console.log('after hours server on',PORT));
for(const s of ['SIGTERM','SIGINT'])process.on(s,()=>{save();for(const c of wss.clients)c.close(1012);setTimeout(()=>process.exit(0),200)});
