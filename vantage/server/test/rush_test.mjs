// Spike Rush: primeiro a 4; a cada ronda todos com a mesma arma, escudo pesado e cargas cheias; não se compra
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
const m = new Match({ id: 'r', world, nav: new Nav(world), cfg, weapons, agents, mode: 'rush', penTable: wj.pen });
for (const t of [0, 1]) for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b', bot: true, team: t });
for (const p of m.players.values()) { p.locked = true; p.agent = agents[0].key; }
m.startRound();
const ps = [...m.players.values()];
const w0 = ps[0].st.inv[0];
ok(w0 >= 0 && ps.every(p => p.st.inv[0] === w0), 'todos com a mesma arma (' + (weapons[w0] || {}).key + ')');
ok(!['melee', 'sidearm'].includes(weapons[w0].cls), 'arma principal, não faca nem pistola');
ok(ps.every(p => p.armor === cfg.player.heavyArmor), 'escudo pesado para todos');
ok(ps.every(p => p.ab.c.n === agents[0].abilities.c.charges && p.ab.q.n === agents[0].abilities.q.charges), 'cargas cheias');
ok(!m.canBuy(ps[0]) && !m.buy(ps[0], 'vanguard').ok, 'não se compra');
ok(m.cfg.rounds.toWin === 4, 'primeiro a 4');
m.phase = PH.LIVE;
for (let r = 0; r < 4; r++) { m.endRound(1, 'elimination'); if (m.winner === undefined) { m.startRound(); m.phase = PH.LIVE; } }
ok(m.winner === 1 && m.score[1] === 4, 'acaba aos 4');
console.log(fails ? 'RUSH FALHA' : 'RUSH OK');
process.exit(fails ? 1 : 0);
