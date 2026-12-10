// Fuzz do protocolo: um cliente mal-comportado (ou malicioso) manda mensagens JSON com tipos e valores errados,
// tramas binárias curtas/aleatórias pelo WebSocket e pacotes UDP com o token certo mas o corpo cortado, no menu e
// dentro de uma partida. O servidor tem de continuar vivo (responde ao /saude e ao ping), não registar erros
// («erro …» no registo) e o perfil do jogador não pode ficar com números inválidos.
import { spawn } from 'node:child_process';
import dgram from 'node:dgram';
import crypto from 'node:crypto';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { PV, T_INPUT, T_PING, T_BIND } from '../proto.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const freePort = () => new Promise(r => { const s = net.createServer().listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });
const PORT = await freePort();
const UDPP = 20000 + Math.floor(Math.random() * 20000);
const state = fs.mkdtempSync(path.join(os.tmpdir(), 'vantage-fuzz-'));
const srv = spawn('node', [path.join(here, '../server.mjs')], { env: { ...process.env, PORT, VANTAGE_UDP: UDPP, VANTAGE_STATE: state, VANTAGE_FAST: '1' }, stdio: ['ignore', 'pipe', 'pipe'] });
let out = '', died = null;
srv.stdout.on('data', d => { out += d; if (process.env.V) process.stdout.write('[srv] ' + d); });
srv.stderr.on('data', d => { out += d; if (process.env.V) process.stdout.write('[srv!] ' + d); });
srv.on('exit', (code, sig) => { died = { code, sig }; });
await new Promise(r => setTimeout(r, 700));

// gerador determinístico (sementes repetíveis: FUZZ_SEED=n)
let seed = +(process.env.FUZZ_SEED || 12345);
const rnd = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; };
const pick = a => a[Math.floor(rnd() * a.length)];
const weird = () => pick([null, undefined, true, false, 0, -1, 1e308, -1e308, 3.7, NaN, '', 'x', 'A'.repeat(5000), '__proto__', 'constructor',
  [], [1, 2, 3], {}, { a: 1 }, { __proto__: { t: 'x' } }, '0', '-1', 'vanguard', 'kairo', 'c', 'x-', 'c-', 'light', 'redline:phase', 255, 2 ** 31, -(2 ** 31)]);
const TYPES = ['name', 'profile', 'store', 'reveal', 'purchase', 'equip', 'seen', 'chroma', 'level', 'career', 'identity', 'queue', 'unqueue',
  'friends', 'party', 'agent', 'buy', 'request', 'buyfor', 'chat', 'vc', 'ff', 'mark', 'ping', 'hello', 'nope'];
const KEYS = ['name', 'i', 'what', 'weapon', 'skin', 'lv', 'ids', 'v', 'card', 'title', 'mode', 'op', 'who', 'id', 'code', 'key', 'lock', 'item', 'pid',
  'text', 'all', 'd', 'yes', 'kind', 'x', 'y', 'z', 'pv', 'c'];
const randomMsg = () => {
  const m = { t: rnd() < 0.9 ? pick(TYPES) : weird() };
  const n = Math.floor(rnd() * 4);
  for (let k = 0; k < n; k++) m[pick(KEYS)] = weird();
  if (m.t === 'leave' || m.t === 'hello') m.t = 'nope';   // não sair da partida nem trocar de perfil a meio
  return m;
};
const randomBin = () => {
  const n = pick([0, 1, 2, 4, 5, 6, 9, 15, 20, 40, Math.floor(rnd() * 300)]);
  const b = Buffer.alloc(n);
  for (let i = 0; i < n; i++) b[i] = Math.floor(rnd() * 256);
  if (n > 0 && rnd() < 0.6) b[0] = pick([T_INPUT, T_PING, T_BIND, 0, 255]);
  return b;
};

