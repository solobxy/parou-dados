// Mapa ADEGA (tools/gen_map_adega.py): tempos dos caminhos dentro dos alvos de docs/map_design.md, com as Tábuas
// fechadas (como começa cada ronda) e abertas; os bots chegam de qualquer callout a qualquer outro; nenhuma linha de
// vista de um spawn para o outro; os dois sites alcançáveis dos dois spawns; a pergunta do mapa (as paredes de tábuas
// partíveis): fechadas no início de cada ronda, param o corpo, as balas e os caminhos dos bots, não se abrem no USAR,
// partem-se com tiros de verdade (Vandal) e com a faca, abrem um caminho mais curto do meio para o site e voltam a
// fechar na ronda seguinte; o muro do cais não se salta e o rio não tem chão.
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
const cfg = data('config.json'), map = data('map_adega.json');
const wd = data('weapons.json');
const weapons = []; for (const w of wd.list) weapons[w.id] = w;
const agents = data('agents.json').list;
const world = new World(map), nav = new Nav(world);
const C = cfg.move, T = cfg.tick, RUN = 6.75;
const meta = map.meta;
// posições da planta original (geradores) convertidas para o mapa encolhido (tools/map_scale.py)
const { X: mX, Z: mZ, P: mP, D: mD } = mapScale(meta);
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

ok((cfg.maps || []).includes('map_adega.json'), 'config.json: ADEGA na rotação de mapas (' + (cfg.maps || []).join(', ') + ')');
ok(typeof meta.hook === 'string' && meta.hook.length > 40, 'meta.hook: a pergunta de desenho do mapa está escrita');
const boards = (meta.doors || []).filter(d => d.kind === 'boards');
ok(boards.length === 2 && boards.map(d => d.id).sort().join('') === 'AB', `duas paredes de tábuas, uma por site (${boards.map(d => d.id).join(', ')})`);

const len = p => { let d = 0; for (let i = 1; i < p.length; i++) d += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1], p[i][2] - p[i - 1][2]); return d; };
const ctr = r => [(r[0] + r[2]) / 2, (r[1] + r[3]) / 2];
const sp = k => [meta.spawns[k][4][0], meta.spawns[k][4][2]];
const call = n => { const c = meta.callouts.find(c => c[0] === n); if (!c) throw new Error('callout ' + n); return [c[1], c[2]]; };
const A = ctr(meta.sites.A), B = ctr(meta.sites.B);
const setBoards = on => { for (const d of boards) nav.block(d.box[0], d.box[2], d.box[3], d.box[5], on); };

// 1) tempos. Métrica (a mesma do KILN/LOTA/BRUMA): do limite da zona de compra (onde as barreiras caem) até entrar na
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
const BA = meta.buy.atk, BD = meta.buy.def, SA = meta.sites.A, SB = meta.sites.B;
const routes = () => ({
  atkA: measure([sp('atk'), A], BA, SA), atkB: measure([sp('atk'), B], BA, SB),
  atkAmain: measure([sp('atk'), call('Vines'), A], BA, SA), atkAmid: measure([sp('atk'), call('Courtyard'), call('Cooperage'), A], BA, SA),
  atkBmain: measure([sp('atk'), call('Tunnel'), B], BA, SB), atkBmid: measure([sp('atk'), call('Courtyard'), call('Bottling'), B], BA, SB),
  defA: measure([sp('def'), A], BD, SA), defB: measure([sp('def'), B], BD, SB),
  rot: measure([A, B], SA, SB), rotSpawn: measure([A, sp('def'), B], SA, SB),
  atkMid: measure([sp('atk'), call('Courtyard')], BA, null), defMid: measure([sp('def'), call('Courtyard')], BD, null),
  coopA: measure([call('Cooperage'), call('Pump')], null, null), bottB: measure([call('Bottling'), call('Vats')], null, null),
});
setBoards(true); const R = routes();       // como começa cada ronda
setBoards(false); const RO = routes();     // as duas Tábuas partidas
setBoards(true);
const s = k => R[k].edge / RUN, so = k => RO[k].edge / RUN;
console.log('\n| Route | Boards shut | Boards broken |\n|---|---|---|');
for (const [k, n] of [['atkA', 'Attackers → A (shortest)'], ['atkB', 'Attackers → B (shortest)'],
  ['atkAmain', 'Attackers → A by the Vines (A Main)'], ['atkAmid', 'Attackers → A through the Cooperage'],
  ['atkBmain', 'Attackers → B by the Tunnel (B Main)'], ['atkBmid', 'Attackers → B through Bottling'],
  ['defA', 'Defenders → A'], ['defB', 'Defenders → B'], ['rot', 'A ↔ B rotation (shortest)'], ['rotSpawn', 'A ↔ B through spawn'],
  ['atkMid', 'Attackers → Courtyard (mid)'], ['defMid', 'Defenders → Courtyard (mid)'],
  ['coopA', 'Cooperage → Pump (back of A)'], ['bottB', 'Bottling → Vats (back of B)']])
  console.log(`| ${n} | ${R[k].edge.toFixed(1)} m / ${s(k).toFixed(1)} s | ${RO[k].edge.toFixed(1)} m / ${so(k).toFixed(1)} s |`);
