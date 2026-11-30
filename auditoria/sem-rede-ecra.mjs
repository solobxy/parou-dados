// A PAROU sem rede, num browser a sério (Chromium) com o service worker ligado:
// 1. com rede, abre o Perto em Campanhã (dados reais) e guarda uma paragem favorita;
// 2. sem rede, a app abre (página inicial e /transportes), mostra «Sem rede · horários guardados de hoje, HH:MM»,
//    mostra as paragens que se viram e só partidas que ainda não passaram; paragem favorita com partidas guardadas;
//    o planeador nunca vem de uma cópia; o mapa usa os quadrados já vistos;
// 3. o aviso em 320/390/1280 px e nos temas (contraste ≥ 4,5:1, sem sair do ecrã);
// 4. a rede volta: «Ligação de volta», o aviso desaparece e as respostas voltam a vir da rede (tempo real intacto).
// Uso: BASE=http://127.0.0.1:3000 SAIDA=res node sem-rede-ecra.mjs   (CHROME=/caminho/do/chrome para usar outro browser)
import fs from 'fs';

let chromium;
try { ({ chromium } = await import('playwright')); } catch { ({ chromium } = await import('playwright-core')); }
const BASE = process.env.BASE || 'http://127.0.0.1:3000';
const SAIDA = process.env.SAIDA || 'res';
fs.mkdirSync(SAIDA, { recursive: true });
const UA_TEL = 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36';
const CAMPANHA = { latitude: 41.14871, longitude: -8.58483 };
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };
const nota = (txt) => console.log('NOTA   ', txt);
const espera = (ms) => new Promise((r) => setTimeout(r, ms));

const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});
const ctx = await browser.newContext({
  viewport: { width: 390, height: 844 }, locale: 'pt-PT', timezoneId: 'Europe/Lisbon', isMobile: true, hasTouch: true, userAgent: UA_TEL,
  geolocation: CAMPANHA, permissions: ['geolocation'], serviceWorkers: 'allow',
});
await ctx.addInitScript({ content: `try{ localStorage.setItem('parou_aviso_instalar','1'); localStorage.setItem('parou_bemvindo','visto'); }catch(e){}` });
// quadrados do mapa falsos (o servidor do mapa não é para testes); o Chromium passa por aqui também os pedidos do service worker
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg==', 'base64');
await ctx.route(/tile\.openstreetmap\.org/, (r) => r.fulfill({ status: 200, contentType: 'image/png', body: PNG, headers: { 'access-control-allow-origin': '*' } }));
const p = await ctx.newPage();
const erros = [];
p.on('pageerror', (e) => erros.push(String(e).slice(0, 200)));

const chavesGuardadas = () => p.evaluate(async () => {
  try { return (await (await caches.open('parou-sem-rede-api-v1')).keys()).map((r) => r.url); } catch { return []; }
});
const quadradosVistos = () => p.evaluate(() => Array.from(document.querySelectorAll('img.leaflet-tile')).filter((i) => i.complete && i.naturalWidth > 0).length);
async function esperarAte(fn, ms, passo = 500) {
  const fim = Date.now() + ms;
  for (;;) { const v = await fn().catch(() => null); if (v) return v; if (Date.now() > fim) return null; await espera(passo); }
}
function contraste(a, b) {
  const lum = (c) => { const [r, g, bb] = c.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * bb; };
  const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m);
  return (x + 0.05) / (y + 0.05);
}
const rgb = (s) => (String(s).match(/[\d.]+/g) || []).slice(0, 3).map(Number);

