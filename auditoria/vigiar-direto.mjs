// Vigia diária: o que cada paragem mostra é o que está mesmo a chegar?
//
// Porquê: a 30/12/2026 uma pessoa deu 1/5 aos horários. Em 20 paragens da UNIR nenhum autocarro aparecia em direto e os atrasados
// desapareciam à hora marcada. Os testes comparavam a app com o horário, nunca com a rua. Este compara com o que cada operador diz
// nesse momento, em todos os operadores com dados em direto, e o destino também.
//
// Falha (e avisa) quando: um operador deixa de aparecer em direto; menos de metade das chegadas anunciadas pelo operador aparece na
// paragem à mesma hora; os destinos não batem; ou os trajetos deixam de trazer horas em direto.
// Uso: [SITE=https://parou.pt] node auditoria/vigiar-direto.mjs
import gtfs from 'gtfs-realtime-bindings';
import fs from 'node:fs';

const SITE = process.env.SITE || 'https://parou.pt';
const UA = { 'User-Agent': 'Mozilla/5.0 (compatible; PAROU.PT vigia)' };
const falhas = [];
const linhas = [];
const diz = (t) => { linhas.push(t); console.log(t); };
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const limpo = (t) => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim();

async function pedir(url, tipo = 'json', extra = {}) {
  for (let i = 0; i < 3; i++) {
    try {
      const r = await fetch(url, { headers: { ...UA, ...extra }, signal: AbortSignal.timeout(25_000) });
      if (r.ok) return tipo === 'json' ? await r.json() : new Uint8Array(await r.arrayBuffer());
      if (r.status === 404) return null;
    } catch { /* tenta outra vez */ }
    await espera(4000 * (i + 1));
  }
  return null;
}
const paragem = async (id) => { await espera(250); return pedir(`${SITE}/api/transit/stop/${encodeURIComponent(id)}?linhas=1`); };
const agora = () => Date.now() / 1000;
const horaDe = (d) => Number(d.realtime_epoch_secs || d.dep_epoch_secs);

// ------------------------------------------------------------------ 1. há autocarros em direto em cada operador?
const ZONAS = {
  stcp: [[41.1446, -8.5320], [41.1520, -8.6093], [41.1586, -8.6306]],
  unir: [[41.1889, -8.4985], [41.1845, -8.6890], [41.1239, -8.6118], [41.1446, -8.5320], [41.3380, -8.5600], [41.1550, -8.5060]],
  carris_metropolitana: [[38.5244, -8.8882], [38.6780, -9.1580], [38.7700, -9.2300]],
  carris: [[38.7253, -9.1496], [38.7140, -9.1394], [38.7470, -9.1880]],
  tub_braga: [[41.5500, -8.4200], [41.5610, -8.3970]],
  horarios_funchal: [[32.6480, -16.9080], [32.6600, -16.9200]],
  'mdb-1272': [[38.7000, -9.4210], [38.7300, -9.4050], [38.6900, -9.3560]],
  siga_rodoeste: [[32.6500, -16.9750], [32.6480, -16.9080]],
  cam_madeira: [[32.7170, -16.7650], [32.6480, -16.9080], [32.7000, -16.7900]],
  cp: [[41.1486, -8.5856], [38.7678, -9.0990], [38.7058, -9.1445], [40.6443, -8.6400]],
};
// A UNIR só tem tempo real pela plataforma da TML. Quando o plano oficial acaba sem outro carregado (1/1/2027), o ficheiro vem vazio:
// não é avaria da app e não há nada a corrigir cá; dizê-lo em vez de falhar (plano_novo.py refaz os dados assim que houver plano).
async function unirVaziaNaFonte() {
  const r = await pedir('https://go.tmlmobilidade.pt/hub/api/v1/53JAZ/eta/gtfs.pb', 'bytes');
  return r ? gtfs.transit_realtime.FeedMessage.decode(r).entity.length === 0 : false;
}
for (const [op, pontos] of Object.entries(ZONAS)) {
  let n = 0, vivas = 0;
  for (const [lat, lon] of pontos) {
    const j = await pedir(`${SITE}/api/transit/nearby?lat=${lat}&lon=${lon}&radius=1200`);
    for (const s of j?.stops || []) for (const d of s.nextDepartures || []) {
      const dele = op === 'unir' ? /unir/i.test(`${d.operatorId} ${d.operatorName}`) : d.operatorId === op;
      if (!dele || (d.etaMinutes ?? 99) > 20 || d.greve) continue;
      n++; if (d.isRealtime) vivas++;
    }
    await espera(700);
  }
  if (op === 'unir' && n >= 12 && vivas === 0 && await unirVaziaNaFonte()) {
    diz(`SEM FONTE · unir: 0 de ${n} em direto; o ficheiro do operador vem vazio (sem plano em vigor na plataforma)`);
    continue;
  }
  const mau = n >= 12 && vivas === 0;
  diz(`${mau ? 'FALHOU' : n < 12 ? 'POUCAS' : 'OK    '} em direto · ${op}: ${vivas} de ${n} partidas dos próximos 20 min`);
  if (mau) falhas.push(`${op}: nenhuma das ${n} partidas dos próximos 20 minutos está em direto`);
}

