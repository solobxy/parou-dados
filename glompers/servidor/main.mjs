// Glompers: the server of the game. It owns the town: every ball, every bite and every score is decided here.
// Listens on 127.0.0.1:PORT. Caddy sends /srv/ws (players) and /srv/saude (health, how many are playing) here.
import http from 'node:http';import fs from 'node:fs';import path from 'node:path';import {randomBytes} from 'node:crypto';
import {WebSocketServer} from 'ws';
import {Room} from './room.mjs';import {Rd,PV,STEP,MAXP,POWS} from './game/wire.js';
const PORT=+process.env.PORT||3290,DEV=process.env.GLOMPERS_STATIC,ROOMS=+process.env.GLOMPERS_ROOMS||4,started=Date.now();
const rooms=[new Room(1,+process.env.GLOMPERS_MIN||10)];const DIR=process.env.STATE_DIRECTORY||process.env.GLOMPERS_STATE||'';
try{if(DIR){const f=path.join(DIR,'town.json');for(const[i,d]of JSON.parse(fs.readFileSync(f,'utf8')).entries()){if(i)rooms.push(new Room(i+1,rooms[0].min));rooms[i].load(d)}fs.unlinkSync(f)}}catch(e){}
let ids=1,total=0,worst=0,load=0;
const clean=s=>String(s??'').normalize('NFKC').replace(/[^\p{L}\p{N} _.\-!?]/gu,'').replace(/\s+/g,' ').trim().slice(0,12)||'Player';
const int=(v,n)=>Number.isInteger(v)&&v>=0&&v<n?v:0;
const profile=o=>{const own=Array.isArray(o.own)?o.own.filter(k=>POWS.includes(k)).slice(0,6):[],lvl={};for(const k of POWS)lvl[k]=Math.min(3,Math.max(1,(o.lvl&&+o.lvl[k])|0||1));const up={};for(const k of['speed','start','dash'])up[k]=Math.min(8,Math.max(0,(o.up&&+o.up[k])|0));return{up,name:clean(o.name),ch:int(o.ch,64),cap:int(o.cap,64),tr:int(o.tr,64),au:int(o.au,64),bt:int(o.bt,64),own:own.length?own:['magnet','rocket','giant'],lvl,tok:typeof o.tok==='string'&&/^[\w-]{16,40}$/.test(o.tok)?o.tok:null}};
const info=()=>({ok:true,players:rooms.reduce((n,r)=>n+r.humans,0),rooms:rooms.length,left:Math.round(rooms[0].s.time),round:rooms[0].round,load:+load.toFixed(3),worst:+worst.toFixed(1),up:Math.round((Date.now()-started)/1000),total});
const TY={html:'text/html; charset=utf-8',js:'text/javascript',css:'text/css',json:'application/json',webp:'image/webp',mp3:'audio/mpeg',bin:'application/octet-stream',png:'image/png',svg:'image/svg+xml',webmanifest:'application/manifest+json',woff2:'font/woff2'};
const srv=http.createServer((q,s)=>{const u=new URL(q.url,'http://x').pathname.replace(/^\/srv\b/,'')||'/';if(u==='/saude'){s.writeHead(200,{'content-type':'application/json','cache-control':'no-store'});s.end(JSON.stringify(info()));return}
  if(DEV){const f=path.normalize(path.join(DEV,u==='/'?'index.html':decodeURIComponent(u)));if(f.startsWith(path.resolve(DEV))&&fs.existsSync(f)&&fs.statSync(f).isFile()){s.writeHead(200,{'content-type':TY[f.split('.').pop()]||'application/octet-stream','cache-control':'no-store'});fs.createReadStream(f).pipe(s);return}}s.writeHead(404);s.end()});
