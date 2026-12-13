// Mapa KILN (tools/gen_map_kiln.py): tempos dos caminhos dentro dos alvos de docs/map_design.md, medidos com a grelha
// dos bots (nav.path, 6,75 m/s); os bots chegam de qualquer callout a qualquer outro; nenhuma linha de vista de um spawn
// para o outro; os dois sites alcançáveis dos dois spawns; o Gantry (a pergunta do mapa) sobe-se a pé e é a rotação
// rápida, mas a rotação pelo spawn também fica dentro do alvo.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { mapScale } from './map_scale.mjs';
import { Nav } from '../nav.mjs';
import { newState, step } from '../sim.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const data = p => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', p), 'utf8'));
const cfg = data('config.json'), map = data('map_kiln.json');
const weapons = []; for (const w of data('weapons.json').list) weapons[w.id] = w;
const world = new World(map), nav = new Nav(world);
const C = cfg.move, T = cfg.tick, RUN = 6.75;
const meta = map.meta;
// posições da planta original (geradores) convertidas para o mapa encolhido (tools/map_scale.py)
const { X: mX, Z: mZ, P: mP, D: mD } = mapScale(meta);
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

ok((cfg.maps || []).includes('map_kiln.json'), 'config.json: KILN na rotação de mapas (' + (cfg.maps || []).join(', ') + ')');
ok(typeof meta.hook === 'string' && meta.hook.length > 40, 'meta.hook: a pergunta de desenho do mapa está escrita');

const len = p => { let d = 0; for (let i = 1; i < p.length; i++) d += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1], p[i][2] - p[i - 1][2]); return d; };
const ctr = r => [(r[0] + r[2]) / 2, (r[1] + r[3]) / 2];
const sp = k => [meta.spawns[k][4][0], meta.spawns[k][4][2]];
const call = n => { const c = meta.callouts.find(c => c[0] === n); return [c[1], c[2]]; };
const A = ctr(meta.sites.A), B = ctr(meta.sites.B);

// 1) tempos. Métrica: do limite da zona de compra (onde as barreiras caem) até entrar na zona de plantar, pelo caminho dos
// bots; na rotação, de sair de uma zona de plantar até entrar na outra. Também se mostra centro a centro (spawn -> site).
const inR = (p, q) => p[0] >= q[0] && p[0] <= q[2] && p[2] >= q[1] && p[2] <= q[3];
function measure(pts, from, to) {
  // caminho por pontos de passagem, densificado a 10 cm; conta só a parte fora de "from" e antes de entrar em "to"
  let full = 0, d = 0; const dense = [];
  for (let i = 1; i < pts.length; i++) {
    const p = nav.path(pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1]);
    if (!p) return { full: NaN, edge: NaN };
    full += len(p);
    for (let k = 1; k < p.length; k++) { const n = Math.max(1, Math.ceil(Math.hypot(p[k][0] - p[k - 1][0], p[k][2] - p[k - 1][2]) / 0.1)); for (let q = 0; q < n; q++) { const f = q / n; dense.push([0, 1, 2].map(c => p[k - 1][c] + (p[k][c] - p[k - 1][c]) * f)); } }
    dense.push(p[p.length - 1]);
  }
  let out = !from;
  for (let i = 1; i < dense.length; i++) {
    if (!out) { if (inR(dense[i], from)) continue; out = true; }
    if (to && inR(dense[i], to)) break;
    d += Math.hypot(dense[i][0] - dense[i - 1][0], dense[i][1] - dense[i - 1][1], dense[i][2] - dense[i - 1][2]);
  }
  return { full, edge: d };
}
const BA = meta.buy.atk, BD = meta.buy.def, SA = meta.sites.A, SB = meta.sites.B;
const gEndA = mP(-27, -44), gEndB = mP(27, -44), gMid = mP(0, -44);
const R = {
  atkA: measure([sp('atk'), A], BA, SA), atkB: measure([sp('atk'), B], BA, SB),
  defA: measure([sp('def'), A], BD, SA), defB: measure([sp('def'), B], BD, SB),
  rot: measure([A, B], SA, SB), rotSpawn: measure([A, sp('def'), B], SA, SB),
  atkGantry: measure([sp('atk'), gMid], BA, null),
  defGantry: [measure([sp('def'), gEndA, gMid], BD, null), measure([sp('def'), gEndB, gMid], BD, null)].sort((x, y) => x.edge - y.edge)[0],
  defGantryEnd: [measure([sp('def'), gEndA], BD, null), measure([sp('def'), gEndB], BD, null)].sort((x, y) => x.edge - y.edge)[0],
};
const s = k => R[k].edge / RUN;
console.log('\n| Route | Distance | Time | Centre to centre |\n|---|---|---|---|');
for (const [k, n] of [['atkA', 'Attackers → A'], ['atkB', 'Attackers → B'], ['defA', 'Defenders → A'], ['defB', 'Defenders → B'],
  ['rot', 'A ↔ B rotation (Gantry, shortest)'], ['rotSpawn', 'A ↔ B rotation through spawn'], ['atkGantry', 'Attackers → middle of the Gantry'], ['defGantry', 'Defenders → middle of the Gantry'], ['defGantryEnd', 'Defenders → end of the Gantry']])
  console.log(`| ${n} | ${R[k].edge.toFixed(1)} m | ${s(k).toFixed(1)} s | ${R[k].full.toFixed(1)} m / ${(R[k].full / RUN).toFixed(1)} s |`);
