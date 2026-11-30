// Tocar duas vezes no mapa aproxima (pedido no Reddit, 30/11/2026). A app bloqueia o duplo toque na página (para não
// fazer zoom ao ecrã inteiro), mas o mapa tem de ficar de fora desse bloqueio: no Perto e no mapa dos alertas.
// Fora do mapa o duplo toque continua bloqueado.
// Uso: BASE=http://127.0.0.1:3000 SAIDA=res node mapa-duplo-toque.mjs   (CHROME=/caminho/do/chrome para usar outro browser)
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

const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});
const ctx = await browser.newContext({
  viewport: { width: 390, height: 844 }, locale: 'pt-PT', timezoneId: 'Europe/Lisbon', isMobile: true, hasTouch: true, userAgent: UA_TEL,
  geolocation: { latitude: 41.14871, longitude: -8.58483 }, permissions: ['geolocation'],
});
await ctx.addInitScript({ content: `try{ localStorage.setItem('parou_aviso_instalar','1'); localStorage.setItem('parou_bemvindo','visto'); }catch(e){}` });
await ctx.route(/tile\.openstreetmap\.org/, (r) => r.fulfill({ status: 200, contentType: 'image/png', body: PNG, headers: { 'access-control-allow-origin': '*' } }));

// nível de zoom do mapa: o maior z dos quadrados pedidos que estão no ecrã
const zoomDe = (p, sel) => p.evaluate((sel) => {
  const m = document.querySelector(sel); if (!m) return null;
  const zs = [...m.querySelectorAll('.leaflet-tile-container')].filter((c) => getComputedStyle(c).opacity !== '0' && c.querySelector('img'))
    .map((c) => Number(/\/(\d+)\/\d+\/\d+\.png/.exec(c.querySelector('img').src)?.[1])).filter(Number.isFinite);
  return zs.length ? Math.max(...zs) : null;
}, sel);

// ponto livre do mapa (sem marcadores nem botões por cima)
const pontoLivre = (p, sel) => p.evaluate((sel) => {
  const m = document.querySelector(sel); if (!m) return null;
  const r = m.getBoundingClientRect();
  for (let fy = 0.5; fy < 0.9; fy += 0.05) for (let fx = 0.3; fx < 0.75; fx += 0.05) {
    const x = r.left + r.width * fx, y = r.top + r.height * fy;
    const e = document.elementFromPoint(x, y);
    if (e && (e === m || e.classList.contains('leaflet-tile') || e.classList.contains('leaflet-tile-container'))) return { x, y };
  }
  return null;
}, sel);

async function duploToque(p, x, y) {
  await p.touchscreen.tap(x, y); await espera(110); await p.touchscreen.tap(x, y);
}

for (const [nome, url, sel, pronto] of [
  ['Perto', '/', '.perto-mapa .leaflet-container', '[data-teste="paragem-perto"]:visible'],
  ['Alertas', '/mapa', '.leaflet-container', '.leaflet-container'],
]) {
  const p = await ctx.newPage();
  await p.goto(`${BASE}${url}`, { waitUntil: 'domcontentloaded' });
  try { await p.waitForSelector(pronto, { timeout: 45000 }); } catch { /* segue: o teste diz o que falta */ }
  const fechar = p.locator('[data-teste="ponto-diario-fechar"]');
  if (await fechar.count()) await fechar.first().click({ timeout: 2000 }).catch(() => {});
  await p.waitForSelector(sel, { timeout: 30000 }).catch(() => {});
  await espera(2500);
  const z0 = await zoomDe(p, sel);
  const pt = await pontoLivre(p, sel);
  ok(`[${nome}] mapa no ecrã com um sítio livre para tocar`, z0 != null && !!pt, JSON.stringify({ z0, pt }));
  if (z0 == null || !pt) { await p.close(); continue; }
  await duploToque(p, pt.x, pt.y);
  await espera(1500);
  const z1 = await zoomDe(p, sel);
  ok(`[${nome}] tocar duas vezes no mapa aproxima um nível`, z1 === z0 + 1, `${z0} -> ${z1}`);
  await p.screenshot({ path: `${SAIDA}/mapa-duplo-toque-${nome.toLowerCase()}.png` });
  await p.close();
}

// Fora do mapa o duplo toque continua bloqueado (não faz zoom à página)
{
  const p = await ctx.newPage();
  await p.goto(`${BASE}/mapa`, { waitUntil: 'domcontentloaded' });
  await p.waitForSelector('.leaflet-container', { timeout: 45000 }).catch(() => {});
  await espera(1500);
  await p.evaluate(() => { window.__bloqueados = 0; document.addEventListener('touchend', (e) => { setTimeout(() => { if (e.defaultPrevented) window.__bloqueados++; }, 0); }, true); });
  const fora = await p.evaluate(() => { const h = document.querySelector('header') || document.body; const r = h.getBoundingClientRect(); return { x: r.left + 120, y: r.top + Math.min(30, r.height / 2) }; });
  await duploToque(p, fora.x, fora.y);
  await espera(400);
  ok('fora do mapa o duplo toque continua bloqueado', (await p.evaluate(() => window.__bloqueados)) >= 1);
  await p.close();
}

await browser.close();
console.log(`\n${falhas ? `${falhas} falhas` : 'Tudo OK'}`);
process.exit(falhas ? 1 : 0);
