// Correções da auditoria de SEO de 17/12/2026 (Seobility, Lighthouse, validador de schema, pesquisas site:):
//  - endereços antigos das linhas urbanas da CP («urbano-…») davam 404: agora 301 para a linha atual
//  - robots.txt fecha os ~14 000 endereços «/?local=…» (abrir na app), que eram cópias da página inicial
//  - /favicon.ico existe (301 para o SVG)
//  - sitemaps sem datas falsas (todas as datas eram «hoje», o Google deixa de confiar nelas)
//  - estações de metro e comboio indexadas mesmo sem visitas (Rossio, Cais do Sodré… já estavam no Google)
//  - título das paragens com «horários», sem «…», e o JSON-LD sem «nonprofitStatus» (valor inválido)
// Uso: BASE=http://127.0.0.1:3000 node auditoria/seo-correcoes.mjs
const BASE = process.env.BASE || 'http://127.0.0.1:3000';
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const get = (u, o = {}) => fetch(BASE + u, { redirect: 'manual', ...o });

const velho = await get('/linhas/cp/urbano-cais-do-sodre-cascais');
ok('CP «urbano-cais-do-sodre-cascais» → 301 para a linha de Cascais', velho.status === 301 && /\/linhas\/cp\/linha-de-cascais/.test(velho.headers.get('location') || ''), `${velho.status} ${velho.headers.get('location')}`);
const velho2 = await get('/linhas/cp/urbano-porto-sao-bento-braga');
ok('CP «urbano-porto-sao-bento-braga» → 301 para a linha de Braga', velho2.status === 301 && /braga/.test(velho2.headers.get('location') || ''), `${velho2.status} ${velho2.headers.get('location')}`);
const nada = await get('/linhas/cp/isto-nao-existe-de-todo');
ok('linha que não existe continua 404', nada.status === 404, String(nada.status));

const robots = await (await fetch(BASE.replace('127.0.0.1', 'localhost') + '/robots.txt')).text();
ok('robots.txt fecha /?local=', /Disallow: \/\*\?local=/.test(robots));
ok('robots.txt continua a abrir o site e a dar o sitemap', /Allow: \//.test(robots) && /Sitemap: https:\/\/parou\.pt\/sitemap\.xml/.test(robots));

const fav = await get('/favicon.ico');
ok('/favicon.ico → 301 para /favicon.svg', fav.status === 301 && /\/favicon\.svg$/.test(fav.headers.get('location') || ''), String(fav.status));

const indice = await (await get('/sitemap.xml')).text();
ok('índice dos sitemaps sem datas', !/<lastmod>/.test(indice));
const sp = await (await get('/sitemap-paragens-1.xml')).text();
ok('sitemap das paragens sem datas', !/<lastmod>/.test(sp) && /<loc>/.test(sp));
const sl = await (await get('/sitemap-linhas.xml')).text();
ok('sitemap das linhas sem datas', !/<lastmod>/.test(sl) && /<loc>/.test(sl));
const metroNoSitemap = /\/paragens\/metro-de-lisboa\//.test(sp) || /\/paragens\/metro-do-porto\//.test(sp);
ok('estações de metro no sitemap das paragens', metroNoSitemap);

const inicio = await (await get('/')).text();
ok('JSON-LD sem «nonprofitStatus»', !/nonprofitStatus/.test(inicio));

// uma paragem de autocarro e uma estação: título com «horários», sem «…», com «| PAROU»
const lista = await (await get('/paragens/stcp')).text();
const umaStcp = (lista.match(/href="(\/paragens\/stcp\/[a-z0-9-]+)"/) || [])[1];
if (umaStcp) {
  const p = await (await get(umaStcp)).text();
  const t = (p.match(/<title>([^<]*)<\/title>/) || [])[1] || '';
  ok('título da paragem com «horários» e sem «…»', /horários/.test(t) && !/…/.test(t) && / \| PAROU$/.test(t), t);
  ok('título da paragem até 72 caracteres', t.length <= 72, String(t.length));
}
const listaMetro = await (await get('/paragens/metro-de-lisboa')).text();
const estacao = (listaMetro.match(/href="(\/paragens\/metro-de-lisboa\/[a-z0-9-]+)"/) || [])[1];
if (estacao) {
  const p = await (await get(estacao)).text();
  const robotsMeta = (p.match(/<meta name="robots"[^>]*>/) || [''])[0];
  const temLinhas = /\/linhas\/metro-de-lisboa\//.test(p);
  ok('estação de metro indexável (sem noindex)', !temLinhas || !/noindex/.test(robotsMeta), `${estacao} ${robotsMeta}`);
}

const greves = await (await get('/greves')).text();
const tg = (greves.match(/<title>([^<]*)<\/title>/) || [])[1] || '';
ok('título de /greves com «greve» e «| PAROU», até 72 caracteres', /grev/i.test(tg) && / \| PAROU$/.test(tg) && tg.length <= 72, tg);

if (falhas) { console.log(`\n${falhas} FALHA(S)`); process.exit(1); }
console.log('\nTodos os testes OK');
