// Sem localização (Dinis, 16/12/2026: «sem localização não deixa procurar percursos nem locais; o mapa devia mostrar a
// última posição do telemóvel»): a pesquisa «Para onde vais?» está à vista, o mapa mostra a última posição conhecida e
// Dinis, 17/12/2026: «sem localização não deve assumir que parto da última posição; deve deixar escrever de onde e para
// onde». Escolher um destino pergunta sempre «De onde partes?» (a última posição é só uma das opções); depois o
// percurso diz «De … a …» com «Mudar».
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
  await c.tap(); await espera(400);
  // no telemóvel a pesquisa abre em ecrã inteiro (17/12/2026); escreve-se lá
  const ecra = p.locator('[data-teste="pesquisa-ecra-inteiro"] input');
  await ((await ecra.count()) ? ecra : c).pressSequentially(texto, { delay: 60 });
  const sug = p.locator('[data-teste="pesquisa-resultados"] button, [data-teste="pesquisa-sem-localizacao"] button').filter({ hasText: /Campanh/i }).first();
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
  await espera(1500);
  const texto = await p.locator('body').innerText();
  ok('escolher o destino não calcula sozinho: pergunta «De onde partes?»', /De onde partes\?/.test(texto) && !/Como chegar/.test(texto));
  ok('… com o destino escrito («Para Campanhã»)', /Campanh/i.test(await p.locator('[data-teste="destino-pendente"]').innerText().catch(() => '')));
  const ultima = p.locator('[data-teste="partir-ultima-posicao"]');
  ok('… e a última posição conhecida como opção', await ultima.isVisible());
  await ultima.tap();
  let calcula = false;
  for (let i = 0; i < 20 && !calcula; i++) { await espera(1000); calcula = /Como chegar/.test(await p.locator('body').innerText()); }
  ok('escolher a última posição calcula o percurso', calcula);
  const mudar = p.locator('[data-teste="mudar-partida"]');
  ok('o percurso diz de onde parte e deixa mudar', (await mudar.count()) > 0 && /última posição conhecida/i.test(await mudar.innerText()), await mudar.innerText().catch(() => ''));
  if (await mudar.count()) {
    await mudar.tap(); await espera(1200);
    ok('«Mudar» volta a perguntar «De onde partes?»', /De onde partes\?/.test(await p.locator('body').innerText()));
    // escrever a partida à mão: o percurso volta a ser calculado a partir dela
    const campo = p.locator('input[placeholder="Rua, localidade ou paragem"]').first();
    await campo.tap(); await campo.pressSequentially('Trindade', { delay: 60 });
    const sugT = p.locator('button').filter({ hasText: /Trindade/ }).first();
    await sugT.waitFor({ timeout: 15000 }).catch(() => {});
    if (await sugT.count()) await sugT.tap();
    let novo = '';
    for (let i = 0; i < 20; i++) { await espera(1000); novo = await mudar.innerText().catch(() => ''); if (/Trindade/.test(novo)) break; }
    ok('escrever outra partida recalcula «De Trindade a Campanhã»', /Trindade/.test(novo) && /Campanh/.test(novo) && /Como chegar/.test(await p.locator('body').innerText()), novo.replace(/\s+/g, ' '));
  }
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
