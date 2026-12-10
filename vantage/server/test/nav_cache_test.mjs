// Cache dos caminhos dos bots (nav.mjs): o mesmo resultado que o A* sem cache, para 600 pedidos em cada mapa;
// mexer no caminho devolvido não estraga a cache; fechar uma porta (nav.block) esvazia-a.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
const here = path.dirname(fileURLToPath(import.meta.url));
let bad = 0;
for (const f of ['map_lumen.json', 'map_kiln.json', 'map_lota.json', 'map_bruma.json', 'map_adega.json', 'map_salina.json']) {
  const map = JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f)));
  const w = new World(map); const a = new Nav(w), b = new Nav(w);
  const [x0, z0, x1, z1] = map.meta.bounds; let seed = 7; const r = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const qs = []; for (let i = 0; i < 300; i++) qs.push([x0 + r() * (x1 - x0), z0 + r() * (z1 - z0), x0 + r() * (x1 - x0), z0 + r() * (z1 - z0), r() < 0.2 ? 2.8 : 0]);
  let diff = 0, hits = 0;
  for (const q of qs.concat(qs)) { const n0 = a.cache ? a.cache.size : 0; b.cache = null; const p1 = a.path(...q), p2 = b.path(...q); if ((a.cache ? a.cache.size : 0) === n0) hits++; if (JSON.stringify(p1) !== JSON.stringify(p2)) diff++; }
  const q0 = qs.find(q => a.path(...q));
  const p = a.path(...q0); p[0][0] = 999; if (a.path(...q0)[0][0] === 999) diff++;
  a.block(x0, z0, x0 + 1, z0 + 1, true); if (a.cache !== null) diff++;
  console.log(f, 'diferenças', diff, 'acertos na cache', hits);
  if (diff || hits < 300) bad++;
}
console.log(bad ? 'NAV CACHE FALHOU' : 'NAV CACHE OK');
process.exit(bad ? 1 : 0);
