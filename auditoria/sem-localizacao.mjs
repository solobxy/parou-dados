// A PAROU sem localização (pedido no Reddit, 30/11/2026: «a app insiste na localização; quero abrir e ver logo os
// favoritos»). Com a localização recusada:
// 1. sem favoritos (mudou a 01/12/2026: «sem localização porque é que o mapa desfoca?»): o mapa fica nítido e para
//    explorar, com as paragens desenhadas; tocar numa abre as partidas; no mapa só o aviso pequeno; «Ativar» mostra o
//    convite completo e «Voltar ao mapa» volta atrás; os pontos de partida continuam na lista;
// 2. com paragens favoritas: a lista começa por elas, com as próximas partidas; no mapa só um aviso pequeno
//    «Sem localização · Ativar»; o mapa mostra a zona das favoritas; tocar numa favorita abre a paragem;
//    «Ativar» mostra o convite completo (com ajuda) e «Ver as minhas paragens» volta atrás; o mapa também nítido;
// 3. em 320/390/1280 px e no tema escuro: nada sai do ecrã e o texto tem contraste ≥ 4,5:1.
// Uso: BASE=http://127.0.0.1:3000 SAIDA=res node sem-localizacao.mjs   (CHROME=/caminho/do/chrome para usar outro browser)
import fs from 'fs';

let chromium;
try { ({ chromium } = await import('playwright')); } catch { ({ chromium } = await import('playwright-core')); }
const BASE = process.env.BASE || 'http://127.0.0.1:3000';
const SAIDA = process.env.SAIDA || 'res';
fs.mkdirSync(SAIDA, { recursive: true });
const UA_TEL = 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg==', 'base64');

// Paragens reais de Campanhã (Porto): metro e STCP
const FAVS = [
  { id: 'metro_porto:5703', title: 'Campanhã', operatorName: 'Metro do Porto', type: 'estacao', lat: 41.15054, lon: -8.586245, modo: 'Metro' },
  { id: 'stcp:CMP1', title: 'CAMPANHÃ', operatorName: 'STCP', type: 'paragem', lat: 41.14972, lon: -8.58603, modo: 'Autocarro' },
];
const guardarFavs = `localStorage.setItem('parou_favorite_stops_v1', ${JSON.stringify(JSON.stringify(FAVS.map((f) => f.id)))});
localStorage.setItem('parou_user_favorites', ${JSON.stringify(JSON.stringify(FAVS.map((f, i) => ({ id: `stop-${f.id}`, type: f.type, category: 'paragens', title: f.title, operatorName: f.operatorName, transportMode: f.modo, latitude: f.lat, longitude: f.lon, addedAt: i + 1 }))))});`;

