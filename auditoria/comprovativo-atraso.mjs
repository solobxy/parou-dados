// Comprovativo de atraso (Dinis, 16/12/2026: «a PAROU vai ser a desculpa para chegar tarde ao trabalho»).
// Abre uma linha da Carris Metropolitana em Almada, escolhe uma partida que já passou e a paragem onde saiu, e pede o
// comprovativo. As posições em direto são as de um ficheiro de ensaio (o formato das gravadas no servidor): o autocarro
// passou 10 min depois e chegou à paragem onde saiu 12 min depois da hora prevista.
// Confirma: a app mostra a passagem e a chegada; a página diz o mesmo, destaca o atraso à chegada, não é indexada e cabe
// em 320 px; sem o autocarro nos dados diz «sem registo» como prova indireta (nunca «não passou»); dá para pedir até 7
// dias para trás e não mais; a API recusa horas futuras, horas fora do horário, paragens de saída que não vêm depois e
// operadores sem dados por paragem.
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
  for (const off of [0, 1, 2]) {
    const t = Date.parse(`${data}T00:00:00Z`) / 1000 - off * 3600;
    const h = new Intl.DateTimeFormat('en-GB', { timeZone: ZONA, hour: '2-digit', hourCycle: 'h23' }).format(new Date(t * 1000));
    if (h === '00') return t;
  }
  return Date.parse(`${data}T00:00:00Z`) / 1000;
}
const hora = (epoch) => new Date(epoch * 1000).toLocaleTimeString('pt-PT', { timeZone: ZONA, hour: '2-digit', minute: '2-digit' });
const semPrefixo = (x) => String(x).replace(/^[^:]*:/, '');

// Gravação de ensaio: frota da CM a enviar posições minuto a minuto nas últimas 13 h
const hojeD = diaLisboa(Date.now());
const pasta = path.join(PONT, 'bruto', hojeD);
fs.mkdirSync(pasta, { recursive: true });
const agora = Math.floor(Date.now() / 1000);
const frota = [];
for (let t = agora - 13 * 3600; t <= agora; t += 60) frota.push(JSON.stringify({ t, com_viagem: 80 }));
fs.writeFileSync(path.join(pasta, 'cm_frota.jsonl'), frota.join('\n') + '\n');
fs.writeFileSync(path.join(pasta, 'cm.jsonl'), '');
const gravar = (r) => fs.appendFileSync(path.join(pasta, 'cm.jsonl'), JSON.stringify(r) + '\n');

const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});
const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, userAgent: UA, locale: 'pt-PT', geolocation: { latitude: 38.6790, longitude: -9.1569 }, permissions: ['geolocation'] });
await ctx.addInitScript(`try{localStorage.setItem('parou_bem_vindo_visto','1');localStorage.setItem('parou_onboarding_done','1');localStorage.setItem('parou_localizacao_ok','1')}catch{}`);
const p = await ctx.newPage();

// As paragens onde se pode sair (para saber a hora prevista de chegada da paragem escolhida)
let paragensSaida = [];
p.on('response', async (r) => { if (/\/api\/comprovativo\/paragens/.test(r.url())) paragensSaida = (await r.json().catch(() => ({})))?.paragens || []; });
// Ao pedir o comprovativo, junta à gravação o autocarro dessa partida: passou 10 min depois e chegou à paragem onde saiu
// 12 min depois da hora prevista
let comRegisto = null;
const pedidos = [];
await p.route('**/api/comprovativo', async (route) => {
  const b = JSON.parse(route.request().postData() || '{}');
  pedidos.push(b);
  if (comRegisto === null) {
    const linha = String(db.prepare('SELECT COALESCE(route_short_name, route_id) AS n FROM routes WHERE route_id = ?').get(b.linha)?.n || semPrefixo(b.linha)).replace(/^(\[[^\]]*\])+/, '');
    const previsto = meiaNoiteLisboa(b.data) + b.s;
    const passa = previsto + 600;
    const trip = `[TESTE]${linha}_0_1_${b.s}`;
    comRegisto = { s: b.s, previsto, passa };
    gravar({ id: '[TESTE]9999', t: passa, timestamp: passa * 1000, line_id: linha, trip_id: trip, stop_id: semPrefixo(b.paragem), current_status: 'STOPPED_AT', atraso_s: 600 });
    const saida = paragensSaida.find((x) => x.id === b.saida);
    if (saida) {
      const [h, m] = saida.hora.split(':').map(Number);
      const prevSaida = meiaNoiteLisboa(b.data) + h * 3600 + m * 60;
      comRegisto.saida = { nome: saida.nome, prev: prevSaida, chega: prevSaida + 720 };
      gravar({ id: '[TESTE]9999', t: prevSaida + 720, timestamp: (prevSaida + 720) * 1000, line_id: linha, trip_id: trip, stop_id: semPrefixo(saida.id), current_status: 'STOPPED_AT', atraso_s: 720 });
    }
  }
  await route.continue();
});