const OK=/^https:\/\/((www\.)?glompers\.com|glompers\.[\d-]+\.sslip\.io|localhost)$|^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$|^(capacitor|ionic):\/\/localhost$/;
const wss=new WebSocketServer({noServer:true,maxPayload:2048,perMessageDeflate:false}),byIp=new Map();
srv.on('upgrade',(q,sock,head)=>{const u=new URL(q.url,'http://x').pathname,ip=String(q.headers['x-forwarded-for']||q.socket.remoteAddress||'').split(',').pop().trim(),o=q.headers.origin;if(!/^(\/srv)?\/ws$/.test(u)||o&&!OK.test(o)||(byIp.get(ip)||0)>=24||wss.clients.size>=400){sock.destroy();return}sock.setNoDelay(true);wss.handleUpgrade(q,sock,head,ws=>{byIp.set(ip,(byIp.get(ip)||0)+1);ws.on('close',()=>{const n=byIp.get(ip)-1;n>0?byIp.set(ip,n):byIp.delete(ip)});talk(ws)})});
function talk(ws){const c={id:ids++,tok:null,p:null,q:[],n:0,send:d=>{if(ws.readyState===1)ws.send(d)},buf:()=>ws.bufferedAmount};let room=null,n=0,t0=Date.now();const late=setTimeout(()=>{if(!room)ws.close()},8000);ws.alive=true;ws.on('pong',()=>{ws.alive=true});
  ws.on('message',(d,bin)=>{const now=Date.now();if(now-t0>1000){n=0;t0=now}if(++n>90){ws.close(1008);return}
    try{if(bin){if(room&&d.length>=6&&d[0]===2){const r=new Rd(d);r.u8();room.input(c,r)}return}
      const m=JSON.parse(d.toString());if(!Array.isArray(m))return;
      if(m[0]==='hi'&&!room){const o=m[1]||{};if(o.v!==PV){c.send(JSON.stringify(['no','version']));ws.close();return}const p=profile(o);room=p.tok&&rooms.find(r=>r.s.balls.some(b=>b.tok===p.tok))||rooms.find(r=>r.humans<MAXP);if(!room){if(rooms.length>=ROOMS){c.send(JSON.stringify(['no','full']));ws.close();return}rooms.push(room=new Room(rooms.length+1,rooms[0].min))}
        clearTimeout(late);c.tok=randomBytes(15).toString('base64url');if(!room.humans&&(room.asleep||0)>20)room.open();room.asleep=0;total++;room.join(c,p)}
      else if(m[0]==='back'&&room)room.back(c);
      else if(m[0]==='chomp'&&room&&Number.isInteger(m[1]))room.chomp(c,m[1]);
      else if(m[0]==='bye'&&room){room.leave(c,false);room=null;ws.close()}}catch(e){ws.close(1007)}});
  ws.on('close',e=>{clearTimeout(late);if(room)room.leave(c,true)});ws.on('error',()=>{})}
setInterval(()=>{for(const w of wss.clients){if(!w.alive){w.terminate();continue}w.alive=false;w.ping()}},15000).unref();
let next=performance.now();function loop(){const a=performance.now();let k=0;while(next<=a&&k<6){for(const r of rooms){if(r.humans)r.step();else r.asleep=(r.asleep||0)+STEP}next+=STEP*1000;k++}if(a-next>250)next=a;const t=performance.now()-a;load+=(t/Math.max(1,k)/(STEP*1000)-load)*.01;worst=Math.max(worst*.9999,t);
  for(let i=rooms.length-1;i>0;i--)if(!rooms[i].humans&&rooms[i].asleep>120)rooms.splice(i,1);setTimeout(loop,Math.max(0,next-performance.now()))}
loop();srv.listen(PORT,'127.0.0.1',()=>console.log('glompers on',PORT));
for(const s of['SIGTERM','SIGINT'])process.on(s,()=>{try{if(DIR){const a=rooms.map(r=>r.save()).filter(Boolean);if(a.length)fs.writeFileSync(path.join(DIR,'town.json'),JSON.stringify(a))}}catch(e){}for(const w of wss.clients)w.close(1012);setTimeout(()=>process.exit(0),150)});
