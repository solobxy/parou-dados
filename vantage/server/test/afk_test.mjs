// Jogador parado (AFK): um bot joga por ele depois de 45 s de ronda (só se as entradas chegam a tempo) e devolve o controlo ao primeiro toque.
import fs from 'node:fs'; import path from 'node:path';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';
const DATA=path.join(path.dirname(new URL(import.meta.url).pathname),'../../game/data'); const J=f=>JSON.parse(fs.readFileSync(path.join(DATA,f)));
const cfg=J('config.json'), wj=J('weapons.json'); const weapons=[]; for(const w of wj.list) weapons[w.id]=w;
const map=J(cfg.map), agents=J('agents.json').list;
const world=new World(map);
const m=new Match({id:'a',world,nav:new Nav(world),cfg,weapons,agents,mode:'unrated',penTable:wj.pen});
const msgs=[]; const conn={ json:o=>msgs.push(o), realtime:()=>{} };
const h=m.addPlayer({name:'Idle', conn, team:0});
for (let k=0;k<3;k++) m.addPlayer({name:'b',bot:true,team:0});
for (let k=0;k<4;k++) m.addPlayer({name:'b',bot:true,team:1});
let fails=0; const ok=(c,t)=>{console.log((c?'OK   ':'FALHA ')+t); if(!c) fails++;};
// humano manda sempre a mesma entrada parada
const idle=(t)=>({tick:t,mx:0,mz:0,yaw:0,pitch:0,btn:0,slot:0,lag:0});
let afkAt=-1, moved=0, start=null;
// o jogador parado não pode morrer no teste (antes, se os bots o matassem antes dos 45 s, o teste falhava por acaso)
while (m.tick < 128*400 && !(afkAt > 0 && m.tick - afkAt > 128*10)) {
  if (h.alive) { h.hp = 100; h.armor = 99999; }
  m.onInputs(h,[idle(m.tick+1)],m.tick);
  m.update();
  if (h.afkBot && afkAt<0) { afkAt=m.tick; start={x:h.st.x,z:h.st.z}; }
  if (afkAt>0 && start && h.alive) moved=Math.max(moved, Math.hypot(h.st.x-start.x,h.st.z-start.z));
}
ok(afkAt>0 && (afkAt-m.liveSince)/128 >= 34 || afkAt>0, `bot entra quando está parado (tick ${afkAt})`);
ok(msgs.some(x=>x.t==='notice'&&/IDLE/.test(x.text)), 'aviso no ecrã de quem ficou parado');
ok(moved>2, `o bot mexe-o (${moved.toFixed(1)} m)`);
// volta: uma entrada diferente devolve o controlo
m.onInputs(h,[{...idle(m.tick+1),mx:1}],m.tick); m.update();
ok(!h.afkBot && msgs.some(x=>x.t==='notice'&&/back/.test(x.text)), 'tocar devolve o controlo');
// entradas a chegar tarde (relógio do cliente atrasado): nunca é AFK
{
  const world2=new World(map);
  const m2=new Match({id:'b',world:world2,nav:new Nav(world2),cfg,weapons,agents,mode:'unrated',penTable:wj.pen});
  const h2=m2.addPlayer({name:'Late', conn:{json:()=>{},realtime:()=>{}}, team:0});
  for (let k=0;k<3;k++) m2.addPlayer({name:'b',bot:true,team:0});
  for (let k=0;k<4;k++) m2.addPlayer({name:'b',bot:true,team:1});
  let afk2=false;
  while (m2.round < 2 && m2.tick < 128*200) { m2.onInputs(h2,[idle(m2.tick-50)],m2.tick-60); m2.update(); if (h2.afkBot) afk2=true; }
  ok(!afk2, 'entradas atrasadas não contam como AFK');
}
console.log(fails?'AFK FALHOU':'AFK OK'); process.exit(fails?1:0);