let paragem = null;
try {
  // ---------------------------------------------------------------- 1. com rede
  await p.goto(BASE + '/', { waitUntil: 'load', timeout: 60000 });
  await p.evaluate(() => navigator.serviceWorker.ready.then(() => true));
  if (!(await p.evaluate(() => Boolean(navigator.serviceWorker.controller)))) await p.reload({ waitUntil: 'load' });
  ok('[com rede] o service worker controla a página', await p.evaluate(() => Boolean(navigator.serviceWorker.controller)));
  const guardouPerto = await esperarAte(async () => (await chavesGuardadas()).some((u) => u.includes('/api/transit/nearby')), 90000, 1000);
  ok('[com rede] o «perto de mim» ficou guardado no telemóvel', Boolean(guardouPerto));
  // a paragem mais perto com partidas por vir, tal como ficou guardada
  paragem = await p.evaluate(async () => {
    const c = await caches.open('parou-sem-rede-api-v1');
    for (const r of (await c.keys()).reverse()) {
      if (!r.url.includes('/api/transit/nearby')) continue;
      const j = await (await c.match(r)).json();
      const s = (j.stops || []).find((x) => (x.nextDepartures || []).length > 0) || (j.stops || [])[0];
      if (s) return { id: s.id, nome: s.name };
    }
    return null;
  });
  ok('[com rede] há paragens à volta de Campanhã', Boolean(paragem), JSON.stringify(paragem));
  await esperarAte(async () => (await quadradosVistos()) > 0, 15000);
  const quadradosComRede = await quadradosVistos();
  await p.screenshot({ path: `${SAIDA}/sem-rede_0_com-rede.png` });

  // paragem favorita: ao fim de ~20 s a app guarda as próximas 40 partidas
  if (paragem) {
    await p.evaluate((id) => localStorage.setItem('parou_favorite_stops_v1', JSON.stringify([id])), paragem.id);
    await p.reload({ waitUntil: 'load' });
    const guardouFav = await esperarAte(async () => (await chavesGuardadas()).some((u) => u.includes('/departures') && u.includes('n=40')), 60000, 1000);
    ok('[com rede] a paragem favorita ficou com as próximas partidas guardadas (40)', Boolean(guardouFav));
  }
  await espera(1500);

  // ---------------------------------------------------------------- 2. sem rede
  await ctx.unroute(/tile\.openstreetmap\.org/); // sem rede, os quadrados só podem vir do que ficou guardado
  await ctx.setOffline(true);
  await p.reload({ waitUntil: 'domcontentloaded', timeout: 30000 });
  const abriu = await esperarAte(() => p.evaluate(() => (document.getElementById('root')?.children.length || 0) > 0 && !document.getElementById('parou-arranque')), 20000);
  ok('[sem rede] a app abre', Boolean(abriu));
  const aviso = p.locator('[data-aviso-rede="sem-rede"]');
  await aviso.waitFor({ state: 'visible', timeout: 20000 }).catch(() => {});
  const txtAviso = (await aviso.innerText().catch(() => '')).replace(/\s+/g, ' ').trim();
  ok('[sem rede] aviso «Sem rede · horários guardados de hoje, HH:MM»', /^Sem rede · horários guardados de (hoje|ontem), \d\d:\d\d$/.test(txtAviso), txtAviso);
  if (paragem) {
    const viu = await esperarAte(() => p.evaluate((n) => document.body.innerText.includes(n), paragem.nome), 20000);
    ok('[sem rede] mostra as paragens que se viram com rede', Boolean(viu), paragem.nome);
  }
  await p.screenshot({ path: `${SAIDA}/sem-rede_1_390.png` });
  const indicador = await p.locator('[data-estado-rede]').first().getAttribute('data-estado-rede').catch(() => null);
  ok('[sem rede] o Perto não diz «Ao vivo» (diz «Guardado»)', indicador === 'guardado', String(indicador));

  const api = await p.evaluate(async ({ lat, lon, id }) => {
    const out = {};
    const r = await fetch(`/api/transit/nearby?lat=${lat + 0.001}&lon=${lon}&radius=500&_t=${Date.now()}`).catch((e) => ({ erro: String(e) }));
    if (r.erro) out.perto = r; else {
      const j = await r.json();
      const agora = Date.now() / 1000;
      const deps = (j.stops || []).flatMap((s) => s.nextDepartures || []);
      out.perto = { guardado: r.headers.get('x-parou-guardado'), paragens: (j.stops || []).length, partidas: deps.length, passadas: deps.filter((d) => d.dep_epoch_secs && d.dep_epoch_secs < agora - 60).length, real: deps.filter((d) => d.isRealtime).length, veiculos: (j.vehicles || []).length };
    }
    if (id) {
      const f = await fetch(`/api/stops/${encodeURIComponent(id)}/departures?n=5`).catch((e) => ({ erro: String(e) }));
      out.fav = f.erro ? f : { guardado: f.headers.get('x-parou-guardado'), n: ((await f.json()).departures || []).length };
    }
    out.planeador = await fetch('/api/transit/plan-route?fromLat=41.1487&fromLon=-8.5848&toLat=41.15&toLon=-8.61').then((x) => `respondeu ${x.status}`, () => 'falhou');
    return out;
  }, { lat: CAMPANHA.latitude, lon: CAMPANHA.longitude, id: paragem?.id });
  ok('[sem rede] «perto de mim» a ~100 m de onde se guardou vem da cópia', api.perto && api.perto.guardado && api.perto.paragens > 0, JSON.stringify(api.perto));
  ok('[sem rede] nenhuma partida que já passou, nenhuma em «tempo real», nenhum veículo', api.perto && api.perto.passadas === 0 && api.perto.real === 0 && api.perto.veiculos === 0, JSON.stringify(api.perto));
  if (paragem) ok('[sem rede] paragem favorita: partidas guardadas (no máximo as 5 pedidas)', api.fav && api.fav.guardado && api.fav.n > 0 && api.fav.n <= 5, JSON.stringify(api.fav));
  ok('[sem rede] o planeador nunca vem de uma cópia', api.planeador === 'falhou', api.planeador);

  if (quadradosComRede > 0) {
    const q = await esperarAte(async () => (await quadradosVistos()) || null, 10000);
    ok('[sem rede] o mapa mostra os quadrados já vistos', (q || 0) > 0, `${q || 0} de ${quadradosComRede}`);
    const nMapa = await p.evaluate(async () => (await (await caches.open('parou-sem-rede-mapa-v1')).keys()).length).catch(() => 0);
    ok('[sem rede] os quadrados do mapa ficaram guardados no telemóvel', nMapa > 0, `${nMapa}`);
  } else nota('o mapa não mostrou quadrados com rede: guarda do mapa não verificada aqui');

  // ---------------------------------------------------------------- 3. aviso em vários tamanhos e temas
  for (const [largura, altura] of [[320, 700], [390, 844], [1280, 800]]) {
    for (const tema of ['claro', 'escuro', 'ambar', 'porto']) {
      await p.setViewportSize({ width: largura, height: altura });
      await p.evaluate((t) => { if (t === 'claro') localStorage.removeItem('parou_tema'); else localStorage.setItem('parou_tema', t); }, tema);
      await p.reload({ waitUntil: 'load', timeout: 30000 }).catch(() => {});
      const a = p.locator('[data-aviso-rede="sem-rede"]');
      await a.waitFor({ state: 'visible', timeout: 25000 }).catch(() => {});
      const m = await a.evaluate((el) => {
        const caixa = el.firstElementChild; const r = caixa.getBoundingClientRect(); const txt = caixa.querySelector('span');
        const cs = getComputedStyle(caixa); const ct = getComputedStyle(txt);
        return { esq: r.left, dir: r.right, larg: innerWidth, fundo: cs.backgroundColor, cor: ct.color, alto: r.height, linhas: Math.round(txt.getBoundingClientRect().height / parseFloat(ct.lineHeight)) };
      }).catch(() => null);
      const c = m ? contraste(rgb(m.fundo), rgb(m.cor)) : 0;
      ok(`[${largura} ${tema}] aviso visível, dentro do ecrã, contraste ≥ 4,5:1`, m && m.esq >= 0 && m.dir <= m.larg && c >= 4.5, m ? `contraste ${c.toFixed(1)}; ${Math.round(m.esq)}–${Math.round(m.dir)} de ${m.larg}px; ${m.linhas} linha(s)` : 'sem aviso');
      if (!m) await p.screenshot({ path: `${SAIDA}/sem-rede_aviso_${largura}_${tema}_falhou.png` });
      if (tema === 'claro' || largura === 390) await p.screenshot({ path: `${SAIDA}/sem-rede_aviso_${largura}_${tema}.png` });
    }
  }
  await p.evaluate(() => localStorage.removeItem('parou_tema'));
  await p.setViewportSize({ width: 390, height: 844 });
  await p.goto(BASE + '/transportes', { waitUntil: 'domcontentloaded' }).catch(() => {});
  const abriuHorarios = await esperarAte(() => p.evaluate(() => (document.getElementById('root')?.children.length || 0) > 0 && !/ERR_|não tem ligação|No internet/i.test(document.body.innerText)), 15000);
  ok('[sem rede] /transportes também abre', Boolean(abriuHorarios));
  await p.screenshot({ path: `${SAIDA}/sem-rede_2_transportes.png` });

  // ---------------------------------------------------------------- 4. a rede volta
  await p.goto(BASE + '/', { waitUntil: 'domcontentloaded' }).catch(() => {});
  await p.locator('[data-aviso-rede="sem-rede"]').waitFor({ state: 'visible', timeout: 15000 }).catch(() => {});
  await ctx.setOffline(false);
  const voltou = await esperarAte(() => p.locator('[data-aviso-rede="voltou"]').isVisible(), 5000, 200);
  ok('[rede de volta] «Ligação de volta»', Boolean(voltou));
  const foi = await esperarAte(async () => (await p.locator('[data-aviso-rede]').count()) === 0, 8000);
  ok('[rede de volta] o aviso desaparece', Boolean(foi));
  const fresco = await p.evaluate(async ({ lat, lon }) => {
    const r = await fetch(`/api/transit/nearby?lat=${lat}&lon=${lon}&radius=500&_t=${Date.now()}`);
    return { ok: r.ok, guardado: r.headers.get('x-parou-guardado') };
  }, { lat: CAMPANHA.latitude, lon: CAMPANHA.longitude });
  const indicador2 = await esperarAte(async () => (await p.locator('[data-estado-rede]').first().getAttribute('data-estado-rede').catch(() => null)) === 'ao-vivo', 5000);
  ok('[rede de volta] o Perto volta a dizer «Ao vivo»', Boolean(indicador2));
  ok('[rede de volta] as respostas vêm outra vez da rede (tempo real intacto)', fresco.ok && !fresco.guardado, JSON.stringify(fresco));
  ok('sem erros na página', erros.length === 0, erros.join(' | '));
} catch (e) {
  ok('o teste correu até ao fim', false, String(e).slice(0, 300));
  await p.screenshot({ path: `${SAIDA}/sem-rede_erro.png` }).catch(() => {});
}
await browser.close();
console.log(falhas ? `\n${falhas} FALHA(S)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
