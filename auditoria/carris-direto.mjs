// Carris (Lisboa) em direto: leitura das posições, cálculo do atraso e hora nas paragens seguintes. Uso: APP=/caminho/da/app tsx auditoria/carris-direto.mjs
import assert from 'node:assert/strict';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
const APP = path.resolve(process.env.APP || '../parou');
const m = await import(pathToFileURL(path.join(APP, 'src/server/carrisTempoReal.ts')).href);
const { chaveDaPartida } = await import(pathToFileURL(path.join(APP, 'src/utils/chaveLinha.ts')).href);
let n = 0; const ok = (t, f) => { f(); n++; console.log('ok ', t); };

// --- escrever um GTFS-Realtime pequeno
const vi = (x) => { const b = []; x = BigInt(x); while (x > 127n) { b.push(Number(x & 127n) | 128); x >>= 7n; } b.push(Number(x)); return b; };
const cv = (f, x) => [...vi(f << 3), ...vi(x)], cb = (f, b) => [...vi((f << 3) | 2), ...vi(b.length), ...b], cs = (f, s) => cb(f, [...Buffer.from(s)]);
const cf = (f, x) => { const b = Buffer.alloc(4); b.writeFloatLE(x); return [...vi((f << 3) | 5), ...b]; };
const veic = (id, trip, lat, lon, seq, est, t) => cb(2, [...cs(1, id), ...cb(4, [...cb(1, [...cs(1, trip), ...cs(5, '60_0')]), ...cb(2, [...cf(1, lat), ...cf(2, lon)]), ...cv(3, seq), ...cv(4, est), ...cv(5, t), ...cb(8, cs(1, id))])]);
const T = Date.parse('2026-12-22T10:10:00Z') / 1000; // inverno: a hora de Lisboa é a UTC
const buf = new Uint8Array([...cb(1, cs(1, '2.0')), ...veic('2786', 'A_1', 38.70, -9.15, 3, 2, T), ...veic('9', 'B_1', 41.15, -8.6, 3, 2, T), ...veic('10', '', 38.7, -9.15, 3, 2, T)]);
const lidas = m.lerPosicoesCarris(buf);
ok('lê a posição boa e ignora a que está fora de Lisboa e a que não tem viagem', () => { assert.equal(lidas.length, 1); assert.equal(lidas[0].veiculo, '2786'); assert.equal(lidas[0].sequencia, 3); assert.equal(lidas[0].parado, false); });
ok('um ficheiro cortado a meio é recusado inteiro (fica o anterior)', () => { assert.throws(() => m.lerPosicoesCarris(buf.slice(0, buf.length - 7))); });

const h = (hh, mm) => hh * 3600 + mm * 60;
const ps = [{ seq: 1, stop: 'p1', seg: h(10, 0), lat: 38.70, lon: -9.17 }, { seq: 2, stop: 'p2', seg: h(10, 4), lat: 38.70, lon: -9.16 }, { seq: 3, stop: 'p3', seg: h(10, 8), lat: 38.70, lon: -9.14 }, { seq: 4, stop: 'p4', seg: h(10, 12), lat: 38.70, lon: -9.13 }];
const pos = (x) => ({ veiculo: '1', tripId: 'A_1', routeId: '', lat: 38.70, lon: -9.15, epoch: T, sequencia: 3, parado: false, ...x });
ok('a meio caminho entre duas paragens: 10:10 face às 10:06 previstas = 4 min', () => assert.ok(Math.abs(m.atrasoCarris(pos({}), ps) - 240) <= 2));
ok('parado na paragem 3 às 10:10 (prevista 10:08) = 2 min', () => assert.equal(m.atrasoCarris(pos({ parado: true }), ps), 120));
ok('à espera na origem antes da hora não conta como adiantado', () => assert.equal(m.atrasoCarris(pos({ sequencia: 1, parado: true, epoch: T - 900 }), ps), 0));
ok('muito adiantado ou muito atrasado é de outra viagem: não se usa', () => { assert.equal(m.atrasoCarris(pos({ epoch: T - 1500 }), ps), null); assert.equal(m.atrasoCarris(pos({ epoch: T + 3 * 3600 }), ps), null); });
const noite = [{ seq: 1, stop: 'p1', seg: h(23, 50), lat: 38.7, lon: -9.17 }, { seq: 2, stop: 'p2', seg: h(24, 2), lat: 38.7, lon: -9.14 }];
ok('depois da meia-noite (24:02 no horário) o atraso continua certo', () => assert.equal(m.atrasoCarris(pos({ sequencia: 2, parado: true, epoch: Date.parse('2026-12-23T00:05:00Z') / 1000 }), noite), 180));

const emDireto = new Map([['carris:A_1', { atraso: 240, sequencia: 3, parado: false, veiculo: '2786', passagens: ps }]]);
const dep = (stop, seg) => ({ trip_id: 'carris:A_1', stop_id: stop, dep_epoch_secs: Date.parse('2026-12-22T00:00:00Z') / 1000 + seg });
ok('paragem seguinte: hora do horário + atraso', () => assert.deepEqual(m.estimativaCarris(dep('p4', h(10, 12)), emDireto, T), { epoch: T + 360, veiculo: '2786' }));
ok('paragem por onde já passou: sem previsão', () => assert.equal(m.estimativaCarris(dep('p2', h(10, 4)), emDireto, T), null));
ok('viagem sem veículo e viagem de outro dia: sem previsão', () => { assert.equal(m.estimativaCarris({ ...dep('p4', h(10, 12)), trip_id: 'carris:Z' }, emDireto, T), null); assert.equal(m.estimativaCarris(dep('p4', h(34, 12)), emDireto, T), null); });
ok('a Carris não se confunde com a Carris Metropolitana', () => { assert.equal(chaveDaPartida({ routeId: 'carris:136_0', lineCode: '206' }), 'carris:206'); assert.equal(chaveDaPartida({ operatorName: 'Carris Metropolitana', lineCode: '1701' }), 'cm:1701'); assert.equal(chaveDaPartida({ operatorName: 'Carris', lineCode: '28E' }), 'carris:28E'); });
console.log(`${n} testes OK`);
process.exit(0);
