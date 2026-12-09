// Loja e perfis. Ids de skins removidas
// (guardados no perfil de quem as tinha) são ignorados e a arma volta ao aspeto de origem. Também confirma que a
// rotação da loja (coleção nova em destaque 14 dias) continua a funcionar quando houver coleções.
// Uso: node test/store_test.mjs
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { Profiles } from '../profiles.mjs';
const skins = JSON.parse(fs.readFileSync(new URL('../../game/data/skins.json', import.meta.url)));
let fails = 0;
const ok = (c, m) => { if (!c) { fails++; console.log('falhou:', m); } };
const mk = (sk) => new Profiles(fs.mkdtempSync(path.join(os.tmpdir(), 'store-')), sk);

// 1) dados reais: as duas facas (Butterfly Midas Noir e Karambit Neon Drift) e as 4 skins de teste, uma por raridade
//    (Select Operator, Premium Phantom, Exclusive faca, Ultra Vandal); midas e synth continuam só na faca
const KEYS = skins.collections.map(c => c.key);
ok(KEYS.join() === 'midas,synth,regalia,redline,voidglass,arctic,lawbringer,shogun,abyss,ember,jade', 'coleções de skins: ' + KEYS);
ok(['arctic', 'ember', 'jade'].every(k => { const c = skins.collections.find(x => x.key === k); return c.bundle && c.weapons.length === 7 + (k === 'arctic' ? 1 : 0) && c.weapons.every(w => c.models[w]); }), 'os 3 pacotes completos (7 armas, Arctic com 8) e cada arma com modelo próprio');
ok(skins.collections.filter(c => ['midas', 'synth'].includes(c.key)).every(c => c.weapons.join() === 'edge'), 'midas e synth só na faca');
const TIERS = Object.fromEntries(skins.collections.map(c => [c.key, c.tier]));
ok(TIERS.regalia === 'ultra' && TIERS.redline === 'premium' && TIERS.voidglass === 'exclusive' && TIERS.arctic === 'select', 'raridades das 4 de teste: ' + JSON.stringify(TIERS));
const ALL = new Set(skins.collections.flatMap(c => c.weapons.map(w => c.key + ':' + w)));
{
  const pr = mk(skins);
  const key = 'a'.repeat(32);
  // perfil antigo (v25) com skins removidas e skins que continuam, no disco
  const p = pr.get(key);
  p.owned = ['velha:vanguard', 'midas:vanguard', 'synth:pulse', 'midas:edge'];
  p.equipped = { vanguard: 'midas:vanguard', edge: 'midas:edge', pulse: 'synth:pulse', phase: 'velha:phase' };
  const pub = pr.pub(p);
  ok(pub.owned.length === 1 && pub.owned[0] === 'midas:edge', 'owned público só com a faca: ' + pub.owned);
  ok(Object.keys(pub.equipped).join() === 'edge', 'equipped só com a faca: ' + Object.keys(pub.equipped));
  const again = pr.get(key);
  ok(Object.keys(again.equipped).join() === 'edge', 'equipped limpo ao carregar o perfil');
  const sf = pr.storefront(p);
  ok(sf.t === 'store' && sf.featured && sf.dailyEndsIn > 0, 'loja com as facas');
  ok(!sf.owned.includes('velha:vanguard') && !sf.owned.includes('midas:vanguard'), 'loja não devolve skins removidas');
  const ids = [...sf.featured.items, ...sf.daily].map(s => s.id);
  ok(ids.length > 0 && ids.every(id => ALL.has(id)), 'ofertas só de skins que existem: ' + ids);
  for (const what of ['velha:vanguard', 'midas:vanguard', 'x']) { const r = pr.purchase(p, what); ok(r.ok === false, 'compra devia falhar: ' + what); }
  ok(pr.equip(p, 'vanguard', 'midas:vanguard') === false, 'equipar skin removida devia falhar');
  ok(pr.equip(p, 'vanguard', 'velha:vanguard') === false, 'equipar skin desconhecida devia falhar');
  ok(pr.equip(p, 'edge', 'midas:edge') === true, 'equipar a faca Midas Noir devia funcionar');
  ok(pr.equip(p, 'edge', '') === true, 'tirar skin (aspeto de origem) devia funcionar');
  ok(pr.equip(p, 'vanguard', undefined) === true, 'equip sem skin devia funcionar');
  ok(pr.allSkins().length === ALL.size, 'allSkins: ' + pr.allSkins().length + ' de ' + ALL.size);
  // conta de teste: desbloqueia todas as skins e dá Prism
  p.name = 'dinis'; pr.unlockTester(p);
  ok(pr.ownedValid(p).length === ALL.size && p.prism >= 999999, 'tester com todas as skins: ' + pr.ownedValid(p).length);
}
// sem nenhuma coleção a loja também não pode falhar
{
  const none = JSON.parse(JSON.stringify(skins)); none.collections = [];
  const pr = mk(none); const p = pr.get('b'.repeat(32));
  const sf = pr.storefront(p);
  ok(sf.featured === null && sf.daily.length === 0 && sf.dailyEndsIn > 0, 'loja vazia sem falhar');
  ok(pr.purchase(p, 'bundle').ok === false, 'compra com loja vazia falha sem rebentar');
}

