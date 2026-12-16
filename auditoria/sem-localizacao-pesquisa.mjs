// Sem localização (Dinis, 16/12/2026: «sem localização não deixa procurar percursos nem locais; o mapa devia mostrar a
// última posição do telemóvel»): a pesquisa «Para onde vais?» está à vista, o mapa mostra a última posição conhecida e
// escolher um destino calcula o percurso a partir dela. Sem posição guardada, pergunta «De onde partes?».
// Uso: BASE=http://127.0.0.1:3000 node sem-localizacao-pesquisa.mjs
let chromium;
try { ({ chromium } = await import('playwright')); } catch { ({ chromium } = await import('playwright-core')); }
const BASE = process.env.BASE || 'http://127.0.0.1:3000';
const UA = 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});

async function abrir(comPosicao) {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, userAgent: UA, locale: 'pt-PT', permissions: [] });
  const pos = { latitude: 41.2280, longitude: -8.5690, accuracy: 20, timestamp: Date.now() - 3 * 3600e3 };
  await ctx.addInitScript(`try{localStorage.setItem('parou_bem_vindo_visto','1');localStorage.setItem('parou_onboarding_done','1');${comPosicao ? `localStorage.setItem('parou_ultima_posicao', ${JSON.stringify(JSON.stringify(pos))});` : ''}}catch{}`);
  const p = await ctx.newPage();
  await p.goto(`${BASE}/`, { waitUntil: 'load' });
  await espera(6000);
  return { ctx, p };
}
async function procurar(p, texto) {
  const c = p.locator('[data-teste="pesquisa-sem-localizacao"] input');
  await c.tap(); await c.pressSequentially(texto, { delay: 60 });
  const sug = p.locator('[data-teste="pesquisa-sem-localizacao"] button').filter({ hasText: /Campanh/i }).first();
  await sug.waitFor({ timeout: 15000 }).catch(() => {});
  if (await sug.count()) await sug.tap();
  return (await sug.count()) > 0 || true;
}

{
  const { ctx, p } = await abrir(true);
  ok('sem localização: a pesquisa «Para onde vais?» está à vista', await p.locator('[data-teste="pesquisa-sem-localizacao"] input').isVisible());
  ok('o mapa mostra a última posição conhecida', (await p.locator('[data-teste="ultima-posicao"]').count()) === 1);
  ok('o aviso «Ativar» continua lá', await p.locator('[data-teste="ativar-localizacao-pequeno"]').isVisible());
  await procurar(p, 'Campanha');
  let calcula = false;
  for (let i = 0; i < 20 && !calcula; i++) { await espera(1000); calcula = /Como chegar/.test(await p.locator('body').innerText()); }
  ok('escolher um destino calcula o percurso a partir da última posição', calcula);
  await ctx.close();
}
{
  const { ctx, p } = await abrir(false);
  ok('sem posição guardada: a pesquisa também está à vista', await p.locator('[data-teste="pesquisa-sem-localizacao"] input').isVisible());
  ok('sem posição guardada: nenhum ponto de última posição', (await p.locator('[data-teste="ultima-posicao"]').count()) === 0);
  await procurar(p, 'Campanha');
  await espera(1500);
  ok('… e pergunta «De onde partes?»', /De onde partes\?/.test(await p.locator('body').innerText()));
  await ctx.close();
}
await browser.close();
console.log(falhas ? `${falhas} FALHA(S)` : 'Tudo certo');
process.exit(falhas ? 1 : 0);
