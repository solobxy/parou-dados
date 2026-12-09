// Swiftplay: primeiro a 5 rondas, troca de lados depois da 4.ª; o config partilhado não muda; o cliente recebe as regras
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
const toWin0 = cfg.rounds.toWin;
const world = new World(map);
const m = new Match({ id: 's', world, nav: new Nav(world), cfg, weapons, agents, mode: 'swift', penTable: wj.pen });
for (const t of [0, 1]) for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b', bot: true, team: t });
ok(m.cfg.rounds.toWin === 5 && m.cfg.rounds.half === 4, 'regras do Swiftplay (5 e 4)');
ok(cfg.rounds.toWin === toWin0, 'config partilhado intacto');
const info = m.info([...m.players.values()][0]);
ok(info.rounds && info.rounds.toWin === 5, 'o cliente recebe toWin 5');
for (const p of m.players.values()) { p.locked = true; p.agent = agents[0].key; }
m.startRound(); m.phase = PH.LIVE;
for (let r = 0; r < 5; r++) { m.endRound(0, 'elimination'); if (m.winner === undefined) m.startRound(), m.phase = PH.LIVE; }
ok(m.winner === 0 && m.score[0] === 5, 'acaba aos 5 (' + m.score + ')');
const u = new Match({ id: 'u', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
ok(u.cfg.rounds.toWin === toWin0, 'unrated continua com ' + toWin0);
console.log(fails ? 'SWIFT FALHA' : 'SWIFT OK');
process.exit(fails ? 1 : 0);
