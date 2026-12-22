// Linhas circulares e em laço: a mesma viagem passa duas vezes na mesma paragem (ida e volta pelo centro).
// Visto a 15/12/2026 na conferência das horas (Faro 3, Leiria 7, Tavira Circular, Lamego 2, Giro 10, AzoresBus 301):
// a app guardava só a 1.ª passagem de cada viagem e a da volta desaparecia. Passagens da mesma viagem com menos de
// 5 minutos entre elas (o autocarro parado na paragem) contam como uma só.
// O relógio do teste fica nas 10:00 de hoje (hora de Lisboa).
// Uso: APP=<pasta da app> node --import tsx auditoria/partidas-linha-circular.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'circular-'));
globalThis.fetch = async () => new Response('sem rede no teste', { status: 503 });
console.warn = () => {};
const { createRequire } = await import('node:module');
const { DateTime } = createRequire(path.join(path.resolve(APP), 'package.json'))('luxon');
const hoje = DateTime.now().setZone('Europe/Lisbon').startOf('day');
const FIXO = hoje.set({ hour: 10, minute: 0 }).toMillis();
const D = Date;
class Falso extends D { constructor(...a) { super(...(a.length ? a : [FIXO])); } static now() { return FIXO; } }
globalThis.Date = Falso;
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const B = await import(path.join(APP, 'src/server/db/gtfsDatabase.ts'));
const LE = (await import(path.join(APP, 'src/server/linesEngine.ts'))).LinesEngine;
const db = B.getDatabase();
db.prepare(`INSERT OR IGNORE INTO feeds (id, operator_name, mode, feed_type, source_origin, url, status, lines_count, trips_count) VALUES ('faro', 'Próximo', 'Autocarro', 'gtfs', 'seed', 'x', 'OK', 1, 1)`).run();
for (const [id, nome] of [['faro:T', 'Terminal'], ['faro:L', 'Teatro Lethes'], ['faro:A', 'Alto'], ['faro:B', 'Bairro']])
  db.prepare('INSERT INTO stops (stop_id, feed_id, stop_name, stop_lat, stop_lon) VALUES (?, ?, ?, 37.01, -7.93)').run(id, 'faro', nome);
db.prepare("INSERT INTO routes (route_id, feed_id, route_short_name, route_long_name, route_type) VALUES ('faro:3', 'faro', '3', 'Circular', 3)").run();
db.prepare(`INSERT INTO calendar_dates VALUES ('faro', 'S', ?, 1)`).run(hoje.toFormat('yyyyMMdd'));
const viagem = (trip, paragens) => {
  db.prepare('INSERT INTO trips (trip_id, feed_id, route_id, service_id, trip_headsign, direction_id) VALUES (?, ?, ?, ?, ?, 0)').run(trip, 'faro', 'faro:3', 'S', 'Circular');
  paragens.forEach(([stop, t], i) => db.prepare('INSERT INTO stop_times (trip_id, feed_id, stop_id, stop_sequence, arrival_secs, departure_secs) VALUES (?, ?, ?, ?, ?, ?)').run(trip, 'faro', stop, i + 1, t, t));
};
const h = (hh, mm) => hh * 3600 + mm * 60;
// laço: Terminal 10:10 → Lethes 10:15 → Alto 10:25 → Lethes 10:38 → Terminal 10:45
viagem('faro:laco', [['faro:T', h(10, 10)], ['faro:L', h(10, 15)], ['faro:A', h(10, 25)], ['faro:L', h(10, 38)], ['faro:T', h(10, 45)]]);
// parado: passa no Bairro às 10:20 e outra vez às 10:22 (o horário marca a paragem duas vezes seguidas)
viagem('faro:parado', [['faro:T', h(10, 12)], ['faro:B', h(10, 20)], ['faro:B', h(10, 22)], ['faro:A', h(10, 30)]]);
const horas = async (id) => ((await LE.getStopDepartures(id, 40)).departures || []).map((x) => x.scheduled_time);
const lethes = await horas('faro:L');
ok('Lethes: a passagem da ida (10:15)', lethes.includes('10:15'), lethes.join(' '));
ok('Lethes: a passagem da volta (10:38) também aparece', lethes.includes('10:38'), lethes.join(' '));
const bairro = await horas('faro:B');
ok('Bairro: o autocarro parado 2 min conta uma vez', bairro.length === 1, bairro.join(' '));
// Lamego, 22/12/2026: linhas que saem da Central de Camionagem com destino «Central de Camionagem» não apareciam; e duas linhas à
// mesma hora para o mesmo sítio são duas partidas
db.prepare("INSERT INTO routes (route_id, feed_id, route_short_name, route_long_name, route_type) VALUES ('faro:4', 'faro', '4', 'Circular 2', 3)").run();
const daCentral = (trip, linha, paragens) => {
  db.prepare('INSERT INTO trips (trip_id, feed_id, route_id, service_id, trip_headsign, direction_id) VALUES (?, ?, ?, ?, ?, 0)').run(trip, 'faro', linha, 'S', 'Terminal');
  paragens.forEach(([stop, t], i) => db.prepare('INSERT INTO stop_times (trip_id, feed_id, stop_id, stop_sequence, arrival_secs, departure_secs) VALUES (?, ?, ?, ?, ?, ?)').run(trip, 'faro', stop, i + 1, t, t));
};
for (const [t, l] of [['faro:c1', 'faro:3'], ['faro:c2', 'faro:4']]) daCentral(t, l, [['faro:T', h(11, 0)], ['faro:L', h(11, 5)], ['faro:A', h(11, 10)], ['faro:B', h(11, 15)], ['faro:T', h(11, 20)]]);
// quase a chegar: do Bairro para o Terminal não se mostra «Terminal» no próprio Terminal
daCentral('faro:chega', 'faro:3', [['faro:A', h(11, 30)], ['faro:T', h(11, 40)], ['faro:T', h(11, 42)]]);
const central = ((await LE.getStopDepartures('faro:T', 39)).departures || []).filter((x) => x.scheduled_time >= '11:00');
ok('Terminal: as duas linhas circulares das 11:00 aparecem', central.filter((x) => x.scheduled_time === '11:00').map((x) => x.line_code).sort().join() === '3,4', JSON.stringify(central.map((x) => [x.line_code, x.scheduled_time])));
ok('Terminal: as chegadas não aparecem como partidas', !central.some((x) => ['11:20', '11:40', '11:42'].includes(x.scheduled_time)), central.map((x) => x.scheduled_time).join(' '));
globalThis.Date = D;
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
