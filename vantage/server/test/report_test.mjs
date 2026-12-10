// Denúncia na tabela (como no Valorant): no servidor real, dois humanos no mesmo grupo entram numa partida;
// um denuncia o outro → resposta {t:'reported', ok}, linha em reports.jsonl; a mesma denúncia outra vez é recusada;
// denunciar-se a si próprio não conta. Uso: node test/report_test.mjs
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url));
const PORT = 3400 + Math.floor(Math.random() * 400), UDP = 7400 + Math.floor(Math.random() * 400);
const state = fs.mkdtempSync(path.join(os.tmpdir(), 'rep-'));
const srv = spawn('node', [path.join(here, '../server.mjs')], { env: { ...process.env, PORT: String(PORT), VANTAGE_UDP: String(UDP), VANTAGE_STATE: state }, stdio: 'ignore' });
let bad = 0;
const ok = (c, msg) => { console.log(`${c ? 'OK   ' : 'FALHA'} ${msg}`); if (!c) bad++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
function client(name) {
  const ws = new WebSocket(`ws://127.0.0.1:${PORT}/srv/ws`);
  const c = { ws, name, msgs: [], send: o => ws.send(JSON.stringify(o)) };
  ws.onopen = () => { c.send({ t: 'hello', pv: 2, key: crypto.randomBytes(16).toString('hex'), name }); c.pinger = setInterval(() => c.send({ t: 'ping', c: 1 }), 3000); };
  ws.onmessage = e => { if (typeof e.data === 'string') c.msgs.push(JSON.parse(e.data)); };
  return c;
}
const wait = async (c, f, ms = 15000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { const m = c.msgs.find(f); if (m) return m; await sleep(50); } return null; };
try {
  await sleep(1200);
  const a = client('Alice'), b = client('Bob');
  await wait(a, m => m.t === 'welcome'); await wait(b, m => m.t === 'welcome');
  a.send({ t: 'party', op: 'create' });
  const pa = await wait(a, m => m.t === 'party' && m.code);
  b.send({ t: 'party', op: 'join', code: pa.code });
  await wait(a, m => m.t === 'party' && m.members && m.members.length > 1);
  a.send({ t: 'queue', mode: 'unrated' });
  const ma = await wait(a, m => m.t === 'match', 40000), mb = await wait(b, m => m.t === 'match', 40000);
  ok(!!ma && !!mb, 'os dois entram na mesma partida');
  a.send({ t: 'report', pid: mb.you, reason: 'cheating' });
  const r1 = await wait(a, m => m.t === 'reported');
  ok(r1 && r1.ok, 'denúncia aceite');
  a.msgs.length = 0;
  a.send({ t: 'report', pid: mb.you, reason: 'abuse' });
  const r2 = await wait(a, m => m.t === 'reported');
  ok(r2 && !r2.ok, 'a mesma pessoa outra vez: recusada');
  a.msgs.length = 0;
  a.send({ t: 'report', pid: ma.you, reason: 'afk' });
  const r3 = await wait(a, m => m.t === 'reported');
  ok(r3 && !r3.ok, 'a si próprio: recusada');
  await sleep(300);
  const lines = fs.existsSync(path.join(state, 'reports.jsonl')) ? fs.readFileSync(path.join(state, 'reports.jsonl'), 'utf8').trim().split('\n') : [];
  const row = lines.length ? JSON.parse(lines[0]) : {};
  ok(lines.length === 1 && row.reason === 'cheating' && row.targetName === 'Bob' && row.fromName === 'Alice' && row.target && row.from, 'fica uma linha em reports.jsonl com quem, quem foi, motivo e partida');
  for (const c of [a, b]) { clearInterval(c.pinger); c.ws.close(); }
} catch (e) { console.log('FALHA', e); bad++; }
srv.kill();
fs.rmSync(state, { recursive: true, force: true });
console.log(bad ? `REPORT FALHOU ${bad}` : 'REPORT OK');
process.exit(bad ? 1 : 0);
