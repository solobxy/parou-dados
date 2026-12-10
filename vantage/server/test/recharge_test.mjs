// Assinatura (E) que recarrega sozinha, como no Valorant: por tempo (recharge) ou por abates (rechargeKills).
//  - Só conta na ronda a decorrer (não na compra) e com o jogador vivo; não passa do máximo de cargas.
//  - O cliente recebe {t:'rech', left} ao começar e left:0 ao recarregar; por abates, {t:'rech', kills} com os que faltam.
// Uso: node test/recharge_test.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), map = J(cfg.map), agents = J('agents.json').list;
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const T = cfg.tick;
let bad = 0;
const ok = (c, msg) => { console.log(`${c ? 'OK   ' : 'FALHA'} ${msg}`); if (!c) bad++; };

function setup(key) {
  const world = new World(map);
  const m = new Match({ id: 'rc', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
  const msgs = [];
  const me = m.addPlayer({ name: 'Me', conn: { json: o => msgs.push(o), realtime: () => {} }, team: 0 });
  const foe = m.addPlayer({ name: 'Foe', conn: { json: () => {}, realtime: () => {} }, team: 1 });
  for (const p of [me, foe]) { p.locked = true; p.agent = p === me ? key : 'kovac'; }
  m.startRound(); m.phase = PH.LIVE; m.phaseEnd = m.tick + T * 600;
  return { m, me, foe, msgs };
}
const rech = msgs => msgs.filter(o => o && o.t === 'rech');

// por tempo: Bram (cura, 45 s)
{
  const { m, me, msgs } = setup('bram');
  const a = agents.find(x => x.key === 'bram').abilities.e;
  ok(a.recharge === 45, 'Bram: cura recarrega a cada 45 s');
  ok(m.abil.charges(me).e === 1, 'começa a ronda com a assinatura');
  for (let i = 0; i < T * 50; i++) m.abil.update();
  ok(m.abil.charges(me).e === 1, 'cheia: não passa do máximo');
  m.abil.setN(me, 'e', 0); msgs.length = 0;
  m.abil.update();
  ok(rech(msgs).some(o => o.left === 45), 'ao gastar, o cliente recebe a contagem (45 s)');
  for (let i = 0; i < T * 44; i++) m.abil.update();
  ok(m.abil.charges(me).e === 0, 'aos 44 s ainda não recarregou');
  for (let i = 0; i < T * 1.1; i++) m.abil.update();
  ok(m.abil.charges(me).e === 1, 'aos 45 s recarregou');
  ok(rech(msgs).some(o => o.left === 0), 'e o cliente sabe (left 0)');
  m.abil.setN(me, 'e', 0); m.phase = PH.BUY;
  for (let i = 0; i < T * 60; i++) m.abil.update();
  ok(m.abil.charges(me).e === 0, 'na fase de compras não recarrega');
  m.phase = PH.LIVE; me.alive = false;
  for (let i = 0; i < T * 60; i++) m.abil.update();
  ok(m.abil.charges(me).e === 0, 'morto não recarrega');
}
// por abates: Kairo (impulso, 2 abates; habilidade de movimento, a carga vive na simulação)
{
  const { m, me, msgs } = setup('kairo');
  ok(agents.find(x => x.key === 'kairo').abilities.e.rechargeKills === 2, 'Kairo: impulso recarrega com 2 abates');
  m.abil.setN(me, 'e', 0); msgs.length = 0;
  for (let i = 0; i < T * 120; i++) m.abil.update();
  ok(m.abil.charges(me).e === 0, 'o tempo não recarrega o impulso');
  m.abil.killCredit(me);
  ok(m.abil.charges(me).e === 0 && rech(msgs).some(o => o.kills === 1), '1 abate: falta 1');
  m.abil.killCredit(me);
  ok(m.abil.charges(me).e === 1, '2 abates: recarregou');
  ok(me.st.mvN[me.mvIdx.e] === 1, 'a carga chega à simulação (mvN)');
  m.abil.killCredit(me); m.abil.killCredit(me);
  ok(m.abil.charges(me).e === 1, 'cheia: abates a mais não passam do máximo');
}
// quem não recarrega: Kovac (3 fumos, como o Brimstone)
{
  const { m, me } = setup('kovac');
  m.abil.setN(me, 'e', 1);
  for (let i = 0; i < T * 120; i++) m.abil.update();
  ok(m.abil.charges(me).e === 1, 'Kovac: fumos não recarregam');
}
console.log(bad ? `RECHARGE FALHOU ${bad}` : 'RECHARGE OK');
process.exit(bad ? 1 : 0);
