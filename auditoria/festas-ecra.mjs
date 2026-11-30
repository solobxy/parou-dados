// Imagens das festas e épocas do ano (src/utils/festas.ts) desenhadas num browser a sério (Chromium), como as vê quem abre
// a Comunidade ou o painel do WhatsApp: todas as de um ano. Verifica que nenhum texto passa a margem direita, que o nome
// da zona aparece em grande, a faixa de baixo com «Boas viagens · parou.pt» e o JPEG final. Guarda as imagens para se verem.
// Uso: APP=<pasta da app> SAIDA=res node festas-ecra.mjs   (precisa do playwright e do esbuild da app)
import { chromium } from 'playwright';
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';

const APP = path.resolve(process.env.APP || path.join('..', 'app'));
const SAIDA = process.env.SAIDA || 'res';
fs.mkdirSync(SAIDA, { recursive: true });
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };

const esbuild = createRequire(path.join(APP, 'package.json'))('esbuild');
const pasta = fs.mkdtempSync('/tmp/festas-');
fs.writeFileSync(path.join(pasta, 'entrada.ts'), `export * from ${JSON.stringify(path.join(APP, 'src/utils/cartazAviso.ts'))};\nexport { festasDoAno } from ${JSON.stringify(path.join(APP, 'src/utils/festas.ts'))};\n`);
await esbuild.build({ entryPoints: [path.join(pasta, 'entrada.ts')], bundle: true, format: 'iife', globalName: 'Cartaz', outfile: path.join(pasta, 'cartaz.js'), logLevel: 'error' });
for (const f of fs.readdirSync(path.join(APP, 'public/fontes'))) fs.copyFileSync(path.join(APP, 'public/fontes', f), path.join(pasta, f));
const ff = (fam, w, f) => `@font-face{font-family:"${fam}";font-weight:${w};src:url(${f})}`;
fs.writeFileSync(path.join(pasta, 'p.html'), `<!doctype html><meta charset="utf-8"><style>${ff('Barlow', 600, 'barlow-600.woff')}${ff('Barlow', 700, 'barlow-700.woff')}${ff('Barlow Condensed', 600, 'barlowcondensed-600.woff')}${ff('Barlow Condensed', 700, 'barlowcondensed-700.woff')}${ff('Barlow Condensed', 800, 'barlowcondensed-800.woff')}</style><script src="cartaz.js"></script>`);

