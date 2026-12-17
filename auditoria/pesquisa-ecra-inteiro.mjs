// Dinis, 17/12/2026: «ao procurar uma rua ou um sítio, a pesquisa devia abrir em ecrã inteiro: mal se vê o que está escrito».
// No telemóvel, tocar em «Para onde vais?» abre a pesquisa em ecrã inteiro: a lista ocupa o ecrã, a letra é grande,
// o «voltar» do telemóvel fecha-a, escolher um resultado fecha-a e calcula o percurso; em 320 px nada sai para o lado.
// No computador continua a lista por baixo da caixa.
// Uso: BASE=http://127.0.0.1:3000 SAIDA=../res node pesquisa-ecra-inteiro.mjs
let chromium;
try { ({ chromium } = await import('playwright')); } catch { ({ chromium } = await import('playwright-core')); }
const BASE = process.env.BASE || 'http://127.0.0.1:3000';
const SAIDA = process.env.SAIDA || '.';
const UA = 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});
const erros = [];

async function abrir(w, h, telemovel = true) {
  const ctx = await browser.newContext({
    viewport: { width: w, height: h }, isMobile: telemovel, hasTouch: telemovel, userAgent: telemovel ? UA : undefined, locale: 'pt-PT',
    geolocation: { latitude: 38.7369, longitude: -9.1427, accuracy: 15 }, permissions: ['geolocation'],
  });
  await ctx.addInitScript(`try{localStorage.setItem('parou_bem_vindo_visto','1');localStorage.setItem('parou_onboarding_done','1')}catch{}`);
  const p = await ctx.newPage();
  p.on('pageerror', (e) => erros.push(String(e)));
  await p.goto(`${BASE}/`, { waitUntil: 'load', timeout: 60000 });
  await espera(7000);
  return { ctx, p };
}
const ecra = (p) => p.locator('[data-teste="pesquisa-ecra-inteiro"]');

{
  const { ctx, p } = await abrir(390, 844);
  const campo = p.locator('input[placeholder="Para onde vais?"]:visible').first();
  await campo.tap({ timeout: 10000 }); await espera(600);
  ok('telemóvel: tocar na pesquisa abre o ecrã inteiro', await ecra(p).isVisible());
  const caixa = await ecra(p).boundingBox();
  ok('… que ocupa o ecrã todo', !!caixa && caixa.width >= 389 && caixa.height >= 600, JSON.stringify(caixa));
  ok('… com o cursor no campo', await p.evaluate(() => !!document.activeElement?.closest('[data-teste="pesquisa-ecra-inteiro"]')));
  await p.keyboard.type('colombo', { delay: 40 });
  const lista = p.locator('[data-teste="pesquisa-resultados"] button');
  await lista.first().waitFor({ timeout: 15000 }).catch(() => {});
  const n = await lista.count();
  ok('os resultados aparecem na lista do ecrã inteiro', n > 0, `n=${n}`);
  if (n) {
    const tam = await lista.first().evaluate((b) => {
      const sp = b.querySelectorAll('span span');
      return { titulo: parseFloat(getComputedStyle(sp[0]).fontSize), sub: sp[1] ? parseFloat(getComputedStyle(sp[1]).fontSize) : 0, alt: b.getBoundingClientRect().height };
    });
    ok('nome com letra de 16 px e local com 14 px', tam.titulo >= 16 && (tam.sub === 0 || tam.sub >= 14), JSON.stringify(tam));
    ok('cada resultado tem pelo menos 64 px de altura (fácil de tocar)', tam.alt >= 63.5, String(tam.alt));
  }
  await p.screenshot({ path: `${SAIDA}/pesquisa-ecra-inteiro_390.png` });
  await p.goBack(); await espera(800);
  ok('o «voltar» do telemóvel fecha a pesquisa', !(await ecra(p).isVisible()));
  ok('… e continua na PAROU', p.url().startsWith(BASE));
  await campo.tap(); await espera(600);
  const alvo = ecra(p).locator('input');
  await alvo.fill('colombo');
  await lista.first().waitFor({ timeout: 15000 }).catch(() => {});
  if (await lista.count()) await lista.first().tap();
  await espera(2500);
  ok('escolher um resultado fecha a pesquisa', !(await ecra(p).isVisible()));
  ok('… e mostra o percurso', /Como chegar|A calcular|Sem ligações|percurso/i.test(await p.locator('body').innerText()));
  await ctx.close();
}
{
  const { ctx, p } = await abrir(320, 640);
  await p.locator('input[placeholder="Para onde vais?"]:visible').first().tap({ timeout: 10000 }); await espera(500);
  await ecra(p).locator('input').fill('estação de santa apolónia');
  await espera(3000);
  const larg = await p.evaluate(() => document.documentElement.scrollWidth);
  ok('320 px: nada sai para o lado', larg <= 320, String(larg));
  await p.screenshot({ path: `${SAIDA}/pesquisa-ecra-inteiro_320.png` });
  await ctx.close();
}
{
  const { ctx, p } = await abrir(1280, 800, false);
  const campo = p.locator('input[placeholder="Para onde vais?"]:visible').first();
  await campo.click({ timeout: 10000 }); await campo.fill('colombo'); await espera(2500);
  ok('computador: sem ecrã inteiro (a lista fica por baixo da caixa)', !(await ecra(p).isVisible()));
  ok('… e a lista aparece', await p.locator('button:visible:has-text("Colombo")').first().isVisible().catch(() => false));
  await ctx.close();
}
ok('sem erros de JavaScript', erros.length === 0, erros.join(' | '));
await browser.close();
console.log(falhas ? `${falhas} FALHA(S)` : 'Tudo certo');
process.exit(falhas ? 1 : 0);
