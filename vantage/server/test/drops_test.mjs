// Armas no chão (como no Valorant): quem morre larga a principal (ou a secundária, menos a Classic); passar por cima
// apanha se o lugar estiver vazio; USAR em cima troca (a antiga fica no chão); a apanhada não se vende; tudo some na
// ronda seguinte; no TDM e no Spike Rush não há. Uso: node test/drops_test.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';
import { BTN } from '../sim.mjs';
const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), map = J(cfg.map), agents = J('agents.json').list;
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const W = k => weapons.find(w => w && w.key === k);
let bad = 0;
const ok = (c, msg) => { console.log(`${c ? 'OK   ' : 'FALHA'} ${msg}`); if (!c) bad++; };
const world = new World(map);
const m = new Match({ id: 'dr', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
const c = () => ({ json: () => {}, realtime: () => {} });
const a = m.addPlayer({ name: 'A', conn: c(), team: 0 }), b = m.addPlayer({ name: 'B', conn: c(), team: 1 }), e = m.addPlayer({ name: 'E', conn: c(), team: 0 });
for (const p of [a, b, e]) { p.locked = true; p.agent = 'kovac'; }
m.startRound(); m.phase = PH.LIVE;
const van = W('vanguard'), ph = W('phase'), sher = W('verdict');
Object.assign(b.st, { x: a.st.x + 5, z: a.st.z });
b.st.inv[0] = van.id; b.st.ammo[0] = 17; b.st.res[0] = 40;
m.kill(a, b, van, false);
ok(m.drops.length === 1 && m.drops[0].wid === van.id && m.drops[0].ammo === 17 && m.drops[0].res === 40, 'quem morre larga a Vandal com as balas que tinha');
ok(b.st.inv[0] === -1, 'e deixa de a ter');
const d = m.drops[0];
// a sem principal passa por cima: apanha
a.st.inv[0] = -1; Object.assign(a.st, { x: d.x, y: d.y, z: d.z });
m.dropTick(a, 0);
ok(a.st.inv[0] === van.id && a.st.ammo[0] === 17 && m.drops.length === 0, 'passar por cima com o lugar vazio apanha');
// e com uma Phantom não apanha sem USAR; com USAR troca
const c2 = m.addPlayer({ name: 'C', conn: c(), team: 1 }); c2.agent = 'kovac'; c2.alive = true;
Object.assign(c2.st, { x: d.x + 2, y: d.y, z: d.z }); c2.st.inv[0] = -1; c2.st.inv[1] = sher.id; c2.st.ammo[1] = 6; c2.st.res[1] = 24;
m.kill(a, c2, van, false);
ok(m.drops.length === 1 && m.drops[0].wid === sher.id, 'sem principal larga a secundária (Sheriff)');
e.st.inv[1] = W('pulse').id; Object.assign(e.st, { x: m.drops[0].x, y: m.drops[0].y, z: m.drops[0].z });
m.dropTick(e, 0);
ok(e.st.inv[1] === W('pulse').id && m.drops.length === 1, 'com a Classic não apanha sem USAR');
m.dropTick(e, BTN.USE);
ok(e.st.inv[1] === sher.id && m.drops.length === 0, 'USAR troca: fica com a Sheriff e a Classic não fica no chão');
e.st.inv[0] = ph.id; e.st.ammo[0] = 30; e.st.res[0] = 60;
m.addDrop(van.id, 25, 75, e.st.x, e.st.y, e.st.z);
m.dropTick(e, BTN.USE);
ok(e.st.inv[0] === van.id && m.drops.length === 1 && m.drops[0].wid === ph.id, 'trocar uma principal deixa a antiga no chão');
// a Classic não se larga
const f = m.addPlayer({ name: 'F', conn: c(), team: 1 }); f.agent = 'kovac'; f.alive = true; f.st.inv[0] = -1; f.st.inv[1] = W('pulse').id;
const n0 = m.drops.length; m.kill(a, f, van, false);
ok(m.drops.length === n0, 'a Classic não fica no chão');
m.startRound();
ok(m.drops.length === 0, 'tudo some na ronda seguinte');
const t = new Match({ id: 't', world, nav: new Nav(world), cfg, weapons, agents, mode: 'tdm', penTable: wj.pen });
const q1 = t.addPlayer({ name: 'q', conn: c(), team: 0 }), q2 = t.addPlayer({ name: 'r', conn: c(), team: 1 });
for (const p of [q1, q2]) { p.locked = true; p.agent = 'kovac'; }
t.startRound(); t.phase = PH.LIVE; q2.st.inv[0] = van.id;
t.kill(q1, q2, van, false);
ok(!(t.drops || []).length, 'no TDM não há armas no chão');
console.log(bad ? `DROPS FALHOU ${bad}` : 'DROPS OK');
process.exit(bad ? 1 : 0);
