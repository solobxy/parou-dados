// Mapa LUMEN (tools/gen_map_lumen.py, planta própria): tempos dos caminhos dentro dos alvos de docs/map_design.md, com
// as persianas abertas (como começa cada ronda) e fechadas; os bots chegam de qualquer callout a qualquer outro;
// nenhuma linha de vista de um spawn para o outro; os dois sites alcançáveis dos dois spawns; a pergunta do mapa
// («fechas o cinema?»): o cinema é o caminho mais curto do meio para cada site e a rotação mais curta dos defensores,
// e fechar as persianas corta as duas coisas (a rotação passa a ser pelo spawn, o meio deixa de dar nos sites).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { mapScale } from './map_scale.mjs';
import { Nav } from '../nav.mjs';
import { Match } from '../match.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const data = p => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', p), 'utf8'));
const cfg = data('config.json'), map = data('map_lumen.json');
const wd = data('weapons.json');
const weapons = []; for (const w of wd.list) weapons[w.id] = w;
const agents = data('agents.json').list;
const world = new World(map), nav = new Nav(world);
const C = cfg.move, RUN = 6.75;
const meta = map.meta;
// posições da planta original (geradores) convertidas para o mapa encolhido (tools/map_scale.py)
const { X: mX, Z: mZ, P: mP, D: mD } = mapScale(meta);
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

ok((cfg.maps || []).includes('map_lumen.json'), 'config.json: LUMEN na rotação de mapas');
ok(meta.name === 'LUMEN' && meta.theme === 'lumen', 'nome e tema do LUMEN');
ok(typeof meta.hook === 'string' && meta.hook.length > 40, 'meta.hook: a pergunta de desenho do mapa está escrita');
const shutters = (meta.doors || []).filter(d => !d.kind);
ok(shutters.length === 2 && shutters.map(d => d.id).sort().join('') === 'AB' && shutters.every(d => d.sw), `duas persianas com interruptor, uma por site (${shutters.map(d => d.id).join(', ')})`);

const len = p => { let d = 0; for (let i = 1; i < p.length; i++) d += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1], p[i][2] - p[i - 1][2]); return d; };
const ctr = r => [(r[0] + r[2]) / 2, (r[1] + r[3]) / 2];
const sp = k => [meta.spawns[k][4][0], meta.spawns[k][4][2]];
const call = n => { const c = meta.callouts.find(c => c[0] === n); if (!c) throw new Error('callout ' + n); return [c[1], c[2]]; };
const A = ctr(meta.sites.A), B = ctr(meta.sites.B);
const setShut = on => { for (const d of shutters) nav.block(d.box[0], d.box[2], d.box[3], d.box[5], on); };

// 1) tempos. Métrica (a mesma do KILN/LOTA/BRUMA/ADEGA): do limite da zona de compra (onde as barreiras caem) até entrar
// na zona de plantar, pelo caminho dos bots; na rotação, de sair de uma zona de plantar até entrar na outra.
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
const BA = meta.buy.atk, BD = meta.buy.def, SA = meta.sites.A, SB = meta.sites.B;
const routes = () => ({
  atkA: measure([sp('atk'), A], BA, SA), atkB: measure([sp('atk'), B], BA, SB),
  atkAmain: measure([sp('atk'), call('Laundry'), call('Cistern'), A], BA, SA), atkAmid: measure([sp('atk'), call('Square'), call('Cinema'), call('A Exit'), A], BA, SA),
  atkBmain: measure([sp('atk'), call('Ropewalk'), call('Garage'), B], BA, SB), atkBmid: measure([sp('atk'), call('Square'), call('Cinema'), call('B Exit'), B], BA, SB),
  defA: measure([sp('def'), A], BD, SA), defB: measure([sp('def'), B], BD, SB),
  rot: measure([A, B], SA, SB), rotSpawn: measure([A, sp('def'), B], SA, SB),
  atkMid: measure([sp('atk'), call('Cinema')], BA, null), defMid: measure([sp('def'), call('Cinema')], BD, null),
  cinA: measure([call('Cinema'), A], null, SA), cinB: measure([call('Cinema'), B], null, SB),
});
setShut(false); const R = routes();       // como começa cada ronda: persianas abertas
setShut(true); const RS = routes();       // as duas fechadas
setShut(false);
const s = k => R[k].edge / RUN, ss = k => RS[k].edge / RUN;
console.log('\n| Route | Shutters open | Shutters shut |\n|---|---|---|');
for (const [k, n] of [['atkA', 'Attackers → A (shortest)'], ['atkB', 'Attackers → B (shortest)'],
  ['atkAmain', 'Attackers → A by Laundry and Cistern (A Main)'], ['atkAmid', 'Attackers → A through the Cinema'],
  ['atkBmain', 'Attackers → B by Ropewalk and Garage (B Main)'], ['atkBmid', 'Attackers → B through the Cinema'],
  ['defA', 'Defenders → A'], ['defB', 'Defenders → B'], ['rot', 'A ↔ B rotation (shortest)'], ['rotSpawn', 'A ↔ B through spawn'],
  ['atkMid', 'Attackers → Cinema (mid)'], ['defMid', 'Defenders → Cinema (mid)'],
  ['cinA', 'Cinema → A'], ['cinB', 'Cinema → B']])
  console.log(`| ${n} | ${R[k].edge.toFixed(1)} m / ${s(k).toFixed(1)} s | ${RS[k].edge.toFixed(1)} m / ${ss(k).toFixed(1)} s |`);
