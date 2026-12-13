// Mapa BRUMA (tools/gen_map_bruma.py), o primeiro com três sites: tempos dos caminhos dentro dos alvos de
// docs/map_design.md (para os três sites, nos dois lados), rotações entre sites vizinhos mais curtas (como nos mapas de
// três sites do Valorant) e A <-> C pelo spawn; os bots chegam de qualquer callout a qualquer outro; nenhuma linha de
// vista de um spawn para o outro; os três sites alcançáveis e plantáveis; a pergunta do mapa (sebes de chá de 1,35 m:
// de pé vê-se por cima, agachado fica-se tapado) medida com raios à altura dos olhos; os bots escolhem os três sites.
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
const cfg = data('config.json'), map = data('map_bruma.json');
const weapons = []; for (const w of data('weapons.json').list) weapons[w.id] = w;
const world = new World(map), nav = new Nav(world);
const C = cfg.move, T = cfg.tick, RUN = 6.75;
const meta = map.meta;
// posições da planta original (geradores) convertidas para o mapa encolhido (tools/map_scale.py)
const { X: mX, Z: mZ, P: mP, D: mD } = mapScale(meta);
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

ok((cfg.maps || []).includes('map_bruma.json'), 'config.json: BRUMA na rotação de mapas (' + (cfg.maps || []).join(', ') + ')');
ok(typeof meta.hook === 'string' && meta.hook.length > 40, 'meta.hook: a pergunta de desenho do mapa está escrita');
const SITES = Object.keys(meta.sites);
ok(SITES.join('') === 'ABC', `três sites: ${SITES.join(', ')}`);

const len = p => { let d = 0; for (let i = 1; i < p.length; i++) d += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1], p[i][2] - p[i - 1][2]); return d; };
const ctr = r => [(r[0] + r[2]) / 2, (r[1] + r[3]) / 2];
const sp = k => [meta.spawns[k][4][0], meta.spawns[k][4][2]];
const call = n => { const c = meta.callouts.find(c => c[0] === n); if (!c) throw new Error('callout ' + n); return [c[1], c[2]]; };

// 1) tempos. Métrica (a mesma do KILN e do LOTA): do limite da zona de compra (onde as barreiras caem) até entrar na
// zona de plantar, pelo caminho dos bots; na rotação, de sair de uma zona de plantar até entrar na outra.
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
const BA = meta.buy.atk, BD = meta.buy.def, S = meta.sites;
const c = k => ctr(S[k]);
const R = {
  atkA: measure([sp('atk'), c('A')], BA, S.A), atkB: measure([sp('atk'), c('B')], BA, S.B), atkC: measure([sp('atk'), c('C')], BA, S.C),
  atkAlong: measure([sp('atk'), call('A Long'), c('A')], BA, S.A), atkAshort: measure([sp('atk'), call('Rolling Room'), c('A')], BA, S.A),
  atkClong: measure([sp('atk'), call('Terraces'), c('C')], BA, S.C), atkCshort: measure([sp('atk'), call('Basket Store'), c('C')], BA, S.C),
  defA: measure([sp('def'), c('A')], BD, S.A), defB: measure([sp('def'), c('B')], BD, S.B), defC: measure([sp('def'), c('C')], BD, S.C),
  rotAB: measure([c('A'), c('B')], S.A, S.B), rotBC: measure([c('B'), c('C')], S.B, S.C), rotAC: measure([c('A'), c('C')], S.A, S.C),
  rotACspawn: measure([c('A'), sp('def'), c('C')], S.A, S.C),
  atkMid: measure([sp('atk'), call('Weigh Lane')], BA, null), defMid: measure([sp('def'), call('Weigh Lane')], BD, null),
};
const s = k => R[k].edge / RUN;
console.log('\n| Route | Distance | Time | Centre to centre |\n|---|---|---|---|');
for (const [k, n] of [['atkA', 'Attackers → A (shortest)'], ['atkB', 'Attackers → B (shortest)'], ['atkC', 'Attackers → C (shortest)'],
  ['atkAlong', 'Attackers → A by A Long'], ['atkAshort', 'Attackers → A by the Rolling Room (A Short)'],
  ['atkClong', 'Attackers → C by the Terraces (C Long)'], ['atkCshort', 'Attackers → C by the Basket Store (C Short)'],
  ['defA', 'Defenders → A'], ['defB', 'Defenders → B'], ['defC', 'Defenders → C'],
  ['rotAB', 'A ↔ B rotation (shortest)'], ['rotBC', 'B ↔ C rotation (shortest)'], ['rotAC', 'A ↔ C rotation (shortest)'], ['rotACspawn', 'A ↔ C through spawn'],
  ['atkMid', 'Attackers → Weigh Lane (mid)'], ['defMid', 'Defenders → Weigh Lane (mid)']])
  console.log(`| ${n} | ${R[k].edge.toFixed(1)} m | ${s(k).toFixed(1)} s | ${R[k].full.toFixed(1)} m / ${(R[k].full / RUN).toFixed(1)} s |`);
