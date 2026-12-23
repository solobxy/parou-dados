// O transbordo a pé conta-se da hora a que o TRANSPORTE chega à paragem, não da hora a que lá se chegava a pé de casa.
//
// O problema que isto impede (23/12/2026): a paragem X fica a 14 min a pé de casa e um autocarro também lá passa, mais tarde. A
// pesquisa juntava «a pé até X» com «a pé de X até Y» e dava a Y uma hora impossível; o percurso por aí não se conseguia
// reconstruir, era deitado fora, e entretanto tinha tapado o percurso bom. No Porto perdiam-se 35 min, no Funchal 23.
// Vê também que o tempo medido pelas ruas entre duas paragens passa a valer na pesquisa seguinte.
// Uso: APP=caminho-da-app tsx auditoria/planeador-transbordo-a-pe.mjs
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'parou-transbordo-'));
const caminho = process.env.APP || '../app';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };
globalThis.fetch = async () => new Response('sem rede no teste', { status: 503 });

const B = await import(`${caminho}/src/server/db/gtfsDatabase.ts`);
const P = await import(`${caminho}/src/server/planeador.ts`);
const I = await import(`${caminho}/src/server/planeadorIndice.ts`);

B.getDatabase().exec('CREATE TABLE IF NOT EXISTS stop_routes (feed_id TEXT NOT NULL, stop_id TEXT NOT NULL, route_id TEXT NOT NULL, direction_id INTEGER DEFAULT 0, stop_sequence INTEGER, PRIMARY KEY (stop_id, route_id, direction_id))');
B.upsertFeed({ id: 'teste', operator_name: 'Teste', mode: 'Autocarro', feed_type: 'gtfs', source_origin: 'seed', url: '', status: 'OK', progress: 'OK', lines_count: 2, stops_count: 4, trips_count: 1, realtime_entities: 'Nenhum' });
B.batchInsertCalendar([{ feed_id: 'teste', service_id: 'todos', monday: 1, tuesday: 1, wednesday: 1, thursday: 1, friday: 1, saturday: 1, sunday: 1, start_date: '20200101', end_date: '20991231' }]);
const KM_LAT = 1 / 111, KM_LON = 1 / 84;
const C0 = { lat: 41.14, lon: -8.49 };
const ponto = (n, e) => ({ lat: C0.lat + n * KM_LAT, lon: C0.lon + e * KM_LON });
// Casa, A a 100 m, X a 800 m (14 min a pé) e Y a 1,1 km (300 m depois de X); destino a 7 km
const PAR = { A: ponto(0.1, 0), X: ponto(0.8, 0), Y: ponto(1.1, 0), D: ponto(0.1, 7) };
B.batchInsertStops(Object.entries(PAR).map(([k, p]) => ({ stop_id: `teste:${k}`, feed_id: 'teste', stop_name: `Paragem ${k}`, stop_lat: p.lat, stop_lon: p.lon })));
const CASA = ponto(0, 0), DEST = ponto(0.15, 7);
function linha(cod, de, para, mins, cada, desf) {
  B.batchInsertRoutes([{ route_id: `teste:${cod}`, feed_id: 'teste', route_short_name: cod, route_long_name: cod, route_type: 3 }]);
  const trips = [], sts = [];
  for (let m = 5 * 60 + desf; m < 23 * 60; m += cada) {
    const t = `teste:${cod}:${m}`;
    trips.push({ trip_id: t, feed_id: 'teste', route_id: `teste:${cod}`, service_id: 'todos', trip_headsign: 'Fim' });
    sts.push({ feed_id: 'teste', trip_id: t, stop_id: `teste:${de}`, arrival_secs: m * 60, departure_secs: m * 60, stop_sequence: 1 });
    sts.push({ feed_id: 'teste', trip_id: t, stop_id: `teste:${para}`, arrival_secs: (m + mins) * 60, departure_secs: (m + mins) * 60, stop_sequence: 2 });
  }
  B.batchInsertTrips(trips); B.batchInsertStopTimes(sts);
}
linha('L1', 'A', 'X', 9, 60, 15);  // sai às :15 e chega a X às :24 (depois de quem lá fosse a pé)
linha('L2', 'Y', 'D', 10, 60, 29); // às :29 não se apanha: de X a Y são 5 min, mais 2 de margem
linha('L3', 'Y', 'D', 10, 60, 40); // às :40 sim

for (let i = 0; i < 400 && !I.indicePronto(); i++) await new Promise((r) => setTimeout(r, 50));
ok('o motor em memória do planeador ficou pronto', !!I.indicePronto(), I.estadoIndice);

const tr = (o) => o.legs.filter((l) => l.mode === 'TRANSIT');
const resumo = (r) => r.routes.map((o) => `${o.id === 'a-pe' ? 'a pé' : tr(o).map((l) => `${l.lineCode}@${l.departureTime}`).join('>')}→${o.arrivalTime} (a pé ${o.walkingMinutes})`).join(' | ');
const temLinha = (r, cod) => r.routes.find((o) => tr(o).some((l) => l.lineCode === cod));

const pedir = (h) => P.planearViagem(CASA.lat, CASA.lon, DEST.lat, DEST.lon, 'Destino', new Date(`2026-12-02T${h}:00Z`));
const r1 = await pedir('08:01');
const certo = r1.routes.find((o) => tr(o).map((x) => x.lineCode).join('>') === 'L1>L3');
ok('aparece o percurso que dá: L1 às 08:15 e L3 às 08:40', certo && tr(certo)[0].departureTime === '08:15' && tr(certo)[1].departureTime === '08:40', resumo(r1));
ok('nenhum percurso com um transbordo impossível (L1 chega às 08:24, L2 sai às 08:29)', !r1.routes.some((o) => { const x = tr(o); return x[0].lineCode === 'L1' && x[1]?.lineCode === 'L2' && x[1].departureTime === '08:29'; }), resumo(r1));

// Medido pelas ruas: de X a Y são afinal 20 min → o L3 das 08:40 já não se apanha
const ix = I.indicePronto();
ok('aprender o tempo pelas ruas muda a pesquisa', I.aprenderTransbordo(ix, 'teste:X', 'teste:Y', 20) === true);
ok('aprender o mesmo outra vez não muda nada', I.aprenderTransbordo(ix, 'teste:X', 'teste:Y', 20) === false);
const r2 = await pedir('08:02');
ok('com 20 min entre X e Y, L1 às 08:15 já não apanha o L3 das 08:40', !r2.routes.some((o) => { const x = tr(o); return x[0].lineCode === 'L1' && x[0].departureTime === '08:15' && x[1]?.departureTime === '08:40'; }), resumo(r2));

console.log(falhas ? `\n${falhas} FALHA(S)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