// ------------------------------------------------------------------ 2. as chegadas que o operador anuncia estão na paragem?
function avaliar(nome, r, minimo = 0.6) {
  const total = r.certas + r.erradas.length;
  if (total < 8) return diz(`POUCAS certas · ${nome}: só ${total} chegadas para comparar`);
  const parte = r.certas / total;
  const mau = parte < minimo;
  diz(`${mau ? 'FALHOU' : 'OK    '} certas · ${nome}: ${r.certas} de ${total} chegadas do operador aparecem na paragem à mesma hora (±3 min)${r.erradas.length ? `\n         ${r.erradas.slice(0, 5).join('\n         ')}` : ''}`);
  if (mau) falhas.push(`${nome}: só ${Math.round(parte * 100)}% das chegadas anunciadas pelo operador aparecem na paragem à mesma hora`);
  if (r.destinos?.total >= 8) {
    const errados = r.destinos.errados.length, m = errados / r.destinos.total > 0.1;
    diz(`${m ? 'FALHOU' : 'OK    '} destino · ${nome}: ${r.destinos.total - errados} de ${r.destinos.total} iguais ao do operador${errados ? ` (${r.destinos.errados.slice(0, 4).join('; ')})` : ''}`);
    if (m) falhas.push(`${nome}: ${errados} de ${r.destinos.total} partidas com um destino diferente do que o operador diz`);
  }
}
/** Palavras em comum chegam (o operador abrevia: «HOSP. S. JOÃO», «Lisboa Oriente») */
const mesmoDestino = (a, b) => { const x = limpo(a).split(' ').filter((p) => p.length > 2), y = limpo(b); return !x.length || !y || x.some((p) => y.includes(p)); };

