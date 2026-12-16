// Auditoria de 16/12/2026 (servidor): o que ficou corrigido não pode voltar.
// - planeamentos longos (Lisboa → Porto) em paralelo não prendem o servidor (o /health continua a responder);
// - sitemaps guardados (a 2.ª vez é rápida) e só com números válidos (-0, -01, -abc dão 404);
// - /paragens/<op>?p=1.5 volta à 1.ª página (301), /api que não existe responde JSON 404;
// - /api/unir/horarios com dia impossível dá 400; /api/coverage sem chaves de acesso.
// Uso: BASE=http://127.0.0.1:3000 node servidor-robusto.mjs
const B = process.env.BASE || 'http://127.0.0.1:3000';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const t = async (u, o) => { const a = Date.now(); const r = await fetch(B + u, { redirect: 'manual', ...o }); const txt = await r.text(); return { st: r.status, ms: Date.now() - a, tipo: r.headers.get('content-type') || '', txt, loc: r.headers.get('location') }; };

// aquece o índice do planeador
for (let i = 0; i < 30; i++) { const r = await t('/api/transit/plan-route?originLat=41.15&originLon=-8.61&destLat=41.16&destLon=-8.62&destName=x'); if (r.st === 200) break; await espera(4000); }
let fim = false, pior = 0, n = 0;
const planos = Promise.all([0, 1, 2].map((i) => t(`/api/transit/plan-route?originLat=38.7139&originLon=-9.1394&destLat=41.1496&destLon=-8.6109&destName=Porto${i}x${Date.now()}`))).then((x) => { fim = true; return x; });
while (!fim) { const h = await t('/health'); pior = Math.max(pior, h.ms); n++; await espera(150); }
const ps = await planos;
ok('3 planeamentos Lisboa → Porto em paralelo: todos respondem', ps.every((p) => p.st === 200), ps.map((p) => `${p.st} ${p.ms}ms`).join(', '));
ok('… e o /health nunca espera mais de 2 s', pior < 2000, `pior ${pior} ms em ${n} pedidos`);

const s1 = await t('/sitemap-paginas.xml'), s2 = await t('/sitemap-paginas.xml');
ok('sitemap das páginas: 200 e a 2.ª vez guardada (< 100 ms)', s1.st === 200 && s2.st === 200 && s2.ms < 100, `${s1.ms} ms → ${s2.ms} ms`);
for (const u of ['/sitemap-paragens-0.xml', '/sitemap-paragens-01.xml', '/sitemap-paragens-abc.xml', '/sitemap-paragens-1e0.xml']) ok(`${u}: 404`, (await t(u)).st === 404);
const p15 = await t('/paragens/stcp?p=1.5');
ok('/paragens/stcp?p=1.5: 301 para a 1.ª página', p15.st === 301 && /\/paragens\/stcp$/.test(p15.loc || ''), `${p15.st} ${p15.loc}`);
const api = await t('/api/isto-nao-existe');
ok('/api que não existe: JSON 404', api.st === 404 && /json/.test(api.tipo), `${api.st} ${api.tipo}`);
ok('/api/unir/horarios com dia impossível: 400', (await t('/api/unir/horarios?id=gon:155&dia=2026-02-30')).st === 400);
const cov = await t('/api/coverage');
ok('/api/coverage sem chaves de acesso', cov.st === 200 && !/auth_key/.test(cov.txt));
console.log(falhas ? `${falhas} FALHA(S)` : 'Tudo certo');
process.exit(falhas ? 1 : 0);
