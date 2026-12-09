// Telhados visitáveis do LUMEN (meta.heights "... Roof"): sobe-se a pé pela escada, a grelha dos bots vê o telhado
// e continua a ligar os callouts todos, e lá de cima não se vê nada dos spawns que não se visse já da rua em baixo.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { newState, step } from '../sim.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const data = p => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', p), 'utf8'));
const cfg = data('config.json'), map = data('map_lumen.json');
const weapons = []; for (const w of data('weapons.json').list) weapons[w.id] = w;
const world = new World(map), nav = new Nav(world);
const C = cfg.move, T = cfg.tick;
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

const meta = map.meta;
const roofs = meta.heights.filter(h => h.id.endsWith('Roof'));
ok(roofs.length >= 2, `telhados no mapa: ${roofs.map(r => r.id).join(', ')}`);

// pé da escada de cada telhado (centro da escada, 1 m fora da fachada) e para onde se sobe (yaw: frente = (-sin, -cos))
const STAIRS = {
  'A Lobby Roof': { x: 18.4, z: -35.0, yaw: 0 },
  'Mid Roof': { x: -15.0, z: 9.0, yaw: Math.PI },
  'B Main Roof': { x: -17.5, z: 41.0, yaw: Math.PI },
};

for (const r of roofs) {
  const [x0, , z0, x1, top, z1] = r.box;
  const s = STAIRS[r.id];
  ok(!!s, `${r.id}: escada conhecida no teste`);
  if (!s) continue;
  // 1) a pé: sobe a escada até ao patamar e passa de lado para o telhado
  const st = newState(); st.x = s.x; st.z = s.z; st.y = 0; st.ground = true; st.inv = [weapons.findIndex(w => w && w.key === 'vanguard'), 1, 0];
  const ctx = { world, cfg, weapons, seed: 1, pid: 1, events: [] };
  for (let k = 0; k < T * 3; k++) step(st, { mx: 0, mz: 1, yaw: s.yaw, pitch: 0, btn: 0, slot: 0 }, ctx);
  for (let k = 0; k < T * 2; k++) step(st, { mx: 0, mz: 1, yaw: -Math.PI / 2, pitch: 0, btn: 0, slot: 0 }, ctx);
  const on = st.x > x0 && st.x < x1 && st.z > z0 && st.z < z1;
  ok(on && Math.abs(st.y - top) < 0.02 && st.ground, `${r.id}: sobe-se a pé (fica em ${st.x.toFixed(2)}, ${st.y.toFixed(2)}, ${st.z.toFixed(2)})`);
  // e desce-se para a rua outra vez (salta da beira aberta)
  for (let k = 0; k < T * 2; k++) step(st, { mx: 0, mz: 1, yaw: s.yaw + Math.PI, pitch: 0, btn: 0, slot: 0 }, ctx);
  ok(st.y < 0.05 && st.ground, `${r.id}: desce-se para a rua (y ${st.y.toFixed(2)})`);

  // 2) grelha dos bots: o telhado é chão caminhável e liga-se à rua pela escada (regras do A*: sobe 0,45, desce 3)
  const cx = (x0 + x1) / 2, cz = (z0 + z1) / 2;
  const g = nav.gz(cz) * nav.w + nav.gx(cx);
  ok(nav.ok[g] === 1 && Math.abs(nav.floor[g] - top) < 0.2, `${r.id}: chão da grelha no telhado ${nav.floor[g]}`);
  const start = nav.gz(s.z) * nav.w + nav.gx(s.x);
  const seen = new Uint8Array(nav.w * nav.d), q = [start]; seen[start] = 1;
  while (q.length) {
    const n = q.pop(), nx = n % nav.w, nz = (n / nav.w) | 0;
    for (let dz = -1; dz <= 1; dz++) for (let dx = -1; dx <= 1; dx++) {
      if (!dx && !dz) continue;
      const mx = nx + dx, mz = nz + dz;
      if (!nav.walk(mx, mz)) continue;
      const m = mz * nav.w + mx;
      if (seen[m] || nav.floor[m] - nav.floor[n] > 0.45 || nav.floor[n] - nav.floor[m] > 3) continue;
      seen[m] = 1; q.push(m);
    }
  }
  ok(seen[g] === 1, `${r.id}: a grelha dos bots chega ao telhado pela escada`);

  // 3) de cima não se vê nada dos spawns que não se visse já da rua em frente (de pé e agachado, a qualquer ponto do
  // deck): o B Main já via a saída do spawn atacante ao fundo do B Lobby; o telhado não pode acrescentar nada
  const targets = [];
  for (const k in meta.buy) {
    const b = meta.buy[k];
    for (let tx = b[0]; tx <= b[2]; tx += 1) for (let tz = b[1]; tz <= b[3]; tz += 1) for (const ty of [0.3, 1.0, 1.7]) targets.push([tx, ty, tz]);
  }
  const face = Math.abs(STAIRS[r.id].z - z0) < Math.abs(STAIRS[r.id].z - z1) ? z0 : z1, out = Math.sign(STAIRS[r.id].z - face);
  const street = new Uint8Array(targets.length);
  for (let x = x0 - 2; x <= x1 + 2; x += 0.5) for (const d of [0.5, 1.0, 1.5, 2.0, 2.5, 3.0]) {
    const z = face + out * d;
    if (world.blocked(x, 0, z, C.radius, C.standH)) continue;
    targets.forEach((t, i) => { if (!street[i] && world.clear(x, C.eyeStand, z, t[0], t[1], t[2])) street[i] = 1; });
  }
  let extra = 0, rays = 0, fromStreet = street.reduce((a, b) => a + b, 0);
  for (let x = x0 + 0.35; x <= x1 - 0.35; x += 0.5) for (let z = z0 + 0.35; z <= z1 - 0.35; z += 0.5) {
    for (const eye of [C.eyeStand, C.eyeCrouch]) {
      if (world.blocked(x, top, z, C.radius, eye)) continue;   // parapeito e chaminé
      targets.forEach((t, i) => { rays++; if (!street[i] && world.clear(x, top + eye, z, t[0], t[1], t[2])) { extra++; if (process.env.DBG) console.log("  ", x.toFixed(2), z.toFixed(2), eye, t); } });
    }
  }
  ok(extra === 0, `${r.id}: não abre linhas novas para os spawns (${extra}/${rays} raios novos; da rua já se viam ${fromStreet} pontos)`);
}

// 4) a grelha continua a ligar os spawns e os callouts todos (os telhados não tapam caminhos)
const pts = meta.callouts.filter(c => !roofs.some(r => r.id === c[0])).map(c => [c[0], c[1], c[2]]);
for (const k of ['atk', 'def']) pts.push([k + ' spawn', meta.spawns[k][4][0], meta.spawns[k][4][2]]);
let bad = [];
for (const a of pts) for (const b of [pts[pts.length - 1], pts[pts.length - 2]]) {
  if (a === b) continue;
  if (!nav.path(a[1], a[2], b[1], b[2])) bad.push(a[0] + ' -> ' + b[0]);
}
ok(bad.length === 0, `caminhos dos bots entre spawns e callouts${bad.length ? ': falham ' + bad.join(', ') : ''}`);

console.log(fails ? `\n${fails} FALHAS` : '\ntudo OK');
process.exit(fails ? 1 : 0);