async function previsoesTml(nome, chave) {
  const corpo = await pedir(`https://go.tmlmobilidade.pt/hub/api/v1/${chave}/eta/gtfs.pb`, 'bytes');
  if (!corpo) { diz(`SEM FONTE · ${nome}: o ficheiro do operador não respondeu`); return null; }
  return gtfs.transit_realtime.FeedMessage.decode(corpo).entity.map((e) => e.tripUpdate).filter(Boolean);
}
const curta = (id) => String(id || '').replace(/^.*\]/, '');
{ // Carris Metropolitana: chegadas ao calhas do ficheiro do operador, na paragem com o mesmo código
  const viagens = await previsoesTml('Carris Metropolitana', 'LA3SO');
  const t0 = agora(), chegadas = [];
  for (const v of viagens || []) {
    const us = v.stopTimeUpdate || [];
    us.forEach((u, i) => { const t = Number(u.arrival?.time || u.departure?.time || 0); if (i < us.length - 1 && t > t0 + 100 && t < t0 + 420) chegadas.push({ viagem: v.trip.tripId, p: u.stopId, t }); });
  }
  const r = { certas: 0, erradas: [] };
  for (const c of chegadas.sort(() => Math.random() - 0.5).slice(0, 25)) {
    const j = await paragem(`cm:${c.p}`);
    if (!j?.departures || /não encontrada/i.test(j?.stop?.name || '')) continue;
    const deps = j.departures.filter((d) => /cm|carris_metropolitana/.test(String(d.feed_id)));
    const dela = deps.find((d) => curta(d.trip_id) === curta(c.viagem)) || deps.filter((d) => d.is_realtime).find((d) => Math.abs(horaDe(d) - c.t) <= 180);
    if (dela && Math.abs(horaDe(dela) - c.t) <= 180) r.certas++;
    else r.erradas.push(`${j.stop.name} (cm:${c.p}) ${curta(c.viagem)}: o operador diz ${Math.round((c.t - agora()) / 60)} min, a app ${dela ? `${Math.round((horaDe(dela) - agora()) / 60)} min${dela.is_realtime ? '' : ' (horário)'}` : 'não a mostra'}`);
  }
  if (viagens) avaliar('Carris Metropolitana', r);
}
{ // UNIR: os códigos de paragem do ficheiro são outros; parte-se da paragem e procura-se cada viagem no ficheiro, pela ordem da paragem
  const viagens = await previsoesTml('UNIR', '53JAZ');
  const porId = new Map((viagens || []).map((v) => [v.trip.tripId, v]));
  const ids = new Set();
  for (const [lat, lon] of ZONAS.unir) {
    const j = await pedir(`${SITE}/api/transit/nearby?lat=${lat}&lon=${lon}&radius=1000`);
    for (const s of (j?.stops || []).filter((x) => /unir/i.test(`${x.operatorId} ${(x.operators || []).join(' ')}`)).slice(0, 4)) ids.add(s.id);
  }
  const r = { certas: 0, erradas: [] };
  for (const id of ids) {
    const j = await paragem(id);
    for (const d of (j?.departures || []).filter((x) => /unir/.test(String(x.feed_id)))) {
      const u = porId.get(String(d.trip_id || '').replace(/^unirh?:/, ''))?.stopTimeUpdate?.find((x) => Number(x.stopSequence) === Number(d.stop_sequence));
      const t = Number(u?.arrival?.time || u?.departure?.time || 0);
      if (!(t > agora() + 60 && t < agora() + 420)) continue; // mais longe a app corrige a previsão do operador (previsaoTml.ts)
      if (d.is_realtime && Math.abs(horaDe(d) - t) <= 180) r.certas++;
      else r.erradas.push(`${j.stop.name} (${id}) linha ${d.route_short_name} das ${d.scheduled_time}: o operador diz ${Math.round((t - agora()) / 60)} min, a app ${Math.round((horaDe(d) - agora()) / 60)} min${d.is_realtime ? '' : ' (horário)'}`);
    }
  }
  if (viagens) avaliar('UNIR', r);
}
// Em dias de desvio anunciado o site da STCP continua a dizer o percurso de sempre (2/1/2027: o 207 «Foz» em Campanhã, que acabava em
// Alexandre Herculano). A app segue o aviso: essas linhas não se comparam nesse dia.
const desviadas = new Set();
try {
  const hoje = new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Lisbon' });
  for (const r of JSON.parse(fs.readFileSync(process.env.FESTIVOS || 'festivos.json', 'utf8')).regras || []) {
    if (r.feeds?.includes('stcp') && r.dias?.includes(hoje)) for (const c of r.cortes || []) for (const l of c.linhas) desviadas.add(String(l));
  }
} catch { /* sem o ficheiro compara-se tudo */ }
{ // STCP: a página de cada paragem no site do operador
  const r = { certas: 0, erradas: [], destinos: { total: 0, errados: [] } };
  for (const c of ['TRD2', 'BLRB1', 'CMO', 'CMP1', 'HSJ5', 'AAL1', 'BS2', 'PRR1', 'GAL1', 'IPO5']) {
    const o = await pedir(`https://stcp.pt/api/stops/${c}/realtime`);
    if (o?.data_source !== 'realtime') continue;
    const j = await paragem(`stcp:${c}`);
    const deps = (j?.departures || []).filter((d) => d.feed_id === 'stcp');
    for (const a of (o.arrivals || []).slice(0, 8)) {
      if (desviadas.has(String(a.route_short_name))) continue;
      const t = Date.parse(a.estimated_arrival_time) / 1000;
      if (!(t > agora() + 90 && t < agora() + 900)) continue;
      const d = deps.filter((x) => x.route_short_name === a.route_short_name).sort((x, y) => Math.abs(horaDe(x) - t) - Math.abs(horaDe(y) - t))[0];
      if (d && Math.abs(horaDe(d) - t) <= 180) {
        r.certas++; r.destinos.total++;
        if (!mesmoDestino(a.trip_headsign, d.headsign)) r.destinos.errados.push(`${c} ${a.route_short_name}: «${a.trip_headsign}» e «${d.headsign}»`);
      } else r.erradas.push(`${c} ${a.route_short_name} ${a.trip_headsign}: o operador diz ${Math.round((t - agora()) / 60)} min, a app ${d ? `${Math.round((horaDe(d) - agora()) / 60)} min` : 'não a mostra'}`);
    }
    await espera(600);
  }
  avaliar('STCP', r);
}
{ // CP: o quadro de cada estação em cp.pt
  const r = { certas: 0, erradas: [], destinos: { total: 0, errados: [] } };
  const cfg = await pedir('https://www.cp.pt/fe-config.json');
  const hoje = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Lisbon' }).format(new Date());
  const minutos = (hm) => { const [h, m] = String(hm).split(':').map(Number); return h * 60 + m; };
  const [hh, mm] = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Lisbon', hour: '2-digit', minute: '2-digit' }).format(new Date()).split(':').map(Number);
  if (cfg?.travelApiUrl) for (const e of ['94_2006', '94_31039', '94_35139', '94_36004', '94_69005', '94_29157', '94_73007']) {
    const q = await pedir(`${cfg.travelApiUrl}/stations/${e.replace('_', '-')}/timetable/${hoje}`, 'json', { 'x-api-key': cfg.travelApiKey, 'x-cp-connect-id': cfg.xcck, 'x-cp-connect-secret': cfg.xccs });
    const j = await paragem(`cp:${e}`);
    const deps = (j?.departures || []).filter((d) => d.feed_id === 'cp');
    for (const c of q?.stationStops || []) {
      if (!c.departureTime || c.delay === undefined || c.delay === null) continue;
      const falta = minutos(c.departureTime) + Number(c.delay) - (hh * 60 + mm);
      if (falta < 2 || falta > 25) continue;
      const d = deps.find((x) => String(x.trip_id || '').startsWith(`cp:${c.trainNumber}_`));
      if (d && Math.abs((horaDe(d) - agora()) / 60 - falta) <= 3) {
        r.certas++; r.destinos.total++;
        const dest = c.trainDestination?.designation || c.trainDestination?.name || c.trainDestination;
        if (typeof dest === 'string' && !mesmoDestino(dest, d.headsign)) r.destinos.errados.push(`${c.trainNumber}: «${dest}» e «${d.headsign}»`);
      } else r.erradas.push(`${e} comboio ${c.trainNumber} das ${c.departureTime} (+${c.delay}): ${d ? `a app diz ${Math.round((horaDe(d) - agora()) / 60)} min` : 'não aparece'}`);
    }
  }
  avaliar('CP', r);
}

