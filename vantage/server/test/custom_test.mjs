// Jogo personalizado (Custom): sozinho → entra já no mapa e modo escolhidos, com bots; em grupo dividido e sem bots →
// os dois humanos em equipas diferentes e nenhum bot; só o líder começa. Uso: node test/custom_test.mjs
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url));
const PORT = 3800 + Math.floor(Math.random() * 300), UDP = 7800 + Math.floor(Math.random() * 300);
const state = fs.mkdtempSync(path.join(os.tmpdir(), 'cus-'));
const srv = spawn('node', [path.join(here, '../server.mjs')], { env: { ...process.env, PORT: String(PORT), VANTAGE_UDP: String(UDP), VANTAGE_STATE: state, VANTAGE_MAP: '' }, stdio: 'ignore' });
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
  const s = client('Solo');
  await wait(s, m => m.t === 'welcome');
  s.send({ t: 'queue', mode: 'custom', game: 'tdm', map: 'LOTA', bots: false });
  const ms = await wait(s, m => m.t === 'match', 8000);
  ok(ms && ms.map === 'LOTA' && ms.mode === 'tdm', 'sozinho: entra logo no LOTA em Deathmatch');
  ok(ms && ms.players.length === 10 && ms.players.filter(p => p.bot).length === 9, 'sozinho sem adversários: os bots entram na mesma (9 bots)');
  s.send({ t: 'leave' });
  const a = client('Ana'), b = client('Beto');
  await wait(a, m => m.t === 'welcome'); await wait(b, m => m.t === 'welcome');
  a.send({ t: 'party', op: 'create' });
  const pa = await wait(a, m => m.t === 'party' && m.code);
  b.send({ t: 'party', op: 'join', code: pa.code });
  await wait(a, m => m.t === 'party' && m.members && m.members.length > 1);
  b.send({ t: 'queue', mode: 'custom', game: 'unrated', split: true, bots: false });
  const nb = await wait(b, m => m.t === 'queue' && m.why);
  ok(nb && /leader/.test(nb.why), 'só o líder começa');
  a.send({ t: 'queue', mode: 'custom', game: 'swift', map: 'KILN', split: true, bots: false });
  const ma = await wait(a, m => m.t === 'match', 8000), mb = await wait(b, m => m.t === 'match', 8000);
  ok(ma && mb && ma.map === 'KILN' && ma.mode === 'swift', 'grupo: KILN em Swiftplay');
  ok(ma && ma.players.length === 2 && ma.players.every(p => !p.bot), 'sem bots: só os dois');
  ok(ma && mb && ma.team !== mb.team, 'divididos: equipas diferentes');
  for (const c of [s, a, b]) { clearInterval(c.pinger); c.ws.close(); }
} catch (e) { console.log('FALHA', e); bad++; }
srv.kill();
fs.rmSync(state, { recursive: true, force: true });
console.log(bad ? `CUSTOM FALHOU ${bad}` : 'CUSTOM OK');
process.exit(bad ? 1 : 0);
