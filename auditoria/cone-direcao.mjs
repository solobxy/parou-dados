// Testa, num browser simulado (Chromium), para onde aponta o cone de direção junto ao ponto da tua posição:
//   - a pé (2,4 m/s para este, como quem anda depressa) com a bússola a dizer sul: o cone aponta para onde o telemóvel
//     aponta (sul), não para a direção em que o GPS acha que se anda. Falha encontrada a 02/12/2026 (o Dinis a pé, cone
//     torto): o cone passava para o rumo da viagem a partir de 2 m/s, e a pé esse rumo é o ruído do GPS;
//   - de autocarro (9 m/s para este) com a bússola a dizer sul: o cone segue o rumo da viagem (este), porque dentro do
//     autocarro o telemóvel aponta para qualquer lado;
//   - a pé sem bússola: o cone usa o rumo da viagem (melhor do que nada).
// A posição muda de segundo a segundo (setGeolocation); a bússola é um evento «deviceorientationabsolute» simulado.
// Não é num telemóvel a sério.
import { chromium } from 'playwright';
import fs from 'fs';

const BASE = process.env.BASE || 'http://127.0.0.1:3000';
const SAIDA = process.env.SAIDA || 'res';
fs.mkdirSync(SAIDA, { recursive: true });
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg==', 'base64');
const res = { testes: [], notas: [] };
const ok = (nome, cond, extra = '') => { res.testes.push({ nome, ok: !!cond, extra: String(extra) }); console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };

const LAT0 = 41.1496, LON0 = -8.6109, M = 111320, COS = Math.cos(LAT0 * Math.PI / 180);
const ll = (x, y) => ({ latitude: LAT0 + y / M, longitude: LON0 + x / (M * COS), accuracy: 8 });
const difAng = (a, b) => { let d = Math.abs(a - b) % 360; return d > 180 ? 360 - d : d; };

async function abrir(browser) {
  const ctx = await browser.newContext({
    viewport: { width: 390, height: 780 }, hasTouch: true, isMobile: true, locale: 'pt-PT', timezoneId: 'Europe/Lisbon', permissions: ['geolocation'],
    geolocation: ll(0, 0), serviceWorkers: 'block',
    userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36',
  });
  await ctx.addInitScript({ content: `try{ Object.defineProperty(Navigator.prototype,'webdriver',{get:()=>false,configurable:true}); localStorage.setItem('parou_tema','escuro'); localStorage.setItem('parou_aviso_instalar','1'); localStorage.setItem('parou_bemvindo','visto'); localStorage.setItem('parou_festas_vistas','*'); localStorage.setItem('parou_localizacao_ok','1'); }catch(e){}` });
  await ctx.route(/(tile|openstreetmap|arcgisonline|cartocdn|basemaps)\./i, (rt) => rt.fulfill({ status: 200, contentType: 'image/png', body: PNG }));
  await ctx.route('**/api/transit/nearby**', (rt) => rt.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ stops: [], vehicles: [], alerts: [], radiusMeters: 500, timestamp: new Date().toISOString() }) }));
  const p = await ctx.newPage();
  await p.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' });
  await p.waitForSelector('.custom-user-marker-icon [data-cone]', { state: 'attached', timeout: 45000 });
  return { ctx, p };
}

const conePonto = (p) => p.evaluate(() => {
  const c = document.querySelector('.custom-user-marker-icon [data-cone]');
  if (!c) return null;
  const m = /rotate\(([-\d.]+)deg\)/.exec(c.style.transform || '');
  return { graus: m ? ((Number(m[1]) % 360) + 360) % 360 : null, visivel: c.style.opacity === '1' };
});

const bussola = (p, rumo) => p.evaluate((r) => {
  // telemóvel quase deitado: rumo = 360 - alpha
  const e = new DeviceOrientationEvent('deviceorientationabsolute', { alpha: (360 - r) % 360, beta: 10, gamma: 0, absolute: true });
  window.dispatchEvent(e);
}, rumo);

/** Anda para este a `vel` m/s durante `seg` segundos (uma posição por segundo, com 1,5 m de ruído), com a bússola a `rumo` */
async function andar(ctx, p, vel, seg, rumo, x0 = 0) {
  let x = x0;
  for (let i = 0; i < seg; i++) {
    x += vel;
    const ruido = () => (Math.random() - 0.5) * 3;
    await ctx.setGeolocation(ll(x + ruido(), ruido()));
    if (rumo !== null) for (let k = 0; k < 4; k++) { await bussola(p, rumo); await p.waitForTimeout(250); }
    else await p.waitForTimeout(1000);
  }
  return x;
}

const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--no-sandbox'] });
try {
  // 1) a pé, bússola a sul
  {
    const { ctx, p } = await abrir(browser);
    await andar(ctx, p, 2.4, 25, 180);
    const c = await conePonto(p);
    await p.screenshot({ path: `${SAIDA}/cone-a-pe.png` });
    ok('a pé: o cone aponta para onde o telemóvel aponta (sul)', c && c.visivel && c.graus !== null && difAng(c.graus, 180) < 25, JSON.stringify(c));
    await ctx.close();
  }
  // 2) de autocarro, bússola a sul
  {
    const { ctx, p } = await abrir(browser);
    await andar(ctx, p, 9, 25, 180);
    const c = await conePonto(p);
    ok('de autocarro: o cone segue o rumo da viagem (este)', c && c.visivel && c.graus !== null && difAng(c.graus, 90) < 25, JSON.stringify(c));
    await ctx.close();
  }
  // 3) a pé sem bússola
  {
    const { ctx, p } = await abrir(browser);
    await andar(ctx, p, 2.4, 25, null);
    const c = await conePonto(p);
    ok('a pé sem bússola: o cone usa o rumo da viagem (este) ou não aparece', c && (!c.visivel || (c.graus !== null && difAng(c.graus, 90) < 35)), JSON.stringify(c));
    await ctx.close();
  }
} finally {
  await browser.close();
}
fs.writeFileSync(`${SAIDA}/cone-direcao.json`, JSON.stringify(res, null, 1));
const falhas = res.testes.filter((t) => !t.ok).length;
console.log(`\n${res.testes.length - falhas}/${res.testes.length} testes OK`);
process.exit(falhas ? 1 : 0);
