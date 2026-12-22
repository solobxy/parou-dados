// Limite de cliques das estatísticas (servidor/estatisticas/e.js), num browser simulado: um clicador automático não enche a
// base de dados (no máximo 1000 cliques por página vista), o jogo recebe todos os cliques e as ligações continuam a contar.
import { chromium } from 'playwright'; import fs from 'fs';
const JS = fs.readFileSync(process.env.EJS || new URL('../servidor/estatisticas/e.js', import.meta.url), 'utf8');
let falhas = 0; const ok = (c, m) => { console.log(`${c ? 'OK ' : 'FALHOU'} ${m}`); if (!c) falhas++; };
const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--no-sandbox', '--disable-blink-features=AutomationControlled'] });
const c = await b.newContext({ timezoneId: 'Europe/Lisbon', userAgent: 'Mozilla/5.0 (Linux; Android 14; SM-A546B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Mobile Safari/537.36', viewport: { width: 412, height: 915 } });
await c.addInitScript(() => Object.defineProperty(navigator, 'webdriver', { get: () => false }));
const corpos = []; const p = await c.newPage(); const erros = []; p.on('pageerror', (e) => erros.push(e.message));
await p.route('**/*', (r) => { const u = new URL(r.request().url());
  if (u.pathname === '/_e') { corpos.push(r.request().postData() || ''); return r.fulfill({ status: 204 }); }
  if (u.pathname === '/_e.js') return r.fulfill({ contentType: 'text/javascript', body: JS });
  return r.fulfill({ contentType: 'text/html', body: '<!doctype html><head><script defer src="/_e.js" data-site="tapmoss"></script></head><body><button id="bMoss">musgo</button><a id="fora" href="https://wa.me/351" onclick="event.preventDefault()">w</a>' }); });
await p.goto('https://tapmoss.com/'); await p.waitForTimeout(500);
const jogo = await p.evaluate(async () => { let n = 0; const m = document.getElementById('bMoss'); m.addEventListener('click', () => n++);
  for (let i = 0; i < 5000; i++) { m.click(); if (i % 100 === 99) await new Promise((r) => setTimeout(r, 5)); } document.getElementById('fora').click(); return n; });
await p.waitForTimeout(1500); await p.goto('https://tapmoss.com/outra'); await p.waitForTimeout(500); await p.evaluate(() => { for (let i = 0; i < 25; i++) document.getElementById('bMoss').click(); }); await p.waitForTimeout(300); await p.goto('about:blank'); await p.waitForTimeout(300);
const d = corpos.map((x) => { const j = JSON.parse(x); return j.d || j; });
const primeira = d.find((x) => x.v)?.id; const n = d.filter((x) => x.id === primeira).reduce((s, x) => s + (x.c?.length || 0), 0);
const acoes = d.flatMap((x) => x.e || []).map((e) => e.n);
ok(jogo === 5000, `o jogo recebeu os ${jogo} cliques`); ok(n > 900 && n <= 1000, `guardados ${n} de 5000 cliques`);
ok(acoes.length > 0, `a ligação depois do limite ainda conta (${acoes.join(', ')})`);
ok(d.filter((x) => x.id !== primeira).some((x) => x.c?.length), 'a página seguinte volta a guardar cliques'); ok(!erros.length, `sem erros ${erros.join(' ')}`);
await b.close(); console.log(falhas ? `${falhas} falha(s)` : 'tudo OK'); process.exit(falhas ? 1 : 0);