// ------------------------------------------------------------------ 3. Metro: o mesmo veículo uma só vez, com o destino verdadeiro
{
  const v = await paragem('metro_porto:5728');
  const f = (v?.departures || []).filter((d) => d.route_short_name === 'F').map((d) => d.headsign);
  const mau = f.length > 0 && f.some((h) => !/Matosinhos|F[âa]nzeres/.test(h));
  diz(`${mau ? 'FALHOU' : f.length ? 'OK    ' : 'POUCAS'} metro · Venda Nova, linha F: ${[...new Set(f)].join(' / ') || 'sem partidas'}`);
  if (mau) falhas.push(`Metro do Porto: em Venda Nova a linha F diz «${[...new Set(f)].join(' / ')}»`);
  const dobradas = [];
  const PARA_OESTE = /Matosinhos|Senhora da Hora/; // o A que acaba na Senhora da Hora também vai para oeste (2/1/2027: confundia-se com a F para Fânzeres)
  for (const p of ['5726', '5703', '5706', '5724', '5715']) {
    const j = await paragem(`metro_porto:${p}`);
    const l = (j?.departures || []).filter((d) => d.feed_id === 'metro_porto');
    for (const d of l) if (d.route_short_name === 'A' && l.some((x) => x.route_short_name === 'F' && Math.abs(x.dep_epoch_secs - d.dep_epoch_secs) <= 60 && PARA_OESTE.test(x.headsign) === PARA_OESTE.test(d.headsign))) dobradas.push(`${j.stop.name} ${d.scheduled_time}`);
  }
  diz(`${dobradas.length ? 'FALHOU' : 'OK    '} metro · o mesmo metro como A e como F: ${dobradas.length ? dobradas.slice(0, 5).join(', ') : 'nenhum'}`);
  if (dobradas.length) falhas.push(`Metro do Porto: ${dobradas.length} metros aparecem duas vezes (A e F)`);
  // Na base a F tem de seguir até Matosinhos (metro_f.py): se a junção falhar na compilação, o trajeto manda mudar de metro sem ser preciso.
  // Em greve a F pode não andar (31/12/2026): uma partida marcada «sem serviço» não conta, e o trajeto faz bem em ir de autocarro.
  const anda = (d) => !['sem-servico', 'suprimida'].includes(d.greve?.estado ?? d.greve);
  const partidas = (v?.departures || []).filter((d) => d.route_short_name === 'F' && /Matosinhos/.test(d.headsign) && anda(d) && horaDe(d) > agora() + 300 && horaDe(d) < agora() + 2400);
  if (partidas.length) {
    const j = await pedir(`${SITE}/api/transit/plan-route?${new URLSearchParams({ originLat: 41.1752, originLon: -8.5420, destLat: 41.1882, destLon: -8.6851, destName: 'Senhor de Matosinhos' })}`);
    const linhasDe = (j?.routes || []).map((o) => (o.legs || []).filter((l) => l.mode === 'TRANSIT').map((l) => l.lineCode).join('+'));
    const direto = linhasDe.includes('F'), troca = linhasDe.includes('F+A');
    diz(`${troca || (linhasDe.length && !direto) ? 'FALHOU' : direto ? 'OK    ' : 'POUCAS'} metro · Venda Nova → Senhor de Matosinhos: ${linhasDe.join(' / ') || 'sem resposta'}`);
    if (troca || (linhasDe.length && !direto)) falhas.push(`Metro do Porto: de Venda Nova a Matosinhos não aparece a F direta (${linhasDe.join(' / ')})`);
  }
}

