// Portas mecânicas: fechar no interruptor, bloquear passagem/tiros/caminhos, não fechar em cima de ninguém, partir.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match } from '../match.mjs';
import { BTN } from '../sim.mjs';
const here = path.dirname(fileURLToPath(import.meta.url));
const data = p => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', p), 'utf8'));
const cfg = data('config.json'), map = data(cfg.map);
const weapons = []; for (const w of data('weapons.json').list) weapons[w.id] = w;
const agents = data('agents.json').list;
const world = new World(map); const nav = new Nav(world);
let fails = 0;
const ok = (c, msg) => { console.log((c ? 'ok   ' : 'FALHA') + ' ' + msg); if (!c) fails++; };

const m = new Match({ id: 't', world, nav, cfg, weapons, agents, mode: 'unrated', onEnd: () => {} });
const a = m.addPlayer({ name: 'A', team: 0 }), b = m.addPlayer({ name: 'B', team: 1 });
for (const p of m.players.values()) p.agent = agents[0].id;
const live = () => { m.phase = 'live'; m.phaseEnd = m.sec(9999); };
m.startRound(); live();
const D = m.doors;
ok(D.list.length === 2, `2 portas no mapa (${D.list.map(d => d.id).join(', ')})`);
const dA = D.list.find(d => d.id === 'A');
const bx = dA.box, cx = (bx[0] + bx[3]) / 2, cz = (bx[2] + bx[5]) / 2;

// caminho pela porta aberta (Olive -> site A) é direto
const len = p => { let s = 0; for (let i = 1; i < p.length; i++) s += Math.hypot(p[i][0] - p[i - 1][0], p[i][2] - p[i - 1][2]); return s; };
const pOpen = nav.path(cx, cz + 4, cx, cz - 4);
ok(pOpen && len(pOpen) < 12, `caminho pela porta aberta: ${pOpen ? len(pOpen).toFixed(1) : '-'} m`);

const put = (p, x, z) => { Object.assign(p.st, { x, y: 0, z, vx: 0, vy: 0, vz: 0, ground: true }); };
const press = (p, btn, n = 1) => { for (let i = 0; i < n; i++) { p.inputs.set(m.tick + 1, { tick: m.tick + 1, mx: 0, mz: 0, yaw: 0, pitch: 0, btn, slot: 0, lag: 0 }); m.update(); } };
const idle = n => { for (let i = 0; i < n; i++) { for (const p of m.players.values()) p.inputs.set(m.tick + 1, { tick: m.tick + 1, mx: 0, mz: 0, yaw: 0, pitch: 0, btn: 0, slot: 0, lag: 0 }); m.update(); } };

// longe do interruptor não faz nada
put(a, cx, cz - 8); put(b, cx, cz + 6);
press(a, BTN.USE); idle(200);
ok(dA.target === 0 && !dA.solid, 'longe do interruptor não fecha');

// ao lado do interruptor fecha e fica sólida
put(a, dA.sw[0], dA.sw[2] - 0.6);
press(a, BTN.USE); idle(Math.round(1.6 * m.T));
ok(dA.target === 1 && dA.solid && dA.p === 1, `fecha (p=${dA.p.toFixed(2)}, sólida=${dA.solid})`);
ok(world.blocked(cx, 0, cz, 0.33, 1.8), 'bloqueia o corpo');
const t = world.ray(cx, 1.4, cz + 3, 0, 0, -1, 10);
ok(t > 2.4 && t < 2.8, `bloqueia raios (bate a ${t.toFixed(2)} m)`);
const pShut = nav.path(cx, cz + 4, cx, cz - 4);
ok(!pShut || len(pShut) > 20, `bots dão a volta: ${pShut ? len(pShut).toFixed(1) + ' m' : 'sem caminho'}`);

// andar contra a porta fechada não passa
put(b, cx, cz + 2);
for (let i = 0; i < 200; i++) { b.inputs.set(m.tick + 1, { tick: m.tick + 1, mx: 0, mz: 1, yaw: 0, pitch: 0, btn: 0, slot: 0, lag: 0 }); a.inputs.set(m.tick + 1, { tick: m.tick + 1, mx: 0, mz: 0, yaw: 0, pitch: 0, btn: 0, slot: 0, lag: 0 }); m.update(); }
ok(b.st.z > bx[5] - 0.01, `não atravessa (z=${b.st.z.toFixed(2)}, porta em ${bx[5]})`);

// abrir de novo (cooldown passado) e não fechar com alguém debaixo
press(a, BTN.USE); idle(Math.round(1.6 * m.T));
ok(dA.target === 0 && !dA.solid && dA.p === 0, 'abre');
put(b, cx, cz);
press(a, BTN.USE); idle(Math.round(2.0 * m.T));
ok(!dA.solid && dA.p < 0.56, `não fecha em cima de um jogador (p=${dA.p.toFixed(2)})`);
put(b, cx, cz + 3); idle(Math.round(0.6 * m.T));
ok(dA.solid, 'fecha quando a passagem fica livre');

// tiros partem a porta
let shots = 0;
while (!dA.broken && shots < 60) { D.hit(world.ns + dA.k, 40); shots++; }
ok(dA.broken && !dA.solid && !world.blocked(cx, 0, cz, 0.33, 1.8), `parte com ${shots} tiros de 40 e deixa passar`);
press(a, BTN.USE); idle(50);
ok(dA.broken && !dA.solid, 'partida não volta a fechar');

// nova ronda: tudo reposto
m.startRound(); live();
ok(!dA.broken && dA.p === 0 && dA.hp === dA.hp0 && !dA.solid, 'nova ronda repõe as portas');
const pAgain = nav.path(cx, cz + 4, cx, cz - 4);
ok(pAgain && len(pAgain) < 12, 'grelha dos bots reaberta');

// snapshot: 1 + 3 bytes por porta
const w = { b: [], u8(v) { this.b.push(v); return this; } };
D.write(w);
ok(w.b.length === 1 + 3 * D.list.length, `snapshot com ${w.b.length} bytes`);
console.log(fails ? `${fails} falhas` : 'portas OK');
process.exit(fails ? 1 : 0);