console.log('');
ok(s('atkA') >= 8 && s('atkA') <= 13 && s('atkB') >= 8 && s('atkB') <= 13, `atacantes 8–13 s aos dois sites (${s('atkA').toFixed(1)} / ${s('atkB').toFixed(1)} s)`);
ok(Math.abs(s('atkA') - s('atkB')) <= 2, `os dois caminhos dos atacantes a menos de 2 s um do outro (${Math.abs(s('atkA') - s('atkB')).toFixed(1)} s)`);
for (const k of ['atkAmain', 'atkAmid', 'atkBmain', 'atkBmid']) ok(s(k) >= 8 && s(k) <= 14 && so(k) >= 8, `${k}: cada caminho para um site dentro de 8–14 s, também com as Tábuas partidas (${s(k).toFixed(1)} / ${so(k).toFixed(1)} s)`);
ok(s('defA') >= 2 && s('defA') <= 5.5 && s('defB') >= 2 && s('defB') <= 5.5, `defensores 2–5,5 s aos dois sites (${s('defA').toFixed(1)} / ${s('defB').toFixed(1)} s)`);
for (const k of ['A', 'B']) {
  const lead = s('atk' + k) - s('def' + k), leadO = so('atk' + k) - so('def' + k);
  ok(lead >= 3.5 && lead <= 7 && leadO >= 3.5 && leadO <= 7, `site ${k}: defensores chegam ${lead.toFixed(1)} s antes (Tábuas partidas: ${leadO.toFixed(1)} s) (3,5–7 s)`);
}
ok(s('rot') >= 7 && s('rot') <= 12, `rotação A ↔ B 7–12 s com as Tábuas fechadas (${s('rot').toFixed(1)} s)`);
ok(s('rotSpawn') >= 7 && s('rotSpawn') <= 14, `rotação segura pelo spawn 7–14 s (${s('rotSpawn').toFixed(1)} s)`);
ok(Math.abs(s('atkMid') - s('defMid')) <= 3, `Terreiro disputado: atacantes no centro aos ${s('atkMid').toFixed(1)} s, defensores aos ${s('defMid').toFixed(1)} s`);
for (const [k, n] of [['coopA', 'Tanoaria → fundo do A (Pump)'], ['bottB', 'Engarrafamento → fundo do B (Tonéis)']])
  ok(RO[k].edge < 0.75 * R[k].edge, `${n}: pelas Tábuas partidas ${RO[k].edge.toFixed(1)} m em vez de ${R[k].edge.toFixed(1)} m pela porta do canto`);

// 2) os bots chegam de qualquer callout a qualquer outro (e aos spawns), à altura do chão de cada um (Tábuas fechadas)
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
// pontos dos bots (meta.bots) em chão caminhável à altura pedida
{
  const miss = [];
  for (const [site, plan] of Object.entries(meta.bots)) for (const kind of ['entry', 'hold']) for (const q of plan[kind] || []) {
    const c = call(q[0]), x = c[0] + q[1], z = c[1] + q[2], y = q[3] || 0;
    const g = y > 0.5 ? nav.nearestAt(x, z, y) : nav.nearestOk(x, z, true);
    if (!g || Math.hypot(nav.cx(g[0]) - x, nav.cz(g[1]) - z) > 1.5 || Math.abs(nav.h(g[0], g[1]) - y) > 0.2) miss.push(`${site}.${kind} ${q[0]}`);
  }
  ok(miss.length === 0, `pontos dos bots em chão caminhável${miss.length ? ': ' + miss.join(', ') : ''}`);
}

// 3) nenhuma linha de vista de um spawn para o outro (olhos de pé, agachado e a saltar; alvo nos pés, corpo e cabeça)
const grid = (r, stp) => { const o = []; for (let x = r[0] + 0.4; x <= r[2] - 0.4; x += stp) for (let z = r[1] + 0.4; z <= r[3] - 0.4; z += stp) if (!world.blocked(x, 0.05, z, C.radius, C.standH)) o.push([x, z]); return o; };
const ea = grid(meta.buy.atk, 1.0), ed = grid(meta.buy.def, 1.0);
let seen = 0, rays = 0;
for (const a of ea) for (const eye of [C.eyeCrouch, C.eyeStand, C.eyeStand + 0.96]) for (const d of ed) for (const ty of [0.3, 1.0, 1.7]) {
  rays++; if (world.clear(a[0], eye, a[1], d[0], ty, d[1]) || world.clear(d[0], eye, d[1], a[0], ty, a[1])) seen++;
}
ok(seen === 0, `nenhuma linha de vista entre os spawns (${rays} pares testados, ${seen} livres)`);

