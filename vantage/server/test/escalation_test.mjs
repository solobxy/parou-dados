// Escalada (Escalation): 12 níveis de armas por equipa; 3 abates sobem a equipa toda; no último nível (faca) o
// primeiro abate ganha; sem compras nem habilidades; ao fim do tempo ganha o nível mais alto. Uso: node test/escalation_test.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH, ESC } from '../match.mjs';
const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), map = J(cfg.map), agents = J('agents.json').list;
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const T = cfg.tick;
let bad = 0;
const ok = (c, msg) => { console.log(`${c ? 'OK   ' : 'FALHA'} ${msg}`); if (!c) bad++; };
const wk = p => { const s = p.st.slot, id = s === 2 ? 0 : p.st.inv[s]; return s === 2 ? 'edge' : (weapons[id] || {}).key; };

const world = new World(map);
const m = new Match({ id: 'es', world, nav: new Nav(world), cfg, weapons, agents, mode: 'escalation', penTable: wj.pen });
ok(m.esc && m.mode === 'tdm', 'Escalada corre por cima do TDM');
const a = [], b = [];
for (let i = 0; i < 3; i++) { a.push(m.addPlayer({ name: 'A' + i, conn: { json: () => {}, realtime: () => {} }, team: 0 })); b.push(m.addPlayer({ name: 'B' + i, conn: { json: () => {}, realtime: () => {} }, team: 1 })); }
for (const p of [...a, ...b]) { p.locked = true; p.agent = 'kairo'; }
m.startRound();
for (let i = 0; i < T * 120 && m.phase !== PH.LIVE; i++) m.update();
ok(m.phase === PH.LIVE, 'começa');
ok([...a, ...b].every(p => wk(p) === ESC.levels[0]), 'todos com a arma do nível 1 (' + ESC.levels[0] + ')');
ok([...a, ...b].every(p => m.abil.charges(p).e === 0 && !p.ab.x.ready && p.armor === 0), 'sem habilidades nem escudo');
ok(!m.canBuy(a[0]), 'não se compra');
const killB = () => { const v = b.find(p => p.alive) || b[0]; v.alive = true; m.kill(a[0], v, weapons[1], false); };
killB(); killB();
ok(m.escLv[0] === 0 && m.escK[0] === 2, '2 abates: ainda nível 1');
killB();
ok(m.escLv[0] === 1 && a.filter(p => p.alive).every(p => wk(p) === ESC.levels[1]), '3.º abate: a equipa toda sobe para ' + ESC.levels[1]);
ok(b.every(p => !p.alive || wk(p) === ESC.levels[0]), 'a outra equipa fica no nível dela');
m.addUlt && 0;
m.abil.addUlt(a[0], 9);
ok(!a[0].ab.x.ready, 'abates não enchem a ultimate');
// respawn com a arma do nível
for (let i = 0; i < T * 4; i++) m.update();
ok(b.every(p => p.alive && wk(p) === ESC.levels[0]), 'quem renasce volta com a arma do nível da equipa');
// último nível: faca; o primeiro abate ganha
m.escLv[0] = ESC.levels.length - 2; m.escK[0] = ESC.perLevel - 1; killB();
ok(m.escLv[0] === ESC.levels.length - 1 && a.filter(p => p.alive).every(p => p.st.slot === 2), 'nível 12: só a faca');
killB();
ok(m.winner === 0, 'abate com a faca: ganha');
// fim do tempo: ganha o nível mais alto
const m2 = new Match({ id: 'es2', world: new World(map), nav: new Nav(world), cfg, weapons, agents, mode: 'escalation', penTable: wj.pen });
for (let i = 0; i < 2; i++) { m2.addPlayer({ name: 'x' + i, conn: { json: () => {}, realtime: () => {} }, team: i }); }
for (const p of m2.players.values()) { p.locked = true; p.agent = 'kairo'; }
m2.startRound();
for (let i = 0; i < T * 120 && m2.phase !== PH.LIVE; i++) m2.update();
m2.escLv = [3, 5]; m2.score = [20, 10]; m2.phaseEnd = m2.tick + 1;
for (let i = 0; i < 5; i++) m2.update();
ok(m2.winner === 1, 'fim do tempo: ganha quem tem o nível mais alto (não quem tem mais abates)');
console.log(bad ? `ESCALATION FALHOU ${bad}` : 'ESCALATION OK');
process.exit(bad ? 1 : 0);