console.log('');
ok(s('atkA') >= 8 && s('atkA') <= 13 && s('atkB') >= 8 && s('atkB') <= 13, `atacantes 8–13 s aos dois sites (${s('atkA').toFixed(1)} / ${s('atkB').toFixed(1)} s)`);
ok(Math.abs(s('atkA') - s('atkB')) <= 2, `os dois caminhos dos atacantes a menos de 2 s um do outro (${Math.abs(s('atkA') - s('atkB')).toFixed(1)} s)`);
ok(s('defA') >= 2 && s('defA') <= 5.5 && s('defB') >= 2 && s('defB') <= 5.5, `defensores 2–5,5 s aos dois sites (${s('defA').toFixed(1)} / ${s('defB').toFixed(1)} s)`);
for (const k of ['A', 'B']) {
  const lead = s('atk' + k) - s('def' + k);
  ok(lead >= 3.5 && lead <= 7, `site ${k}: defensores chegam ${lead.toFixed(1)} s antes dos atacantes (3,5–7 s)`);
}
ok(s('rot') >= 7 && s('rot') <= 12, `rotação A ↔ B 7–12 s (${s('rot').toFixed(1)} s)`);
ok(s('rotSpawn') >= 7 && s('rotSpawn') <= 14, `rotação segura pelo spawn 7–14 s (${s('rotSpawn').toFixed(1)} s)`);
ok(s('rot') < s('rotSpawn') - 1, `o Gantry é a rotação rápida (${s('rot').toFixed(1)} s contra ${s('rotSpawn').toFixed(1)} s pelo spawn)`);
// a pergunta do mapa: os defensores seguram as pontas do Gantry antes de os atacantes chegarem ao meio dele, e quem
// toma o meio chega primeiro ao centro (escada); sem isto o Gantry seria só de um lado
ok(s('defGantryEnd') < s('atkGantry') - 1 && s('atkGantry') < s('defGantry') && s('defGantry') - s('atkGantry') <= 4,
  `Gantry disputado: defensores nas pontas aos ${s('defGantryEnd').toFixed(1)} s, atacantes no meio aos ${s('atkGantry').toFixed(1)} s, defensores no meio aos ${s('defGantry').toFixed(1)} s`);

// 2) os bots chegam de qualquer callout a qualquer outro (e aos spawns)
const pts = meta.callouts.map(c => [c[0], c[1], c[2]]);
for (const k of ['atk', 'def']) pts.push([k + ' spawn', ...sp(k)]);
const bad = [];
for (const c of pts) { const g = nav.nearestOk(c[1], c[2]); if (!g || Math.hypot(nav.cx(g[0]) - c[1], nav.cz(g[1]) - c[2]) > 1.5) bad.push(c[0] + ' (fora do chão)'); }
// destino à altura do chão do callout (Gantry a 2,8 m, cais a 1,2 m): o caminho tem de acabar lá em cima, não ao lado
const fy = c => { const g = nav.nearestOk(c[1], c[2]); return g ? nav.h(g[0], g[1]) : 0; };
for (let i = 0; i < pts.length; i++) for (let j = 0; j < pts.length; j++) {
  if (i === j) continue;
  const ty = fy(pts[j]), p = nav.path(pts[i][1], pts[i][2], pts[j][1], pts[j][2], ty);
  if (!p || Math.abs(p[p.length - 1][1] - ty) > 0.2) bad.push(pts[i][0] + ' -> ' + pts[j][0]);
}
ok(bad.length === 0, `caminhos dos bots entre os ${pts.length} callouts e spawns (${pts.length * (pts.length - 1)} caminhos, à altura de cada um)${bad.length ? ': falham ' + bad.slice(0, 8).join(', ') : ''}`);

