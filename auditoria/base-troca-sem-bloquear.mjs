// Troca da base de horários sem parar o servidor.
//
// Porquê: em produção, sempre que entrava uma base nova (várias vezes por dia), reloadDatabaseConnection() corria
// PRAGMA quick_check no gtfs.db (~1,1 GB) no fio principal: 17 a 45 s sem responder a nada (14/12/2026 20:40: 44998 ms,
// o vigia registou "/health sem resposta"). A base nova já foi verificada noutro processo antes da troca
// (dadosProntos.baseValidaNoutroProcesso), por isso a reabertura não pode voltar a ler o ficheiro todo.
// O teste regista o SQL que o node:sqlite recebe durante a reabertura: nenhum quick_check/integrity_check,
// e a ligação nova tem de ler a base nova.
// Uso: APP=caminho-da-app tsx auditoria/base-troca-sem-bloquear.mjs
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { DatabaseSync } from 'node:sqlite';

const PASTA = fs.mkdtempSync(path.join(os.tmpdir(), 'parou-troca-'));
process.env.PAROU_DATA_DIR = PASTA;
const caminho = process.env.APP || '../app';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };

// Regista o SQL de todas as ligações (prepare e exec)
const sql = [];
const prepOrig = DatabaseSync.prototype.prepare;
const execOrig = DatabaseSync.prototype.exec;
DatabaseSync.prototype.prepare = function (s, ...r) { sql.push(String(s)); return prepOrig.call(this, s, ...r); };
DatabaseSync.prototype.exec = function (s, ...r) { sql.push(String(s)); return execOrig.call(this, s, ...r); };

const B = await import(`${caminho}/src/server/db/gtfsDatabase.ts`);
B.getDatabase().exec('PRAGMA wal_checkpoint(TRUNCATE)'); // cria o esquema em PASTA/gtfs.db e passa-o para o ficheiro

// Base "nova" escrita por fora (como faz a descarga de dadosProntos): uma paragem que a antiga não tinha
{
  const novo = path.join(PASTA, 'gtfs.db.novo');
  fs.copyFileSync(B.DB_FILE, novo);
  const d = new DatabaseSync(novo);
  d.exec("INSERT INTO stops (stop_id, feed_id, stop_name, stop_lat, stop_lon) VALUES ('troca-1', 'teste', 'Paragem da base nova', 38.7, -9.1)");
  d.close();
  for (const s of ['-wal', '-shm']) try { fs.unlinkSync(B.DB_FILE + s); } catch {}
  fs.renameSync(novo, B.DB_FILE);
}

sql.length = 0;
const t0 = Date.now();
B.reloadDatabaseConnection();
const ms = Date.now() - t0;
const pesadas = sql.filter((s) => /quick_check|integrity_check/i.test(s));
ok('a reabertura não corre quick_check/integrity_check no fio principal', pesadas.length === 0, pesadas.join(' | '));
const linha = B.getDatabase().prepare("SELECT stop_name FROM stops WHERE stop_id = 'troca-1'").get();
ok('a ligação nova lê a base nova', linha?.stop_name === 'Paragem da base nova', JSON.stringify(linha));
ok('a reabertura é rápida', ms < 1000, `${ms} ms`);

// Base estragada (ficheiro que não é SQLite): a ligação atual mantém-se
{
  const atual = B.getDatabase();
  const lixo = path.join(PASTA, 'gtfs.db.lixo');
  fs.writeFileSync(lixo, Buffer.alloc(64 * 1024, 7));
  const guardado = path.join(PASTA, 'gtfs.db.guardado');
  fs.renameSync(B.DB_FILE, guardado);
  fs.renameSync(lixo, B.DB_FILE);
  B.reloadDatabaseConnection();
  ok('com um ficheiro estragado, mantém a ligação que funcionava', B.getDatabase() === atual);
  fs.renameSync(guardado, B.DB_FILE);
}

console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo certo');
process.exit(falhas ? 1 : 0);