// ------------------------------------------------------------------ 3b. há carreiras na rua sem nenhuma partida na app?
// A 30/12/2026 o ficheiro da Carris punha nestes dias um horário sem a 25E, a 12E e a 79B e com 4 viagens da 736: havia 29 veículos
// na rua em carreiras que a app dizia não terem autocarros. O construtor já as repõe (festivos.linhas_em_falta); isto confirma-o.
for (const [nome, feed, url] of [['Carris', 'carris', 'https://gateway.carris.pt/gateway/gtfs/api/v2.11/GTFS/realtime/vehiclepositions'], ['TUB', 'tub_braga', 'https://mobibus-gateway.fleetaware.pt/gtfs-rt/feed/vehicle_positions.pb']]) {
  const corpo = await pedir(url, 'bytes');
  const naRua = new Map();
  try { for (const e of corpo ? gtfs.transit_realtime.FeedMessage.decode(corpo).entity : []) { const r = e.vehicle?.trip?.routeId; if (r) naRua.set(r, (naRua.get(r) || 0) + 1); } } catch { /* ficheiro estragado: conta como sem fonte */ }
  if (naRua.size < 5) { diz(`POUCAS na rua · ${nome}: ${naRua.size} carreiras com veículos`); continue; }
  const sem = [];
  let vistas = 0;
  for (const [r, n] of naRua) {
    await espera(200);
    const j = await pedir(`${SITE}/api/lines/${encodeURIComponent(`${feed}:${r}`)}`);
    const paragens = (j?.directions || []).flatMap((x) => x.stops || []);
    if (!j?.code || !paragens.length) continue; // código de carreira que não está na base
    vistas++;
    if (paragens.every((x) => !/\d/.test(String(x.next_arrival || '')))) sem.push(`${j.code} (${n})`);
  }
  // uma ou outra na última viagem do dia não é erro
  // Ao fim do dia muitas carreiras acabam de fechar com o último autocarro ainda na rua (30/12/2026 às 22h: 26B, 67B, 763 e a 797 de dia,
  // que passa à variante da noite): só é erro se forem muitas mais.
  const hora = Number(new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Lisbon', hour: '2-digit', hourCycle: 'h23' }).format(new Date()));
  const fimDoDia = hora >= 20 || hora < 6;
  const mau = vistas >= 5 && sem.length > Math.max(fimDoDia ? 6 : 2, vistas * (fimDoDia ? 0.15 : 0.04));
  diz(`${mau ? 'FALHOU' : 'OK    '} na rua · ${nome}: ${vistas} carreiras com veículos, ${sem.length} sem partidas na app${sem.length ? `: ${sem.slice(0, 12).join(', ')}` : ''}`);
  if (mau) falhas.push(`${nome}: ${sem.length} carreiras com veículos na rua e sem partidas na app (${sem.slice(0, 8).join(', ')})`);
}

// ------------------------------------------------------------------ 4. os trajetos também trazem horas em direto?
{
  const V = [['Porto: Gondomar → Aliados', 41.1446, -8.5320, 41.1480, -8.6110], ['Valongo → Trindade', 41.1889, -8.4985, 41.1520, -8.6093], ['Aveiro → Porto (comboio)', 40.6443, -8.6400, 41.1496, -8.5855],
    ['Espinho → Porto (comboio)', 41.0072, -8.6410, 41.1520, -8.6093], ['Almada → Setúbal', 38.6765, -9.1650, 38.5244, -8.8882], ['Sintra → Rossio', 38.7990, -9.3860, 38.7140, -9.1394]];
  let vivas = 0, pernas = 0, semResposta = 0;
  for (const [nome, a, b, c, d] of V) {
    const j = await pedir(`${SITE}/api/transit/plan-route?${new URLSearchParams({ originLat: a, originLon: b, destLat: c, destLon: d, destName: 'Destino' })}`);
    const ps = (j?.routes || []).flatMap((o) => o.legs || []).filter((l) => l.mode === 'TRANSIT');
    if (!ps.length) semResposta++;
    pernas += ps.length; vivas += ps.filter((l) => l.isRealtime).length;
    diz(`       trajeto · ${nome}: ${j?.routes?.length || 0} opções, ${ps.filter((l) => l.isRealtime).length} de ${ps.length} transportes em direto`);
    await espera(1200);
  }
  if (semResposta) falhas.push(`${semResposta} de ${V.length} trajetos sem nenhuma opção`);
  if (pernas >= 10 && !vivas) falhas.push('Nenhum trajeto traz horas em direto');
}

if (process.env.GITHUB_STEP_SUMMARY) (await import('node:fs')).appendFileSync(process.env.GITHUB_STEP_SUMMARY, '```\n' + linhas.join('\n') + '\n```\n');
if (falhas.length) { console.log(`\n${falhas.length} FALHA(S):\n- ${falhas.join('\n- ')}`); for (const f of falhas) console.log(`::error::${f}`); process.exit(1); }
console.log('\nTUDO OK');
