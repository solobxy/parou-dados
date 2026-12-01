// Sentidos e paragens no horário de TODAS as linhas (falha encontrada no Reddit a 01/12/2026: nas linhas da
// Carris Metropolitana o horário não tinha sentidos nem paragens, porque as viagens estão em "cmh:<id>"
// e as paragens dessas viagens são as "cm:<id>" da app).
//  - Carris Metropolitana: os dois sentidos, paragens "cm:" com nome e próxima passagem;
//  - linha normal (STCP) e UNIR (só percurso) continuam iguais;
//  - a pesquisa de linhas não mostra linhas sem viagens nem percurso (abriam uma página vazia);
//  - barreira: TODAS as linhas que a pesquisa mostra abrem com pelo menos um sentido com 2 ou mais paragens.
// Uso: APP=<pasta da app> node --import tsx auditoria/sentidos-todas-operadoras.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'sentidos-'));
globalThis.fetch = async () => new Response('sem rede no teste', { status: 503 });
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const { createRequire } = await import('node:module');
const { DateTime } = createRequire(path.join(path.resolve(APP), 'package.json'))('luxon');
const B = await import(path.join(APP, 'src/server/db/gtfsDatabase.ts'));
const LE = (await import(path.join(APP, 'src/server/linesEngine.ts'))).LinesEngine;

const db = B.getDatabase();
db.exec('CREATE TABLE IF NOT EXISTS stop_routes (stop_id TEXT, route_id TEXT, direction_id INTEGER, stop_sequence INTEGER)');
const feed = (id, nome, modo) => db.prepare(`INSERT OR IGNORE INTO feeds (id, operator_name, mode, feed_type, source_origin, url, status, lines_count, trips_count) VALUES (?, ?, ?, 'gtfs', 'seed', 'x', 'OK', 1, 1)`).run(id, nome, modo);
feed('stcp', 'STCP', 'Autocarro');
feed('carris_metropolitana', 'Carris Metropolitana', 'Autocarro');
feed('mdb-1272', 'MobiCascais', 'Autocarro');
feed('unir', 'UNIR', 'Autocarro');
const hoje = DateTime.now().setZone('Europe/Lisbon');
const dias = [-1, 0, 1, 2].map((d) => hoje.plus({ days: d }).toFormat('yyyyMMdd'));
const paragem = (id, feedId, nome, la, lo) => db.prepare('INSERT INTO stops (stop_id, feed_id, stop_name, stop_lat, stop_lon) VALUES (?, ?, ?, ?, ?)').run(id, feedId, nome, la, lo);
const rota = (id, feedId, curto, longo) => db.prepare('INSERT INTO routes (route_id, feed_id, route_short_name, route_long_name, route_type) VALUES (?, ?, ?, ?, 3)').run(id, feedId, curto, longo);
let nv = 0;
// viagens de 20 em 20 min o dia todo, nos dois sentidos (o teste corre a qualquer hora)
function viagens(feedId, rotaViagens, servico, paragens, destinos) {
  for (let sentido = 0; sentido < 2; sentido++) {
    const lista = sentido === 0 ? paragens : [...paragens].reverse();
    for (let parte = 0; parte < 26 * 3600; parte += 1200) {
      const trip = `${feedId}:v${nv++}`;
      db.prepare('INSERT INTO trips (trip_id, feed_id, route_id, service_id, trip_headsign, direction_id) VALUES (?, ?, ?, ?, ?, ?)').run(trip, feedId, rotaViagens, servico, destinos[sentido], sentido);
      lista.forEach((p, i) => db.prepare('INSERT INTO stop_times (trip_id, feed_id, stop_id, stop_sequence, arrival_secs, departure_secs) VALUES (?, ?, ?, ?, ?, ?)').run(trip, feedId, p, i + 1, parte + i * 180, parte + i * 180));
    }
  }
}

// STCP 200: linha normal
['A', 'B', 'C'].forEach((k, i) => paragem(`stcp:${k}`, 'stcp', `Paragem STCP ${k}`, 41.15 + i / 100, -8.61));
rota('stcp:200', 'stcp', '200', 'Bolhão - Castelo do Queijo');
db.prepare(`INSERT INTO calendar VALUES ('stcp', 'TODOS', 1,1,1,1,1,1,1, ?, ?)`).run(dias[0], dias[3]);
viagens('stcp', 'stcp:200', 'TODOS', ['stcp:A', 'stcp:B', 'stcp:C'], ['Castelo do Queijo', 'Bolhão']);

// Carris Metropolitana 1001: a linha e as paragens da app são "cm:", as viagens e as suas paragens são "cmh:"
// (como no servidor: não há paragens "cmh:" na tabela das paragens)
['030001', '030003', '030005'].forEach((k, i) => paragem(`cm:${k}`, 'carris_metropolitana', `Paragem CM ${k}`, 38.75 + i / 100, -9.22));
rota('cm:1001', 'carris_metropolitana', '1001', 'Alfragide (Estr Seminario) - Reboleira (Estação)');
for (const d of dias) db.prepare(`INSERT INTO calendar_dates VALUES ('cmh', 'S1', ?, 1)`).run(d);
viagens('cmh', 'cmh:1001', 'S1', ['cmh:030001', 'cmh:030003', 'cmh:030005'], ['Reboleira (Estação)', 'Alfragide (Hosp Veterinário)']);
// Carris Metropolitana 1999: existe, mas sem viagens nos próximos dias
rota('cm:1999', 'carris_metropolitana', '1999', 'Linha sem viagens');

