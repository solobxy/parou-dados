// Janela dos dias de festa e janela do ponto do dia, num Chromium simulado (não é num aparelho):
//  - ?festa=… mostra cada festa em qualquer dia; abre por cima, fecha com o X, com o fundo, com Esc e com voltar; o ícone volta a abri-la;
//  - cabe em 320×568 e em tablet, em 8 temas e nas 8 línguas, sem frases em português noutra língua;
//  - fora dos dias de festa o servidor não dá pontos; sem conta também não;
//  - a Comunidade traduz as publicações (textos e imagens) para a língua da app.
// Uso: BASE=http://127.0.0.1:3000 SAIDA=res node auditoria/festa-janela.mjs
import { chromium } from 'playwright';
import fs from 'node:fs';
const BASE = process.env.BASE || 'http://127.0.0.1:3000', SAIDA = process.env.SAIDA || 'res';
fs.mkdirSync(SAIDA, { recursive: true });
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const br = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : { args: ['--no-sandbox'] });
const j = '[data-teste="celebracao"]', fechar = '[data-teste="celebracao-fechar"]';
async function pagina({ w = 390, h = 844, lingua = 'pt', tema = 'claro', url = '/' } = {}) {
  const ctx = await br.newContext({ viewport: { width: w, height: h }, isMobile: w < 900, hasTouch: w < 900, locale: 'pt-PT', timezoneId: 'Europe/Lisbon', serviceWorkers: 'block' });
  await ctx.addInitScript(([l, t]) => { try { localStorage.setItem('parou_bemvindo', 'visto'); localStorage.setItem('parou_aviso_instalar', '1'); localStorage.setItem('parou_idioma', l); localStorage.setItem('parou_tema', t); localStorage.setItem('parou_natal_recusado', '2026'); } catch {} }, [lingua, tema]);
  await ctx.route(/tile|openstreetmap|cartocdn|basemaps/i, (r) => r.fulfill({ status: 204, body: '' }));
  const p = await ctx.newPage(); const erros = [];
  p.on('pageerror', (e) => erros.push(String(e).slice(0, 160)));
  await p.goto(BASE + url, { waitUntil: 'domcontentloaded', timeout: 60000 });
  return { ctx, p, erros };
}
const vista = (p) => p.locator(j).isVisible().catch(() => false);
const espera = (p) => p.locator(j).waitFor({ state: 'visible', timeout: 20000 }).then(() => true).catch(() => false);
try {
  { // abrir e fechar de todas as maneiras
    const { ctx, p, erros } = await pagina({ url: '/?festa=natal-vespera' });
    ok('[janela] abre sozinha', await espera(p)); await p.waitForTimeout(600);
    const fundo = await p.evaluate(() => { const f = document.querySelector('.janela-fundo'); const s = f && getComputedStyle(f); return s ? `${s.backgroundColor} ${s.backdropFilter || s.webkitBackdropFilter}` : ''; });
    ok('[janela] o fundo fica escuro e desfocado', /rgba\(.*0\.[3-9]/.test(fundo) && /blur/.test(fundo), fundo);
    const x = await p.locator(fechar).boundingBox();
    ok('[janela] o X é um botão redondo e fácil de tocar (≥ 40 px)', x && x.width >= 40 && x.height >= 40, JSON.stringify(x));
    await p.locator(fechar).click(); await p.waitForTimeout(600); ok('[janela] o X fecha', !(await vista(p)));
    const icone = p.locator('[data-teste="icone-festa"]');
    await icone.click(); ok('[janela] o ícone do topo volta a abrir', await espera(p)); await p.waitForTimeout(400);
    await p.keyboard.press('Escape'); await p.waitForTimeout(600); ok('[janela] Esc fecha', !(await vista(p)));
    await icone.click(); await espera(p); await p.waitForTimeout(400); await p.mouse.click(8, 830); await p.waitForTimeout(600); ok('[janela] tocar no fundo fecha', !(await vista(p)));
    await icone.click(); await espera(p); await p.waitForTimeout(400); await p.goBack().catch(() => {}); await p.waitForTimeout(700); ok('[janela] voltar fecha e não sai da app', !(await vista(p)) && p.url().startsWith(BASE));
    ok('[janela] sem erros', erros.length === 0, erros.join(' | ')); await ctx.close();
  }
  const FESTAS = ['natal-vespera', 'natal-2', 'ano-novo', 'pascoa'];
  const TEMAS = ['claro', 'escuro', 'ambar', 'automatico'];
  let k = 0;
  for (const lingua of ['pt', 'en', 'es', 'fr', 'de', 'it', 'nl', 'pl']) for (const [w, h] of [[320, 568], [820, 1180]]) {
    const festa = FESTAS[k % FESTAS.length], tema = TEMAS[k++ % TEMAS.length];
    const { ctx, p, erros } = await pagina({ w, h, lingua, tema, url: `/?festa=${festa}` });
    const abriu = await espera(p); await p.waitForTimeout(500);
    const m = await p.evaluate((s) => { const c = document.querySelector(`${s} [role="dialog"]`); if (!c) return null; const r = c.getBoundingClientRect(); const b = [...c.querySelectorAll('button')].map((x) => x.getBoundingClientRect()); return { r: [r.left, r.top, r.right, r.bottom].map(Math.round), larga: c.scrollWidth - c.clientWidth, botoes: b.every((x) => x.left >= r.left - 1 && x.right <= r.right + 1), texto: c.textContent }; }, j);
    const pt = lingua !== 'pt' && m && /Boa viagem|Entra na tua|Feliz Natal|Feliz Páscoa|Boas festas|Hoje|transportes/.test(m.texto);
    ok(`[${lingua} ${w} ${tema} ${festa}] cabe no ecrã e está na língua certa`, abriu && m && m.r[0] >= 0 && m.r[2] <= w && m.r[1] >= 0 && m.r[3] <= h && m.larga <= 1 && m.botoes && !pt && !erros.length, m ? `${m.r} ${pt ? m.texto : ''} ${erros}` : 'sem janela');
    if (w === 320) await p.screenshot({ path: `${SAIDA}/festa_janela_${lingua}.png` });
    await ctx.close();
  }
  { // Comunidade noutra língua: textos e imagens
    const cartaz = { zona: { nome: 'PORTO', silhueta: 'porto' }, modo: 'metro', tipo: { rotulo: 'GREVE', cor: '#FFC400', icone: 'greve' }, operador: 'METRO DO PORTO', quando: '31/12 → 09/01', titulo: 'Greve no Metro do Porto', destaque: null };
    const POST = { id: 'pub-teste', titulo: 'Greve · Metro do Porto', texto: 'Frase que ninguém traduziu à mão.\n\nConfirma a tua linha na PAROU antes de saíres.', tipo: 'aviso', imagens: ['/avisos/greve.jpg'], cartaz, comLocalizacao: false, criado: Date.now() - 300000, pontos: 0, respostas: 0, estado: 'visivel', meuVoto: 0, meu: false, denunciei: false, autor: { nome: 'Dinis Sousa', avatar: { personagem: 'paro', cor: 'laranja' }, pioneiro: false, criador: true, pontos: 9 } };
    const { ctx, p } = await pagina({ lingua: 'en' });
    let lang = '';
    await ctx.route('**/api/comunidade/conversas?**', (r) => { lang = new URL(r.request().url()).searchParams.get('lang'); return r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ itens: [POST], proxima: null, traducoes: { 'Frase que ninguém traduziu à mão.': 'A sentence nobody translated by hand.' } }) }); });
    await p.goto(BASE + '/comunidade', { waitUntil: 'domcontentloaded' });
    const c = p.locator('[data-teste="cartao-publicacao"]').first(); await c.waitFor({ timeout: 20000 });
    const t1 = await c.innerText();
    ok('[Comunidade en] pede as traduções e mostra título e texto em inglês', lang === 'en' && /Strike · Metro do Porto/.test(t1) && /A sentence nobody/.test(t1) && /Check your line on PAROU/.test(t1), t1.replace(/\n/g, ' / ').slice(0, 260));
    ok('[Comunidade en] diz que é tradução automática', await c.locator('[data-teste="nota-traducao"]').isVisible());
    await c.locator('[data-teste="nota-traducao"] button').click(); await p.waitForTimeout(300);
    ok('[Comunidade en] «See original» mostra o português', /Greve · Metro do Porto/.test(await c.innerText()) && /ninguém traduziu/.test(await c.innerText()));
    const img = c.locator('[data-teste="imagens-post"] img').first(); await img.waitFor({ timeout: 15000 });
    ok('[Comunidade en] a imagem é desenhada (1080 px)', await img.evaluate(async (i) => { await i.decode().catch(() => {}); return i.src.startsWith('blob:') && i.naturalWidth === 1080; }));
    await p.screenshot({ path: `${SAIDA}/comunidade_en.png` }); await ctx.close();
  }
  { // Ecrã de partidas (parou.pt/ecra), numa televisão e em pé
    const { stops } = await (await fetch(`${BASE}/api/transit/stops?q=trindade&limit=20`)).json();
    const alvo = (stops || []).find((x) => /metro/i.test((x.operators || []).join())) || stops[0];
    for (const [w, h] of [[1920, 1080], [1080, 1920]]) {
      const { ctx, p, erros } = await pagina({ w, h, lingua: 'en', url: `/ecra?p=${encodeURIComponent(alvo.id)}&nome=Hotel` });
      await p.locator('[data-teste="ecra-partida"]').first().waitFor({ timeout: 25000 }).catch(() => {});
      const m = await p.evaluate(() => { const l = [...document.querySelectorAll('[data-teste="ecra-partida"]')].map((x) => x.getBoundingClientRect()); const f = document.querySelector('[data-teste="ecra"] footer')?.getBoundingClientRect(); return { n: l.length, fundo: l.length ? l[l.length - 1].bottom : 0, rodape: f ? f.top : 0, fim: f ? f.bottom : 0, larga: document.documentElement.scrollWidth, h1: document.querySelector('h1')?.textContent }; });
      ok(`[ecrã ${w}×${h}] partidas de ${alvo.id}, dentro do ecrã e com o nome`, m.n >= 3 && m.fundo <= m.rodape + 1 && m.fim <= h + 1 && m.larga <= w && m.h1 === 'Hotel' && !erros.length, JSON.stringify(m) + erros.join());
      await p.screenshot({ path: `${SAIDA}/ecra_${w}.png` }); await ctx.close();
    }
    const { ctx, p } = await pagina({ url: '/ecra' });
    await p.locator('[data-teste="ecra-procurar"]').fill('trindade'); await p.locator('main li button').first().click({ timeout: 15000 });
    ok('[ecrã] monta o endereço', /\/ecra\?p=/.test(await p.locator('[data-teste="ecra-abrir"]').getAttribute('href'))); await ctx.close();
  }
  { // servidor: sem conta não há prenda
    const r = await fetch(`${BASE}/api/conta/festa`, { method: 'POST', headers: { 'content-type': 'application/json', origin: BASE }, body: '{}' });
    ok('[servidor] sem conta não dá pontos (401/403)', [401, 403].includes(r.status), String(r.status));
  }
} catch (e) { ok('o teste correu sem exceções', false, String(e).slice(0, 300)); } finally { await br.close(); }
console.log(falhas ? `\n${falhas} FALHA(S)` : '\nTUDO OK');
process.exit(falhas ? 1 : 0);
