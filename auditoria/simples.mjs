// A PAROU tem de ser simples (pedido do Dinis, 22/12/2026). Guarda o que se mudou depois de ver 200 000 toques reais:
//  - 4 separadores em baixo; Alertas em lista ou no mapa, com as greves antes do tempo e dos feriados;
//  - tocar numa hora do horário mostra as paragens dessa viagem (também na UNIR); tocar em «7 paragens» num trajeto diz quais são;
//  - na viagem aberta os passos vêm antes do bilhete, e há um só botão «+»;
//  - nos Favoritos a lista vem primeiro, dá para procurar linhas e paragens, e apagar tem volta atrás.
// Uso: [CHROME=<caminho>] BASE=http://127.0.0.1:3000 node auditoria/simples.mjs [chromium|webkit]
import * as pw from 'playwright';
const BASE = process.env.BASE || 'http://127.0.0.1:3000';
const b = await pw[process.argv[2] || 'chromium'].launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const j = async (u) => { const r = await fetch(BASE + u); return r.ok ? r.json() : {}; };
// --- UNIR: horário do dia nos dois sentidos, com as paragens da viagem certas
{
  const d = await j('/api/lines/unir:8003');
  const amanha = new Date(Date.now() + 864e5).toLocaleDateString('en-CA', { timeZone: 'Europe/Lisbon' });
  for (const dir of d.directions || []) {
    const st = dir.stops[7];
    const h = await j(`/api/lines/unir:8003/dia?paragem=${encodeURIComponent(st.id)}&sentido=${dir.direction_id}&data=${amanha}`);
    const p = h.partidas?.[0];
    if (h.estado === 'sem-partidas') { console.log('NOTA   ', 'UNIR 8003 sem partidas amanhã'); continue; }
    const v = p ? await j(`/api/transit/percurso?trip=${encodeURIComponent(p.v)}&stop=${encodeURIComponent(st.id)}`) : {};
    const seguinte = v.paragens?.[(v.indice ?? -2) + 1]?.id;
    ok(`UNIR 8003 (${dir.headsign}): tem horário do dia e segue para a paragem certa`, Boolean(p) && seguinte === dir.stops[8].id, `${h.estado} ${p?.hora || ''}`);
  }
  ok('UNIR 8003: os dois sentidos', (d.directions || []).length === 2);
}
for (const [w, h] of [[320, 640], [412, 892]]) {
  const c = await b.newContext({ viewport: { width: w, height: h }, hasTouch: true, isMobile: true, geolocation: { latitude: 41.1496, longitude: -8.6109, accuracy: 12 }, permissions: ['geolocation'], locale: 'pt-PT' });
  await c.addInitScript(() => { try { localStorage.setItem('parou_bemvindo','visto'); localStorage.setItem('parou_festas_vistas','*'); localStorage.setItem('parou_tema', 'claro'); localStorage.setItem('parou_natal_recusado', String(new Date().getFullYear())); localStorage.setItem('parou_aviso_instalar', '1'); } catch {} });
  const p = await c.newPage(); p.setDefaultTimeout(15000);
  const erros = []; p.on('pageerror', (e) => erros.push(e.message));
  const t = (x) => p.locator(`[data-teste="${x}"]`).first();
  const semScroll = () => p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1);
  const N = (s) => `[${w}] ${s}`;
  try {
    // Alertas
    await p.goto(`${BASE}/alertas`, { waitUntil: 'domcontentloaded' });
    await p.locator('.d6-tabbar button').first().waitFor();
    ok(N('4 separadores em baixo'), (await p.locator('.d6-tabbar button').count()) === 4);
    await p.getByRole('heading', { name: 'Na rede e na estrada' }).waitFor();
    ok(N('Alertas: a rede vem antes dos feriados'), await p.evaluate(() => { const y = (r) => [...document.querySelectorAll('h2,div')].find((e) => r.test(e.textContent || '') && e.children.length === 0)?.getBoundingClientRect().top ?? 1e9; return y(/^Na rede e na estrada$/) < y(/^Próximo feriado$/); }));
    ok(N('Alertas (lista): sem deslizar para o lado'), await semScroll());
    const y1 = (await p.getByRole('heading', { name: 'Alertas', exact: true }).first().boundingBox())?.y;
    await t('alertas-mapa').click(); await p.waitForURL(/\/mapa/); await p.locator('[data-teste="alertas-mapa"][aria-pressed="true"]').waitFor();
    ok(N('Alertas: a lista e o mapa trocam num toque'), (await t('alertas-mapa').getAttribute('aria-pressed')) === 'true');
    const y2 = (await p.locator('h2', { hasText: /^Alertas$/ }).first().boundingBox())?.y;
    ok(N('Alertas: o título não salta entre a lista e o mapa'), Math.abs((y1 || 0) - (y2 || 99)) <= 6, `${y1} ${y2}`);
    ok(N('Alertas (mapa): sem deslizar para o lado'), await semScroll());
    // Horários: tocar numa partida e numa hora
    await p.goto(`${BASE}/transportes`, { waitUntil: 'domcontentloaded' });
    await p.locator('main input').first().fill('600'); await p.locator('[data-linha="stcp:600"], [data-linha]').first().waitFor(); await p.waitForTimeout(1500);
    await p.locator('[data-linha="stcp:600"]').first().click().catch(() => p.locator('[data-linha]').first().click());
    await t('paragem-da-linha').click();
    await p.locator('[data-teste="dias-horario"] button').nth(1).click();
    const hora = p.locator('[data-teste="horario-dia"] button[aria-expanded]').first(); await hora.waitFor();
    const caixa = await hora.boundingBox();
    ok(N('as horas são fáceis de tocar (32 px)'), (caixa?.width || 0) >= 31.5 && (caixa?.height || 0) >= 31.5, `${caixa?.width}×${caixa?.height}`);
    await hora.click(); await t('paragens-da-viagem').waitFor();
    ok(N('tocar numa hora mostra as paragens com as horas'), (await t('paragens-da-viagem').locator('li').count()) >= 2);
    // Trajeto
    await p.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' }); await p.waitForTimeout(3000);
    await p.locator('input:visible').first().click(); await p.locator('input:visible').first().fill('Casa da Música');
    await p.locator('button:visible').filter({ hasText: /Casa da M/i }).first().click();
    await t('opcao-rota').waitFor({ timeout: 30000 });
    ok(N('trajeto: um só «+»'), (await p.locator('[data-teste^="juntar-paragem"]:visible').count()) === 1);
    const abertos = () => p.locator('[data-teste="passo-a-passo"]:visible').count();
    if (!(await abertos())) await t('opcao-rota').click();
    await t('passo-a-passo').waitFor();
    const antes = await p.evaluate(() => { const a = document.querySelector('[data-teste="passo-a-passo"]'); const bi = [...(a?.parentElement?.querySelectorAll('a,button') || [])].find((e) => /Tarifário|Partilhar/.test(e.textContent || '')); return !bi || Boolean(a.compareDocumentPosition(bi) & Node.DOCUMENT_POSITION_FOLLOWING); });
    ok(N('trajeto: os passos vêm antes do bilhete e da partilha'), antes);
    const troco = t('paragens-do-troco');
    if (await troco.count()) { await troco.click(); ok(N('trajeto: «N paragens» diz quais são'), (await troco.locator('xpath=following-sibling::ol/li').count()) >= 1); }
    // Favoritos
    await p.goto(`${BASE}/favoritos`, { waitUntil: 'domcontentloaded' });
    await p.getByRole('button', { name: 'Adicionar', exact: true }).click();
    await p.locator('[data-teste="adicionar-favorito"] input').fill('801');
    await p.locator('[data-teste="adicionar-favorito"] li button').first().click();
    await p.locator('[data-teste="adicionar-favorito"] button[aria-label="Fechar"]').click();
    const apagar = p.locator('button[title="Remover"]');
    ok(N('favoritos: a linha procurada fica guardada'), (await apagar.count()) === 1);
    ok(N('favoritos: a lista vem antes das cidades'), await p.evaluate(() => Boolean(document.querySelector('button[title="Remover"]').compareDocumentPosition(document.querySelector('[data-teste="cidades-favoritos"]')) & Node.DOCUMENT_POSITION_FOLLOWING)));
    await apagar.first().click(); await t('favorito-removido').getByRole('button').click();
    ok(N('favoritos: apagar tem volta atrás'), (await apagar.count()) === 1);
    // Comunidade
    await p.goto(`${BASE}/comunidade`, { waitUntil: 'domcontentloaded' });
    const pub = p.locator('[data-teste="cartao-publicacao"]').first();
    if (await pub.waitFor({ timeout: 8000 }).then(() => true, () => false)) ok(N('comunidade: a primeira publicação vê-se logo'), ((await pub.boundingBox())?.y || 999) < h * 0.62, String((await pub.boundingBox())?.y));
  } catch (e) { ok(N('percurso completo'), false, String(e.message).split('\n')[0]); }
  ok(N('sem erros na página'), erros.length === 0, erros.join(' | ').slice(0, 200));
  await c.close();
}
// Perto no telemóvel do Dinis (22/12/2026: «o mapa é alto demais e só se vê um transporte»; os filtros pareciam transparentes)
for (const [w, h, loc] of [[384, 785, false], [384, 785, true], [384, 718, true], [320, 640, false]]) {
  const c = await b.newContext({ viewport: { width: w, height: h }, hasTouch: true, isMobile: true, locale: 'pt-PT', ...(loc ? { geolocation: { latitude: 41.1496, longitude: -8.6109, accuracy: 12 }, permissions: ['geolocation'] } : {}) });
  await c.addInitScript(() => { try { localStorage.setItem('parou_bemvindo','visto'); localStorage.setItem('parou_festas_vistas','*'); localStorage.setItem('parou_natal_recusado', String(new Date().getFullYear())); localStorage.setItem('parou_aviso_instalar', '1'); localStorage.setItem('parou_favorite_stops_v1', JSON.stringify(['stcp:AAL1', 'stcp:1AL5', 'stcp:TRD3'])); } catch {} });
  const p = await c.newPage(); const N = (s) => `[${w}×${h} ${loc ? 'com' : 'sem'} localização] ${s}`;
  try {
    await p.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' });
    await p.locator('[data-teste="paragem-rapida"].d6-partida').first().waitFor({ timeout: 25000 }).catch(() => {});
    await p.waitForTimeout(2500);
    const r = await p.evaluate(() => {
      const nav = document.querySelector('.d6-tabbar').getBoundingClientRect().top;
      const cs = [...document.querySelectorAll('[data-teste="paragem-rapida"], [data-teste="partida-perto"] .d6-partida')].map((e) => e.getBoundingClientRect());
      const f = [...document.querySelectorAll('.d6-sheet .d6-pill')].filter((e) => e.getClientRects().length);
      return { mapa: document.querySelector('.perto-mapa').getBoundingClientRect().height / innerHeight, inteiros: cs.filter((x) => x.width && x.bottom <= nav + 1).length, total: cs.length, apagados: f.filter((e) => e.disabled || Number(getComputedStyle(e).opacity) < 1).length, filtros: f.length, alturaFiltro: Math.min(...f.map((e) => e.getBoundingClientRect().height)), pega: document.querySelector('.d6-sheet .d6-grabber')?.getClientRects().length || 0 };
    });
    const dePe = new Date().getHours() >= 7 && new Date().getHours() < 22;
    ok(N('o mapa não passa de 40% do ecrã'), r.mapa <= 0.4, r.mapa.toFixed(2));
    if (dePe && r.total >= 3) ok(N('cabem pelo menos 3 partidas inteiras'), r.inteiros >= (h < 700 ? 2 : 3), JSON.stringify(r));
    ok(N('os filtros têm a cor toda, funcionam e são fáceis de tocar'), r.filtros >= 5 && r.apagados === 0 && r.alturaFiltro >= 40, JSON.stringify(r));
    ok(N('sem a pega que não arrasta'), r.pega === 0);
  } catch (e) { ok(N('abriu'), false, String(e.message).split('\n')[0]); }
  await c.close();
}
// Em cima do metro (estação Carreira) o primeiro é o metro, e as paragens guardadas vêm depois das mais perto (22/12/2026)
if (new Date().getHours() >= 7 && new Date().getHours() < 23) {
  const c = await b.newContext({ viewport: { width: 384, height: 785 }, hasTouch: true, isMobile: true, locale: 'pt-PT', geolocation: { latitude: 41.17975, longitude: -8.54362, accuracy: 10 }, permissions: ['geolocation'] });
  await c.addInitScript(() => { try { localStorage.setItem('parou_bemvindo','visto'); localStorage.setItem('parou_festas_vistas','*'); localStorage.setItem('parou_natal_recusado', String(new Date().getFullYear())); localStorage.setItem('parou_aviso_instalar', '1'); localStorage.setItem('parou_favorite_stops_v1', JSON.stringify(['stcp:ECOC2'])); } catch {} });
  const p = await c.newPage();
  try {
    await p.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' });
    await p.locator('[data-teste="paragem-perto"]').first().waitFor({ timeout: 25000 }); await p.waitForTimeout(2500);
    const r = await p.evaluate(() => { const a = document.querySelector('[data-teste="paragem-perto"]'), f = document.querySelector('[data-teste="paragens-rapidas"]'); return { nome: a.querySelector('h2').textContent.trim(), metros: a.textContent.match(/\d+ ?m/)?.[0], antes: !f || Boolean(a.compareDocumentPosition(f) & Node.DOCUMENT_POSITION_FOLLOWING), guardadas: Boolean(f) }; });
    ok('[Carreira] em cima do metro, o primeiro é o metro', r.nome === 'Carreira' && parseInt(r.metros) <= 50, JSON.stringify(r));
    ok('[Carreira] as paragens guardadas aparecem, depois das mais perto', r.antes && r.guardadas, JSON.stringify(r));
  } catch (e) { ok('[Carreira] abriu', false, String(e.message).split('\n')[0]); }
  await c.close();
}
await b.close();
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
