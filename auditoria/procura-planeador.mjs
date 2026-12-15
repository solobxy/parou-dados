// Procura do planeador (privada, agregada): conta pedidos por zona de ~1 km e hora, marca os sem transporte,
// não conta robôs e não guarda coordenadas exatas nem nada de quem pediu.
// Uso: APP=<pasta da app> tsx auditoria/procura-planeador.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'procura-'));
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const P = await import(path.join(APP, 'src/server/procuraPlaneador.ts'));
const { DatabaseSync } = await import('node:sqlite');
const quando = new Date('2026-12-15T08:20:00Z');
const pessoa = 'Mozilla/5.0 (Linux; Android 14) Chrome/131';
const comAutocarro = [{ totalDurationMinutes: 40, transfersCount: 1, legs: [{ mode: 'WALK' }, { mode: 'BUS' }] }, { totalDurationMinutes: 55, transfersCount: 0, legs: [{ mode: 'BUS' }] }];
P.registarProcura({ oLat: 41.14612, oLon: -8.61123, dLat: 41.18001, dLon: -8.55002, quando, agente: pessoa, rotas: comAutocarro });
P.registarProcura({ oLat: 41.14702, oLon: -8.61401, dLat: 41.17999, dLon: -8.54998, quando, agente: pessoa, rotas: [{ totalDurationMinutes: 90, legs: [{ mode: 'WALK' }] }] });
P.registarProcura({ oLat: 41.14612, oLon: -8.61123, dLat: 41.18001, dLon: -8.55002, quando, agente: 'Googlebot/2.1', rotas: comAutocarro });
P.gravarProcura();
const b = new DatabaseSync(path.join(process.env.PAROU_DATA_DIR, 'procura.db'));
const linhas = b.prepare('SELECT * FROM procura').all();
ok('uma linha (mesma zona de ~1 km e mesma hora)', linhas.length === 1, JSON.stringify(linhas));
const l = linhas[0] || {};
ok('2 pedidos (o robô não conta)', l.pedidos === 2, l.pedidos);
ok('1 sem transporte (só a pé)', l.sem_transporte === 1, l.sem_transporte);
ok('melhor tempo do que tinha transporte: 40 min, 1 transbordo', l.soma_min === 40 && l.com_min === 1 && l.soma_trocas === 1, `${l.soma_min} ${l.com_min} ${l.soma_trocas}`);
ok('zona arredondada a 0,01° (sem coordenadas exatas)', l.origem === '41.15,-8.61' && l.destino === '41.18,-8.55', `${l.origem} → ${l.destino}`);
ok('hora de Lisboa', l.dia === '2026-12-15' && l.hora === 8, `${l.dia} ${l.hora}`);
const colunas = b.prepare('PRAGMA table_info(procura)').all().map((c) => c.name).join(',');
ok('sem colunas de pessoas (ip, agente, utilizador)', !/ip|agente|utiliz|user/i.test(colunas), colunas);
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
