// No computador o mapa do «Perto» enche a altura do painel, em qualquer altura de ecrã.
// A 22/12/2026 viu-se que em portáteis de 1366×768 o mapa ficava com 242 px (e 96 px com uma paragem aberta em 1280×620):
// as classes «[@media(max-height:…)]:h-…», feitas para telemóveis baixos, ganhavam a «lg:h-full».
// Uso: [CHROME=<caminho>] BASE=http://127.0.0.1:3000 node auditoria/mapa-altura.mjs [chromium|webkit|firefox]
import * as pw from 'playwright';
const BASE = process.env.BASE || 'http://127.0.0.1:3000';
const motor = process.argv[2] || 'chromium';
const b = await pw[motor].launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
for (const [w, h] of [[1366, 768], [1366, 650], [1280, 620], [1024, 700], [1440, 900], [1920, 1080]]) {
  const c = await b.newContext({ viewport: { width: w, height: h }, geolocation: { latitude: 41.1482, longitude: -8.611 }, permissions: ['geolocation'], locale: 'pt-PT' });
  const p = await c.newPage();
  await p.goto(BASE + '/', { waitUntil: 'domcontentloaded' });
  await p.locator('.leaflet-marker-icon:has(.parou-pg)').first().waitFor({ state: 'attached', timeout: 25000 }).catch(() => {});
  const medir = () => p.evaluate(() => { const a = (s) => Math.round(document.querySelector(s)?.getBoundingClientRect().height || 0); return { mapa: a('.perto-mapa'), painel: a('.d6-sheet'), pega: document.querySelector('.d6-grabber')?.getClientRects().length || 0 }; });
  const ver = async (nome) => { const m = await medir(); ok(`${w}×${h} ${nome}: o mapa enche a altura`, m.painel > 400 && m.mapa >= m.painel - 2, JSON.stringify(m)); return m; };
  const m = await ver('início');
  ok(`${w}×${h}: sem a pega dos telemóveis`, m.pega === 0);
  const pinos = p.locator('.leaflet-marker-icon:has(.parou-pg)');
  const n = await pinos.count();
  if (n) { await pinos.nth(Math.min(6, n - 1)).dispatchEvent('click').catch(() => {}); await p.waitForTimeout(2000); await ver('paragem aberta'); }
  await c.close();
}
await b.close();
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
