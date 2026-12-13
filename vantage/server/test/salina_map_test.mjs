// Mapa SALINA (tools/gen_map_salina.py): tempos dos caminhos dentro dos alvos de docs/map_design.md; os bots chegam de
// qualquer callout a qualquer outro, em cima e em baixo; nenhuma linha de vista de um spawn para o outro; os dois sites
// alcançáveis dos dois spawns e plantáveis (o B no fundo da cratera); a pergunta do mapa (saltar da borda para as
// salinas é mais rápido mas não tem volta): as beiras não se sobem a saltar nem agachado, salta-se sem dano e sem
// ficar preso, os bots saltam quando é mais curto e só voltam a subir pelas Escadas do Sal ou pela rampa do Corte.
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
const cfg = data('config.json'), map = data('map_salina.json');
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

ok((cfg.maps || []).includes('map_salina.json'), 'config.json: SALINA na rotação de mapas (' + (cfg.maps || []).join(', ') + ')');
ok(typeof meta.hook === 'string' && meta.hook.length > 40, 'meta.hook: a pergunta de desenho do mapa está escrita');
const PAN = meta.pan;
ok(typeof PAN === 'number' && PAN <= -2.5, `fundo da cratera a ${PAN} m (2,5 m ou mais abaixo da borda)`);

const len = p => { let d = 0; for (let i = 1; i < p.length; i++) d += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1], p[i][2] - p[i - 1][2]); return d; };
const ctr = r => [(r[0] + r[2]) / 2, (r[1] + r[3]) / 2];
const sp = k => [meta.spawns[k][4][0], meta.spawns[k][4][2]];
const call = n => { const c = meta.callouts.find(c => c[0] === n); if (!c) throw new Error('callout ' + n); return [c[1], c[2]]; };
const A = ctr(meta.sites.A), B = ctr(meta.sites.B);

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
const R = {
  atkA: measure([sp('atk'), A], BA, SA), atkB: measure([sp('atk'), B], BA, SB),
  atkAmain: measure([sp('atk'), call('Dunes'), A], BA, SA), atkAmid: measure([sp('atk'), call('West Drop'), call('Salt Stairs'), A], BA, SA),
  atkBmain: measure([sp('atk'), call('Salt Road'), B], BA, SB), atkBmid: measure([sp('atk'), call('East Drop'), call('South Pans'), B], BA, SB),
  atkBwest: measure([sp('atk'), call('West Drop'), call('South Pans'), B], BA, SB),
  defA: measure([sp('def'), A], BD, SA), defB: measure([sp('def'), B], BD, SB),
  rot: measure([A, B], SA, SB), rotSpawn: measure([A, sp('def'), B], SA, SB),
  atkMid: measure([sp('atk'), call('Brine')], BA, null), defMid: measure([sp('def'), call('Brine')], BD, null),
  down: measure([call('West Drop'), call('Brine')], null, null), up: measure([call('Brine'), call('West Drop')], null, null),
};
const s = k => R[k].edge / RUN;
console.log('\n| Route | Distance | Time |\n|---|---|---|');
for (const [k, n] of [['atkA', 'Attackers → A (shortest)'], ['atkB', 'Attackers → B (shortest)'],
  ['atkAmain', 'Attackers → A by the Dunes (A Main)'], ['atkAmid', 'Attackers → A dropping at West Drop and up the Salt Stairs'],
  ['atkBmain', 'Attackers → B by the Salt Road (B Main, B Ramp)'], ['atkBmid', 'Attackers → B dropping at East Drop'],
  ['atkBwest', 'Attackers → B dropping at West Drop, through the Brine'],
  ['defA', 'Defenders → A'], ['defB', 'Defenders → B'], ['rot', 'A ↔ B rotation (shortest)'], ['rotSpawn', 'A ↔ B through spawn'],
  ['atkMid', 'Attackers → Brine (mid)'], ['defMid', 'Defenders → Brine (mid)'],
  ['down', 'West Drop → Brine (drop)'], ['up', 'Brine → West Drop (the way back)']])
  console.log(`| ${n} | ${R[k].edge.toFixed(1)} m | ${s(k).toFixed(1)} s |`);
