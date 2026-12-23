// «Estou a bordo» SEM localização (pedido do Dinis a 01/12/2026: «testa, não escondas, faz isso funcionar»).
// Desde 01/12/2026 o mapa fica à vista sem localização e mostra os autocarros em direto; tocar num dá «Estou a bordo».
// Sem GPS a app não sabe onde a pessoa está, mas sabe onde está o autocarro: tem de seguir a viagem na mesma.
// Mundo simulado em Lisboa (onde o mapa abre sem localização): um autocarro 1709 da Carris Metropolitana a andar a 8 m/s por 12 paragens.
// Verifica:
//  1. o autocarro aparece no mapa sem localização e tocar nele mostra «Estou a bordo»;
//  2. ao confirmar, abre o painel «A bordo» à vista (por cima da lista), com a linha, o destino e a próxima paragem;
//  3. o painel vai acompanhando a viagem (a próxima paragem muda à medida que o autocarro anda);
//  4. o mapa segue o autocarro (a bola fica no centro) e mostra o percurso à volta;
//  5. o aviso «Sem localização» não tapa nada e a app não pede a localização por causa disto;
//  6. «Já saí» fecha o painel e volta ao mapa normal; sem erros na página.
// Os pedidos /veiculos e /a-bordo são simulados; o que se testa é a app. Não é num telemóvel a sério.
// Uso: BASE=http://127.0.0.1:3000 SAIDA=res node a-bordo-sem-localizacao.mjs   (CHROME=/caminho/do/chrome para usar outro browser)
import fs from 'fs';
let chromium;
try { ({ chromium } = await import('playwright')); } catch { ({ chromium } = await import('playwright-core')); }

const BASE = process.env.BASE || 'http://127.0.0.1:3000';
const SAIDA = process.env.SAIDA || 'res';
fs.mkdirSync(SAIDA, { recursive: true });
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg==', 'base64');
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };
const espera = (ms) => new Promise((r) => setTimeout(r, ms));

// Lisboa: o centro onde o mapa abre sem localização nem vista guardada
const LAT0 = 38.7253, LON0 = -9.15, M = 111320, COS = Math.cos(LAT0 * Math.PI / 180);
const ll = (x, y) => ({ lat: Math.round((LAT0 + y / M) * 1e5) / 1e5, lon: Math.round((LON0 + x / (M * COS)) * 1e5) / 1e5 });
const xDe = (lon) => (lon - LON0) * M * COS;
const VEL = 8;
const NOMES = ['Rato', 'Largo do Rato', 'São Bento', 'Calçada da Estrela', 'Estrela', 'Lapa', 'Santos', 'Conde Barão', 'Cais do Sodré', 'Corpo Santo', 'Praça do Comércio', 'Martim Moniz'];
const PARAGENS = NOMES.map((nome, i) => ({ id: `P${i}`, nome, x: -300 + 350 * i }));
const mundo = { t0: null };
const xBus = (tMs) => (mundo.t0 === null ? -150 : -150 + VEL * Math.max(0, tMs - mundo.t0) / 1000);
const veiculos = () => {
  const tm = Math.floor((Date.now() - 8000) / 5000) * 5000; // posição medida há 8 a 13 s
  return [{ id: 'cm:1709_0_1|101', op: 'cm', linha: '1709', ...ll(xBus(tm), 3), ...(mundo.t0 ? { rumo: 90, vel: 29 } : {}), t: tm / 1000, viagem: 'T1709' }];
};
const hhmm = (ms) => new Date(ms).toLocaleTimeString('pt-PT', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Lisbon' });
function respostaABordo(completo) {
  const v = veiculos()[0];
  const xa = xDe(v.lon);
  let indice = PARAGENS.length - 1, naParagem = false, dist = 0;
  for (let i = 0; i < PARAGENS.length; i++) { const d = PARAGENS[i].x - xa; if (Math.abs(d) <= 25) { indice = i; naParagem = true; break; } if (d > 25) { indice = i; dist = d; break; } }
  const r = { veiculo: v, origem: 'viagem', linha: '1709', cor: '#C61D23', destino: 'Martim Moniz', total: PARAGENS.length, indice, naParagem, distanciaProximaM: Math.round(dist), desvioM: 3, agora: Math.floor(Date.now() / 1000) };
  if (completo) r.paragens = PARAGENS.map((p) => ({ id: p.id, nome: p.nome, ...ll(p.x, 0), hora: hhmm(Date.now() + ((p.x - xa) / VEL) * 1000) }));
  return r;
}

const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : { args: ['--no-sandbox'] });
const ctx = await browser.newContext({
  viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, locale: 'pt-PT', timezoneId: 'Europe/Lisbon', permissions: [], serviceWorkers: 'block',
  userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36',
});
await ctx.addInitScript({ content: `try{ localStorage.setItem('parou_tema','claro'); localStorage.setItem('parou_aviso_instalar','1'); localStorage.setItem('parou_bemvindo','visto'); localStorage.setItem('parou_festas_vistas','*'); }catch(e){}
  // conta os pedidos de localização (a bordo, sem localização, a app não deve pôr-se a pedi-la)
  (() => { const g = navigator.geolocation; if (!g) return; window.__pedidosGeo = 0; const w = g.watchPosition.bind(g), c = g.getCurrentPosition.bind(g);
    g.watchPosition = (...a) => { window.__pedidosGeo++; return w(...a); }; g.getCurrentPosition = (...a) => { window.__pedidosGeo++; return c(...a); }; })();` });
