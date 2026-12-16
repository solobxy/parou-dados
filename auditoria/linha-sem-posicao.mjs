// Linha aberta no mapa sem nenhum autocarro a enviar a posição (Dinis, 16/12/2026: «o 8007 não aparece no mapa»; a UNIR
// não estava a mandar a posição de nenhum autocarro do 8007). O mapa já não fica só vazio: diz porquê e que os horários
// previstos continuam a valer. Com um autocarro a enviar a posição, o aviso não aparece.
// Uso: BASE=http://127.0.0.1:3000 node linha-sem-posicao.mjs
let chromium;
try { ({ chromium } = await import('playwright')); } catch { ({ chromium } = await import('playwright-core')); }
const BASE = process.env.BASE || 'http://127.0.0.1:3000';
const UA = 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});

async function abrirLinha(comAutocarro) {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, userAgent: UA, locale: 'pt-PT', geolocation: { latitude: 41.1496, longitude: -8.6109 }, permissions: ['geolocation'] });
  await ctx.addInitScript(`try{localStorage.setItem('parou_bem_vindo_visto','1');localStorage.setItem('parou_onboarding_done','1');localStorage.setItem('parou_localizacao_ok','1')}catch{}`);
  const p = await ctx.newPage();
  let linhaPedida = '';
  await p.route('**/api/transit/veiculos**', async (route) => {
    const u = new URL(route.request().url());
    const linhas = (u.searchParams.get('linhas') || '').split(',').filter(Boolean);
    if (linhas.length) linhaPedida = linhas[0];
    const agora = Math.floor(Date.now() / 1000);
    const veiculos = comAutocarro && linhas.length
      ? [{ id: `${linhas[0].split(':')[0]}:999`, op: linhas[0].split(':')[0], linha: linhas[0].split(':')[1], lat: 41.15, lon: -8.61, rumo: 90, vel: 5, t: agora - 10 }]
      : [];
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ veiculos, agora }) });
  });
  await p.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' });
  // uma partida de autocarro (número de linha) que abre o percurso
  const partidas = p.locator('[data-teste="partida-perto"][role="button"]');
  await partidas.first().waitFor({ timeout: 40000 }).catch(() => {});
  const n = await partidas.count();
  let escolhida = null;
  for (let i = 0; i < n; i++) {
    const rotulo = (await partidas.nth(i).getAttribute('aria-label')) || '';
    if (/linha \d{2,4}\b/.test(rotulo)) { escolhida = partidas.nth(i); break; }
  }
  if (!escolhida) { await ctx.close(); return { semPartida: true }; }
  const rotulo = await escolhida.getAttribute('aria-label');
  await escolhida.scrollIntoViewIfNeeded();
  await escolhida.tap();
  const aviso = p.locator('[data-teste="linha-sem-posicao"]');
  let visivel = false;
  for (let i = 0; i < 20 && !visivel; i++) { await espera(1000); visivel = await aviso.isVisible().catch(() => false); }
  const texto = visivel ? await aviso.innerText() : '';
  await ctx.close();
  return { rotulo, linhaPedida, visivel, texto };
}

const sem = await abrirLinha(false);
if (sem.semPartida) {
  console.log('NOTA    nenhuma partida de autocarro perto (dados em direto em baixo?): teste não feito');
} else {
  ok('linha aberta sem autocarros a enviar a posição: o mapa diz porquê', sem.visivel, `${sem.rotulo} (${sem.linhaPedida})`);
  ok('… e diz que os horários previstos continuam a valer', /horários previstos/.test(sem.texto), sem.texto);
  const com = await abrirLinha(true);
  ok('com um autocarro a enviar a posição, o aviso não aparece', !com.visivel, `${com.rotulo} (${com.linhaPedida})`);
}
await browser.close();
console.log(falhas ? `${falhas} FALHA(S)` : 'Tudo certo');
process.exit(falhas ? 1 : 0);
