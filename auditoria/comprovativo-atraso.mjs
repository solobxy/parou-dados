// Comprovativo de atraso (Dinis, 16/12/2026: «a PAROU vai ser a desculpa para chegar tarde ao trabalho»).
// Abre uma linha da Carris Metropolitana em Almada, escolhe uma partida que já passou e pede o comprovativo. As posições
// em direto são as de um ficheiro de ensaio (o mesmo formato das gravadas no servidor): o autocarro passou 10 min depois.
// Confirma: a app mostra «Passou às …, com 10 min de atraso»; a página do comprovativo diz o mesmo, não é indexada e cabe
// em 320 px; sem o autocarro nos dados (com a gravação a funcionar) diz «sem registo», nunca «não passou»; a API recusa
// horas futuras, horas fora do horário e operadores sem dados por paragem.
// Uso: BASE=http://127.0.0.1:3000 PONTUALIDADE=/tmp/pontualidade-teste DADOS=../app/dados node comprovativo-atraso.mjs
// (a app tem de arrancar com PAROU_PONTUALIDADE e PAROU_COMPROVATIVO_SCRIPT a apontar para o mesmo sítio)
import fs from 'node:fs';
import path from 'node:path';
import { DatabaseSync } from 'node:sqlite';
let chromium;
try { ({ chromium } = await import('playwright')); } catch { ({ chromium } = await import('playwright-core')); }
const BASE = process.env.BASE || 'http://127.0.0.1:3000';
const PONT = process.env.PONTUALIDADE || '/tmp/pontualidade-teste';
const DADOS = process.env.DADOS || '../app/dados';
const UA = 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const db = new DatabaseSync(path.join(DADOS, 'gtfs.db'), { readOnly: true });
const ZONA = 'Europe/Lisbon';
const diaLisboa = (ms) => new Date(ms).toLocaleDateString('en-CA', { timeZone: ZONA });
function meiaNoiteLisboa(data) {
  // segundos epoch da meia-noite de Lisboa nesse dia (inverno/verão)
  for (const off of [0, 1, 2]) {
    const t = Date.parse(`${data}T00:00:00Z`) / 1000 - off * 3600;
    const h = new Intl.DateTimeFormat('en-GB', { timeZone: ZONA, hour: '2-digit', hourCycle: 'h23' }).format(new Date(t * 1000));
    if (h === '00') return t;
  }
  return Date.parse(`${data}T00:00:00Z`) / 1000;
}
const hora = (epoch) => new Date(epoch * 1000).toLocaleTimeString('pt-PT', { timeZone: ZONA, hour: '2-digit', minute: '2-digit' });

// Gravação de ensaio: frota da CM a enviar posições minuto a minuto nas últimas 13 h
const hojeD = diaLisboa(Date.now());
const pasta = path.join(PONT, 'bruto', hojeD);
fs.mkdirSync(pasta, { recursive: true });
const agora = Math.floor(Date.now() / 1000);
const frota = [];
for (let t = agora - 13 * 3600; t <= agora; t += 60) frota.push(JSON.stringify({ t, com_viagem: 80 }));
fs.writeFileSync(path.join(pasta, 'cm_frota.jsonl'), frota.join('\n') + '\n');
fs.writeFileSync(path.join(pasta, 'cm.jsonl'), '');

const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});
const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, userAgent: UA, locale: 'pt-PT', geolocation: { latitude: 38.6790, longitude: -9.1569 }, permissions: ['geolocation'] });
await ctx.addInitScript(`try{localStorage.setItem('parou_bem_vindo_visto','1');localStorage.setItem('parou_onboarding_done','1');localStorage.setItem('parou_localizacao_ok','1')}catch{}`);
const p = await ctx.newPage();

// Ao pedir o comprovativo da partida «com registo», junta à gravação o autocarro dessa partida a passar 10 min depois
let comRegisto = null;
const pedidos = [];
await p.route('**/api/comprovativo', async (route) => {
  const b = JSON.parse(route.request().postData() || '{}');
  pedidos.push(b);
  if (comRegisto === null) {
    const linha = db.prepare('SELECT COALESCE(route_short_name, route_id) AS n FROM routes WHERE route_id = ?').get(b.linha)?.n || String(b.linha).replace(/^[^:]*:/, '');
    const previsto = meiaNoiteLisboa(b.data) + b.s;
    const passa = previsto + 600;
    comRegisto = { s: b.s, previsto, passa };
    const reg = { id: '[TESTE]9999', t: passa, timestamp: passa * 1000, line_id: String(linha), trip_id: `[TESTE]${linha}_0_1_${b.s}`, stop_id: String(b.paragem).replace(/^[^:]*:/, ''), current_status: 'STOPPED_AT', atraso_s: 600 };
    fs.appendFileSync(path.join(pasta, 'cm.jsonl'), JSON.stringify(reg) + '\n');
  }
  await route.continue();
});