await ctx.route(/(tile|openstreetmap|arcgisonline|cartocdn|basemaps)\./i, (rt) => rt.fulfill({ status: 200, contentType: 'image/png', body: PNG }));
await ctx.route('**/api/transit/veiculos**', (rt) => {
  const u = new URL(rt.request().url());
  const linhas = (u.searchParams.get('linhas') || '').split(',').filter(Boolean);
  const caixa = (u.searchParams.get('caixa') || '').split(',').map(Number);
  let lista = veiculos();
  if (caixa.length === 4 && caixa.every(Number.isFinite)) { const [s, w, n, e] = caixa; lista = lista.filter((v) => v.lat >= s && v.lat <= n && v.lon >= w && v.lon <= e); }
  if (linhas.length) lista = lista.filter((v) => linhas.includes(`${v.op}:${v.linha}`));
  return rt.fulfill({ status: 200, contentType: 'application/json', headers: { 'cache-control': 'no-store' }, body: JSON.stringify({ veiculos: lista, agora: Math.floor(Date.now() / 1000) }) });
});
await ctx.route('**/api/transit/a-bordo**', (rt) => {
  const u = new URL(rt.request().url());
  return rt.fulfill({ status: 200, contentType: 'application/json', headers: { 'cache-control': 'no-store' }, body: JSON.stringify(respostaABordo(u.searchParams.get('completo') === '1')) });
});
const p = await ctx.newPage();
const erros = [];
p.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource|favicon|ERR_|net::/.test(m.text())) erros.push(m.text().slice(0, 240)); });
p.on('pageerror', (e) => erros.push('PAGEERROR ' + String(e).slice(0, 240)));

const visivelNoTopo = (sel) => p.evaluate((sel) => {
  const e = document.querySelector(sel); if (!e) return false;
  const r = e.getBoundingClientRect(); if (r.width < 10 || r.height < 10 || r.bottom < 0 || r.top > innerHeight) return false;
  const x = r.left + r.width / 2, y = Math.min(r.top + 24, innerHeight - 2);
  const el = document.elementFromPoint(x, y); return !!el && (el === e || e.contains(el));
}, sel);
const MAPA = () => p.evaluate(() => {
  const m = document.querySelector('.leaflet-container'); const bola = document.querySelector('.bus-pin--meu .bus-pin__num');
  if (!m || !bola) return { erro: 'sem mapa ou bola «meu»' };
  const r = m.getBoundingClientRect(), b = bola.getBoundingClientRect();
  const fora = Math.hypot(b.left + b.width / 2 - (r.left + r.width / 2), b.top + b.height / 2 - (r.top + r.height / 2));
  let paragens = 0;
  document.querySelectorAll('path.leaflet-interactive').forEach((e) => { const q = e.getBoundingClientRect(); const x = q.left + q.width / 2, y = q.top + q.height / 2; if (x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) paragens++; });
  return { fora, paragens };
});
const textoPainel = () => p.evaluate(() => document.querySelector('[data-teste="painel-a-bordo"]')?.innerText.replace(/\s+/g, ' ') || '');

