// Partidas da UNIR e da Carris Metropolitana quando a fonte em direto falha (8/12/2026: o site da AMP, de onde vinham as
// partidas da UNIR, deixou de responder, e TODAS as paragens da UNIR ficaram sem partidas na app).
// Os horários oficiais estão na base («unirh:» da TMP e «cmh:» da Carris Metropolitana, os mesmos do planeador): com a
// fonte em baixo a paragem tem de mostrar esses, com o número da linha certo, e responder depressa.
// Uso: APP=<pasta da app> node --import tsx auditoria/partidas-unir-sem-amp.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'unir-sem-amp-'));
// a AMP e a API da Carris Metropolitana não respondem (pendem até ao prazo de quem pede)
globalThis.fetch = (url, op = {}) => new Promise((_, rej) => { op.signal?.addEventListener('abort', () => rej(new Error('abortado'))); });
console.warn = () => {}; console.error = () => {};
// o prazo do fetch (AbortSignal.timeout) não segura o processo: sem isto o teste acabava a meio
const manter = setInterval(() => {}, 1000);
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const { createRequire } = await import('node:module');
const { DateTime } = createRequire(path.join(path.resolve(APP), 'package.json'))('luxon');
const B = await import(path.join(APP, 'src/server/db/gtfsDatabase.ts'));
const LE = (await import(path.join(APP, 'src/server/linesEngine.ts'))).LinesEngine;
const db = B.getDatabase();
db.exec('CREATE TABLE IF NOT EXISTS stop_routes (stop_id TEXT, route_id TEXT, direction_id INTEGER, stop_sequence INTEGER)');
const feed = (id, nome) => db.prepare(`INSERT OR IGNORE INTO feeds (id, operator_name, mode, feed_type, source_origin, url, status, lines_count, trips_count) VALUES (?, ?, 'Autocarro', 'gtfs', 'seed', 'x', 'OK', 1, 1)`).run(id, nome);
feed('unir', 'UNIR');
feed('carris_metropolitana', 'Carris Metropolitana');
const hoje = DateTime.now().setZone('Europe/Lisbon');
const agoraS = hoje.hour * 3600 + hoje.minute * 60;
const d = (n) => hoje.plus({ days: n }).toFormat('yyyyMMdd');
const paragem = (id, f, nome) => db.prepare('INSERT INTO stops (stop_id, feed_id, stop_name, stop_lat, stop_lon) VALUES (?, ?, ?, 41.15, -8.53)').run(id, f, nome);
paragem('unir:gon:155', 'unir', 'S. Pedro da Cova (Carvalheiras)');
paragem('unir:gon:217', 'unir', 'Fim UNIR');
paragem('cm:030001', 'carris_metropolitana', 'Paragem CM');
paragem('cm:030003', 'carris_metropolitana', 'Fim CM');
db.prepare("INSERT INTO routes (route_id, feed_id, route_short_name, route_long_name, route_type) VALUES ('unir:8006', 'unir', '8006', 'Gens - Gondomar', 3)").run();
db.prepare("INSERT INTO routes (route_id, feed_id, route_short_name, route_long_name, route_type) VALUES ('cm:1001', 'carris_metropolitana', '1001', 'Alfragide - Reboleira', 3)").run();
// como no servidor: as viagens estão em «unirh»/«cmh», sem linhas nem paragens próprias
db.prepare(`INSERT INTO calendar VALUES ('unirh', 'U', 1,1,1,1,1,1,1, ?, ?)`).run(d(-1), d(3));
for (const x of [-1, 0, 1, 2]) db.prepare(`INSERT INTO calendar_dates VALUES ('cmh', 'C', ?, 1)`).run(d(x));
let nv = 0;
const viagem = (f, rota, servico, a, b, t, destino) => {
  const trip = `${f}:t${nv++}`;
  db.prepare('INSERT INTO trips (trip_id, feed_id, route_id, service_id, trip_headsign, direction_id) VALUES (?, ?, ?, ?, ?, 0)').run(trip, f, rota, servico, destino);
  db.prepare('INSERT INTO stop_times (trip_id, feed_id, stop_id, stop_sequence, arrival_secs, departure_secs) VALUES (?, ?, ?, 1, ?, ?)').run(trip, f, a, t, t);
  db.prepare('INSERT INTO stop_times (trip_id, feed_id, stop_id, stop_sequence, arrival_secs, departure_secs) VALUES (?, ?, ?, 2, ?, ?)').run(trip, f, b, t + 600, t + 600);
};
for (let t = 0; t < 26 * 3600; t += 1800) viagem('unirh', 'unirh:8006', 'U', 'unirh:gon:155', 'unirh:gon:217', t, 'Gondomar (Souto)');
for (let t = 300; t < 26 * 3600; t += 1800) viagem('cmh', 'cmh:1001', 'C', 'cmh:030001', 'cmh:030003', t, 'Reboleira');
const hhmm = (s) => `${String(Math.floor(s / 3600) % 24).padStart(2, '0')}:${String(Math.floor((s % 3600) / 60)).padStart(2, '0')}`;
const proximas = (ini) => { const out = []; for (let t = ini; t < 26 * 3600 && out.length < 3; t += 1800) if (t >= agoraS + 60) out.push(hhmm(t)); return out; };