// 3) nenhuma linha de vista de um spawn para o outro (olhos de pé, agachado e a saltar; alvo nos pés, corpo e cabeça)
const grid = (r, step) => { const o = []; for (let x = r[0] + 0.4; x <= r[2] - 0.4; x += step) for (let z = r[1] + 0.4; z <= r[3] - 0.4; z += step) if (!world.blocked(x, 0.05, z, C.radius, C.standH)) o.push([x, z]); return o; };
const ea = grid(meta.buy.atk, 1.0), ed = grid(meta.buy.def, 1.0);
let seen = 0, rays = 0;
for (const a of ea) for (const eye of [C.eyeCrouch, C.eyeStand, C.eyeStand + 0.96]) for (const d of ed) for (const ty of [0.3, 1.0, 1.7]) {
  rays++; if (world.clear(a[0], eye, a[1], d[0], ty, d[1]) || world.clear(d[0], eye, d[1], a[0], ty, a[1])) seen++;
}
ok(seen === 0, `nenhuma linha de vista entre os spawns (${rays} pares testados, ${seen} livres)`);

// 4) sites alcançáveis: dos dois spawns a pontos espalhados pelo chão de cada site (não os topos das caixas); há chão para plantar
for (const k of ['A', 'B']) {
  const r = meta.sites[k], lvl = nav.h(nav.gx(r[0] + 0.5), nav.gz(r[1] + 0.5)), pts2 = [];
  for (let x = r[0] + 1; x <= r[2] - 1; x += 3) for (let z = r[1] + 1; z <= r[3] - 1; z += 3) if (nav.walk(nav.gx(x), nav.gz(z)) && Math.abs(nav.h(nav.gx(x), nav.gz(z)) - lvl) < 0.1) pts2.push([x, z]);
  let miss = 0; for (const p of pts2) for (const side of ['atk', 'def']) if (!nav.path(...sp(side), p[0], p[1])) miss++;
  let cells = 0; for (let x = r[0]; x < r[2]; x += 0.5) for (let z = r[1]; z < r[3]; z += 0.5) if (nav.walk(nav.gx(x + 0.25), nav.gz(z + 0.25)) && Math.abs(nav.h(nav.gx(x + 0.25), nav.gz(z + 0.25)) - lvl) < 0.1) cells++;
  ok(pts2.length >= 10 && miss === 0, `site ${k} (chão a ${lvl.toFixed(1)} m): ${pts2.length} pontos alcançáveis dos dois spawns (${miss} falhas), ${(cells * 0.25).toFixed(0)} m² de chão para plantar`);
}

// 5) o Gantry sobe-se a pé pela escada do meio (simulação do jogador) e desce-se pelas pontas; a grelha dos bots vê-o como chão
{
  const g = meta.heights.find(h => h.id === 'Gantry').box, top = g[4];
  const st = newState(); st.x = mX(0); st.z = mZ(-33); st.y = 0; st.ground = true; st.inv = [weapons.findIndex(w => w && w.key === 'vanguard'), 1, 0];
  const ctx = { world, cfg, weapons, seed: 1, pid: 1, events: [] };
  const walk = (yaw, sec) => { for (let k = 0; k < T * sec; k++) step(st, { mx: 0, mz: 1, yaw, pitch: 0, btn: 0, slot: 0 }, ctx); };
  walk(0, 2.2);
  ok(Math.abs(st.y - top) < 0.02 && st.z < g[5] && st.ground, `sobe-se ao Gantry a pé pela escada do meio (fica em ${st.x.toFixed(2)}, ${st.y.toFixed(2)}, ${st.z.toFixed(2)})`);
  walk(Math.PI / 2, 7);
  ok(st.x < g[0] - mD(4) && st.y < 0.05, `desce-se a pé para o site A pela escada da ponta (fica em ${st.x.toFixed(2)}, ${st.y.toFixed(2)}, ${st.z.toFixed(2)})`);
  st.x = mX(20); st.z = mZ(-44); st.y = top; st.vx = st.vz = st.vy = 0; st.ground = true;
  walk(-Math.PI / 2, 2.5);
  ok(st.x > g[3] + 1.5 && Math.abs(st.y - 1.2) < 0.05, `desce-se a pé para o cais B pela escada da ponta (fica em ${st.x.toFixed(2)}, ${st.y.toFixed(2)}, ${st.z.toFixed(2)})`);
  const c = nav.gz(mZ(-44)) * nav.w + nav.gx(mX(-10));
  ok(nav.ok[c] === 1 && Math.abs(nav.floor[c] - top) < 0.2, `grelha dos bots: o Gantry é chão a ${nav.floor[c].toFixed(2)} m (o deck de tábuas fica por cima)`);
  const up = nav.path(mX(0), mZ(-30), mX(-10), mZ(-44), top);
  ok(!!up && Math.abs(up[up.length - 1][1] - top) < 0.2, 'os bots sobem do meio ao Gantry');
}

console.log(fails ? `\n${fails} FALHAS` : '\ntudo OK');
process.exit(fails ? 1 : 0);