try {
  await p.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' });
  await p.waitForSelector('[data-teste="ativar-localizacao-pequeno"]', { timeout: 45000 });
  ok('[sem localização] abre com o aviso pequeno e o mapa à vista', await p.evaluate(() => !document.querySelector('[data-teste="ativar-localizacao"]')));
  // 1. o autocarro aparece no mapa e tocar nele mostra «Estou a bordo»
  const temBus = await p.waitForSelector('.bus-pin', { timeout: 30000 }).then(() => true).catch(() => false);
  ok('[mapa] o autocarro em direto aparece sem localização', temBus);
  mundo.t0 = Date.now();
  await espera(6000);
  const caixa = await p.locator('.parou-bus-icone', { has: p.locator('.bus-pin__num', { hasText: '1709' }) }).first().boundingBox();
  await p.touchscreen.tap(caixa.x + caixa.width / 2, caixa.y + caixa.height / 2);
  const cartao = await p.waitForSelector('[data-teste="cartao-autocarro"]', { timeout: 8000 }).then(() => true).catch(() => false);
  ok('[mapa] tocar no autocarro mostra o cartão com «Estou a bordo»', cartao && (await p.locator('[data-teste="estou-a-bordo"]').count()) === 1);
  const pedidosAntes = await p.evaluate(() => window.__pedidosGeo || 0);
  await p.locator('[data-teste="estou-a-bordo"]').click({ timeout: 8000 });
  // 2. o painel «A bordo» à vista, com a linha, o destino e a próxima paragem
  const painel = await p.waitForSelector('[data-teste="painel-a-bordo"]', { timeout: 10000 }).then(() => true).catch(() => false);
  await espera(2500);
  ok('[a bordo] abre o painel «A bordo»', painel);
  ok('[a bordo] o painel está à vista, por cima da lista (não tapado)', await visivelNoTopo('[data-teste="painel-a-bordo"]'));
  const t1 = await textoPainel();
  ok('[a bordo] o painel diz a linha e o destino', /1709/.test(t1) && /Martim Moniz/.test(t1), t1.slice(0, 160));
  const nomeProxima = (t) => NOMES.filter((n) => t.includes(n));
  ok('[a bordo] o painel mostra as paragens da viagem', nomeProxima(t1).length >= 2, nomeProxima(t1).join(', '));
  ok('[a bordo] o autocarro fica marcado como «meu»', (await p.locator('.bus-pin--meu').count()) === 1);
  await p.screenshot({ path: `${SAIDA}/a-bordo-sem-localizacao-1.png` });
  // 3. acompanha a viagem: o painel muda à medida que o autocarro anda (8 m/s, paragens a 350 m: ~44 s entre paragens)
  const proxima = () => p.evaluate(() => document.querySelector('[data-teste="painel-a-bordo"] [data-teste="a-bordo-proxima"]')?.textContent?.trim() || '');
  const p1 = await proxima();
  const m1 = await MAPA();
  ok('[mapa] o mapa segue o autocarro (a bola no centro, ≤ 24 px)', !m1.erro && m1.fora <= 24, m1.erro || `${m1.fora.toFixed(1)} px`);
  ok('[mapa] e mostra o percurso à volta (2+ paragens à vista)', !m1.erro && m1.paragens >= 2, m1.erro || `${m1.paragens} paragens`);
  await espera(50000);
  const p2 = await proxima();
  ok('[a bordo] a próxima paragem avança com o autocarro', !!p1 && !!p2 && p1 !== p2, `${p1} → ${p2}`);
  const m2 = await MAPA();
  ok('[mapa] passados 50 s o mapa continua a seguir o autocarro', !m2.erro && m2.fora <= 24, m2.erro || `${m2.fora.toFixed(1)} px`);
  await p.screenshot({ path: `${SAIDA}/a-bordo-sem-localizacao-2.png` });
  // 5. sem pedidos de localização por causa disto, e o aviso pequeno não tapa o painel
  const pedidosDepois = await p.evaluate(() => window.__pedidosGeo || 0);
  ok('[localização] a bordo, a app não fica a pedir a localização sem ninguém tocar', pedidosDepois - pedidosAntes <= 2, `${pedidosDepois - pedidosAntes} pedidos`);
  // 6. «Já saí»
  await p.locator('[data-teste="a-bordo-sair"]').click({ timeout: 8000 });
  await espera(1500);
  ok('[já saí] o painel fecha', (await p.locator('[data-teste="painel-a-bordo"]').count()) === 0);
  ok('[já saí] o autocarro deixa de ser «meu»', (await p.locator('.bus-pin--meu').count()) === 0);
  ok('[já saí] volta o mapa normal com o aviso pequeno e os pontos de partida', (await p.locator('[data-teste="ativar-localizacao-pequeno"]').count()) === 1 && (await p.locator('[data-teste="pontos-partida"]').count()) === 1);
  await p.screenshot({ path: `${SAIDA}/a-bordo-sem-localizacao-3.png` });
} catch (e) {
  ok('[tudo] correu sem exceções', false, String(e).slice(0, 300));
  await p.screenshot({ path: `${SAIDA}/a-bordo-sem-localizacao-erro.png` }).catch(() => {});
}
ok('[tudo] sem erros na página', erros.length === 0, erros.slice(0, 2).join(' | '));
await browser.close();
console.log(`\n${falhas ? `${falhas} falhas` : 'Tudo OK'}`);
process.exit(falhas ? 1 : 0);