// 4) sites alcançáveis dos dois spawns; chão para plantar; o servidor reconhece o site certo
const mt = new Match({ id: 't', world, nav, cfg, weapons, agents, mode: 'unrated', penTable: wd.pen, onEnd: () => {} });
for (const k of ['A', 'B']) {
  const r = meta.sites[k], pts2 = [];
  for (let x = r[0] + 1; x <= r[2] - 1; x += 3) for (let z = r[1] + 1; z <= r[3] - 1; z += 3) if (nav.walk(nav.gx(x), nav.gz(z)) && nav.h(nav.gx(x), nav.gz(z)) < 0.1) pts2.push([x, z]);
  let miss = 0; for (const p of pts2) for (const side of ['atk', 'def']) if (!nav.path(...sp(side), p[0], p[1])) miss++;
  let cells = 0; for (let x = r[0]; x < r[2]; x += 0.5) for (let z = r[1]; z < r[3]; z += 0.5) if (nav.walk(nav.gx(x + 0.25), nav.gz(z + 0.25))) cells++;
  const inS = pts2.every(p => mt.inSite({ x: p[0], z: p[1] }) === k);
  ok(pts2.length >= 10 && miss === 0 && inS, `site ${k}: ${pts2.length} pontos alcançáveis dos dois spawns (${miss} falhas), ${(cells * 0.25).toFixed(0)} m² de chão para plantar, Match.inSite = ${k}`);
}
ok(Math.hypot(A[0] - B[0], A[1] - B[1]) >= 45, `sites afastados (${Math.hypot(A[0] - B[0], A[1] - B[1]).toFixed(0)} m entre os centros)`);