// MobiCascais: variante de evento sem viagens (abria uma página vazia)
rota('mdb-1272:M01_B', 'mdb-1272', '1', 'Parede - CascaiShopping IronMan');

// UNIR: sem viagens, só o percurso (stop_routes)
['U1', 'U2', 'U3'].forEach((k, i) => paragem(`unir:${k}`, 'unir', `Paragem UNIR ${k}`, 41.2 + i / 100, -8.5));
rota('unir:3001', 'unir', '3001', 'Gondomar - Porto');
['U1', 'U2', 'U3'].forEach((k, i) => db.prepare('INSERT INTO stop_routes VALUES (?, ?, 0, ?)').run(`unir:${k}`, 'unir:3001', i + 1));

const resumo = (l) => (l?.directions || []).map((d) => `${d.direction_id}:${d.headsign}:${d.stops.length}`).join(' | ');

// ------------------------------------------------------------ Carris Metropolitana
const cm = await LE.getLineDetail('cm:1001');
ok('[CM] a linha 1001 tem os dois sentidos', cm?.directions?.length === 2, resumo(cm));
ok('[CM] cada sentido tem as 3 paragens', cm?.directions?.every((d) => d.stops.length === 3), resumo(cm));
ok('[CM] os sentidos têm os destinos das viagens', ['Reboleira (Estação)', 'Alfragide (Hosp Veterinário)'].every((h) => cm?.directions?.some((d) => d.headsign === h)), resumo(cm));
ok('[CM] as paragens são as da app (cm:030001…), com nome', cm?.directions?.[0]?.stops.map((s) => `${s.id}=${s.name}`).join(' ') === 'cm:030001=Paragem CM 030001 cm:030003=Paragem CM 030003 cm:030005=Paragem CM 030005', cm?.directions?.[0]?.stops.map((s) => `${s.id}=${s.name}`).join(' '));
ok('[CM] cada paragem tem a próxima passagem', cm?.directions?.every((d) => d.stops.every((s) => /^\d\d:\d\d$/.test(s.next_arrival))), cm?.directions?.[0]?.stops.map((s) => s.next_arrival).join(' '));

// ------------------------------------------------------------ linhas perto de ti (Horários): a 1001 aparece junto às paragens dela
const perto = await LE.getLinesNear(38.76, -9.22, 1000);
const l1001 = perto.find((l) => l.id === 'cm:1001');
ok('[CM perto] a 1001 aparece nas linhas perto, na paragem certa', !!l1001 && /^cm:0300\d\d$/.test(l1001.nearest_stop?.id || ''), perto.map((l) => `${l.id}@${l.nearest_stop?.id}`).join(' '));

// ------------------------------------------------------------ STCP e UNIR continuam iguais
const stcp = await LE.getLineDetail('stcp:200');
ok('[STCP] a 200 tem os dois sentidos com 3 paragens e próximas passagens', stcp?.directions?.length === 2 && stcp.directions.every((d) => d.stops.length === 3 && d.stops.every((s) => /^\d\d:\d\d$/.test(s.next_arrival))), resumo(stcp));
const unir = await LE.getLineDetail('unir:3001');
ok('[UNIR] a 3001 tem o percurso', unir?.directions?.length === 1 && unir.directions[0].stops.length === 3, resumo(unir));

// ------------------------------------------------------------ pesquisa: só linhas que abrem com conteúdo
const todas = (await LE.searchLines(undefined, undefined, 1, 500)).lines.map((l) => l.id).sort();
ok('[pesquisa] mostra a 1001 da Carris Metropolitana, a 200 da STCP e a 3001 da UNIR', ['cm:1001', 'stcp:200', 'unir:3001'].every((id) => todas.includes(id)), todas.join(' '));
ok('[pesquisa] não mostra linhas sem viagens nem percurso (CM 1999, IronMan)', !todas.includes('cm:1999') && !todas.includes('mdb-1272:M01_B'), todas.join(' '));
const total = (await LE.searchLines(undefined, undefined, 1, 500)).total;
ok('[pesquisa] o total conta só as linhas mostradas', total === todas.length, `${total} vs ${todas.length}`);

// ------------------------------------------------------------ barreira: todas as linhas da pesquisa abrem com paragens
const vazias = [];
for (const id of todas) {
  const l = await LE.getLineDetail(id);
  if (!l?.directions?.some((d) => d.stops.length >= 2)) vazias.push(id);
}
ok('[todas] cada linha da pesquisa abre com pelo menos um sentido com 2+ paragens', vazias.length === 0, vazias.join(' '));

console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