const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});
const p = await browser.newPage();
const erros = [];
p.on('pageerror', (e) => erros.push(String(e)));
await p.goto('file://' + path.join(pasta, 'p.html'));
const res = await p.evaluate(async () => {
  await Promise.all(['800 100px "Barlow Condensed"', '700 40px "Barlow Condensed"', '600 40px "Barlow Condensed"', '700 40px Barlow', '600 40px Barlow'].map((f) => document.fonts.load(f)));
  const out = [];
  for (const f of Cartaz.festasDoAno(2027)) {
    const d = Cartaz.cartazValido(f.cartaz);
    if (!d) { out.push({ id: f.id, invalido: true }); continue; }
    const c = document.createElement('canvas'); c.width = 1080; c.height = 1080;
    const ctx = c.getContext('2d');
    Cartaz.desenharCartaz(ctx, d);
    const px = ctx.getImageData(0, 0, 1080, 1080).data;
    const em = (x, y) => { const i = (y * 1080 + x) * 4; return [px[i], px[i + 1], px[i + 2]]; };
    let fora = 0;
    for (let y = 150; y < 960; y += 2) for (let x = 1012; x < 1080; x++) { const [r, g, b] = em(x, y); if (r > 200 && g > 200 && b > 200) fora++; }
    let zona = 0;
    for (let y = 190; y < 360; y += 2) for (let x = 72; x < 600; x += 2) { const [r, g, b] = em(x, y); if (r > 230 && g > 230 && b > 230) zona++; }
    let rodape = 0; // letras escuras na faixa laranja
    for (let y = 1000; y < 1070; y += 2) for (let x = 300; x < 780; x += 2) { const [r, g, b] = em(x, y); if (r < 80 && g < 80 && b < 80) rodape++; }
    out.push({ id: f.id, png: c.toDataURL('image/png'), fora, zona, rodape, faixa: em(40, 1070), rodapeTxt: d.rodape });
  }
  const blob = await Cartaz.gerarCartazDeDados(Cartaz.cartazValido(Cartaz.festasDoAno(2027).find((f) => f.id === 'natal-2027').cartaz));
  return { out, jpeg: { tipo: blob.type, tamanho: blob.size }, fontes: document.fonts.check('800 100px "Barlow Condensed"') };
});
ok('letras da marca carregadas', res.fontes);
ok('20 festas desenhadas', res.out.length === 20, String(res.out.length));
for (const r of res.out) {
  if (r.invalido) { ok(`[${r.id}] imagem válida`, false); continue; }
  fs.writeFileSync(path.join(SAIDA, `festa_${r.id}.png`), Buffer.from(r.png.split(',')[1], 'base64'));
  const [R, G, B] = r.faixa;
  ok(`[${r.id}] zona em grande, nenhum texto passa a margem, faixa com «${r.rodapeTxt}»`, r.zona > 2500 && r.fora === 0 && r.rodape > 300 && Math.abs(R - 255) < 6 && Math.abs(G - 107) < 8, `zona ${r.zona} fora ${r.fora} rodapé ${r.rodape}`);
}
ok('JPEG final pronto a partilhar (Natal)', res.jpeg.tipo === 'image/jpeg' && res.jpeg.tamanho > 30000, JSON.stringify(res.jpeg));
ok('sem erros na página', erros.length === 0, erros.join(' | '));
// Painel do WhatsApp (só com a app a correr e a chave de administração de ensaio): a festa de hoje ou dos próximos 3 dias
// aparece com a imagem e o texto prontos (só se houver alguma festa nesses dias)
const BASE = process.env.BASE || '';
const CHAVE = process.env.CHAVE_ADMIN || 'ensaio-chave-admin-1234567890';
if (BASE) {
  const hoje = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Lisbon' }).format(new Date());
  const ini = Date.parse(`${hoje}T12:00:00Z`);
  const ano = Number(hoje.slice(0, 4));
  const vem = await p.evaluate(({ ano }) => [...Cartaz.festasDoAno(ano), ...Cartaz.festasDoAno(ano + 1)].map((f) => ({ id: f.id, data: f.data })), { ano });
  const proximas = vem.filter((f) => { const d = (Date.parse(`${f.data}T12:00:00Z`) - ini) / 86400_000; return d >= 0 && d <= 3; });
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, serviceWorkers: 'block', locale: 'pt-PT', timezoneId: 'Europe/Lisbon' });
  await ctx.addInitScript({ content: `try{localStorage.setItem('parou_aviso_instalar','1');localStorage.setItem('parou_bemvindo','visto');localStorage.setItem('parou_tema','claro')}catch(e){}` });
  const q = await ctx.newPage();
  const errosApp = [];
  q.on('pageerror', (e) => errosApp.push(String(e).slice(0, 200)));
  try {
    await q.goto(`${BASE}/?admin=${encodeURIComponent(CHAVE)}`, { waitUntil: 'load', timeout: 60000 });
    await q.waitForTimeout(2500);
    await q.locator('header button', { hasText: 'Mais' }).first().click();
    await q.locator('[data-teste="menu-whatsapp"]').click();
    await q.locator('[data-teste="painel-whatsapp"]').waitFor({ timeout: 15000 });
    await q.waitForTimeout(3000);
    const n = await q.locator('[data-teste="cartao-festa"]').count();
    ok(`[painel do WhatsApp] festas de hoje e dos próximos 3 dias (${proximas.map((f) => f.id).join(', ') || 'nenhuma'})`, n === proximas.length, `${n} cartões`);
    if (n) {
      const img = await q.locator('[data-teste="cartao-festa"] img').first().evaluate((i) => i.complete && i.naturalWidth >= 1000);
      ok('[painel do WhatsApp] a imagem da festa está desenhada (1080 px)', img);
      await q.locator('[data-teste="cartao-festa"]').first().screenshot({ path: path.join(SAIDA, 'festa_painel.png') });
    }
    ok('[painel do WhatsApp] sem erros na página', errosApp.length === 0, errosApp.join(' | '));
  } catch (e) { ok('[painel do WhatsApp] abriu', false, String(e).slice(0, 200)); }
  await ctx.close();
}
await browser.close();
console.log(falhas ? `\n${falhas} FALHAS` : '\nTUDO OK');
process.exit(falhas ? 1 : 0);
