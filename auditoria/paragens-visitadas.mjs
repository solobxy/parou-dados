// Teste: só as paragens com visitas reais nos últimos 30 dias vão para o Google, e sem lista de confiança
// nada se esconde. Uso: APP=<pasta da app> tsx auditoria/paragens-visitadas.mjs
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const APP = process.env.APP || '/home/claude/parou';
const pasta = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-'));
process.env.PAROU_DATA_DIR = pasta;
const m = await import(path.join(APP, 'src/server/seo/paragensVisitadas.ts'));

let falhas = 0;
const ok = (c, msg) => { console.log(`${c ? 'OK     ' : 'FALHOU '} ${msg}`); if (!c) falhas++; };

const muitas = Array.from({ length: 300 }, (_, i) => `stcp/paragem-${i}`);
const agora = Date.now();
const lista = (extra = {}) => JSON.stringify({ gerado: new Date(agora).toISOString(), dias: 30, paragens: muitas, ...extra });

// validarLista
ok(m.validarLista(lista())?.size === 300, 'lista válida aceite');
ok(m.validarLista(lista({ gerado: new Date(agora - 5 * 86400e3).toISOString() })) === null, 'lista com 5 dias recusada (deixa de esconder)');
ok(m.validarLista(lista({ paragens: muitas.slice(0, 50) })) === null, 'lista pequena demais (recolha falhou) recusada');
ok(m.validarLista('{isto não é json') === null, 'ficheiro estragado recusado');
ok(m.validarLista(JSON.stringify({ gerado: new Date(agora).toISOString() })) === null, 'sem paragens recusada');
ok(m.validarLista(lista({ paragens: [...muitas, '../x', 'sem-barra', 42] }))?.size === 300, 'entradas estranhas ignoradas');

// paragemComVisitas
const f = path.join(pasta, m.FICHEIRO_PARAGENS_VISITADAS);
m._reporParagensVisitadas();
ok(m.paragemComVisitas('stcp', 'qualquer') === true, 'sem ficheiro: tudo indexado');
fs.writeFileSync(f, lista());
m._reporParagensVisitadas();
ok(m.paragemComVisitas('stcp', 'paragem-7') === true, 'paragem visitada: indexada');
ok(m.paragemComVisitas('stcp', 'nunca-visitada') === false, 'paragem sem visitas: noindex');
ok(m.paragemComVisitas('carris', 'paragem-7') === false, 'mesmo nome noutro operador conta à parte');
fs.writeFileSync(f, lista({ gerado: new Date(agora - 6 * 86400e3).toISOString() }));
m._reporParagensVisitadas();
ok(m.paragemComVisitas('stcp', 'nunca-visitada') === true, 'lista velha: volta a indexar tudo');
fs.writeFileSync(f, 'lixo');
m._reporParagensVisitadas();
ok(m.paragemComVisitas('stcp', 'nunca-visitada') === true, 'ficheiro estragado: indexa tudo');

// No servidor de teste (sem lista): as paragens continuam indexadas
const BASE = process.env.BASE;
if (BASE) {
  const r = await fetch(`${BASE}/sitemap.xml`);
  const t = await r.text();
  ok(/sitemap-paragens-1\.xml/.test(t), 'sem lista no servidor: sitemap de paragens continua lá');
  const s = await (await fetch(`${BASE}/sitemap-paragens-1.xml`)).text();
  const urls = [...s.matchAll(/<loc>([^<]+)<\/loc>/g)].map((x) => x[1]);
  ok(urls.length > 1000, `sem lista no servidor: ${urls.length} paragens no sitemap`);
  if (urls[0]) {
    const p = await (await fetch(urls[0].replace('https://parou.pt', BASE))).text();
    ok(!/noindex/.test(p.match(/<meta name="robots"[^>]*>/)?.[0] || ''), 'sem lista no servidor: página da paragem indexável');
  }
}

fs.rmSync(pasta, { recursive: true, force: true });
console.log(falhas ? `${falhas} FALHA(S)` : 'Tudo certo');
process.exit(falhas ? 1 : 0);