console.log('');
const atk = SITES.map(k => s('atk' + k));
ok(atk.every(t => t >= 8 && t <= 13), `atacantes 8–13 s aos três sites (${atk.map(t => t.toFixed(1)).join(' / ')} s)`);
ok(Math.max(...atk) - Math.min(...atk) <= 2, `os caminhos dos atacantes aos três sites a menos de 2 s uns dos outros (${(Math.max(...atk) - Math.min(...atk)).toFixed(1)} s)`);
for (const k of ['atkAlong', 'atkAshort', 'atkClong', 'atkCshort']) ok(s(k) >= 8 && s(k) <= 14, `${k}: cada caminho para um site também dentro de 8–14 s (${s(k).toFixed(1)} s)`);
const def = SITES.map(k => s('def' + k));
ok(def.every(t => t >= 2 && t <= 5.5), `defensores 2–5,5 s aos três sites (${def.map(t => t.toFixed(1)).join(' / ')} s)`);
for (const k of SITES) {
  const lead = s('atk' + k) - s('def' + k);
  ok(lead >= 3.5 && lead <= 7, `site ${k}: defensores chegam ${lead.toFixed(1)} s antes dos atacantes (3,5–7 s)`);
}
// três sites: rotações entre vizinhos mais curtas do que nos mapas de dois sites (7–12 s), A <-> C dentro do alvo normal
ok(s('rotAB') >= 5 && s('rotAB') <= 9 && s('rotBC') >= 5 && s('rotBC') <= 9, `rotações entre vizinhos 5–9 s (A↔B ${s('rotAB').toFixed(1)} s, B↔C ${s('rotBC').toFixed(1)} s)`);
ok(Math.abs(s('rotAB') - s('rotBC')) <= 1.5, `as duas rotações vizinhas parecidas (${Math.abs(s('rotAB') - s('rotBC')).toFixed(1)} s de diferença)`);
ok(s('rotAC') >= 9 && s('rotAC') <= 14, `rotação A ↔ C 9–14 s (${s('rotAC').toFixed(1)} s)`);
// justo com três sites: um ataque a qualquer site tem resposta de um site vizinho antes de a spike ficar plantada e
// armada (entrar + 4 s a plantar): a rotação vizinha mais curta não passa a vantagem dos defensores + 4 s
for (const k of SITES) {
  const rot = k === 'B' ? Math.min(s('rotAB'), s('rotBC')) : (k === 'A' ? s('rotAB') : s('rotBC'));
  ok(rot <= s('atk' + k) - s('def' + k) + 4, `site ${k}: o vizinho chega em ${rot.toFixed(1)} s (≤ ${(s('atk' + k) - s('def' + k) + 4).toFixed(1)} s)`);
}
ok(Math.abs(s('atkMid') - s('defMid')) <= 3, `pátio do meio disputado: atacantes aos ${s('atkMid').toFixed(1)} s, defensores aos ${s('defMid').toFixed(1)} s`);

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

// 4) sites alcançáveis: dos dois spawns a pontos espalhados pelo chão de cada site; há chão para plantar; o servidor
// reconhece o site certo (Match.inSite) e deixa plantar lá
const wd = data('weapons.json');
const mt = new Match({ id: 't', world, nav, cfg, weapons, agents: data('agents.json').list, mode: 'unrated', penTable: wd.pen, onEnd: () => {} });
for (const k of SITES) {
  const r = S[k], lvl = 0, pts2 = [];
  for (let x = r[0] + 1; x <= r[2] - 1; x += 3) for (let z = r[1] + 1; z <= r[3] - 1; z += 3) if (nav.walk(nav.gx(x), nav.gz(z)) && Math.abs(nav.h(nav.gx(x), nav.gz(z)) - lvl) < 0.1) pts2.push([x, z]);
  let miss = 0; for (const p of pts2) for (const side of ['atk', 'def']) if (!nav.path(...sp(side), p[0], p[1])) miss++;
  let cells = 0; for (let x = r[0]; x < r[2]; x += 0.5) for (let z = r[1]; z < r[3]; z += 0.5) if (nav.walk(nav.gx(x + 0.25), nav.gz(z + 0.25)) && Math.abs(nav.h(nav.gx(x + 0.25), nav.gz(z + 0.25)) - lvl) < 0.1) cells++;
  const inS = pts2.every(p => mt.inSite({ x: p[0], z: p[1] }) === k);
  ok(pts2.length >= 10 && miss === 0 && inS, `site ${k}: ${pts2.length} pontos alcançáveis dos dois spawns (${miss} falhas), ${(cells * 0.25).toFixed(0)} m² de chão para plantar, Match.inSite = ${k}`);
}
// as zonas de plantar não se tocam (cada ponto pertence a um site só) e estão longe umas das outras
for (const [a, b] of [['A', 'B'], ['B', 'C'], ['A', 'C']]) {
  const d = Math.hypot(c(a)[0] - c(b)[0], c(a)[1] - c(b)[1]);
  ok(d >= 30, `sites ${a} e ${b} afastados (${d.toFixed(0)} m entre os centros)`);
}