function luminancia(rgb) {
  const [r, g, b] = rgb.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
const contraste = (a, b) => { const [x, y] = [luminancia(a), luminancia(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
const rgb = (s) => (s.match(/\d+(\.\d+)?/g) || []).slice(0, 3).map(Number);
// quadrado do mapa (Web Mercator) onde cai um sítio a um nível de zoom
const quadrado = (lat, lon, z) => { const n = 2 ** z; return [Math.floor(((lon + 180) / 360) * n), Math.floor(((1 - Math.log(Math.tan((lat * Math.PI) / 180) + 1 / Math.cos((lat * Math.PI) / 180)) / Math.PI) / 2) * n)]; };

const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});
async function abrir(w, tema, comFavs) {
  const movel = w < 600;
  const ctx = await browser.newContext({
    viewport: { width: w, height: movel ? 844 : 900 }, locale: 'pt-PT', timezoneId: 'Europe/Lisbon', isMobile: movel, hasTouch: movel,
    userAgent: movel ? UA_TEL : undefined, permissions: [], // localização recusada
  });
  await ctx.addInitScript({ content: `try{ localStorage.setItem('parou_aviso_instalar','1'); localStorage.setItem('parou_bemvindo','visto'); localStorage.setItem('parou_festas_vistas','*'); localStorage.setItem('parou_tema','${tema}'); ${comFavs ? guardarFavs : ''} }catch(e){}` });
  await ctx.route(/tile\.openstreetmap\.org/, (r) => r.fulfill({ status: 200, contentType: 'image/png', body: PNG, headers: { 'access-control-allow-origin': '*' } }));
  const p = await ctx.newPage();
  const erros = [];
  p.on('pageerror', (e) => erros.push(String(e).slice(0, 200)));
  await p.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' });
  await p.waitForSelector('[data-teste="pontos-partida"]', { timeout: 45000 }).catch(() => {});
  await espera(1500);
  return { ctx, p, erros };
}
const visivel = (p, sel) => p.evaluate((sel) => { const e = document.querySelector(sel); if (!e) return false; const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; }, sel);
const saiDoEcra = (p, sel) => p.evaluate((sel) => [...document.querySelectorAll(sel)].some((e) => { const r = e.getBoundingClientRect(); return r.width > 0 && (r.left < -1 || r.right > window.innerWidth + 1); }), sel);

const mapaNitido = (p) => p.evaluate(() => { const e = document.querySelector('[data-teste="mapa-involucro"]'); return !!e && getComputedStyle(e).filter === 'none'; });
// paragens desenhadas no mapa e visíveis (não tapadas por nada)
// Longe (40 px) dos autocarros em direto: andam entre encontrar a paragem e tocar, e o toque abria o autocarro
// (15/12/2026: a bola da 1716 passou por cima da paragem e o teste falhou sem a app ter mal nenhum)
const paragemNoMapa = (p, saltar = 0) => p.evaluate((saltar) => {
  const autocarros = [...document.querySelectorAll('.leaflet-marker-icon:not(.custom-stop-marker-icon)')].map((b) => b.getBoundingClientRect())
    .filter((b) => b.width >= 4).map((b) => ({ x: b.left + b.width / 2, y: b.top + b.height / 2 }));
  for (const m of document.querySelectorAll('.leaflet-marker-icon.custom-stop-marker-icon')) {  // só paragens (os autocarros em direto também são marcadores)
    const r = m.getBoundingClientRect(); if (r.width < 4) continue;
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (autocarros.some((b) => Math.hypot(b.x - x, b.y - y) < 40)) continue;
    if (saltar-- > 0) continue;
    const el = document.elementFromPoint(x, y);
    if (el && (el === m || m.contains(el))) return { x, y, n: document.querySelectorAll('.leaflet-marker-icon.custom-stop-marker-icon').length };
  }
  return null;
}, saltar);
async function esperarParagem(p) { for (let i = 0; i < 40; i++) { const m = await paragemNoMapa(p); if (m) return m; await espera(500); } return null; }

// 1. sem favoritos
{
  const { ctx, p, erros } = await abrir(390, 'claro', false);
  ok('[sem favoritos] o mapa está nítido (sem desfoque)', await mapaNitido(p));
  ok('[sem favoritos] só o aviso pequeno no mapa (sem o convite grande por cima)', (await visivel(p, '[data-teste="convite-localizacao-pequeno"]')) && !(await visivel(p, '[data-teste="ativar-localizacao"]')));
  ok('[sem favoritos] pontos de partida na lista', await visivel(p, '[data-teste="pontos-partida"]'));
  const m = await esperarParagem(p);
  ok('[sem favoritos] o mapa tem paragens para tocar', !!m, m ? `${m.n} marcadores` : 'nenhuma');
  await p.screenshot({ path: `${SAIDA}/sem-localizacao-sem-favoritos.png` });
  if (m) {
    let aberto = false;
    for (let tentativa = 0; tentativa < 3 && !aberto; tentativa++) {
      const alvo = tentativa === 0 ? m : await paragemNoMapa(p, tentativa);
      if (!alvo) break;
      await p.touchscreen.tap(alvo.x, alvo.y);
      for (let i = 0; i < 20 && !aberto; i++) {
        aberto = await visivel(p, '.painel-paragem');
        // sítio com várias paragens: a app pergunta qual; escolhe-se a primeira
        const escolha = p.locator('[role="dialog"]', { hasText: 'Qual paragem?' });
        if (!aberto && await escolha.count()) await escolha.locator('button').filter({ hasNotText: 'Fechar' }).filter({ hasText: /\S/ }).first().tap().catch(() => {});
        if (!aberto) await espera(500);
      }
      if (!aberto) await p.keyboard.press('Escape').catch(() => {});
    }
    ok('[sem favoritos] tocar numa paragem do mapa abre as partidas', aberto);
    await p.screenshot({ path: `${SAIDA}/sem-localizacao-sem-favoritos-paragem.png` });
  }
  await p.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' });
  await p.waitForSelector('[data-teste="ativar-localizacao-pequeno"]', { timeout: 30000 }).catch(() => {});
  await p.locator('[data-teste="ativar-localizacao-pequeno"]').click().catch(() => {});
  await espera(1500);
  ok('[sem favoritos] «Ativar» mostra o convite completo', (await visivel(p, '[data-teste="ativar-localizacao"]')) || (await visivel(p, '[data-teste="tentar-localizacao"]')));
  ok('[sem favoritos] o botão de voltar diz «Voltar ao mapa»', /Voltar ao mapa/.test(await p.locator('[data-teste="voltar-favoritas"]').textContent().catch(() => '')));
  await p.locator('[data-teste="voltar-favoritas"]').click().catch(() => {});
  await espera(500);
  ok('[sem favoritos] «Voltar ao mapa» volta ao aviso pequeno', (await visivel(p, '[data-teste="convite-localizacao-pequeno"]')) && !(await visivel(p, '[data-teste="ativar-localizacao"]')));
  ok('[sem favoritos] sem erros na página', erros.length === 0, erros.join(' | '));
  await ctx.close();
}

// 2. com favoritos
for (const [w, tema] of [[390, 'claro'], [320, 'claro'], [390, 'escuro'], [1280, 'claro']]) {
  const nome = `[favoritas ${w} px, ${tema}]`;
  const { ctx, p, erros } = await abrir(w, tema, true);
  try { await p.waitForSelector('[data-teste="paragens-rapidas"]', { timeout: 20000 }); } catch { /* falha a seguir */ }
  ok(`${nome} a lista começa pelas paragens favoritas`, await p.evaluate(() => {
    const f = document.querySelector('[data-teste="paragens-rapidas"]'); const pp = document.querySelector('[data-teste="pontos-partida"]');
    return !!f && !!pp && (f.compareDocumentPosition(pp) & Node.DOCUMENT_POSITION_FOLLOWING) > 0;
  }));
  ok(`${nome} as duas favoritas`, (await p.locator('[data-teste="paragem-rapida"]').count()) >= 2);
  // espera que as partidas cheguem (nunca fica «a carregar»)
  let carregadas = false;
  for (let i = 0; i < 30 && !carregadas; i++) {
    carregadas = await p.evaluate(() => ![...document.querySelectorAll('[data-teste="paragem-rapida"]')].some((b) => /A carregar partidas/.test(b.textContent)));
    if (!carregadas) await espera(500);
  }
  const partidas = await p.evaluate(() => [...document.querySelectorAll('[data-teste="paragem-rapida"]')].filter((b) => /\d+ ?min|\d{2}:\d{2}|agora/i.test(b.textContent)).length);
  const textos = await p.evaluate(() => [...document.querySelectorAll('[data-teste="paragem-rapida"]')].map((b) => b.textContent.trim().slice(0, 120)));
  ok(`${nome} as partidas chegam (ou diz que não há)`, carregadas && textos.every((t) => /Sem partidas|Não foi possível|\d|chegar|agora/i.test(t)), JSON.stringify(textos));
  if (w === 390 && tema === 'claro') ok(`${nome} Campanhã tem próximas partidas`, partidas > 0, `${partidas} partidas`);
  ok(`${nome} o mapa está nítido`, await mapaNitido(p));
  ok(`${nome} só o aviso pequeno no mapa (sem o convite grande)`, (await visivel(p, '[data-teste="convite-localizacao-pequeno"]')) && !(await visivel(p, '[data-teste="ativar-localizacao"]')));
  ok(`${nome} nada sai do ecrã`, !(await saiDoEcra(p, '[data-teste="convite-localizacao-pequeno"], [data-teste="paragem-rapida"], [data-teste="partida-favorita"]')));
  const cont = await p.evaluate(() => {
    const el = document.querySelector('[data-teste="ativar-localizacao-pequeno"]'); const txt = document.querySelector('[data-teste="convite-localizacao-pequeno"] span.truncate');
    const fundoDe = (e) => { while (e) { const c = getComputedStyle(e).backgroundColor; if (c && !/rgba\(0, 0, 0, 0\)|transparent/.test(c)) return c; e = e.parentElement; } return 'rgb(255,255,255)'; };
    return [[getComputedStyle(el).color, fundoDe(el)], [getComputedStyle(txt).color, fundoDe(txt)]];
  }).catch(() => []);
  const valores = cont.map(([c, f]) => contraste(rgb(c), rgb(f)));
  ok(`${nome} contraste do aviso ≥ 4,5:1`, valores.length === 2 && valores.every((v) => v >= 4.5), valores.map((v) => v.toFixed(2)).join(', '));
  // o mapa mostra a zona das favoritas (Campanhã), não Lisboa
  const [qx] = quadrado(41.1501, -8.5861, 16);
  const zona = await p.evaluate(() => [...document.querySelectorAll('img.leaflet-tile')].map((i) => i.src.split('.org/')[1]).filter(Boolean));
  ok(`${nome} o mapa mostra Campanhã`, zona.some((z) => z.startsWith('16/') && Math.abs(Number(z.split('/')[1]) - qx) <= 2), zona.slice(0, 3).join(' '));
  await p.screenshot({ path: `${SAIDA}/sem-localizacao-${w}-${tema}.png` });
  if (w === 390 && tema === 'claro') {
    // tocar numa favorita abre a paragem
    await p.locator('[data-teste="paragem-rapida"]').first().click();
    await espera(1500);
    ok(`${nome} tocar numa favorita abre a paragem`, await p.evaluate(() => /Campanh/i.test(document.querySelector('.painel-paragem')?.textContent || '')));
    await p.screenshot({ path: `${SAIDA}/sem-localizacao-paragem.png` });
    await p.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' });
    await p.waitForSelector('[data-teste="ativar-localizacao-pequeno"]', { timeout: 30000 }).catch(() => {});
    await p.locator('[data-teste="ativar-localizacao-pequeno"]').click().catch(() => {});
    await espera(1500);
    ok(`${nome} «Ativar» mostra o convite completo (localização continua recusada)`, (await visivel(p, '[data-teste="ativar-localizacao"]')) || (await visivel(p, '[data-teste="tentar-localizacao"]')));
    await p.locator('[data-teste="voltar-favoritas"]').click().catch(() => {});
    await espera(500);
    ok(`${nome} «Ver as minhas paragens» volta ao aviso pequeno`, (await visivel(p, '[data-teste="convite-localizacao-pequeno"]')) && !(await visivel(p, '[data-teste="ativar-localizacao"]')));
  }
  ok(`${nome} sem erros na página`, erros.length === 0, erros.join(' | '));
  await ctx.close();
}
await browser.close();
console.log(`\n${falhas ? `${falhas} falhas` : 'Tudo OK'}`);
process.exit(falhas ? 1 : 0);