console.log('');
ok(s('atkA') >= 8 && s('atkA') <= 13 && s('atkB') >= 8 && s('atkB') <= 13, `atacantes 8–13 s aos dois sites (${s('atkA').toFixed(1)} / ${s('atkB').toFixed(1)} s)`);
ok(Math.abs(s('atkA') - s('atkB')) <= 2, `os dois caminhos dos atacantes a menos de 2 s um do outro (${Math.abs(s('atkA') - s('atkB')).toFixed(1)} s)`);
for (const k of ['atkAmain', 'atkAmid', 'atkBmain', 'atkBmid', 'atkBwest']) ok(s(k) >= 8 && s(k) <= 14, `${k}: cada caminho para um site dentro de 8–14 s (${s(k).toFixed(1)} s)`);
ok(s('defA') >= 2 && s('defA') <= 6.5 && s('defB') >= 2 && s('defB') <= 6.5, `defensores 2–6,5 s aos dois sites (${s('defA').toFixed(1)} / ${s('defB').toFixed(1)} s)`);
for (const k of ['A', 'B']) {
  const lead = s('atk' + k) - s('def' + k);
  ok(lead >= 3.5 && lead <= 7, `site ${k}: defensores chegam ${lead.toFixed(1)} s antes dos atacantes (3,5–7 s)`);
}
ok(s('rot') >= 7 && s('rot') <= 12, `rotação A ↔ B 7–12 s (${s('rot').toFixed(1)} s)`);
ok(s('rotSpawn') >= 7 && s('rotSpawn') <= 14, `rotação segura pelo spawn 7–14 s (${s('rotSpawn').toFixed(1)} s)`);
ok(Math.abs(s('atkMid') - s('defMid')) <= 3, `Brine disputado: atacantes aos ${s('atkMid').toFixed(1)} s, defensores aos ${s('defMid').toFixed(1)} s`);
ok(s('atkBmain') - Math.min(s('atkBmid'), s('atkBwest')) >= 0.75, `saltar poupa tempo: para o B ${Math.min(s('atkBmid'), s('atkBwest')).toFixed(1)} s a saltar contra ${s('atkBmain').toFixed(1)} s pela volta de cima (Salt Road)`);
ok(R.up.full > 3 * R.down.full, `não há volta: West Drop → Brine ${R.down.full.toFixed(1)} m a saltar, de volta ${R.up.full.toFixed(1)} m (pelo A ou pelo B)`);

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
    const g = nav.nearestOk(x, z, true);
    if (!g || Math.hypot(nav.cx(g[0]) - x, nav.cz(g[1]) - z) > 1.5 || (q[0] !== 'B Ramp' && Math.abs(nav.h(g[0], g[1]) - y) > 0.2)) miss.push(`${site}.${kind} ${q[0]}`);
  }
  ok(miss.length === 0 && meta.siteY && meta.siteY.B === PAN, `pontos dos bots em chão caminhável, à altura dada (e meta.siteY com o B no fundo)${miss.length ? ': ' + miss.join(', ') : ''}`);
}

// 3) nenhuma linha de vista de um spawn para o outro (olhos de pé, agachado e a saltar; alvo nos pés, corpo e cabeça)
const grid = (r, stp) => { const o = []; for (let x = r[0] + 0.4; x <= r[2] - 0.4; x += stp) for (let z = r[1] + 0.4; z <= r[3] - 0.4; z += stp) if (!world.blocked(x, 0.05, z, C.radius, C.standH)) o.push([x, z]); return o; };
const ea = grid(meta.buy.atk, 1.0), ed = grid(meta.buy.def, 1.0);
let seen = 0, rays = 0;
for (const a of ea) for (const eye of [C.eyeCrouch, C.eyeStand, C.eyeStand + 0.96]) for (const d of ed) for (const ty of [0.3, 1.0, 1.7]) {
  rays++; if (world.clear(a[0], eye, a[1], d[0], ty, d[1]) || world.clear(d[0], eye, d[1], a[0], ty, a[1])) seen++;
}
ok(seen === 0, `nenhuma linha de vista entre os spawns (${rays} pares testados, ${seen} livres)`);