await p.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' });
const partidas = p.locator('[data-teste="partida-perto"][role="button"]');
await partidas.first().waitFor({ timeout: 40000 }).catch(() => {});
const rotulos = [];
for (let i = 0, n = await partidas.count(); i < n; i++) rotulos.push((await partidas.nth(i).getAttribute('aria-label')) || '');
ok('números das linhas sem o código da versão do horário («[YA15B]3703»)', !rotulos.some((r) => /linha \[/.test(r)), rotulos.filter((r) => /\[/.test(r)).slice(0, 2).join(' | '));
const idxLinha = rotulos.findIndex((r) => /linha \d{4}\b/.test(r));
// toque com nova tentativa: um toque logo a seguir a deslizar só pára o deslize (como num telemóvel)
async function tocar(loc, apareceu) {
  for (let k = 0; k < 3; k++) {
    await espera(700);
    await loc.scrollIntoViewIfNeeded().catch(() => {});
    await loc.tap().catch(() => {});
    if (await apareceu().catch(() => false)) return true;
  }
  return false;
}
const visivel = (sel, ms = 4000) => () => p.locator(sel).first().waitFor({ timeout: ms }).then(() => true);

if (idxLinha < 0) {
  console.log('NOTA    nenhuma partida da Carris Metropolitana perto de Almada agora: teste da app não feito');
} else {
  const escolhida = partidas.nth(idxLinha);
  await escolhida.scrollIntoViewIfNeeded();
  await escolhida.tap();
  const botao = p.locator('[data-teste="comprovativo-abrir"]');
  await botao.waitFor({ timeout: 20000 }).catch(() => {});
  ok('linha da Carris Metropolitana aberta: botão «Comprovativo de atraso»', await botao.isVisible().catch(() => false));
  await tocar(botao, visivel('[data-teste="comprovativo-escolher"]'));
  const dias = await p.locator('[data-teste="comprovativo-dia"]').allInnerTexts();
  ok('dá para escolher hoje e os 7 dias anteriores', dias.length === 8 && dias[0] === 'Hoje' && dias[1] === 'Ontem', dias.join(' '));
  const chips = p.locator('[data-teste="comprovativo-partida"]');
  await chips.first().waitFor({ timeout: 15000 }).catch(() => {});
  const textos = await chips.allInnerTexts();
  const agoraMin = (() => { const [h, m] = hora(Math.floor(Date.now() / 1000)).split(':').map(Number); return h * 60 + m; })();
  ok('hoje: só partidas que já deviam ter passado, por ordem (de madrugada pode não haver nenhuma)', (textos.length > 0 || agoraMin < 420) && textos.every((x, i) => (i === 0 || x >= textos[i - 1]) && Number(x.split(':')[0]) * 60 + Number(x.split(':')[1]) <= agoraMin), textos.slice(-6).join(' '));
  // uma partida com pelo menos 40 min (o autocarro de ensaio passa 10 min depois e chega à saída 12 min depois do previsto)
  const cand = textos.map((x, i) => ({ i, min: Number(x.split(':')[0]) * 60 + Number(x.split(':')[1]) })).filter((x) => agoraMin - x.min >= 40 && agoraMin - x.min <= 600);
  if (!cand.length) {
    console.log('NOTA    nenhuma partida desta linha entre 40 min e 10 h atrás: resto do teste da app não feito');
  } else {
    const chip = chips.nth(cand[cand.length - 1].i);
    await tocar(chip, visivel('[data-teste="comprovativo-saida"]'));
    const saidas = p.locator('[data-teste="comprovativo-paragem-saida"]');
    await saidas.first().waitFor({ timeout: 15000 }).catch(() => {});
    const nSaidas = await saidas.count();
    ok('2.º passo: lista das paragens seguintes para dizer onde saiu', nSaidas > 0 && paragensSaida.length === nSaidas, `${nSaidas} paragens`);
    if (nSaidas > 0) {
      const alvo = saidas.nth(Math.min(3, nSaidas - 1));
      await alvo.scrollIntoViewIfNeeded().catch(() => {});
      await p.screenshot({ path: '../res/comprovativo-saida-390.png' }).catch(() => {});
      for (let k = 0; k < 3 && !pedidos.length; k++) { await espera(600); await alvo.tap().catch(() => {}); for (let j = 0; j < 10 && !pedidos.length; j++) await espera(200); }
      const res = p.locator('[data-teste="comprovativo-resultado"]');
      await res.waitFor({ timeout: 40000 }).catch(() => {});
      const txt = (await res.innerText().catch(() => '')).replace(/\s+/g, ' ') || `erro: ${await p.locator('[data-teste="comprovativo-erro"]').innerText().catch(() => '?')}`;
      ok('app: «Passou às …, com 10 min de atraso»', comRegisto && txt.includes(`Passou às ${hora(comRegisto.passa)}, com 10 min de atraso`), txt);
      ok('app: chegada à paragem onde saiu, 12 min depois da hora prevista', comRegisto?.saida && txt.includes(`Chegou a ${comRegisto.saida.nome} às ${hora(comRegisto.saida.chega)}: 12 min depois`), txt);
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
            ok('página: o número grande é o atraso à chegada (+12 min)', r.status() === 200 && /\+12 min de atraso à chegada/.test(corpo), corpo.slice(0, 160));
            ok('página: hora do horário, de passagem e de chegada', corpo.includes(hora(comRegisto.previsto)) && corpo.includes(hora(comRegisto.passa)) && corpo.includes(hora(comRegisto.saida.chega)));
            ok('página fora dos motores de pesquisa (noindex)', /noindex/.test(robots || '') && /noindex/i.test(r.headers()['x-robots-tag'] || ''), robots || '');
            ok('página com código de verificação', corpo.includes(href.split('/').pop()));
            ok('página diz que mostra o autocarro, não quem ia nele', /não quem ia nele/.test(corpo));
          }
          ok(`página cabe em ${w} px sem deslizar para o lado`, !largo);
          await pg.screenshot({ path: `../res/comprovativo-pagina-${w}.png`, fullPage: true });
          await pg.close();
        }
      }
    }
  }
}