// 5) a pergunta do mapa: as Tábuas numa partida a sério
{
  const m = new Match({ id: 't2', world: new World(map), nav: new Nav(new World(map)), cfg, weapons, agents, mode: 'unrated', penTable: wd.pen, onEnd: () => {} });
  m.nav = new Nav(m.world);
  const a = m.addPlayer({ name: 'A', team: 0 }), b = m.addPlayer({ name: 'B', team: 1 });
  for (const p of m.players.values()) p.agent = agents[0].id;
  const live = () => { m.phase = 'live'; m.phaseEnd = m.sec(9999); };
  m.startRound(); live();
  const W = m.world, D = m.doors;
  const dA = D.list.find(d => d.id === 'A');
  const bx = dA.box, cxx = (bx[0] + bx[3]) / 2, czz = (bx[2] + bx[5]) / 2;
  ok(dA.boards && dA.solid && !dA.broken && dA.p === 1, 'A Boards fechadas no início da ronda');
  ok(W.blocked(cxx, 0, czz, C.radius, C.standH), 'as Tábuas param o corpo');
  const t = W.ray(cxx - 3, 1.4, czz, 1, 0, 0, 10);
  ok(t > 2.5 && t < 3.1, `as Tábuas param os raios (bate a ${t.toFixed(2)} m)`);
  const pS = m.nav.path(cxx + 3, czz, cxx - 3, czz);
  ok(!pS || len(pS) > 12, `os bots dão a volta pela porta do canto (${pS ? len(pS).toFixed(1) + ' m' : 'sem caminho'})`);
  const put = (p, x, z) => { Object.assign(p.st, { x, y: 0, z, vx: 0, vy: 0, vz: 0, ground: true }); };
  const inp = (p, btn, yaw = 0, mx = 0, mz = 0) => p.inputs.set(m.tick + 1, { tick: m.tick + 1, mx, mz, yaw, pitch: 0, btn, slot: 0, lag: 0 });
  const idle = n => { for (let i = 0; i < n; i++) { for (const p of m.players.values()) inp(p, 0); m.update(); } };
  // USAR ao lado não abre (não há interruptor)
  put(a, cxx - 1.0, czz); put(b, cxx + 3, czz);
  inp(a, BTN.USE); inp(b, 0); m.update(); idle(T * 2);
  ok(dA.solid && !dA.broken, 'USAR ao lado das Tábuas não as abre');
  // andar contra elas não passa
  for (let i = 0; i < T * 2; i++) { inp(a, 0, -Math.PI / 2, 0, 1); inp(b, 0); m.update(); }
  ok(a.st.x < bx[0] + 0.01, `não se atravessam a andar (x=${a.st.x.toFixed(2)}, tábuas em ${bx[0]})`);
  // tiros de Vandal: param as balas (quem está atrás não leva dano) até partirem; depois passam
  const van = weapons.find(w => w && w.key === 'vanguard');
  put(a, cxx - 4, czz); put(b, cxx + 3, czz);
  Object.assign(a.st, { slot: 0 }); a.st.inv[0] = van.id; a.st.ammo[0] = van.mag; a.st.res[0] = van.reserve;
  b.hp = 100; b.armor = 0;
  let ticks = 0, hpWhileShut = 100;
  while (!dA.broken && ticks < T * 6) { inp(a, BTN.FIRE, -Math.PI / 2); inp(b, 0); m.update(); ticks++; if (!dA.broken) hpWhileShut = Math.min(hpWhileShut, b.hp); }
  const used = van.mag - a.st.ammo[0];
  ok(dA.broken && !dA.solid, `partem-se com ${used} balas de Vandal em ${(ticks / T).toFixed(2)} s`);
  ok(hpWhileShut === 100, `enquanto estão de pé as balas não passam (vida de quem está atrás: ${hpWhileShut})`);
  ok(used >= 8 && used <= 20, `partir custa meio carregador (${used} de ${van.mag})`);
  ok(!W.blocked(cxx, 0, czz, C.radius, C.standH) && W.ray(cxx - 3, 1.4, czz, 1, 0, 0, 10) > 4, 'partidas deixam passar o corpo e as balas');
  const pO = m.nav.path(cxx + 3, czz, cxx - 3, czz);
  ok(pO && len(pO) < 8, `os bots passam pela abertura (${pO ? len(pO).toFixed(1) : '-'} m)`);
  // faca: a outra parede (B) também se parte à facada
  const dB = D.list.find(d => d.id === 'B'), bb = dB.box, bxc = (bb[0] + bb[3]) / 2, bzc = (bb[2] + bb[5]) / 2;
  const knife = weapons.find(w => w && w.cls === 'melee');
  put(a, bxc + 0.9, bzc); a.st.slot = 2; a.st.inv[2] = knife.id;
  let stabs = 0;
  for (let i = 0; i < T * 12 && !dB.broken; i++) { inp(a, BTN.FIRE, Math.PI / 2); inp(b, 0); m.update(); stabs = i; }
  ok(dB.broken, `B Boards partem-se à facada (${(stabs / T).toFixed(1)} s)`);
  // nova ronda: tudo fechado de novo e a grelha dos bots outra vez bloqueada
  m.startRound(); live();
  ok(dA.solid && !dA.broken && dA.hp === dA.hp0 && dB.solid && !dB.broken, 'nova ronda: as duas Tábuas inteiras e fechadas');
  const pAgain = m.nav.path(cxx + 3, czz, cxx - 3, czz);
  ok(!pAgain || len(pAgain) > 12, 'grelha dos bots fechada outra vez');
  const w = { b: [], u8(v) { this.b.push(v); return this; } };
  D.write(w);
  ok(w.b.length === 7 && (w.b[2] & 1) && (w.b[5] & 1), `snapshot: as duas sólidas (${w.b.join(',')})`);
}

// 6) o muro do cais (1,5 m) não se salta e o rio não tem chão
{
  const ctx = { world, cfg, weapons, seed: 1, pid: 1, events: [] };
  let maxZ = -1e9;
  for (const x of [-15, 0, 15]) {
    const st = newState(); st.x = mX(x); st.z = mZ(45.5); st.y = 0; st.ground = true; st.inv = [-1, 1, 0];
    for (let k = 0; k < T * 3; k++) step(st, { mx: 0, mz: 1, yaw: Math.PI, pitch: 0, btn: (k % 40 < 2 ? BTN.JUMP : 0) | (k > T ? BTN.CROUCH : 0), slot: 1 }, ctx);
    maxZ = Math.max(maxZ, st.z);
  }
  ok(maxZ < mZ(47) + 0.1, `o muro do cais não se salta (z máximo ${maxZ.toFixed(2)}, muro em ${mZ(47).toFixed(2)})`);
  let wet = 0;
  for (let x = -21; x < 21; x += 1) for (let z = 48; z < 57; z += 1) if (nav.walk(nav.gx(mX(x)), nav.gz(mZ(z)))) wet++;
  ok(wet === 0 && typeof meta.sea === 'number', `o rio (a ${meta.sea} m) não tem chão: os bots nunca vão lá (${wet} células)`);
}

console.log(fails ? `\n${fails} FALHAS` : '\ntudo OK');
process.exit(fails ? 1 : 0);
