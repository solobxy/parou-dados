// Posição das ocorrências da Comunidade no mapa, sem parar o servidor.
//
// Porquê: perfil de CPU em produção (16/12/2026, 60 s): 15,3 s em listarOcorrencias → posicaoDaOcorrencia → localidade,
// a correr "SELECT … FROM locais WHERE nome = ? COLLATE NOCASE" (sem índice: lê a tabela toda, 150–600 ms cada) para cada
// ocorrência sem coordenadas, em CADA pedido da lista, porque o que não se encontrava não ficava guardado. Pedidos de /health
// demoravam 400–600 ms e houve blocos de 2,6 s.
// O que se exige: (1) a procura não lê a tabela toda (usa o índice de texto locais_fts); (2) o que não se encontra fica
// guardado por um tempo (o 2.º pedido não volta à base); (3) os resultados continuam certos (nome exato, acentos
// diferentes, concelho certo entre homónimos, sede do concelho, nada para um sítio que não existe).
// Uso: APP=caminho-da-app tsx auditoria/posicao-ocorrencias-rapida.mjs
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { DatabaseSync } from 'node:sqlite';

process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'parou-posicao-'));
const caminho = process.env.APP || '../app';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };

const sql = [];
const prepOrig = DatabaseSync.prototype.prepare;
DatabaseSync.prototype.prepare = function (s, ...r) { sql.push(String(s)); return prepOrig.call(this, s, ...r); };

const B = await import(`${caminho}/src/server/db/gtfsDatabase.ts`);
const P = await import(`${caminho}/src/server/comunidade/posicaoOcorrencia.ts`);
const db = B.getDatabase();

// Base de locais como a do construir_dados.py: rowid pela ordem de importância, índice FTS5 sem acentos
db.exec(`DROP TABLE IF EXISTS locais; DROP TABLE IF EXISTS locais_fts;
  CREATE TABLE locais (id INTEGER PRIMARY KEY, nome TEXT NOT NULL, cat TEXT NOT NULL, sitio TEXT, lat REAL NOT NULL, lon REAL NOT NULL, imp REAL NOT NULL, alt TEXT);
  CREATE VIRTUAL TABLE locais_fts USING fts5(texto, content='', columnsize=0, detail='none', tokenize='unicode61 remove_diacritics 2');`);
const locais = [
  ['Lisboa', 'cidade', '', 38.72, -9.14, 100],
  ['Figueira da Foz', 'cidade', 'Figueira da Foz', 40.15, -8.86, 50],
  ['Buarcos', 'vila', 'Figueira da Foz', 40.17, -8.88, 20],
  ['São João', 'aldeia', 'Ovar', 40.88, -8.62, 5],
  ['São João', 'aldeia', 'Lamego', 41.08, -7.80, 4],
  ['Paço de Arcos', 'vila', 'Oeiras', 38.70, -9.29, 12],
  ['Oeiras', 'vila', 'Oeiras', 38.69, -9.31, 30],
];
const ins = db.prepare('INSERT INTO locais VALUES (?, ?, ?, ?, ?, ?, ?, ?)');
const insF = db.prepare('INSERT INTO locais_fts (rowid, texto) VALUES (?, ?)');
let id = 0;
db.exec('BEGIN');
for (const [nome, cat, sitio, lat, lon, imp] of locais) { id++; ins.run(id, nome, cat, sitio, lat, lon, imp, ''); insF.run(id, nome); }
// enchimento: muitos lugares (a tabela real tem centenas de milhares), para uma leitura completa ser cara
for (let i = 0; i < 300000; i++) { id++; const n = `Lugar ${i}`; ins.run(id, n, 'lugar', 'Algures', 39 + (i % 100) / 100, -8, 0, ''); insF.run(id, n); }
db.exec('COMMIT');

const perto = (p, lat, lon) => p && Math.abs(p.lat - lat) < 0.01 && Math.abs(p.lon - lon) < 0.01;
sql.length = 0;
const t0 = performance.now();
const buarcos = P.posicaoDaOcorrencia({ locationDetails: 'Buarcos', concelho: 'Figueira da Foz' });
const saoJoao = P.posicaoDaOcorrencia({ locationDetails: 'Sao Joao', concelho: 'Lamego' });
const pacoArcos = P.posicaoDaOcorrencia({ locationDetails: 'Rua Direita, paço de arcos', concelho: 'Oeiras' });
const sede = P.posicaoDaOcorrencia({ locationDetails: 'Mata Nacional', concelho: 'Figueira da Foz' });
const nada = P.posicaoDaOcorrencia({ locationDetails: 'Sítio Que Não Existe', concelho: 'Concelho Inventado' });
const ms1 = performance.now() - t0;
ok('nome exato no concelho (Buarcos)', perto(buarcos, 40.17, -8.88), JSON.stringify(buarcos));
ok('acentos diferentes e homónimos: São João de Lamego', perto(saoJoao, 41.08, -7.80), JSON.stringify(saoJoao));
ok('parte da morada, outra maiúscula (paço de arcos)', perto(pacoArcos, 38.70, -9.29), JSON.stringify(pacoArcos));
ok('sem localidade conhecida: a sede do concelho', perto(sede, 40.15, -8.86), JSON.stringify(sede));
ok('sítio inexistente fica fora do mapa', nada === null);
const leituraCompleta = sql.filter((s) => /FROM locais WHERE nome = \?/i.test(s));
ok('não lê a tabela locais toda (sem "nome = ? COLLATE NOCASE")', leituraCompleta.length === 0, `${leituraCompleta.length} consultas`);
ok('5 posições em menos de 100 ms', ms1 < 100, `${ms1.toFixed(0)} ms`);

// 2.º pedido da lista: o que não se encontrou não volta à base
sql.length = 0;
for (let i = 0; i < 20; i++) P.posicaoDaOcorrencia({ locationDetails: 'Sítio Que Não Existe', concelho: 'Concelho Inventado' });
ok('o que não se encontrou fica guardado (sem novas consultas)', sql.length === 0, `${sql.length} consultas`);

console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo certo');
process.exit(falhas ? 1 : 0);
