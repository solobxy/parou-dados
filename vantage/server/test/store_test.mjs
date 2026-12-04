// Loja: uma coleção nova (campo "new") fica em destaque nos 14 dias a seguir ao lançamento; antes e depois volta a
// rotação semanal. Uso: node test/store_test.mjs
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { Profiles } from '../profiles.mjs';
const skins = JSON.parse(fs.readFileSync(new URL('../../game/data/skins.json', import.meta.url)));
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'store-'));
const pr = new Profiles(dir, skins);
const fresh = skins.collections.find(c => c.new);
if (!fresh) { console.log('LOJA FALHOU: nenhuma coleção nova'); process.exit(1); }
const p = { prism: 5000, owned: [] };
const RealDate = Date; let fails = 0;
function at(iso) { global.Date = class extends RealDate { constructor(...a) { super(...(a.length ? a : [iso])); } static now() { return new RealDate(iso).getTime(); } }; }
const day0 = new RealDate(fresh.new + 'T12:00:00Z');
for (const [d, want] of [[0, true], [7, true], [13, true], [14, false], [-1, false]]) {
  at(new RealDate(day0.getTime() + d * 86400000).toISOString());
  const sf = pr.storefront(p);
  const ok = (sf.featured.col === fresh.key) === want && sf.featured.endsIn > 0 && sf.featured.items.length === fresh.weapons.length || (!want && sf.featured.col !== fresh.key);
  if (!ok) { fails++; console.log('falhou dia', d, sf.featured.col, sf.featured.endsIn); }
}
global.Date = RealDate;
// compra do pacote da coleção nova no 1.º dia
at(day0.toISOString());
const r = pr.purchase(p, 'bundle');
global.Date = RealDate;
if (!r.ok || !p.owned.includes(fresh.key + ':' + fresh.weapons[0])) { fails++; console.log('compra falhou', r); }
console.log(fails ? 'LOJA FALHOU' : 'LOJA OK');
process.exit(fails ? 1 : 0);
