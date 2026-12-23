// O sentido da linha tem de estar à vista no horário da linha (pedido no Reddit, 30/11/2026): o detalhe abre já
// a descer até à paragem mais perto e os botões do sentido, que estavam no topo da lista, ficavam fora do ecrã.
// Agora ficam fixos por baixo do nome da linha. Verifica em 320/390/1280 px, nos temas claro e escuro, que os dois
// sentidos estão visíveis sem rolar, que o texto cabe, e que trocar de sentido muda a lista de paragens.
// Uso: BASE=http://127.0.0.1:3000 SAIDA=res node sentido-linha.mjs   (CHROME=/caminho/do/chrome para usar outro browser)
import fs from 'fs';

let chromium;
try { ({ chromium } = await import('playwright')); } catch { ({ chromium } = await import('playwright-core')); }
const BASE = process.env.BASE || 'http://127.0.0.1:3000';
const SAIDA = process.env.SAIDA || 'res';
const LINHA = process.env.LINHA || 'stcp:801';
fs.mkdirSync(SAIDA, { recursive: true });
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };
const espera = (ms) => new Promise((r) => setTimeout(r, ms));

function luminancia(rgb) {
  const [r, g, b] = rgb.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
const contraste = (a, b) => { const [x, y] = [luminancia(a), luminancia(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };

const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});
for (const [w, tema] of [[320, 'claro'], [390, 'claro'], [390, 'escuro'], [1280, 'claro']]) {
  const movel = w < 600;
  const ctx = await browser.newContext({
    viewport: { width: w, height: movel ? 700 : 900 }, locale: 'pt-PT', timezoneId: 'Europe/Lisbon', isMobile: movel, hasTouch: movel,
    // perto do meio da linha 801, para o detalhe abrir a descer até à paragem mais perto
    geolocation: { latitude: 41.14871, longitude: -8.58483 }, permissions: ['geolocation'],
  });
  await ctx.addInitScript({ content: `try{ localStorage.setItem('parou_aviso_instalar','1'); localStorage.setItem('parou_bemvindo','visto'); localStorage.setItem('parou_festas_vistas','*'); localStorage.setItem('parou_tema','${tema}'); }catch(e){}` });
  await ctx.route(/tile\.openstreetmap\.org/, (r) => r.abort());
  const p = await ctx.newPage();
  const nome = `[${w} px, ${tema}]`;
  await p.goto(`${BASE}/horarios?linha=${encodeURIComponent(LINHA)}`, { waitUntil: 'domcontentloaded' });
  try { await p.waitForSelector('[data-teste="paragem-da-linha"]', { timeout: 45000 }); } catch { /* o teste diz o que falta */ }
  await espera(1500);
  const estado = await p.evaluate(() => {
    const botoes = [...document.querySelectorAll('[data-sentido]')];
    const vh = window.innerHeight, vw = window.innerWidth;
    return botoes.map((b) => {
      const r = b.getBoundingClientRect();
      const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
      const topo = document.elementFromPoint(cx, cy);
      const cs = getComputedStyle(b);
      const span = b.querySelector('span') || b;
      return {
        texto: b.textContent.trim(), ativo: b.getAttribute('aria-pressed') === 'true',
        visivel: r.width > 0 && r.top >= 0 && r.bottom <= vh && r.left >= 0 && r.right <= vw && !!topo && b.contains(topo),
        cortado: span.scrollWidth > span.clientWidth + 1, alto: Math.round(r.height), cor: cs.color, fundo: cs.backgroundColor,
      };
    });
  });
  const lista1 = await p.evaluate(() => [...document.querySelectorAll('[data-teste="paragem-da-linha"]')].slice(0, 2).map((e) => e.textContent.trim()).join(' | '));
  const rolou = await p.evaluate(() => { const l = document.querySelector('[data-teste="paragem-da-linha"]')?.closest('.overflow-y-auto'); return l ? l.scrollTop : 0; });
  ok(`${nome} a linha tem dois sentidos`, estado.length === 2, JSON.stringify(estado.map((e) => e.texto)));
  ok(`${nome} a lista abriu a descer até à paragem mais perto (o caso do Reddit)`, rolou > 0 || w >= 1280, `scrollTop=${rolou}`);
  ok(`${nome} os dois sentidos à vista sem rolar`, estado.length === 2 && estado.every((e) => e.visivel), JSON.stringify(estado.map((e) => e.visivel)));
  ok(`${nome} o texto dos sentidos cabe (sem cortes)`, estado.every((e) => !e.cortado), JSON.stringify(estado.map((e) => e.texto)));
  ok(`${nome} botões com pelo menos 44 px de altura`, estado.every((e) => e.alto >= 44), JSON.stringify(estado.map((e) => e.alto)));
  const rgb = (s) => (s.match(/\d+(\.\d+)?/g) || []).slice(0, 3).map(Number);
  const cont = estado.map((e) => contraste(rgb(e.cor), rgb(e.fundo).length === 3 && !/rgba\(0, 0, 0, 0\)/.test(e.fundo) ? rgb(e.fundo) : (tema === 'escuro' ? [17, 17, 17] : [255, 255, 255])));
  ok(`${nome} contraste do texto ≥ 4,5:1`, cont.every((c) => c >= 4.5), cont.map((c) => c.toFixed(2)).join(', '));
  ok(`${nome} um sentido escolhido`, estado.filter((e) => e.ativo).length === 1);
  await p.screenshot({ path: `${SAIDA}/sentido-linha-${w}-${tema}.png` });
  // trocar de sentido
  const outro = p.locator('[data-sentido][aria-pressed="false"]').first();
  if (await outro.count()) {
    await outro.click();
    await espera(600);
    const lista2 = await p.evaluate(() => [...document.querySelectorAll('[data-teste="paragem-da-linha"]')].slice(0, 2).map((e) => e.textContent.trim()).join(' | '));
    const ativo2 = await p.evaluate(() => document.querySelector('[data-sentido][aria-pressed="true"]')?.textContent.trim());
    ok(`${nome} trocar de sentido muda o escolhido e as paragens`, ativo2 !== estado.find((e) => e.ativo)?.texto && lista2 !== lista1, `${lista1} -> ${lista2}`);
  }
  await ctx.close();
}
await browser.close();
console.log(`\n${falhas ? `${falhas} falhas` : 'Tudo OK'}`);
process.exit(falhas ? 1 : 0);
