// Deslizar nas paredes: em muitos pontos do mapa, encostado a uma parede e a empurrar na diagonal, o jogador
// tem de continuar a andar ao longo dela (sem ficar «colado»). Também tenta andar paralelo a paredes com
// várias caixas seguidas (costuras), onde é comum prender.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { newState, step } from '../sim.mjs';
const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), map = J(cfg.map);
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const world = new World(map), T = cfg.tick, C = cfg.move;
const ctx = { world, cfg, weapons, seed: 1, pid: 1, events: [] };
const K = k => weapons.find(w => w && w.key === k).id;
let rnd = 12345; const rand = () => (rnd = (rnd * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
const [bx0, bz0, bx1, bz1] = map.meta.bounds;
const free = (x, y, z) => !world.blocked(x, y + 0.01, z, C.radius + 0.02, C.standH);
function spawnAt(x, z) {
  const st = newState(); st.x = x; st.y = 0; st.z = z; st.ground = true;
  st.inv = [K('vanguard'), 1, 0]; st.slot = 0; st.ammo = [25, 12, 0]; st.res = [50, 36, 0];
  return st;
}
// mundo: direção em mundo (dx,dz) -> entrada (mx,mz) para yaw 0: frente = -z, direita = +x
const inp = (dx, dz) => ({ mx: dx, mz: -dz, yaw: 0, pitch: 0, btn: 0, slot: 0 });
let tried = 0, stuck = 0; const examples = [];
for (let n = 0; n < 6000 && tried < 1500; n++) {
  const x = bx0 + rand() * (bx1 - bx0), z = bz0 + rand() * (bz1 - bz0);
  if (!free(x, 0, z) || world.blocked(x, -0.5, z, 0.05, 0.4) === false && false) continue;
  // procura a parede mais perto em 4 direções
  for (const [ax, az] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
    let d = 0; while (d < 3 && free(x + ax * d, 0, z + az * d)) d += 0.05;
    if (d >= 3 || d < 0.2) continue;
    // encostar à parede e empurrar na diagonal (45°) — tem de deslizar ao longo dela
    const st = spawnAt(x + ax * (d - 0.06), z + az * (d - 0.06));
    if (!free(st.x, 0, st.z)) continue;
    for (const side of [1, -1]) {
      const s = { ...st, inv: st.inv.slice(), ammo: st.ammo.slice(), res: st.res.slice() };
      const dx = ax * 0.7071 + (az !== 0 ? side * 0.7071 : 0), dz = az * 0.7071 + (ax !== 0 ? side * 0.7071 : 0);
      // só conta se o caminho ao longo da parede está livre por 1,5 m
      const tx = az !== 0 ? side : 0, tz = ax !== 0 ? side : 0;
      let clear = true; for (let k = 0.1; k <= 1.5; k += 0.1) if (!free(s.x + tx * k, 0, s.z + tz * k)) { clear = false; break; }
      if (!clear) continue;
      // chão contínuo (sem degraus) ao longo do caminho
      const y0 = s.y;
      tried++;
      for (let k = 0; k < Math.round(T * 0.6); k++) step(s, inp(dx, dz), ctx);
      const along = (s.x - st.x) * tx + (s.z - st.z) * tz;
      if (Math.abs(s.y - y0) < 0.05 && along < 0.6) { stuck++; if (examples.length < 8) examples.push(`(${st.x.toFixed(2)}, ${st.z.toFixed(2)}) parede ${ax},${az} lado ${side}: andou ${along.toFixed(2)} m em 0,6 s`); }
    }
  }
}
console.log(`testes ${tried}, presos ${stuck}`);
for (const e of examples) console.log('  ' + e);
console.log(stuck === 0 ? 'PAREDES OK' : 'PAREDES PRENDEM');
process.exit(stuck ? 1 : 0);
