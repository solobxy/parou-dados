// Imagens das festas e épocas do ano (src/utils/festas.ts) desenhadas num browser a sério (Chromium), como as vê quem abre
// a Comunidade ou o painel do WhatsApp: todas as de um ano, nas 8 línguas. Nenhum texto sai das margens nem tapa o desenho.
// Uso: APP=<pasta da app> SAIDA=res node festas-ecra.mjs   (precisa do playwright e do esbuild da app)
import { chromium } from 'playwright';
import fs from 'node:fs';
import path from 'node:path';
import { LINGUAS, bem, paginaDeCartazes, resumo } from './ver-cartazes.mjs';

const APP = path.resolve(process.env.APP || path.join('..', 'app'));
const SAIDA = process.env.SAIDA || 'res';
fs.mkdirSync(SAIDA, { recursive: true });
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };

const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});
const { p, erros } = await paginaDeCartazes(browser, APP);
for (const lingua of LINGUAS) {
  const res = await p.evaluate(async (l) => {
    const out = [];
    for (const f of Cartaz.festasDoAno(2027)) { const d = Cartaz.cartazValido(f.cartaz); out.push({ id: f.id, ...(d ? await medir(d, l, l === 'pt') : { invalido: true }) }); }
    return out;
  }, lingua);
  for (const r of res) if (r.png) fs.writeFileSync(path.join(SAIDA, `festa_${r.id}.png`), Buffer.from(r.png.split(',')[1], 'base64'));
  const maus = res.filter((r) => r.invalido || !bem(r));
  ok(`[${lingua}] ${res.length} festas: texto dentro das margens, acima do desenho, título grande e legível`, res.length >= 21 && maus.length === 0, maus.map((r) => (r.invalido ? `${r.id}: inválida` : `${r.id}: ${resumo(r)}`)).join(' | '));
  if (lingua === 'pt') ok('cada festa tem um desenho só seu', new Set(res.map((r) => r.cena)).size === res.length, res.map((r) => r.cena).join(' '));
}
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
  await ctx.addInitScript({ content: `try{localStorage.setItem('parou_aviso_instalar','1');localStorage.setItem('parou_bemvindo','visto'); localStorage.setItem('parou_festas_vistas','*');localStorage.setItem('parou_tema','claro')}catch(e){}` });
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