console.log('');
ok(s('atkA') >= 8 && s('atkA') <= 13 && s('atkB') >= 8 && s('atkB') <= 13, `atacantes 8–13 s aos dois sites (${s('atkA').toFixed(1)} / ${s('atkB').toFixed(1)} s)`);
ok(Math.abs(s('atkA') - s('atkB')) <= 2, `os dois caminhos dos atacantes a menos de 2 s um do outro (${Math.abs(s('atkA') - s('atkB')).toFixed(1)} s)`);
for (const k of ['atkAmain', 'atkAmid', 'atkBmain', 'atkBmid']) ok(s(k) >= 8 && s(k) <= 14, `${k}: cada caminho para um site dentro de 8–14 s (${s(k).toFixed(1)} s)`);
ok(Math.abs(s('atkAmain') - s('atkAmid')) <= 2.5 && Math.abs(s('atkBmain') - s('atkBmid')) <= 2.5, `lado de fora e cinema a menos de 2,5 s (A ${s('atkAmain').toFixed(1)}/${s('atkAmid').toFixed(1)}, B ${s('atkBmain').toFixed(1)}/${s('atkBmid').toFixed(1)} s)`);
ok(s('defA') >= 2 && s('defA') <= 5.5 && s('defB') >= 2 && s('defB') <= 5.5, `defensores 2–5,5 s aos dois sites (${s('defA').toFixed(1)} / ${s('defB').toFixed(1)} s)`);
for (const k of ['A', 'B']) {
  const lead = s('atk' + k) - s('def' + k), leadS = ss('atk' + k) - ss('def' + k);
  ok(lead >= 3.5 && lead <= 7 && leadS >= 3.5, `site ${k}: defensores chegam ${lead.toFixed(1)} s antes (persianas fechadas: ${leadS.toFixed(1)} s) (3,5–7 s)`);
}
ok(s('rot') >= 7 && s('rot') <= 12, `rotação A ↔ B pelo cinema 7–12 s (${s('rot').toFixed(1)} s)`);
ok(s('rotSpawn') >= 7 && s('rotSpawn') <= 14, `rotação segura pelo spawn 7–14 s (${s('rotSpawn').toFixed(1)} s)`);
ok(Math.abs(s('atkMid') - s('defMid')) <= 3, `cinema disputado: atacantes no centro aos ${s('atkMid').toFixed(1)} s, defensores aos ${s('defMid').toFixed(1)} s`);
// a pergunta: fechar troca a rotação rápida por um site mais seguro
ok(s('rot') < s('rotSpawn') - 1 && ss('rot') >= s('rotSpawn') - 0.5, `fechar corta a rotação rápida: ${s('rot').toFixed(1)} s abertas, ${ss('rot').toFixed(1)} s fechadas (pelo spawn ${s('rotSpawn').toFixed(1)} s)`);
ok(RS.cinA.edge > 1.8 * R.cinA.edge && RS.cinB.edge > 1.8 * R.cinB.edge, `fechadas, o cinema deixa de dar nos sites: A ${R.cinA.edge.toFixed(0)} → ${RS.cinA.edge.toFixed(0)} m, B ${R.cinB.edge.toFixed(0)} → ${RS.cinB.edge.toFixed(0)} m`);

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
{
  const miss = [];
  for (const [site, plan] of Object.entries(meta.bots)) for (const kind of ['entry', 'hold']) for (const q of plan[kind] || []) {
    const c = call(q[0]), x = c[0] + q[1], z = c[1] + q[2], y = q[3] || 0;
    const g = y > 0.5 ? nav.nearestAt(x, z, y) : nav.nearestOk(x, z, true);
    if (!g || Math.hypot(nav.cx(g[0]) - x, nav.cz(g[1]) - z) > 1.5 || Math.abs(nav.h(g[0], g[1]) - y) > 0.2) miss.push(`${site}.${kind} ${q[0]}`);
  }
  ok(miss.length === 0, `pontos dos bots em chão caminhável${miss.length ? ': ' + miss.join(', ') : ''}`);
}
// alturas: chão da grelha em cima de cada uma e ligadas ao chão (degraus)
for (const h of meta.heights) {
  const [x0, , z0, x1, top, z1] = h.box;
  const g = nav.nearestAt((x0 + x1) / 2, (z0 + z1) / 2, top);
  const p = g && nav.path(...sp('def'), nav.cx(g[0]), nav.cz(g[1]), top);
  ok(!!p && Math.abs(p[p.length - 1][1] - top) < 0.2, `${h.id}: sobe-se a pé (a ${top} m)`);
}

