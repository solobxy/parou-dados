// Alturas do LUMEN (meta.heights: a escadaria da igreja no A, «Steps», e o cais de carga no B, «Dock»): sobe-se a pé
// pela escada e desce-se outra vez, a grelha dos bots vê o chão lá em cima e chega lá pela escada, e lá de cima não se
// vê nenhum dos spawns. O cais só tem escada do lado dos defensores (Loading Bay): do site não se sobe a saltar.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { mapScale } from './map_scale.mjs';
import { Nav } from '../nav.mjs';
import { newState, step, BTN } from '../sim.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const data = p => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', p), 'utf8'));
const cfg = data('config.json'), map = data('map_lumen.json');
const weapons = []; for (const w of data('weapons.json').list) weapons[w.id] = w;
const world = new World(map), nav = new Nav(world);
const C = cfg.move, T = cfg.tick;
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

const meta = map.meta;
// posições da planta original (geradores) convertidas para o mapa encolhido (tools/map_scale.py)
const { X: mX, Z: mZ, P: mP, D: mD } = mapScale(meta);
const H = Object.fromEntries((meta.heights || []).map(h => [h.id, h]));
ok(!!H.Steps && !!H.Dock, `alturas no mapa: ${Object.keys(H).join(', ')}`);

// pé de cada escada e para onde se sobe (yaw: frente = (-sin, -cos))
const STAIRS = {
  Steps: { x: mX(-39.5), z: mZ(-43.5), yaw: Math.PI / 2 },     // do site, sobe para oeste
  Dock: { x: mX(50), z: mZ(-53.2), yaw: Math.PI },             // da Loading Bay, sobe para sul
};
const ctx = () => ({ world, cfg, weapons, seed: 1, pid: 1, events: [] });
const newSt = (x, z) => { const st = newState(); st.x = x; st.z = z; st.y = 0; st.ground = true; st.inv = [weapons.findIndex(w => w && w.key === 'vanguard'), 1, 0]; return st; };

for (const [id, s] of Object.entries(STAIRS)) {
  const h = H[id]; if (!h) continue;
  const [x0, , z0, x1, top, z1] = h.box;
  // 1) a pé: sobe a escada até ao deck e volta a descer
  const st = newSt(s.x, s.z), c = ctx();
  for (let k = 0; k < T * 1.5; k++) step(st, { mx: 0, mz: 1, yaw: s.yaw, pitch: 0, btn: 0, slot: 0 }, c);
  const on = st.x > x0 && st.x < x1 && st.z > z0 && st.z < z1;
  ok(on && Math.abs(st.y - top) < 0.02 && st.ground, `${id}: sobe-se a pé (fica em ${st.x.toFixed(2)}, ${st.y.toFixed(2)}, ${st.z.toFixed(2)})`);
  for (let k = 0; k < T * 2; k++) step(st, { mx: 0, mz: 1, yaw: s.yaw + Math.PI, pitch: 0, btn: 0, slot: 0 }, c);
  ok(st.y < 0.05 && st.ground, `${id}: desce-se pela escada (y ${st.y.toFixed(2)})`);

  // 2) grelha dos bots: o deck é chão caminhável à altura certa e liga-se ao chão pela escada
  const g = nav.nearestAt((x0 + x1) / 2, (z0 + z1) / 2, top);
  ok(!!g && Math.abs(nav.h(g[0], g[1]) - top) < 0.2, `${id}: chão da grelha no deck a ${g ? nav.h(g[0], g[1]) : '-'} m`);
  const p = g && nav.path(s.x, s.z, nav.cx(g[0]), nav.cz(g[1]), top);
  ok(!!p && Math.abs(p[p.length - 1][1] - top) < 0.2, `${id}: a grelha dos bots chega ao deck pela escada`);

  // 3) de cima (de pé e agachado, em qualquer ponto do deck) não se vê nenhum ponto dos dois spawns
  const targets = [];
  for (const k in meta.buy) { const b = meta.buy[k]; for (let tx = b[0]; tx <= b[2]; tx += 1) for (let tz = b[1]; tz <= b[3]; tz += 1) for (const ty of [0.3, 1.0, 1.7]) targets.push([tx, ty, tz]); }
  let seen = 0, rays = 0;
  for (let x = x0 + 0.35; x <= x1 - 0.35; x += 0.5) for (let z = z0 + 0.35; z <= z1 - 0.35; z += 0.5) for (const eye of [C.eyeStand, C.eyeCrouch]) {
    if (world.blocked(x, top, z, C.radius, eye)) continue;
    for (const t of targets) { rays++; if (world.clear(x, top + eye, z, t[0], t[1], t[2])) seen++; }
  }
  ok(seen === 0, `${id}: não se vê nenhum spawn lá de cima (${seen}/${rays} raios)`);
}

// 4) o cais não se sobe do site: a saltar (e agachado no ar) contra a beira, de vários pontos, fica-se no chão
{
  const [x0, , z0, , top, z1] = H.Dock.box;
  let best = 0;
  for (let z = z0 + 2; z < z1 - 2; z += 2) {
    const st = newSt(x0 - 1.5, z), c = ctx();
    for (let k = 0; k < T * 2; k++) step(st, { mx: 0, mz: 1, yaw: -Math.PI / 2, pitch: 0, btn: (k % 30 < 2 ? BTN.JUMP : 0) | (k % 30 > 4 ? BTN.CROUCH : 0), slot: 0 }, c);
    best = Math.max(best, st.ground ? st.y : 0);
  }
  ok(best < top - 0.5, `do site não se sobe ao cais a saltar (altura máxima no chão ${best.toFixed(2)} m, cais a ${top} m)`);
}

console.log(fails ? `\n${fails} FALHAS` : '\ntudo OK');
process.exit(fails ? 1 : 0);