const ws = new WebSocket(`ws://127.0.0.1:${PORT}/ws`);
ws.binaryType = 'arraybuffer';
const key = crypto.randomBytes(16).toString('hex');
let token = null, inMatch = false, welcomed = false, pongs = 0;
const NUMK = new Set(['credits', 'coins', 'vp', 'kp', 'xp', 'level', 'armor', 'hp', 'cost', 'minNext', 'regenPool']);
const badNums = [];
const scan = (o, where) => {
  if (!o || typeof o !== 'object') return;
  for (const [k, v] of Object.entries(o)) {
    if (NUMK.has(k) && v === null) badNums.push(where + '.' + k);
    else if (typeof v === 'object') scan(v, where + '.' + k);
  }
};
ws.onmessage = e => {
  if (typeof e.data !== 'string') return;
  const m = JSON.parse(e.data);
  scan(m, m.t);
  if (m.t === 'welcome') { welcomed = true; token = Buffer.from(m.udp.token, 'hex'); }
  if (m.t === 'match') inMatch = true;
  if (m.t === 'pong') pongs++;
};
await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
ws.send(JSON.stringify({ t: 'hello', pv: PV, key, name: 'Fuzzer' }));
// lixo antes de dizer olá numa 2.ª ligação (sem perfil)
const ws2 = new WebSocket(`ws://127.0.0.1:${PORT}/ws`);
await new Promise(r => { ws2.onopen = r; ws2.onerror = r; });
for (const s of ['null', '5', '"x"', '[]', '{"t":null}', '{', '{"t":"hello","pv":2,"key":null}', '{"t":"hello","pv":2,"key":{}}', '{"t":"hello","pv":2,"key":"zz","name":123}']) ws2.send(s);
for (let i = 0; i < 20; i++) ws2.send(randomBin());
await new Promise(r => setTimeout(r, 300));
if (!welcomed) await new Promise(r => setTimeout(r, 500));
const sock = dgram.createSocket('udp4');
const udpSend = body => sock.send(Buffer.concat([Buffer.from([0x56]), token, body]), UDPP, '127.0.0.1');

// ritmo: o servidor aceita 60 mensagens JSON por segundo; manda-se ~40/s
const burst = async (n, inMatchPhase) => {
  for (let i = 0; i < n && !died; i++) {
    ws.send(JSON.stringify(randomMsg()));
    ws.send(randomBin());
    if (token) udpSend(randomBin());
    if (i % 4 === 3) await new Promise(r => setTimeout(r, 100));
  }
};
console.log('menu: lixo antes da partida');
await burst(80);
// tramas curtas exatas (cabeçalhos cortados)
for (const b of [[T_INPUT], [T_INPUT, 1], [T_INPUT, 1, 2, 3, 4], [T_INPUT, 0, 0, 0, 0, 200], [T_PING], [T_PING, 1]]) { ws.send(Buffer.from(b)); if (token) udpSend(Buffer.from(b)); }
ws.send(JSON.stringify({ t: 'queue', mode: 'practice' }));
for (let i = 0; i < 40 && !inMatch && !died; i++) await new Promise(r => setTimeout(r, 100));
console.log('partida:', inMatch ? 'sim' : 'NÃO');
await new Promise(r => setTimeout(r, 300));
for (const b of [[T_INPUT], [T_INPUT, 1], [T_INPUT, 1, 2, 3, 4], [T_INPUT, 0, 0, 0, 0, 200], [T_INPUT, 0, 0, 0, 0, 3, 1, 2]]) { ws.send(Buffer.from(b)); if (token) udpSend(Buffer.from(b)); }
await burst(240);
await new Promise(r => setTimeout(r, 500));

// ainda vivo?
let health = null;
if (!died) {
  try { health = await (await fetch(`http://127.0.0.1:${PORT}/saude`)).json(); } catch (e) { health = null; }
  ws.send(JSON.stringify({ t: 'ping', c: 1 }));
  await new Promise(r => setTimeout(r, 400));
}
// perfil: números válidos (moedas, nível, xp)
let profOk = true;
try {
  ws.send(JSON.stringify({ t: 'profile' }));
} catch (e) { }
const alive = !died;
srv.kill('SIGTERM');
await new Promise(r => setTimeout(r, 400));
for (const f of fs.readdirSync(state)) {
  if (!f.endsWith('.json')) continue;
  const txt = fs.readFileSync(path.join(state, f), 'utf8');
  if (/NaN|Infinity/.test(txt)) { profOk = false; console.log('estado com números inválidos em', f); }
}
const errs = out.split('\n').filter(l => /erro|TypeError|RangeError|ReferenceError|uncaught/i.test(l));
for (const l of errs.slice(0, 12)) console.log('  ', l);
sock.close(); try { ws.close(); ws2.close(); } catch (e) { }
if (badNums.length) console.log('números inválidos nas mensagens:', [...new Set(badNums)].slice(0, 10).join(' '));
const ok = alive && health && health.ok && pongs > 0 && errs.length === 0 && profOk && badNums.length === 0;
console.log(`vivo=${alive} saude=${!!(health && health.ok)} pongs=${pongs} erros=${errs.length} perfil=${profOk ? 'ok' : 'MAU'}`);
console.log(ok ? 'FUZZ OK' : 'FUZZ FALHOU');
process.exit(ok ? 0 : 1);