// 5) a pergunta do mapa: as sebes de chá. Para cada sebe, dos dois lados a 1,5 m: de pé (olhos 1,62 m) vê-se a
// cabeça de quem está de pé do outro lado; agachado (olhos 1,16 m) não se vê a cabeça de quem está agachado (1,2 m)
// nem o corpo; e no caminho dos Socalcos a maior linha de vista de pé é comprida e a de agachado curta.
{
  let stand = 0, crouchHid = 0, n = 0;
  for (const h of meta.hedges) {
    const wx = h[2] - h[0], wz = h[3] - h[1];
    const along = wx > wz;      // a sebe corre ao longo de x: atravessa-se em z
    for (let t = 0.25; t <= 0.75; t += 0.25) {
      const mx = along ? h[0] + wx * t : (h[0] + h[2]) / 2, mz = along ? (h[1] + h[3]) / 2 : h[1] + wz * t;
      const a = along ? [mx, h[1] - 1.5] : [h[0] - 1.5, mz], b = along ? [mx, h[3] + 1.5] : [h[2] + 1.5, mz];
      if (world.blocked(a[0], 0.05, a[1], C.radius, C.standH) || world.blocked(b[0], 0.05, b[1], C.radius, C.standH)) continue;
      n++;
      if (world.clear(a[0], C.eyeStand, a[1], b[0], 1.62, b[1])) stand++;
      if (!world.clear(a[0], C.eyeCrouch, a[1], b[0], 1.2, b[1]) && !world.clear(a[0], C.eyeCrouch, a[1], b[0], 0.9, b[1])) crouchHid++;
    }
  }
  ok(n >= 30 && stand === n, `sebes: de pé vê-se a cabeça do outro lado em ${stand} de ${n} pontos`);
  ok(crouchHid === n, `sebes: agachado fica-se tapado em ${crouchHid} de ${n} pontos`);
  // o caminho dos Socalcos: maior linha de vista de pé (olhos 1,62 -> cabeça 1,62) e agachado (1,16 -> 1,0)
  const lane = [mX(42), mZ(-30), mX(58), mZ(42)], P = [];
  for (let x = lane[0] + 0.5; x < lane[2]; x += 1) for (let z = lane[1] + 0.5; z < lane[3]; z += 1)
    if (nav.walk(nav.gx(x), nav.gz(z)) && nav.h(nav.gx(x), nav.gz(z)) < 0.1 && !world.blocked(x, 0.05, z, C.radius, C.standH)) P.push([x, z]);
  let bs = 0, bc = 0;
  for (let i = 0; i < P.length; i++) for (let j = i + 1; j < P.length; j++) {
    const d = Math.hypot(P[i][0] - P[j][0], P[i][1] - P[j][1]);
    if (Math.abs(P[i][0] - P[j][0]) > mD(6) && d < mD(30)) continue;   // só ao longo do caminho
    if (d > bs && world.clear(P[i][0], C.eyeStand, P[i][1], P[j][0], 1.62, P[j][1])) bs = d;
    if (d > bc && world.clear(P[i][0], C.eyeCrouch, P[i][1], P[j][0], 1.0, P[j][1])) bc = d;
  }
  console.log(`  Socalcos: maior linha de vista de pé ${bs.toFixed(1)} m, agachado ${bc.toFixed(1)} m`);
  ok(bs >= mD(55) && bc <= mD(25) && bs >= 2.5 * bc, `Socalcos: de pé vê-se o caminho todo (${bs.toFixed(1)} m ≥ ${mD(55).toFixed(0)}), agachado menos de metade (${bc.toFixed(1)} m ≤ ${mD(25).toFixed(0)})`);
}

// 6) a sebe não se atravessa e não se sobe a andar (só a saltar agachado, como uma caixa baixa)
{
  const ctx = { world, cfg, weapons, seed: 1, pid: 1, events: [] };
  const h = meta.hedges[0], zc = h[1] - 1.5, x = (h[0] + h[2]) / 2;
  const st = newState(); st.x = x; st.z = zc; st.y = 0; st.ground = true; st.inv = [weapons.findIndex(w => w && w.key === 'vanguard'), 1, 0];
  for (let k = 0; k < T * 2; k++) step(st, { mx: 0, mz: -1, yaw: Math.PI, pitch: 0, btn: 0, slot: 0 }, ctx);
  ok(st.z < h[1] && st.y < 0.1, `a andar contra uma sebe fica-se do lado de cá (z ${st.z.toFixed(2)} < ${h[1]}, y ${st.y.toFixed(2)})`);
}

// 7) os bots atacantes escolhem os três sites e os defensores ficam espalhados pelos três
{
  const seenSites = new Set();
  for (let r = 1; r <= 60; r++) { mt.round = r; mt.botSite = null; const k = mt.pickBotSite(); seenSites.add(k); }
  ok(['A', 'B', 'C'].every(k => seenSites.has(k)), `bots atacantes escolhem ${[...seenSites].sort().join(', ')} em 60 rondas`);
}

console.log(fails ? `\n${fails} FALHAS` : '\ntudo OK');
process.exit(fails ? 1 : 0);