// 4) sites alcançáveis dos dois spawns, chão para plantar à altura do site; o servidor reconhece o site certo
const mt = new Match({ id: 't', world, nav, cfg, weapons, agents, mode: 'unrated', penTable: wd.pen, onEnd: () => {} });
for (const [k, lvl] of [['A', 0], ['B', PAN]]) {
  const r = meta.sites[k], pts2 = [];
  for (let x = r[0] + 1; x <= r[2] - 1; x += 3) for (let z = r[1] + 1; z <= r[3] - 1; z += 3) if (nav.walk(nav.gx(x), nav.gz(z)) && Math.abs(nav.h(nav.gx(x), nav.gz(z)) - lvl) < 0.15) pts2.push([x, z]);
  let miss = 0; for (const p of pts2) for (const side of ['atk', 'def']) if (!nav.path(...sp(side), p[0], p[1])) miss++;
  let cells = 0; for (let x = r[0]; x < r[2]; x += 0.5) for (let z = r[1]; z < r[3]; z += 0.5) if (nav.walk(nav.gx(x + 0.25), nav.gz(z + 0.25)) && Math.abs(nav.h(nav.gx(x + 0.25), nav.gz(z + 0.25)) - lvl) < 0.15) cells++;
  const inS = pts2.every(p => mt.inSite({ x: p[0], z: p[1] }) === k);
  ok(pts2.length >= 10 && miss === 0 && inS, `site ${k} (a ${lvl} m): ${pts2.length} pontos alcançáveis dos dois spawns (${miss} falhas), ${(cells * 0.25).toFixed(0)} m² de chão para plantar, Match.inSite = ${k}`);
}
ok(Math.hypot(A[0] - B[0], A[1] - B[1]) >= 45, `sites afastados (${Math.hypot(A[0] - B[0], A[1] - B[1]).toFixed(0)} m entre os centros)`);

