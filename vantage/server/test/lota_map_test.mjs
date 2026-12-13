// Mapa LOTA (tools/gen_map_lota.py): tempos dos caminhos dentro dos alvos de docs/map_design.md, medidos com a grelha
// dos bots (nav.path, 6,75 m/s); os bots chegam de qualquer callout a qualquer outro; nenhuma linha de vista de um spawn
// para o outro; os dois sites alcançáveis dos dois spawns; a pergunta do mapa (cada caminho tem a sua distância de
// combate) medida com linhas de vista à altura dos olhos; o muro do mar não se salta e o mar não tem chão.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { mapScale } from './map_scale.mjs';
import { Nav } from '../nav.mjs';
import { newState, step, BTN } from '../sim.mjs';
import { Match } from '../match.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const data = p => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', p), 'utf8'));
const cfg = data('config.json'), map = data('map_lota.json');
const weapons = []; for (const w of data('weapons.json').list) weapons[w.id] = w;
const world = new World(map), nav = new Nav(world);
const C = cfg.move, T = cfg.tick, RUN = 6.75;
const meta = map.meta;
// posições da planta original (geradores) convertidas para o mapa encolhido (tools/map_scale.py)
const { X: mX, Z: mZ, P: mP, D: mD } = mapScale(meta);
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

ok((cfg.maps || []).includes('map_lota.json'), 'config.json: LOTA na rotação de mapas (' + (cfg.maps || []).join(', ') + ')');
ok(typeof meta.hook === 'string' && meta.hook.length > 40, 'meta.hook: a pergunta de desenho do mapa está escrita');

const len = p => { let d = 0; for (let i = 1; i < p.length; i++) d += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1], p[i][2] - p[i - 1][2]); return d; };
const ctr = r => [(r[0] + r[2]) / 2, (r[1] + r[3]) / 2];
const sp = k => [meta.spawns[k][4][0], meta.spawns[k][4][2]];
const A = ctr(meta.sites.A), B = ctr(meta.sites.B);