// API
const post = async (b) => { const r = await fetch(`${BASE}/api/comprovativo`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) }); return { st: r.status, j: await r.json().catch(() => ({})) }; };
if (pedidos[0]) {
  const b0 = { ...pedidos[0] };
  delete b0.saida;
  const q = (extra = {}) => new URLSearchParams({ linha: b0.linha, paragem: b0.paragem, data: b0.data, ...(b0.viagem ? { viagem: b0.viagem } : {}), ...extra });
  const h = await (await fetch(`${BASE}/api/comprovativo/partidas?${q()}`)).json();
  const agoraS = Math.floor(Date.now() / 1000) - meiaNoiteLisboa(b0.data);
  // outra partida, sem o autocarro nos dados mas com o de ensaio registado perto: «sem registo», prova indireta
  const outra = (h.partidas || []).map((x) => x.s).filter((s) => s !== b0.s && s <= agoraS - 25 * 60 && Math.abs(s - b0.s) > 300 && Math.abs(s - b0.s) < 80 * 60).pop();
  if (outra !== undefined) {
    const r = await post({ ...b0, s: outra });
    ok('sem o autocarro nos dados (outro da linha registado perto): «sem registo»', r.st === 201 && r.j?.comprovativo?.prova?.estado === 'nao_passou', JSON.stringify(r.j).slice(0, 160));
    if (r.j?.url) {
      const html = await (await fetch(`${BASE}${r.j.url}`)).text();
      ok('… a página marca-o como prova indireta e nunca diz «não passou»', /data-teste="prova-indireta"/.test(html) && /Não há registo de o autocarro/.test(html) && !/não passou/i.test(html.replace(/Autocarro não passou\?/g, '')));
    }
  } else console.log('NOTA    nenhuma outra partida a menos de 80 min da primeira: caso «sem registo» não feito');
  const longe = (h.partidas || []).map((x) => x.s).find((s) => s <= agoraS - 25 * 60 && Math.abs(s - b0.s) > 4 * 3600);
  if (longe !== undefined) {
    const r = await post({ ...b0, s: longe });
    ok('nenhum autocarro desta linha registado perto dessa hora: não faz comprovativo («sem registo» precisa de prova)', r.j?.semDados === true && !r.j?.ok, JSON.stringify(r.j).slice(0, 120));
  }
  const ha3 = diaLisboa(Date.now() - 3 * 86400_000), ha9 = diaLisboa(Date.now() - 9 * 86400_000);
  const r3 = await fetch(`${BASE}/api/comprovativo/partidas?${q({ data: ha3 })}`);
  const j3 = await r3.json().catch(() => ({}));
  ok('há 3 dias: dá para escolher a partida', r3.status === 200 && Array.isArray(j3.partidas), `${r3.status} ${(j3.partidas || []).length} partidas`);
  // um dia antigo cujo horário a base já não tem (fins de semana passados da CM): autocarros registados, só «passou»
  let diaSem = null;
  for (let k = 2; k <= 7 && !diaSem; k++) {
    const d = diaLisboa(Date.now() - k * 86400_000);
    const j = await (await fetch(`${BASE}/api/comprovativo/partidas?${q({ data: d })}`)).json().catch(() => ({}));
    if (j.registadas) diaSem = d;
  }
  if (!diaSem) console.log('NOTA    todos os dias anteriores têm horário na base: caso «autocarros registados» não feito');
  else {
    const linha = String(db.prepare('SELECT COALESCE(route_short_name, route_id) AS n FROM routes WHERE route_id = ?').get(b0.linha)?.n || semPrefixo(b0.linha)).replace(/^(\[[^\]]*\])+/, '');
    const m0 = meiaNoiteLisboa(diaSem), prev = m0 + 10 * 3600;
    const pd = path.join(PONT, 'bruto', diaSem);
    fs.mkdirSync(pd, { recursive: true });
    fs.writeFileSync(path.join(pd, 'cm.jsonl'), JSON.stringify({ id: '[TESTE]8888', line_id: linha, trip_id: '[TESTE]antigo', stop_id: semPrefixo(b0.paragem), current_status: 'STOPPED_AT', timestamp: (prev + 300) * 1000, atraso_s: 300 }) + '\n');
    const fr = []; for (let t = prev - 3600; t <= prev + 3600; t += 60) fr.push(JSON.stringify({ t, com_viagem: 80 }));
    fs.writeFileSync(path.join(pd, 'cm_frota.jsonl'), fr.join('\n') + '\n');
    const j = await (await fetch(`${BASE}/api/comprovativo/partidas?${q({ data: diaSem })}`)).json().catch(() => ({}));
    ok(`dia sem horário na base (${diaSem}): mostra os autocarros registados`, j.registadas && (j.partidas || []).some((x) => x.s === 10 * 3600 && x.hora === '10:00'), JSON.stringify(j).slice(0, 120));
    const r = await post({ ...b0, data: diaSem, s: 10 * 3600 });
    ok('… e o comprovativo desse autocarro: passou 5 min depois', r.st === 201 && r.j?.comprovativo?.prova?.estado === 'passou' && r.j?.comprovativo?.prova?.atraso_s === 300, JSON.stringify(r.j).slice(0, 140));
    const inventada = await post({ ...b0, data: diaSem, s: 10 * 3600 - 140 });
    ok('… e recusa uma hora inventada perto do autocarro registado (não aumenta o atraso)', inventada.st === 400, JSON.stringify(inventada.j).slice(0, 100));
    const r2 = await post({ ...b0, data: diaSem, s: 11 * 3600 });
    ok('… sem horário na base nunca diz «sem registo»', !r2.j?.ok && r2.j?.comprovativo === undefined, JSON.stringify(r2.j).slice(0, 120));
  }
  ok('há 9 dias: recusa (só até 7 dias)', (await fetch(`${BASE}/api/comprovativo/partidas?${q({ data: ha9 })}`)).status === 400);
  const futuro = (h.partidas || []).map((x) => x.s).find((s) => s > agoraS + 600);
  if (futuro !== undefined) ok('recusa uma partida que ainda não chegou à hora', (await post({ ...b0, s: futuro })).st === 400);
  ok('recusa uma hora que não está no horário', (await post({ ...b0, s: b0.s + 7 })).st === 400);
  ok('recusa uma paragem de saída que não vem depois nessa viagem', (await post({ ...b0, saida: b0.paragem })).st === 400);
  ok('recusa um operador sem dados por paragem', (await post({ ...b0, linha: 'stcp:200' })).st === 400);
}
const r404 = await fetch(`${BASE}/comprovativo/zzzzzzzzzzzz`);
ok('código que não existe: 404 e noindex', r404.status === 404 && /noindex/i.test(r404.headers.get('x-robots-tag') || ''));
await browser.close();
console.log(falhas ? `${falhas} FALHA(S)` : 'Tudo certo');
process.exit(falhas ? 1 : 0);