let t0 = Date.now();
const u = await LE.getStopDepartures('unir:gon:155', 5);
const uTempo = Date.now() - t0;
const uh = (u.departures || []).map((x) => `${x.line_code} ${x.scheduled_time}`);
ok('[UNIR] com a AMP em baixo, a paragem mostra os horários oficiais', proximas(0).every((h) => uh.includes(`8006 ${h}`)), `${uh.join(', ')} · esperadas ${proximas(0).join(', ')}`);
ok('[UNIR] o destino é o da viagem', (u.departures || [])[0]?.destination === 'Gondomar (Souto)', (u.departures || [])[0]?.destination);
ok('[UNIR] responde em menos de 10 s', uTempo < 10_000, `${uTempo} ms`);
t0 = Date.now();
const u2 = await LE.getStopDepartures('unir:gon:155', 6);
ok('[UNIR] com a AMP já dada como em baixo, o pedido seguinte não espera por ela', Date.now() - t0 < 1500 && (u2.departures || []).length > 0, `${Date.now() - t0} ms`);
const c = await LE.getStopDepartures('cm:030001', 5);
const ch = (c.departures || []).map((x) => `${x.line_code} ${x.scheduled_time}`);
ok('[Carris Metropolitana] com a API em baixo, a paragem mostra os horários oficiais', proximas(300).every((h) => ch.includes(`1001 ${h}`)), `${ch.join(', ')} · esperadas ${proximas(300).join(', ')}`);
// ------------------------------------------------------------ telemóvel: a AMP falha, vem o horário da PAROU
const H = await import(path.join(APP, 'src/server/horarioUnir.ts'));
globalThis.fetch = async (url) => {
  const u = String(url);
  if (u.startsWith('/api/unir/horarios')) {
    const q = new URLSearchParams(u.split('?')[1]);
    return new Response(JSON.stringify(H.horarioUnirDoDia(q.get('id'), q.get('dia'))), { status: 200, headers: { 'content-type': 'application/json' } });
  }
  throw new Error('a AMP não responde');
};
const A = await import(path.join(APP, 'src/services/unirAmp.ts'));
const r = await A.passagensUnir(['gon:155']);
const lis = (e) => new Date(e * 1000).toLocaleTimeString('pt-PT', { timeZone: 'Europe/Lisbon', hour: '2-digit', minute: '2-digit' });
const vistas = (r.passagens || []).map((p) => `${p.linha} ${lis(p.epoch)}`);
ok('[telemóvel] com a AMP em baixo, as passagens vêm do horário oficial da PAROU', r.ok && proximas(0).every((h) => vistas.includes(`8006 ${h}`)), `${r.ok} ${vistas.slice(0, 5).join(', ')}`);
ok('[telemóvel] com o destino e a viagem', !!r.passagens?.[0]?.destino && !!r.passagens?.[0]?.viagem, JSON.stringify(r.passagens?.[0]));
clearInterval(manter);
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