// 1) tempos. Métrica (a mesma do KILN): do limite da zona de compra (onde as barreiras caem) até entrar na zona de
// plantar, pelo caminho dos bots; na rotação, de sair de uma zona de plantar até entrar na outra.
const inR = (p, q) => p[0] >= q[0] && p[0] <= q[2] && p[2] >= q[1] && p[2] <= q[3];
function measure(pts, from, to) {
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
const call = n => { const c = meta.callouts.find(c => c[0] === n); return [c[1], c[2]]; };
const BA = meta.buy.atk, BD = meta.buy.def, SA = meta.sites.A, SB = meta.sites.B;
const R = {
  atkA: measure([sp('atk'), A], BA, SA), atkB: measure([sp('atk'), B], BA, SB),
  atkAquay: measure([sp('atk'), call('Long Quay'), A], BA, SA), atkAmid: measure([sp('atk'), call('Lota'), call('Salt Store'), A], BA, SA),
  atkBalley: measure([sp('atk'), call('Alleys'), B], BA, SB), atkBmid: measure([sp('atk'), call('Lota'), call('Net Loft'), B], BA, SB),
  defA: measure([sp('def'), A], BD, SA), defB: measure([sp('def'), B], BD, SB),
  rot: measure([A, B], SA, SB), rotSpawn: measure([A, sp('def'), B], SA, SB),
  atkMid: measure([sp('atk'), call('Lota')], BA, null), defMid: measure([sp('def'), call('Lota')], BD, null),
};
const s = k => R[k].edge / RUN;
console.log('\n| Route | Distance | Time | Centre to centre |\n|---|---|---|---|');
for (const [k, n] of [['atkA', 'Attackers → A (shortest)'], ['atkB', 'Attackers → B (shortest)'], ['atkAquay', 'Attackers → A by the Long Quay'], ['atkAmid', 'Attackers → A through the Lota'],
  ['atkBalley', 'Attackers → B by the alleys'], ['atkBmid', 'Attackers → B through the Lota'], ['defA', 'Defenders → A'], ['defB', 'Defenders → B'],
  ['rot', 'A ↔ B rotation (through the Lota)'], ['rotSpawn', 'A ↔ B rotation through spawn'], ['atkMid', 'Attackers → Lota (centre)'], ['defMid', 'Defenders → Lota (centre)']])
  console.log(`| ${n} | ${R[k].edge.toFixed(1)} m | ${s(k).toFixed(1)} s | ${R[k].full.toFixed(1)} m / ${(R[k].full / RUN).toFixed(1)} s |`);
console.log('');
ok(s('atkA') >= 8 && s('atkA') <= 13 && s('atkB') >= 8 && s('atkB') <= 13, `atacantes 8–13 s aos dois sites (${s('atkA').toFixed(1)} / ${s('atkB').toFixed(1)} s)`);
ok(Math.abs(s('atkA') - s('atkB')) <= 2, `os dois caminhos dos atacantes a menos de 2 s um do outro (${Math.abs(s('atkA') - s('atkB')).toFixed(1)} s)`);
for (const k of ['atkAquay', 'atkAmid', 'atkBalley', 'atkBmid']) ok(s(k) >= 8 && s(k) <= 14, `${k}: cada caminho para um site também dentro de 8–14 s (${s(k).toFixed(1)} s)`);
ok(s('defA') >= 2 && s('defA') <= 5.5 && s('defB') >= 2 && s('defB') <= 5.5, `defensores 2–5,5 s aos dois sites (${s('defA').toFixed(1)} / ${s('defB').toFixed(1)} s)`);
for (const k of ['A', 'B']) {
  const lead = s('atk' + k) - s('def' + k);
  ok(lead >= 3.5 && lead <= 7, `site ${k}: defensores chegam ${lead.toFixed(1)} s antes dos atacantes (3,5–7 s)`);
}
ok(s('rot') >= 7 && s('rot') <= 12, `rotação A ↔ B 7–12 s (${s('rot').toFixed(1)} s)`);
ok(s('rotSpawn') >= 7 && s('rotSpawn') <= 14, `rotação segura pelo spawn 7–14 s (${s('rotSpawn').toFixed(1)} s)`);
// o meio vale a pena para os dois lados: chegam ao centro da Lota com menos de 2 s de diferença
ok(Math.abs(s('atkMid') - s('defMid')) <= 3, `Lota disputada: atacantes no centro aos ${s('atkMid').toFixed(1)} s, defensores aos ${s('defMid').toFixed(1)} s`);

// 2) os bots chegam de qualquer callout a qualquer outro (e aos spawns), à altura do chão de cada um
const pts = meta.callouts.map(c => [c[0], c[1], c[2]]);
for (const k of ['atk', 'def']) pts.push([k + ' spawn', ...sp(k)]);
const bad = [];
for (const c of pts) { const g = nav.nearestOk(c[1], c[2]); if (!g || Math.hypot(nav.cx(g[0]) - c[1], nav.cz(g[1]) - c[2]) > 1.5) bad.push(c[0] + ' (fora do chão)'); }
const fy = c => { const g = nav.nearestOk(c[1], c[2]); return g ? nav.h(g[0], g[1]) : 0; };
for (let i = 0; i < pts.length; i++) for (let j = 0; j < pts.length; j++) {
  if (i === j) continue;
  const ty = fy(pts[j]), p = nav.path(pts[i][1], pts[i][2], pts[j][1], pts[j][2], ty);
  if (!p || Math.abs(p[p.length - 1][1] - ty) > 0.2) bad.push(pts[i][0] + ' -> ' + pts[j][0]);
}
ok(bad.length === 0, `caminhos dos bots entre os ${pts.length} callouts e spawns (${pts.length * (pts.length - 1)} caminhos, à altura de cada um)${bad.length ? ': falham ' + bad.slice(0, 8).join(', ') : ''}`);

// 3) nenhuma linha de vista de um spawn para o outro (olhos de pé, agachado e a saltar; alvo nos pés, corpo e cabeça)
const grid = (r, stp) => { const o = []; for (let x = r[0] + 0.4; x <= r[2] - 0.4; x += stp) for (let z = r[1] + 0.4; z <= r[3] - 0.4; z += stp) if (!world.blocked(x, 0.05, z, C.radius, C.standH)) o.push([x, z]); return o; };
const ea = grid(meta.buy.atk, 1.0), ed = grid(meta.buy.def, 1.0);
let seen = 0, rays = 0;
for (const a of ea) for (const eye of [C.eyeCrouch, C.eyeStand, C.eyeStand + 0.96]) for (const d of ed) for (const ty of [0.3, 1.0, 1.7]) {
  rays++; if (world.clear(a[0], eye, a[1], d[0], ty, d[1]) || world.clear(d[0], eye, d[1], a[0], ty, a[1])) seen++;
}
ok(seen === 0, `nenhuma linha de vista entre os spawns (${rays} pares testados, ${seen} livres)`);

// 4) sites alcançáveis: dos dois spawns a pontos espalhados pelo chão de cada site; há chão para plantar
for (const k of ['A', 'B']) {
  const r = meta.sites[k], lvl = 0, pts2 = [];
  for (let x = r[0] + 1; x <= r[2] - 1; x += 3) for (let z = r[1] + 1; z <= r[3] - 1; z += 3) if (nav.walk(nav.gx(x), nav.gz(z)) && Math.abs(nav.h(nav.gx(x), nav.gz(z)) - lvl) < 0.1) pts2.push([x, z]);
  let miss = 0; for (const p of pts2) for (const side of ['atk', 'def']) if (!nav.path(...sp(side), p[0], p[1])) miss++;
  let cells = 0; for (let x = r[0]; x < r[2]; x += 0.5) for (let z = r[1]; z < r[3]; z += 0.5) if (nav.walk(nav.gx(x + 0.25), nav.gz(z + 0.25)) && Math.abs(nav.h(nav.gx(x + 0.25), nav.gz(z + 0.25)) - lvl) < 0.1) cells++;
  ok(pts2.length >= 10 && miss === 0, `site ${k}: ${pts2.length} pontos alcançáveis dos dois spawns (${miss} falhas), ${(cells * 0.25).toFixed(0)} m² de chão para plantar`);
}

// 5) a pergunta do mapa: cada caminho tem a sua distância de combate. Maior linha de vista (olhos de pé a 1,62 m, alvo
// no peito a 1,3 m) entre dois pontos de chão do mesmo caminho, numa grelha de 1 m.
function longest(rects) {
  const P = [];
  for (const r0 of rects) { const r = [mX(r0[0]), mZ(r0[1]), mX(r0[2]), mZ(r0[3])]; for (let x = r[0] + 0.5; x < r[2]; x += 1) for (let z = r[1] + 0.5; z < r[3]; z += 1)
    if (nav.walk(nav.gx(x), nav.gz(z)) && nav.h(nav.gx(x), nav.gz(z)) < 0.1 && !world.blocked(x, 0.05, z, C.radius, C.standH)) P.push([x, z]); }
  let best = 0, bp = null;
  for (let i = 0; i < P.length; i++) for (let j = i + 1; j < P.length; j++) {
    const d = Math.hypot(P[i][0] - P[j][0], P[i][1] - P[j][1]);
    if (d <= best) continue;
    if (world.clear(P[i][0], C.eyeStand, P[i][1], P[j][0], 1.3, P[j][1])) { best = d; bp = [P[i], P[j]]; }
  }
  return { best, bp, n: P.length };
}
const LANES = {
  'Long Quay (A)': [[-46, -26, -34, 24]],
  'Lota (mid)': [[-14, -36, 14, -6]],
  'Alleys (B)': [[12, 24, 26, 36], [20, 6, 24, 24], [20, 2, 40, 6], [36, -6, 40, 2], [30, -10, 40, -6], [30, -14, 34, -10], [30, -18, 50, -14], [46, -32, 50, -18]],
};
const L = {};
for (const [n, rs] of Object.entries(LANES)) { L[n] = longest(rs); console.log(`  ${n}: maior linha de vista ${L[n].best.toFixed(1)} m (${L[n].n} pontos) entre ${L[n].bp.map(p => '(' + p.join(', ') + ')').join(' e ')}`); }
const q = L['Long Quay (A)'].best, m = L['Lota (mid)'].best, b = L['Alleys (B)'].best;
ok(q >= mD(44), `Long Quay: caminho de longa distância, linha de vista de ${q.toFixed(1)} m (≥ ${mD(44).toFixed(0)} m)`);
ok(m >= mD(25) && m <= mD(40), `Lota: meia distância, maior linha de vista ${m.toFixed(1)} m (${mD(25).toFixed(0)}–${mD(40).toFixed(0)} m)`);
ok(b <= mD(25), `vielas do B (com o lobby): curta distância, nenhuma linha de vista acima de ${mD(25).toFixed(0)} m (${b.toFixed(1)} m)`);
ok(q > m + mD(4) && m > b + mD(5), `as três distâncias são claramente diferentes (${q.toFixed(0)} > ${m.toFixed(0)} > ${b.toFixed(0)} m)`);

// 6) o mar: o muro de granito não se salta (nem a correr, nem com salto agachado) e o mar não tem chão para os bots
{
  const ctx = { world, cfg, weapons, seed: 1, pid: 1, events: [] };
  // [x, z, direção, coordenada a que o corpo encosta ao muro]: cais (oeste), cabeça do cais (oeste), beira sul do site A
  let maxY = 0; const reach = [];
  for (const [x0, z0, yaw, axis, wallAt] of [[mX(-43), mZ(0), Math.PI / 2, 'x', mX(-46) + 0.33], [mX(-55), mZ(-40), Math.PI / 2, 'x', mX(-58) + 0.33], [mX(-52), mZ(-32), Math.PI, 'z', mZ(-27) - 0.33]]) {
    const st = newState(); st.x = x0; st.z = z0; st.y = 0; st.ground = true; st.inv = [weapons.findIndex(w => w && w.key === 'vanguard'), 1, 0];
    let near = false;
    for (let k = 0; k < T * 6; k++) {
      // salta e encolhe as pernas no ar, sempre contra o muro
      const btn = (k % 30 < 2 ? BTN.JUMP : 0) | (k % 30 >= 6 && k % 30 < 24 ? BTN.CROUCH : 0);
      step(st, { mx: 0, mz: 1, yaw, pitch: 0, btn, slot: 0 }, ctx);
      if (st.ground) maxY = Math.max(maxY, st.y);
      if (Math.abs(st[axis] - wallAt) < 0.1) near = true;
    }
    reach.push(near);
  }
  ok(maxY < 0.5 && reach.every(Boolean), `o muro do mar (1,5 m) não se sobe a saltar nem agachado em 3 sítios (encostou: ${reach.join(', ')}; altura máxima em pé: ${maxY.toFixed(2)} m)`);
  // quem cai ao mar com a spike larga-a no cais mais perto (Match.floorNear), não no fundo do mar
  const wd = data('weapons.json'), mt = new Match({ id: 't', world, nav, cfg, weapons, agents: data('agents.json').list, mode: 'unrated', penTable: wd.pen, onEnd: () => {} });
  const f1 = mt.floorNear(...mP(-55, 0)), f2 = mt.floorNear(...mP(-61, -45));
  ok(!!f1 && f1[0] > mX(-46) && f1[0] < mX(-34) && Math.abs(f1[1]) < 0.05 && !!f2 && f2[0] > mX(-58) && Math.abs(f2[1]) < 0.05,
    `spike caída ao mar volta ao chão mais perto: (${f1 && f1.map(v => v.toFixed(1))}) e (${f2 && f2.map(v => v.toFixed(1))})`);
  let water = 0; for (let x = -61.5; x < -47; x += 1) for (let z = -20; z < 30; z += 2) if (nav.walk(nav.gx(mX(x)), nav.gz(mZ(z)))) water++;
  ok(water === 0 && typeof meta.sea === 'number', `o mar (a ${meta.sea} m) não tem chão: os bots nunca vão lá (${water} células caminháveis)`);
}

// 7) a Lota é coberta (o telhado tapa por cima do pavilhão) e os bots andam por baixo dele
{
  let cov = 0, n = 0;
  for (let x = -13; x <= 13; x += 2) for (let z = -35; z <= -7; z += 2) { n++; if (world.ray(mX(x), 2.0, mZ(z), 0, 1, 0, 10) < 4) cov++; }
  ok(cov / n > 0.6 && cov < n, `Lota coberta: ${cov} de ${n} pontos com telhado por cima (claraboias no resto)`);
  const p = nav.path(mX(-12), mZ(-30), mX(12), mZ(-12));
  ok(!!p && len(p) < mD(40), `os bots atravessam a Lota por baixo do telhado (${p ? len(p).toFixed(1) : '-'} m)`);
}

console.log(fails ? `\n${fails} FALHAS` : '\ntudo OK');
process.exit(fails ? 1 : 0);
