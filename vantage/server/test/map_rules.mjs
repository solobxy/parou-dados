// Análise de geometria das retomas em todos os mapas (sem bots), para acompanhar docs/map_design.md «Balance».
// Só a regra 3 é verificação; 1 e 2 são informação (não previram sozinhas os resultados dos bots, ver o documento):
// 1) por quantas entradas chegam as retomas: os caminhos mais curtos dos defensores até ao centro de cada site (do
//    spawn e de cada outro site), 12 m antes da zona de plantar, agrupados a 6 m.
//    Mostra-se também quantos metros dos últimos 25 m antes de entrar ficam à vista de quem segura a spike (só
//    informação: não previu os resultados dos bots).
// 2) plantas seguras e abertas: fração do chão da zona de plantar escondida de todas as entradas das retomas e à vista
//    de alguma (só informação).
// 3) sem ângulos de sentido único: world.clear é simétrico e os olhos são à mesma altura para todos; verifica-se com
//    raios ao calhas entre olhos de pé que A vê B se e só se B vê A (a única assimetria é agachado contra de pé, de
//    propósito nas sebes do BRUMA).
// Uso: node test/map_rules_test.mjs [mapa.json ...]   (sem argumentos: os mapas da rotação em config.json)
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(f.startsWith('/') ? f : path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json');
const C = cfg.move;
const files = process.argv.slice(2).length ? process.argv.slice(2) : cfg.maps;
// limites (calibrados com os mapas medidos com bots, ver docs/map_design.md; nota C até haver jogadores)
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };
const out = {};

for (const f of files) {
  const map = J(f), meta = map.meta, world = new World(map), nav = new Nav(world);
  const sites = Object.keys(meta.sites);
  const sy = k => (meta.siteY || {})[k] || 0;
  const ctr = k => { const r = meta.sites[k]; return [(r[0] + r[2]) / 2, (r[1] + r[3]) / 2]; };
  const inR = (x, z, r, pad = 0) => x >= r[0] - pad && x <= r[2] + pad && z >= r[1] - pad && z <= r[3] + pad;
  const floorAt = (x, z) => { const g = nav.nearestOk(x, z); return g && Math.hypot(nav.cx(g[0]) - x, nav.cz(g[1]) - z) < 0.8 ? nav.h(g[0], g[1]) : null; };
  const res = out[meta.name] = {};
  console.log(`\n== ${meta.name}`);
  for (const k of sites) {
    const r = meta.sites[k], c = ctr(k), lvl = sy(k);
    // quem segura a spike: pontos com chão a 3 m uns dos outros até 6 m do centro
    const watch = [];
    for (let dx = -6; dx <= 6; dx += 3) for (let dz = -6; dz <= 6; dz += 3) {
      if (Math.hypot(dx, dz) > 6.01) continue;
      const y = floorAt(c[0] + dx, c[1] + dz); if (y === null || world.blocked(c[0] + dx, y + 0.05, c[1] + dz, C.radius, C.standH)) continue;
      watch.push([c[0] + dx, y + C.eyeStand, c[1] + dz]);
    }
    const seen = (x, y, z) => watch.some(w => world.clear(w[0], w[1], w[2], x, y + 1.1, z) || world.clear(w[0], w[1], w[2], x, y + 1.5, z));
    // de onde vêm as retomas: spawn dos defensores e os outros sites
    const from = [['def spawn', meta.spawns.def[4][0], meta.spawns.def[4][2]], ...sites.filter(o => o !== k).map(o => ['site ' + o, ...ctr(o)])];
    const rs = [];
    const entries = [];
    for (const [name, x, z] of from) {
      const p = nav.path(x, z, c[0], c[1], lvl);
      if (!p) { rs.push({ name, run: NaN, vis: NaN }); continue; }
      // caminho denso a 0,25 m
      const d = [];
      for (let i = 1; i < p.length; i++) { const n = Math.max(1, Math.ceil(Math.hypot(p[i][0] - p[i - 1][0], p[i][2] - p[i - 1][2]) / 0.25)); for (let q = 0; q < n; q++) d.push([0, 1, 2].map(j => p[i - 1][j] + (p[i][j] - p[i - 1][j]) * q / n)); }
      const e = d.findIndex(q => inR(q[0], q[2], r));
      if (e < 0) { rs.push({ name, run: NaN, vis: NaN }); continue; }
      entries.push(d[Math.max(0, e - 48)]);     // 12 m antes de entrar na zona de plantar: a «entrada» desta retoma
      let vis = 0, run = 0, best = 0, acc = 0;
      for (let i = e - 1; i > 0 && acc < 25; i--) {
        const s = Math.hypot(d[i + 1][0] - d[i][0], d[i + 1][2] - d[i][2]); acc += s;
        if (seen(d[i][0], d[i][1], d[i][2])) { vis += s; run += s; best = Math.max(best, run); } else run = 0;
      }
      rs.push({ name, run: +best.toFixed(1), vis: +vis.toFixed(1) });
    }
    // plantas: chão da zona de plantar (grelha de 1 m) escondido de todas as entradas / à vista de alguma
    let safe = 0, open = 0, n = 0;
    for (let x = r[0] + 0.5; x < r[2]; x += 1) for (let z = r[1] + 0.5; z < r[3]; z += 1) {
      const y = floorAt(x, z); if (y === null || Math.abs(y - lvl) > 0.3 || world.blocked(x, y + 0.05, z, C.radius, C.standH)) continue;
      n++;
      const v = entries.some(q => world.clear(q[0], q[1] + C.eyeStand, q[2], x, y + 0.3, z));
      if (v) open++; else safe++;
    }
    res[k] = { retake: rs, safe: +(safe / n).toFixed(2), open: +(open / n).toFixed(2) };
    // entradas distintas (a mais de 6 m umas das outras)
    const dist = [];
    for (const q of entries) if (!dist.some(d => Math.hypot(d[0] - q[0], d[2] - q[2]) < 6)) dist.push(q);
    console.log(`INFO  site ${k}: retomas por ${dist.length} entradas (${dist.map(q => q[0].toFixed(0) + ',' + q[2].toFixed(0)).join(' / ')})`);
    console.log(`      à vista de quem segura a spike nos últimos 25 m: ${rs.map(q => q.name + ' ' + q.vis + ' m').join(', ')}; plantas seguras ${(100 * safe / n).toFixed(0)}%, abertas ${(100 * open / n).toFixed(0)}% (${n} m²)`);
  }
  // 3) simetria das linhas de vista entre olhos de pé
  let seed = 11; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const [x0, z0, x1, z1] = meta.bounds; let asym = 0, pairs = 0;
  const pts = []; while (pts.length < 400) { const x = x0 + rnd() * (x1 - x0), z = z0 + rnd() * (z1 - z0), y = floorAt(x, z); if (y !== null && !world.blocked(x, y + 0.05, z, C.radius, C.standH)) pts.push([x, y + C.eyeStand, z]); }
  for (let i = 0; i < pts.length; i += 2) for (let j = 1; j < pts.length; j += 2) { pairs++; const a = pts[i], b = pts[j]; if (world.clear(...a, ...b) !== world.clear(...b, ...a)) asym++; }
  ok(asym === 0, `linhas de vista simétricas entre olhos de pé (${pairs} pares, ${asym} de sentido único)`);
}
if (process.env.JSON_OUT) fs.writeFileSync(process.env.JSON_OUT, JSON.stringify(out, null, 1));
console.log(fails ? `\n${fails} FALHAS` : '\nREGRAS DOS MAPAS OK');
process.exit(fails ? 1 : 0);
