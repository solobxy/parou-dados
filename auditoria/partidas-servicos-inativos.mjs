// Partidas numa paragem com muitos horários de outros dias (falha encontrada a 8/12/2026 pela conferência das horas do país
// todo: em paragens movimentadas faltavam partidas de hoje, e às vezes já aparecia o horário de amanhã).
// A causa: as consultas liam só as primeiras 60 horas da paragem, de TODOS os dias de serviço (inverno, verão, férias,
// sábados, feriados…), e só depois tiravam as que não são de hoje. Com vários horários, as 60 enchiam-se com os de outros
// dias e ficavam só as partidas de hoje dos 10 ou 15 minutos seguintes.
// Aqui: uma paragem com a linha 10 (hoje, de 20 em 20 min) e a linha 20 (hoje, de hora a hora), e 6 horários de outros
// dias com partidas de 2 em 2 minutos. A paragem e as «linhas perto» têm de mostrar as partidas de hoje, todas.
// Uso: APP=<pasta da app> node --import tsx auditoria/partidas-servicos-inativos.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'inativos-'));
globalThis.fetch = async () => new Response('sem rede no teste', { status: 503 });
console.warn = () => {};
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const { createRequire } = await import('node:module');
const { DateTime } = createRequire(path.join(path.resolve(APP), 'package.json'))('luxon');
const B = await import(path.join(APP, 'src/server/db/gtfsDatabase.ts'));
const LE = (await import(path.join(APP, 'src/server/linesEngine.ts'))).LinesEngine;

const db = B.getDatabase();
db.exec('CREATE TABLE IF NOT EXISTS stop_routes (stop_id TEXT, route_id TEXT, direction_id INTEGER, stop_sequence INTEGER)');
db.prepare(`INSERT OR IGNORE INTO feeds (id, operator_name, mode, feed_type, source_origin, url, status, lines_count, trips_count) VALUES ('carris', 'Carris', 'Autocarro', 'gtfs', 'seed', 'x', 'OK', 1, 1)`).run();
const hoje = DateTime.now().setZone('Europe/Lisbon');
const agoraS = hoje.hour * 3600 + hoje.minute * 60;
const d = (n) => hoje.plus({ days: n }).toFormat('yyyyMMdd');
db.prepare('INSERT INTO stops (stop_id, feed_id, stop_name, stop_lat, stop_lon) VALUES (?, ?, ?, ?, ?)').run('carris:X', 'carris', 'Praça Movimentada', 38.72, -9.14);
db.prepare('INSERT INTO stops (stop_id, feed_id, stop_name, stop_lat, stop_lon) VALUES (?, ?, ?, ?, ?)').run('carris:Y', 'carris', 'Fim', 38.73, -9.14);
for (const [id, curto] of [['carris:10', '10'], ['carris:20', '20'], ['carris:99', '99']]) {
  db.prepare('INSERT INTO routes (route_id, feed_id, route_short_name, route_long_name, route_type) VALUES (?, ?, ?, ?, 3)').run(id, 'carris', curto, `Linha ${curto}`);
}
// hoje e amanhã: o serviço HOJE; os outros 6 horários só valeram no ano passado
db.prepare(`INSERT INTO calendar VALUES ('carris', 'HOJE', 1,1,1,1,1,1,1, ?, ?)`).run(d(-1), d(3));
for (let k = 0; k < 6; k++) db.prepare(`INSERT INTO calendar VALUES ('carris', ?, 1,1,1,1,1,1,1, '20250101', '20250601')`).run(`VELHO${k}`);
let nv = 0;
const viagem = (rotaId, servico, t) => {
  const trip = `carris:t${nv++}`;
  db.prepare('INSERT INTO trips (trip_id, feed_id, route_id, service_id, trip_headsign, direction_id) VALUES (?, ?, ?, ?, ?, 0)').run(trip, 'carris', rotaId, servico, 'Fim');
  db.prepare('INSERT INTO stop_times (trip_id, feed_id, stop_id, stop_sequence, arrival_secs, departure_secs) VALUES (?, ?, ?, 1, ?, ?)').run(trip, 'carris', 'carris:X', t, t);
  db.prepare('INSERT INTO stop_times (trip_id, feed_id, stop_id, stop_sequence, arrival_secs, departure_secs) VALUES (?, ?, ?, 2, ?, ?)').run(trip, 'carris', 'carris:Y', t + 300, t + 300);
};
db.exec('BEGIN');
for (let t = 0; t < 26 * 3600; t += 1200) viagem('carris:10', 'HOJE', t);
for (let t = 1800; t < 26 * 3600; t += 3600) viagem('carris:20', 'HOJE', t);
for (let k = 0; k < 6; k++) for (let t = 0; t < 26 * 3600; t += 120) viagem(k % 2 ? 'carris:10' : 'carris:99', `VELHO${k}`, t + k);
db.exec('COMMIT');

const hhmm = (s) => `${String(Math.floor(s / 3600) % 24).padStart(2, '0')}:${String(Math.floor((s % 3600) / 60)).padStart(2, '0')}`;
// partidas de hoje que deviam aparecer (a partir de agora, até 2 h depois)
const esperadas = [];
for (let t = 0; t < 26 * 3600; t += 1200) if (t >= agoraS + 60 && t <= agoraS + 7200) esperadas.push(`10 ${hhmm(t)}`);
for (let t = 1800; t < 26 * 3600; t += 3600) if (t >= agoraS + 60 && t <= agoraS + 7200) esperadas.push(`20 ${hhmm(t)}`);

const r = await LE.getStopDepartures('carris:X', 40);
const vistas = new Set((r.departures || []).map((x) => `${x.line_code} ${x.scheduled_time}`));
const faltam = esperadas.filter((e) => !vistas.has(e));
ok('[paragem] mostra todas as partidas de hoje das 2 horas seguintes', faltam.length === 0 && esperadas.length > 0, `faltam ${faltam.length} de ${esperadas.length}: ${faltam.slice(0, 6).join(', ')}`);
ok('[paragem] nenhuma partida de horários de outros dias (linha 99)', ![...vistas].some((v) => v.startsWith('99 ')), [...vistas].filter((v) => v.startsWith('99 ')).slice(0, 3).join(', '));

const perto = await LE.getLinesNear(38.72, -9.14, 300);
for (const [id, passo, ini] of [['carris:10', 1200, 0], ['carris:20', 3600, 1800]]) {
  const l = perto.find((x) => x.id === id);
  let prox = ini;
  while (prox < agoraS - 60) prox += passo;
  const primeira = l?.departures?.[0]?.time;
  ok(`[linhas perto] a ${id.slice(7)} mostra a próxima partida de hoje (${hhmm(prox)})`, primeira === hhmm(prox) || primeira === hhmm(prox + passo), `${primeira} · ${(l?.departures || []).map((x) => x.time).join(' ')}`);
}
ok('[linhas perto] a 99 (só horários de outros dias) não tem partidas de hoje', !(perto.find((x) => x.id === 'carris:99')?.departures || []).length,
  (perto.find((x) => x.id === 'carris:99')?.departures || []).map((x) => x.time).join(' '));
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