const diasPedidos = [];
p.on('response', async (r) => { if (/\/api\/lines\/.*\/dia/.test(r.url())) diasPedidos.push(`${r.status()} ${decodeURIComponent(r.url().replace(BASE, ''))} ${(await r.text().catch(() => '')).slice(0, 80)}`); });
await p.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' });
const partidas = p.locator('[data-teste="partida-perto"][role="button"]');
await partidas.first().waitFor({ timeout: 40000 }).catch(() => {});
let escolhida = null;
const rotulos = [];
for (let i = 0, n = await partidas.count(); i < n; i++) rotulos.push((await partidas.nth(i).getAttribute('aria-label')) || '');
ok('números das linhas sem o código da versão do horário («[YA15B]3703»)', !rotulos.some((r) => /linha \[/.test(r)), rotulos.filter((r) => /\[/.test(r)).slice(0, 2).join(' | '));
for (let i = 0, n = await partidas.count(); i < n; i++) {
  const r = (await partidas.nth(i).getAttribute('aria-label')) || '';
  if (/linha \d{4}\b/.test(r)) { escolhida = partidas.nth(i); break; }
}
if (!escolhida) {
  console.log('NOTA    nenhuma partida da Carris Metropolitana perto de Almada agora: teste da app não feito');
} else {
  await escolhida.scrollIntoViewIfNeeded();
  await escolhida.tap();
  const botao = p.locator('[data-teste="comprovativo-abrir"]');
  await botao.waitFor({ timeout: 20000 }).catch(() => {});
  ok('linha da Carris Metropolitana aberta: botão «Comprovativo de atraso»', await botao.isVisible().catch(() => false));
  // o painel ainda pode estar a deslizar: toca de novo se o seletor não abriu
  for (let k = 0; k < 3; k++) {
    await espera(800);
    await botao.scrollIntoViewIfNeeded().catch(() => {});
    await botao.tap().catch(() => {});
    if (await p.locator('[data-teste="comprovativo-escolher"]').waitFor({ timeout: 4000 }).then(() => true).catch(() => false)) break;
  }
  const chips = p.locator('[data-teste="comprovativo-partida"]');
  await chips.first().waitFor({ timeout: 15000 }).catch(() => {});
  const textos = await chips.allInnerTexts();
  if (!textos.length) await p.screenshot({ path: '../res/comprovativo-sem-partidas.png' }).catch(() => {});
  // partidas com pelo menos 25 min (o autocarro de ensaio passa 10 min depois; «sem registo» só depois de 20 min)
  const agoraMin = (() => { const [h, m] = new Date().toLocaleTimeString('pt-PT', { timeZone: ZONA, hour: '2-digit', minute: '2-digit' }).split(':').map(Number); return h * 60 + m; })();
  const idx = textos.map((x, i) => ({ i, min: Number(x.split(':')[0]) * 60 + Number(x.split(':')[1]) })).filter((x) => agoraMin - x.min >= 25);
  ok('mostra as partidas que já passaram, da mais recente para trás', textos.length > 0 && textos.every((x, i) => i === 0 || x <= textos[i - 1]), textos.join(' ') || `${await escolhida.getAttribute('aria-label').catch(() => '')} ${diasPedidos.join(' | ')}`);
  if (idx.length < 2) {
    console.log('NOTA    menos de 2 partidas com mais de 25 min nesta linha: resto do teste não feito');
  } else {
    await chips.nth(idx[0].i).scrollIntoViewIfNeeded().catch(() => {});
    await p.screenshot({ path: '../res/comprovativo-escolher-390.png' }).catch(() => {});
    // um toque logo a seguir a deslizar só pára o deslize (como num telemóvel): toca de novo se o pedido não saiu
    for (let k = 0; k < 3 && !pedidos.length; k++) {
      await espera(700);
      await chips.nth(idx[0].i).tap().catch(() => {});
      for (let j = 0; j < 10 && !pedidos.length; j++) await espera(200);
    }
    const res = p.locator('[data-teste="comprovativo-resultado"]');
    await res.waitFor({ timeout: 30000 }).catch(() => {});
    const txt = (await res.innerText().catch(() => '')).replace(/\s+/g, ' ') || `erro: ${await p.locator('[data-teste="comprovativo-erro"]').innerText().catch(() => '?')} ${JSON.stringify(pedidos.at(-1) || {})}`;
    ok('com o autocarro nos dados: «Passou às …, com 10 min de atraso»', comRegisto && txt.includes(`Passou às ${hora(comRegisto.passa)}, com 10 min de atraso`), txt);
    await p.screenshot({ path: '../res/comprovativo-app-390.png' }).catch(() => {});
    const href = await p.locator('[data-teste="comprovativo-link"]').getAttribute('href').catch(() => null);
    ok('ligação para a página do comprovativo', /^\/comprovativo\/[a-z0-9]{12}$/.test(href || ''), href || '');
    if (href) {
      for (const w of [390, 320]) {
        const pg = await browser.newPage({ viewport: { width: w, height: 900 } });
        const r = await pg.goto(`${BASE}${href}`, { waitUntil: 'load' });
        const corpo = (await pg.locator('[data-teste="comprovativo"]').innerText().catch(() => '')).replace(/\s+/g, ' ');
        const robots = await pg.locator('meta[name="robots"]').getAttribute('content').catch(() => '');
        const largo = await pg.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
        if (w === 390) {
          ok('página: 200, «+10 min de atraso», hora do horário e de passagem', r.status() === 200 && corpo.includes('+10 min') && corpo.includes(hora(comRegisto.previsto)) && corpo.includes(hora(comRegisto.passa)), corpo.slice(0, 200));
          ok('página fora dos motores de pesquisa (noindex)', /noindex/.test(robots || '') && /noindex/i.test(r.headers()['x-robots-tag'] || ''), robots || '');
          ok('página com código de verificação', corpo.includes(href.split('/').pop()));
        }
        ok(`página cabe em ${w} px sem deslizar para o lado`, !largo);
        await pg.screenshot({ path: `../res/comprovativo-pagina-${w}.png`, fullPage: true });
        await pg.close();
      }
    }
  }
}

// API: o mesmo pedido de outra partida (sem o autocarro nos dados) e os casos recusados
if (pedidos[0]) {
  const b0 = pedidos[0];
  const h = await (await fetch(`${BASE}/api/lines/${encodeURIComponent(b0.linha)}/dia?paragem=${encodeURIComponent(b0.paragem)}&data=${b0.data}${b0.viagem ? `&viagem=${encodeURIComponent(b0.viagem)}` : ''}`)).json();
  const agoraS = Math.floor(Date.now() / 1000) - meiaNoiteLisboa(b0.data);
  const outra = (h.partidas || []).map((x) => x.s).filter((s) => s !== b0.s && s <= agoraS - 25 * 60 && s >= agoraS - 11 * 3600 && Math.abs(s - b0.s) > 300).pop();
  const post = async (b) => { const r = await fetch(`${BASE}/api/comprovativo`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) }); return { st: r.status, j: await r.json().catch(() => ({})) }; };
  if (outra !== undefined) {
    const r = await post({ ...b0, s: outra });
    ok('sem o autocarro nos dados: comprovativo «sem registo de ter passado»', r.st === 201 && r.j?.comprovativo?.prova?.estado === 'nao_passou', JSON.stringify(r.j).slice(0, 160));
    if (r.j?.url) {
      const html = await (await fetch(`${BASE}${r.j.url}`)).text();
      ok('… a página diz «Não há registo» e nunca «não passou»', /Não há registo de o autocarro/.test(html) && !/não passou/i.test(html.replace(/Autocarro não passou\?/g, '')));
    }
  }
  const futuro = (h.partidas || []).map((x) => x.s).find((s) => s > agoraS + 600);
  if (futuro !== undefined) ok('recusa uma partida que ainda não chegou à hora', (await post({ ...b0, s: futuro })).st === 400);
  ok('recusa uma hora que não está no horário', (await post({ ...b0, s: b0.s + 7 })).st === 400);
  ok('recusa um operador sem dados por paragem', (await post({ ...b0, linha: 'stcp:200' })).st === 400);
}
const r404 = await fetch(`${BASE}/comprovativo/zzzzzzzzzzzz`);
ok('código que não existe: 404 e noindex', r404.status === 404 && /noindex/i.test(r404.headers.get('x-robots-tag') || ''));
await browser.close();
console.log(falhas ? `${falhas} FALHA(S)` : 'Tudo certo');
process.exit(falhas ? 1 : 0);
