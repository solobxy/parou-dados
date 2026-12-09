// After Hours (evento da loja): 6 ofertas escondidas por jogador, com desconto, iguais o evento todo; só se compram
// depois de viradas e só dentro das datas do evento. Uso: node test/market_test.mjs
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { Profiles } from '../profiles.mjs';
const skins = JSON.parse(fs.readFileSync(new URL('../../game/data/skins.json', import.meta.url)));
const cfg = JSON.parse(fs.readFileSync(new URL('../../game/data/config.json', import.meta.url)));
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };
const pr = new Profiles(fs.mkdtempSync(path.join(os.tmpdir(), 'market-')), skins);
pr.marketCfg = cfg.market;
const inside = Date.parse(cfg.market.start) + 3600000, outside = Date.parse(cfg.market.start) - 86400000;
const a = pr.get('a'.repeat(32)), b = pr.get('b'.repeat(32));
a.prism = b.prism = 100000;

ok(pr.marketOf(a, outside) === null, 'fora das datas não há evento');
const ma = pr.marketOf(a, inside);
ok(ma && ma.items.length === cfg.market.n, `${cfg.market.n} ofertas`);
ok(ma.items.every(x => !x.revealed && !x.id), 'começam todas escondidas (sem revelar qual é a skin)');
const full = pr.marketItems(a);
ok(full.every(x => x.off >= cfg.market.offMin && x.off <= cfg.market.offMax && x.off % 5 === 0 && x.price < x.full), 'descontos entre os limites, em passos de 5, preço abaixo do normal');
ok(new Set(full.map(x => x.id)).size === full.length, 'ofertas sem repetidos');
ok(full.every(x => x.tier !== 'select'), 'sem skins Select');
ok(JSON.stringify(pr.marketItems(a)) === JSON.stringify(full), 'iguais o evento todo para o mesmo jogador');
ok(JSON.stringify(pr.marketItems(b).map(x => x.id)) !== JSON.stringify(full.map(x => x.id)), 'outro jogador tem outras ofertas');

// comprar sem virar: recusado
const id0 = full[0].id;
const sf0 = pr.storefront(a);
ok(sf0.market === null || sf0.market.items.length === cfg.market.n, 'a montra leva o evento (ou null fora das datas)');
// a montra usa a hora real; para testar a compra dentro do evento, a janela muda para hoje
pr.marketCfg = { ...cfg.market, start: new Date().toISOString().slice(0, 10), end: new Date(Date.now() + 5 * 86400000).toISOString().slice(0, 10) };
const items = pr.marketItems(a);
let r = pr.purchase(a, 'market:' + items[0].id);
ok(!r.ok, 'não se compra antes de virar: ' + r.why);
ok(pr.marketReveal(a, 0), 'virar a 1.ª');
ok(!pr.marketReveal(a, 99), 'virar uma que não existe: recusado');
const m1 = pr.marketOf(a);
ok(m1.items[0].revealed && m1.items[0].id === items[0].id && m1.items[1].revealed === false, 'a virada mostra a skin, as outras continuam escondidas');
const before = a.prism;
r = pr.purchase(a, 'market:' + items[0].id);
ok(r.ok && before - a.prism === items[0].price && a.owned.includes(items[0].id), `comprada ao preço com desconto (${items[0].price} em vez de ${items[0].full})`);
r = pr.purchase(a, 'market:' + items[0].id);
ok(!r.ok, 'outra vez: já tem');
ok(!pr.purchase(a, 'market:' + items[1].id).ok, 'a 2.ª ainda escondida: recusada');
// fim do evento: some e não se compra
pr.marketCfg = { ...cfg.market, start: '2020-01-01', end: '2020-01-02' };
ok(pr.storefront(a).market === null && !pr.purchase(a, 'market:' + items[1].id).ok, 'acabado o evento: sem ofertas');
console.log(fails ? `MARKET FALHOU (${fails})` : 'MARKET OK');
process.exit(fails ? 1 : 0);
