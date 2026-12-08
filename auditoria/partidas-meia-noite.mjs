// Partidas perto da meia-noite: as primeiras viagens do dia seguinte (00:00–01:30) têm de aparecer junto com as da noite.
// Visto a 8/12/2026 na conferência das horas do país todo (Carris Metropolitana, MobiCascais, UNIR): às 23:30 faltavam
// as partidas das 00:0x, porque o horário de amanhã só era lido quando hoje não havia partidas que chegassem.
// O relógio do teste fica nas 23:40 de hoje (hora de Lisboa).
// Uso: APP=<pasta da app> node --import tsx auditoria/partidas-meia-noite.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'meia-noite-'));
globalThis.fetch = async () => new Response('sem rede no teste', { status: 503 });
console.warn = () => {};
const { createRequire } = await import('node:module');
const { DateTime } = createRequire(path.join(path.resolve(APP), 'package.json'))('luxon');
const hoje = DateTime.now().setZone('Europe/Lisbon').startOf('day');
const FIXO = hoje.set({ hour: 23, minute: 40 }).toMillis();
const D = Date;
class Falso extends D { constructor(...a) { super(...(a.length ? a : [FIXO])); } static now() { return FIXO; } }
globalThis.Date = Falso;
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const B = await import(path.join(APP, 'src/server/db/gtfsDatabase.ts'));
const LE = (await import(path.join(APP, 'src/server/linesEngine.ts'))).LinesEngine;
const db = B.getDatabase();
db.prepare(`INSERT OR IGNORE INTO feeds (id, operator_name, mode, feed_type, source_origin, url, status, lines_count, trips_count) VALUES ('carris', 'Carris', 'Autocarro', 'gtfs', 'seed', 'x', 'OK', 1, 1)`).run();
db.prepare('INSERT INTO stops (stop_id, feed_id, stop_name, stop_lat, stop_lon) VALUES (?, ?, ?, 38.72, -9.14)').run('carris:X', 'carris', 'Paragem');
db.prepare('INSERT INTO stops (stop_id, feed_id, stop_name, stop_lat, stop_lon) VALUES (?, ?, ?, 38.73, -9.14)').run('carris:Y', 'carris', 'Fim');
db.prepare("INSERT INTO routes (route_id, feed_id, route_short_name, route_long_name, route_type) VALUES ('carris:10', 'carris', '10', 'Linha 10', 3)").run();
const d = (n) => hoje.plus({ days: n }).toFormat('yyyyMMdd');
// HOJE só anda hoje; AMANHA só amanhã (as viagens de amanhã às 00:05 e 00:15 pertencem ao dia de serviço de amanhã)
for (const n of [-1, 0]) db.prepare(`INSERT INTO calendar_dates VALUES ('carris', 'HOJE', ?, 1)`).run(d(n));
db.prepare(`INSERT INTO calendar_dates VALUES ('carris', 'AMANHA', ?, 1)`).run(d(1));
let nv = 0;
const viagem = (servico, t, destino = 'Fim') => {
  const trip = `carris:t${nv++}`;
  db.prepare('INSERT INTO trips (trip_id, feed_id, route_id, service_id, trip_headsign, direction_id) VALUES (?, ?, ?, ?, ?, 0)').run(trip, 'carris', 'carris:10', servico, destino);
  db.prepare('INSERT INTO stop_times (trip_id, feed_id, stop_id, stop_sequence, arrival_secs, departure_secs) VALUES (?, ?, ?, 1, ?, ?)').run(trip, 'carris', 'carris:X', t, t);
  db.prepare('INSERT INTO stop_times (trip_id, feed_id, stop_id, stop_sequence, arrival_secs, departure_secs) VALUES (?, ?, ?, 2, ?, ?)').run(trip, 'carris', 'carris:Y', t + 300, t + 300);
};
// hoje: de minuto a minuto até às 25:30 (muitas partidas de noite); amanhã: 00:05 e 00:35 e depois de manhã
for (let t = 22 * 3600; t <= 25.5 * 3600; t += 60) viagem('HOJE', t);
for (const t of [300, 900, 6 * 3600]) viagem('AMANHA', t, 'Primeira de amanhã');
const r = await LE.getStopDepartures('carris:X', 40);
const horas = (r.departures || []).map((x) => `${x.scheduled_time}${x.destination === 'Primeira de amanhã' ? '*' : ''}`);
ok('às 23:40 aparece a partida de amanhã às 00:05', horas.includes('00:05*'), horas.join(' '));
ok('e a das 00:15', horas.includes('00:15*'), horas.join(' '));
const ordem = (r.departures || []).map((x) => x.countdown_minutes);
ok('pela ordem dos minutos que faltam', ordem.every((m, i) => i === 0 || m >= ordem[i - 1]), ordem.join(' '));
globalThis.Date = D;
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