// 5) a pergunta do mapa: as beiras da cratera. Salta-se de cima para baixo sem dano; de baixo não se sobe (a andar, a
// saltar, agachado) em nenhum ponto das beiras; os bots descem a saltar e sobem só pelas escadas/rampa.
{
  const ctx = { world, cfg, weapons, seed: 1, pid: 1, events: [] };
  // beiras: células da borda (0 m) com uma célula do fundo ao lado; uma amostra a cada 4 m
  const edges = [];
  for (let gz = 1; gz < nav.d - 1; gz++) for (let gx = 1; gx < nav.w - 1; gx++) {
    const h = nav.floor[gz * nav.w + gx];
    if (!(Math.abs(h) < 0.05)) continue;
    for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const g = nav.floor[(gz + dz * 2) * nav.w + gx + dx * 2];
      const g1 = nav.floor[(gz + dz) * nav.w + gx + dx];
      if (Math.abs(g - PAN) < 0.15 && g1 < 0.05 && nav.walk(gx + dx * 3, gz + dz * 3)) { edges.push([nav.cx(gx), nav.cz(gz), dx, dz]); break; }
    }
  }
  const sample = edges.filter((e, i) => i % 4 === 0);
  let climbed = 0, maxY = -9, dropped = 0;
  for (const [ex, ez, dx, dz] of sample) {
    // de baixo: encostado à beira, a andar para ela com saltos (de pé e agachado)
    const yaw = Math.atan2(-dx, -dz) + Math.PI;     // virado para a beira (para -d)
    const st = newState(); st.x = ex + dx * 2.2; st.z = ez + dz * 2.2; st.y = PAN; st.ground = true; st.inv = [-1, 1, 0];
    let top = -9;
    for (let k = 0; k < T * 3; k++) { step(st, { mx: 0, mz: 1, yaw, pitch: 0, btn: (k % 30 < 2 ? BTN.JUMP : 0) | (k > T * 1.5 ? BTN.CROUCH : 0), slot: 1 }, ctx); top = Math.max(top, st.y); }
    maxY = Math.max(maxY, top);
    if (st.y > PAN + 1.5) climbed++;
    // de cima: anda para fora da beira e cai no fundo
    const s2 = newState(); s2.x = ex - dx * 1.0; s2.z = ez - dz * 1.0; s2.y = 0; s2.ground = true; s2.inv = [-1, 1, 0];
    for (let k = 0; k < T * 2; k++) step(s2, { mx: 0, mz: 1, yaw: yaw + Math.PI, pitch: 0, btn: 0, slot: 1 }, ctx);
    if (Math.abs(s2.y - PAN) < 0.15 && s2.ground) dropped++;
  }
  ok(sample.length >= 20 && climbed === 0, `as beiras não se sobem de baixo: ${sample.length} pontos, ${climbed} subidas (os pés chegam no máximo a ${maxY.toFixed(2)} m, a beira está a 0 m)`);
  ok(dropped >= sample.length * 0.8, `de cima salta-se para o fundo: ${dropped} de ${sample.length} pontos`);
  // os bots: do West Drop para o Brine descem a saltar (caminho direto); de volta só pelas Escadas do Sal (pelo A)
  const pd = nav.path(...call('West Drop'), ...call('Brine')), pu = nav.path(...call('Brine'), ...call('West Drop'));
  // de volta, o caminho passa por um dos sites (sobe pelas Escadas do Sal para o A ou pela rampa do B): não há atalho
  const dense = p => { const o = []; for (let i = 1; i < p.length; i++) for (let f = 0; f < 1; f += 0.05) o.push([0, 2].map(c => p[i - 1][c] + (p[i][c] - p[i - 1][c]) * f)); return o; };
  const inSiteArea = q => (q[0] >= mX(-66) && q[0] <= mX(-34) && q[1] >= mZ(-58) && q[1] <= mZ(-26)) || (q[0] >= mX(42) && q[0] <= mX(50) && q[1] >= mZ(-38) && q[1] <= mZ(-32));
  ok(pd && pu && len(pd) < 25 && len(pu) > mD(120) && dense(pu).some(inSiteArea), `bots: descem a saltar (${len(pd).toFixed(1)} m) e só voltam para cima através do A ou da rampa do B (${len(pu).toFixed(1)} m)`);
  // os parapeitos (1,5 m) do Miradouro e da estação não se saltam
  let over = 0;
  for (const [x, z, yaw] of [[20, -6.5, 0], [10, -6.5, 0], [20, -49.4, Math.PI]]) {
    const st = newState(); st.x = mX(x); st.z = mZ(z); st.y = 0; st.ground = true; st.inv = [-1, 1, 0];
    for (let k = 0; k < T * 3; k++) step(st, { mx: 0, mz: 1, yaw, pitch: 0, btn: (k % 30 < 2 ? BTN.JUMP : 0) | (k % 30 > 5 && k % 30 < 20 ? BTN.CROUCH : 0), slot: 1 }, ctx);
    if (st.y < -1) over++;
  }
  ok(over === 0, `os parapeitos de 1,5 m não se saltam (a saltar e agachar contra elas em 3 sítios: ${over} passaram)`);
}

// 6) plantar no B, no fundo da cratera: o servidor deixa plantar lá e a spike fica no chão do fundo
{
  const m = new Match({ id: 't3', world, nav, cfg, weapons, agents, mode: 'unrated', penTable: wd.pen, onEnd: () => {} });
  const a = m.addPlayer({ name: 'A', team: 0 }); m.addPlayer({ name: 'B', team: 1 });
  for (const p of m.players.values()) p.agent = agents[0].id;
  m.startRound(); m.phase = 'live'; m.phaseEnd = m.sec(9999);
  const atk = [...m.players.values()].find(p => p.team === m.atk);
  m.spike.carrier = atk.pid; m.spike.state = 'carried';
  Object.assign(atk.st, { x: B[0], y: PAN, z: B[1] + 2, vx: 0, vy: 0, vz: 0, ground: true });
  for (let i = 0; i < T * 5; i++) { atk.inputs.set(m.tick + 1, { tick: m.tick + 1, mx: 0, mz: 0, yaw: 0, pitch: 0, btn: BTN.USE, slot: 3, lag: 0 }); m.update(); if (m.spike.state === 'planted') break; }
  ok(m.spike.state === 'planted' && m.spike.site === 'B' && Math.abs(m.spike.y - PAN) < 0.3, `planta-se no B, no fundo (estado ${m.spike.state}, site ${m.spike.site}, y ${m.spike.y != null ? m.spike.y.toFixed(2) : '-'})`);
}

console.log(fails ? `\n${fails} FALHAS` : '\ntudo OK');
process.exit(fails ? 1 : 0);
