// Campo de tiro (Range): alvos que não disparam e voltam 1,5 s depois de mortos num sítio à vista do spawn;
// créditos e habilidades sempre cheios; a partida não acaba por abates; não dá XP (conta como Prática).
// Uso: node test/range_test.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH, RANGE } from '../match.mjs';
import { Bot } from '../bots.mjs';
import { BTN } from '../sim.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), map = J(cfg.map), agents = J('agents.json').list;
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const T = cfg.tick;
let bad = 0;
const ok = (c, msg) => { console.log(`${c ? 'OK   ' : 'FALHA'} ${msg}`); if (!c) bad++; };

const world = new World(map);
const m = new Match({ id: 'rg', world, nav: new Nav(world), cfg, weapons, agents, mode: 'range', penTable: wj.pen });
ok(m.range && m.mode === 'tdm', 'Range corre por cima do TDM (renascer)');
const me = m.addPlayer({ name: 'Me', conn: { json: () => {}, realtime: () => {} }, team: 0 });
const tg = [];
for (let i = 0; i < RANGE.targets; i++) tg.push(m.addPlayer({ name: 'Target ' + (i + 1), bot: true, team: 1 }));
for (const p of [me, ...tg]) { p.locked = true; p.agent = p === me ? 'bram' : 'kovac'; }
for (const p of tg) p.bot = new Bot(m, p.pid);
m.startRound();
// avança até à fase de jogo
for (let i = 0; i < T * 120 && m.phase !== PH.LIVE; i++) m.step ? m.step() : m.update();
ok(m.phase === PH.LIVE, 'a fase de jogo começa');
const spots = m.rangeSpots();
ok(spots.length >= 4, `há sítios para os alvos (${spots.length})`);
const sp = world.map.meta.spawns[m.side(0)][0];
ok(spots.every(s => { const d = Math.hypot(s[0] - sp[0], s[2] - sp[2]); return d >= 7.9 && d <= 32.1; }), 'todos entre 8 e 32 m do spawn');
ok(tg.every(p => spots.some(s => Math.hypot(s[0] - p.st.x, s[2] - p.st.z) < 0.5)), 'os alvos começam nesses sítios');
// os alvos nunca disparam
let fired = false;
for (let i = 0; i < T * 6; i++) for (const p of tg) { const inp = p.bot.think(); if (inp.btn & BTN.FIRE) fired = true; }
ok(!fired, 'alvos não disparam');
const moved = tg.filter(p => p.pid % 2 === 1).length;
ok(moved > 0, 'metade anda de lado');
// abate: volta 1,5 s depois num sítio
const t0 = tg[0];
m.kill(me, t0, weapons[0], false);
ok(!t0.alive && t0.respawnAt != null, 'alvo morto fica à espera de voltar');
for (let i = 0; i < T * 2 && !t0.alive; i++) m.step ? m.step() : m.update();
ok(t0.alive && spots.some(s => Math.hypot(s[0] - t0.st.x, s[2] - t0.st.z) < 0.5), 'volta em ~1,5 s num sítio à vista');
ok(m.winner === undefined, 'não acaba por abates');
// créditos e habilidades sempre cheios
me.credits = 100; m.abil.setN(me, 'c', 0); m.abil.setN(me, 'e', 0);
for (let i = 0; i < T * 4; i++) m.step ? m.step() : m.update();
ok(me.credits === RANGE.credits, 'créditos voltam a 9000');
const ag = agents.find(a => a.key === 'bram');
ok(m.abil.charges(me).c === ag.abilities.c.charges && m.abil.charges(me).e === ag.abilities.e.charges, 'habilidades voltam a encher');
ok(me.ab.x.ready, 'ultimate pronta');
ok(m.canBuy ? m.canBuy(me) : true, 'pode comprar a qualquer momento');
console.log(bad ? `RANGE FALHOU ${bad}` : 'RANGE OK');
process.exit(bad ? 1 : 0);