// 2) rotação da loja com uma coleção de teste (não faz parte dos dados do jogo)
{
  const fx = JSON.parse(JSON.stringify(skins));
  fx.collections = [
    { key: 'ta', name: 'TA', tier: 'ultra', weapons: ['vanguard', 'edge'], new: '2026-12-04', finish: {} },
    { key: 'tb', name: 'TB', tier: 'premium', weapons: ['phase'], finish: {} },
  ];
  const pr = mk(fx);
  const fresh = fx.collections[0];
  const p = { prism: 50000, owned: [], equipped: {} };
  const RealDate = Date;
  function at(iso) { global.Date = class extends RealDate { constructor(...a) { super(...(a.length ? a : [iso])); } static now() { return new RealDate(iso).getTime(); } }; }
  const day0 = new RealDate(fresh.new + 'T12:00:00Z');
  for (const [d, want] of [[0, true], [7, true], [13, true], [14, false], [-1, false]]) {
    at(new RealDate(day0.getTime() + d * 86400000).toISOString());
    const sf = pr.storefront(p);
    const good = want ? (sf.featured.col === fresh.key && sf.featured.endsIn > 0 && sf.featured.items.length === fresh.weapons.length) : sf.featured.endsIn <= 7 * 86400;   // fora da janela volta a rotação semanal (termina em ≤ 7 dias)
    ok(good, 'rotação no dia ' + d + ' ' + sf.featured.col);
  }
  at(day0.toISOString());
  const r = pr.purchase(p, 'bundle');
  global.Date = RealDate;
  ok(r.ok && p.owned.includes('ta:vanguard'), 'compra do pacote falhou ' + JSON.stringify(r));
  ok(pr.equip(p, 'vanguard', 'ta:vanguard') === true && p.equipped.vanguard === 'ta:vanguard', 'equipar skin válida');
  ok(pr.equip(p, 'phase', 'ta:vanguard') === false, 'skin de outra arma não equipa');
}
// 5) vários pacotes ao mesmo tempo, com o preço do Valorant
{
  const sk = { tiers: skins.tiers, collections: [
    { key: 'b1', name: 'B1', tier: 'deluxe', bundle: true, weapons: ['edge', 'vanguard', 'pulse'], finish: {} },
    { key: 'b2', name: 'B2', tier: 'select', bundle: true, weapons: ['phase', 'needle', 'gavel'], finish: {} } ] };
  const pr = mk(sk);
  const p = pr.get('c'.repeat(32));
  const sf = pr.storefront(p);
  ok(sf.bundles.length === 2 && sf.featured.col === 'b1', 'dois pacotes à venda, o primeiro em destaque');
  const t = skins.tiers;
  ok(sf.bundles[0].price === 2 * t.deluxe.price, 'com faca paga-se só as armas: ' + sf.bundles[0].price);
  ok(sf.bundles[1].price === Math.round(3 * t.select.price * 0.67 / 25) * 25, 'sem faca ~33% de desconto: ' + sf.bundles[1].price);
  p.prism = 100000;
  const r1 = pr.purchase(p, 'b1:vanguard');
  ok(r1.ok && p.owned.includes('b1:vanguard'), 'comprar uma arma do pacote');
  const before = p.prism;
  const r2 = pr.purchase(p, 'bundle:b1');
  ok(r2.ok && before - p.prism === t.deluxe.price && p.owned.includes('b1:edge'), 'o resto do pacote custa menos o que já tem: ' + (before - p.prism));
  ok(pr.purchase(p, 'bundle:b1').ok === false, 'pacote já completo');
  ok(pr.purchase(p, 'bundle:b2').ok && p.owned.includes('b2:gavel'), 'segundo pacote');
  ok(pr.purchase(p, 'bundle:nada').ok === false, 'pacote que não existe');
}
console.log(fails ? 'LOJA FALHOU' : 'LOJA OK');
process.exit(fails ? 1 : 0);