// 3) nenhuma linha de vista de um spawn para o outro (olhos de pé, agachado e a saltar; alvo nos pés, corpo e cabeça)
const grid = (r, stp) => { const o = []; for (let x = r[0] + 0.4; x <= r[2] - 0.4; x += stp) for (let z = r[1] + 0.4; z <= r[3] - 0.4; z += stp) if (!world.blocked(x, 0.05, z, C.radius, C.standH)) o.push([x, z]); return o; };
const ea = grid(meta.buy.atk, 1.0), ed = grid(meta.buy.def, 1.0);
let seen = 0, rays = 0;
for (const a of ea) for (const eye of [C.eyeCrouch, C.eyeStand, C.eyeStand + 0.96]) for (const d of ed) for (const ty of [0.3, 1.0, 1.7]) {
  rays++; if (world.clear(a[0], eye, a[1], d[0], ty, d[1]) || world.clear(d[0], eye, d[1], a[0], ty, a[1])) seen++;
}
ok(seen === 0, `nenhuma linha de vista entre os spawns (${rays} pares testados, ${seen} livres)`);

// 4) sites alcançáveis dos dois spawns; chão para plantar; o servidor reconhece o site certo; cobertura em cada site
const mt = new Match({ id: 't', world, nav, cfg, weapons, agents, mode: 'unrated', penTable: wd.pen, onEnd: () => {} });
for (const k of ['A', 'B']) {
  const r = meta.sites[k], pts2 = [];
  for (let x = r[0] + 1; x <= r[2] - 1; x += 3) for (let z = r[1] + 1; z <= r[3] - 1; z += 3) if (nav.walk(nav.gx(x), nav.gz(z)) && nav.h(nav.gx(x), nav.gz(z)) < 0.1) pts2.push([x, z]);
  let miss = 0; for (const p of pts2) for (const side of ['atk', 'def']) if (!nav.path(...sp(side), p[0], p[1])) miss++;
  let cells = 0; for (let x = r[0]; x < r[2]; x += 0.5) for (let z = r[1]; z < r[3]; z += 0.5) if (nav.walk(nav.gx(x + 0.25), nav.gz(z + 0.25))) cells++;
  const inS = pts2.every(p => mt.inSite({ x: p[0], z: p[1] }) === k);
  ok(pts2.length >= 10 && miss === 0 && inS, `site ${k}: ${pts2.length} pontos alcançáveis dos dois spawns (${miss} falhas), ${(cells * 0.25).toFixed(0)} m² de chão para plantar, Match.inSite = ${k}`);
  // cobertura: caixas de pelo menos 1 m dentro do site (alargado 4 m), para 2–3 defensores
  const [x0, z0, x1, z1] = [r[0] - 4, r[1] - 4, r[2] + 4, r[3] + 4];
  const cover = map.boxes.filter(b => b[6] !== 1 && b[1] >= -0.01 && b[1] < 1.5 && b[4] - b[1] >= 0.9 && b[3] - b[0] < 6 && b[5] - b[2] < 6 && b[0] >= x0 && b[3] <= x1 && b[2] >= z0 && b[5] <= z1);
  ok(cover.length >= 5, `site ${k}: ${cover.length} peças de cobertura (≥ 5)`);
}
ok(Math.hypot(A[0] - B[0], A[1] - B[1]) >= 45, `sites afastados (${Math.hypot(A[0] - B[0], A[1] - B[1]).toFixed(0)} m entre os centros)`);

console.log(fails ? `\n${fails} FALHAS` : '\ntudo OK');
process.exit(fails ? 1 : 0);
