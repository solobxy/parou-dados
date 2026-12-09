// Trocas (trade) como no Valorant: matar, até 3 s depois, o inimigo que acabou de matar um colega conta +1
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json');
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const map = J(cfg.map), agents = J('agents.json').list;
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

const world = new World(map);
const m = new Match({ id: 't', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
for (const t of [0, 1]) for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b', bot: true, team: t });
for (const p of m.players.values()) { p.locked = true; p.agent = agents[0].key; }
m.startRound(); m.phase = PH.LIVE;
const [a1, a2, a3] = m.team(0), [b1, b2] = m.team(1);
const w = weapons.find(x => x && !x.ability);
m.kill(b1, a1, w, false);                 // b1 mata a1
m.tick += Math.round(2 * m.T);
m.kill(a2, b1, w, false);                 // a2 vinga a1 em 2 s: troca
ok(a2.tr === 1, 'vingar em 2 s conta como troca (' + a2.tr + ')');
ok(b1.tr === 0 && a1.tr === 0, 'quem não trocou fica a 0');
m.kill(b2, a3, w, false);                 // b2 mata a3
m.tick += Math.round(5 * m.T);
const a4 = m.team(0)[3] || a2;
const before = a4.tr;
m.kill(a4, b2, w, false);                 // 5 s depois: já não é troca
ok(a4.tr === before, 'depois de 3 s não conta');
console.log(fails ? 'TROCAS FALHA' : 'TROCAS OK');
process.exit(fails ? 1 : 0);
