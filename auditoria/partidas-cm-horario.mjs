// Carris Metropolitana: a paragem mostra todas as passagens da API oficial, não só as que têm autocarro com GPS.
// Visto a 8/12/2026 na conferência das horas do país todo: nas paragens da Carris Metropolitana a app mostrava 1 ou 2
// partidas (só as com hora estimada) e faltavam ~90 % das do horário das 2 horas seguintes. As passagens sem estimativa
// vêm na mesma resposta com a hora do horário: entram como «Programado».
// Uso: APP=<pasta da app> node --import tsx auditoria/partidas-cm-horario.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'cm-horario-'));
const { createRequire } = await import('node:module');
const { DateTime } = createRequire(path.join(path.resolve(APP), 'package.json'))('luxon');
const agora = DateTime.now().setZone('Europe/Lisbon');
const hms = (min) => { const t = agora.plus({ minutes: min }); const h = t.hour + (t.day !== agora.day ? 24 : 0); return `${String(h).padStart(2, '0')}:${t.toFormat('mm:ss')}`; };
const hm = (min) => agora.plus({ minutes: min }).toFormat('HH:mm');
const chegadas = [
  { line_id: '1001', headsign: 'Reboleira', trip_id: 'a', scheduled_arrival: hms(5), estimated_arrival: hms(7) },
  { line_id: '1001', headsign: 'Reboleira', trip_id: 'b', scheduled_arrival: hms(35), estimated_arrival: null },
  { line_id: '1002', headsign: 'Alfragide', trip_id: 'c', scheduled_arrival: hms(20), estimated_arrival: null },
  { line_id: '1002', headsign: 'Alfragide', trip_id: 'd', scheduled_arrival: hms(-10), estimated_arrival: null }, // já passou
];
globalThis.fetch = async (url) => {
  if (String(url).includes('arrivals/by_stop/030001')) return new Response(JSON.stringify(chegadas), { status: 200, headers: { 'content-type': 'application/json' } });
  return new Response('sem rede no teste', { status: 503 });
};
console.warn = () => {};
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const B = await import(path.join(APP, 'src/server/db/gtfsDatabase.ts'));
const LE = (await import(path.join(APP, 'src/server/linesEngine.ts'))).LinesEngine;
const db = B.getDatabase();
db.prepare(`INSERT OR IGNORE INTO feeds (id, operator_name, mode, feed_type, source_origin, url, status, lines_count, trips_count) VALUES ('carris_metropolitana', 'Carris Metropolitana', 'Autocarro', 'api', 'seed', 'x', 'OK', 1, 1)`).run();
db.prepare('INSERT INTO stops (stop_id, feed_id, stop_name, stop_lat, stop_lon) VALUES (?, ?, ?, 38.75, -9.22)').run('cm:030001', 'carris_metropolitana', 'Paragem CM');
// horário oficial na base («cmh»): uma viagem igual a uma da API (não pode repetir) e outra mais tarde (tem de aparecer)
db.prepare("INSERT INTO routes (route_id, feed_id, route_short_name, route_long_name, route_type) VALUES ('cm:1001', 'carris_metropolitana', '1001', 'Reboleira', 3), ('cm:1002', 'carris_metropolitana', '1002', 'Alfragide', 3)").run();
for (const dd of [-1, 0, 1]) db.prepare(`INSERT INTO calendar_dates VALUES ('cmh', 'C', ?, 1)`).run(agora.plus({ days: dd }).toFormat('yyyyMMdd'));
const seg = (min) => { const t = agora.plus({ minutes: min }); return (t.hour + (t.day !== agora.day ? 24 : 0)) * 3600 + t.minute * 60; };
for (const [n, linha, min, dest] of [[1, '1002', 20, 'Alfragide'], [2, '1001', 80, 'Reboleira'], [3, '1002', 30, 'Alfragide']]) {
  db.prepare("INSERT INTO trips (trip_id, feed_id, route_id, service_id, trip_headsign, direction_id) VALUES (?, 'cmh', ?, 'C', ?, 0)").run(`cmh:v${n}`, `cmh:${linha}`, dest);
  db.prepare("INSERT INTO stop_times (trip_id, feed_id, stop_id, stop_sequence, arrival_secs, departure_secs) VALUES (?, 'cmh', 'cmh:030001', 1, ?, ?)").run(`cmh:v${n}`, seg(min), seg(min));
  db.prepare("INSERT INTO stop_times (trip_id, feed_id, stop_id, stop_sequence, arrival_secs, departure_secs) VALUES (?, 'cmh', 'cmh:030003', 2, ?, ?)").run(`cmh:v${n}`, seg(min) + 300, seg(min) + 300);
}
const r = await LE.getStopDepartures('cm:030001', 10);
const v = (r.departures || []).map((x) => `${x.line_code} ${x.actual_time || x.scheduled_time} ${x.state}`);
ok('a passagem com GPS aparece em tempo real (hora estimada)', v.includes(`1001 ${hm(7)} Tempo Real`), v.join(' | '));
ok('as passagens só com horário também aparecem, como «Programado»', v.includes(`1002 ${hm(20)} Programado`) && v.includes(`1001 ${hm(35)} Programado`), v.join(' | '));
ok('a que já passou não aparece', !v.some((x) => x.startsWith(`1002 ${hm(-10)}`)), v.join(' | '));
ok('o resto do horário da base também aparece (1001 daqui a 80 min)', v.includes(`1001 ${hm(80)} Programado`), v.join(' | '));
ok('sem repetir as que a API já tem (1002 daqui a 20 min só uma vez)', v.filter((x) => x.startsWith(`1002 ${hm(20)}`)).length === 1, v.join(' | '));
ok('pela ordem da hora', v.length === 5 && v.map((x) => x.split(' ')[1]).join() === [hm(7), hm(20), hm(30), hm(35), hm(80)].join(), v.join(' | '));
ok('horas sempre de 00:00 a 23:59', (r.departures || []).every((x) => /^([01]\d|2[0-3]):[0-5]\d$/.test(x.scheduled_time) && /^([01]\d|2[0-3]):[0-5]\d$/.test(x.actual_time)), (r.departures || []).map((x) => x.scheduled_time).join(' '));
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
