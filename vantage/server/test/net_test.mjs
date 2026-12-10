// Teste de rede ponta a ponta: arranca o servidor, liga um cliente real (WebSocket + UDP) com latência e
// perdas simuladas, faz previsão local com a mesma simulação e mede quantas vezes o servidor discorda.
import { spawn } from 'node:child_process';
import dgram from 'node:dgram';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { newState, step, copyState, BTN } from '../sim.mjs';
import { T_INPUT, T_SNAP, T_BIND, T_BOUND, qYaw, qPitch, dYaw, dPitch } from '../proto.mjs';
import { PV } from '../proto.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const data = p => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', p), 'utf8'));
const cfg = data('config.json'); const weapons = []; for (const w of data('weapons.json').list) weapons[w.id] = w;
const world = new World(data(cfg.map));
const LAT = +(process.env.LAT || 40), JIT = +(process.env.JIT || 8), LOSS = +(process.env.LOSS || 0.02);
const PORT = 3299, UDPP = 7799;
const state = fs.mkdtempSync(path.join(os.tmpdir(), 'vantage-'));
// o servidor escolhe o mapa de cada partida (rotação): fixa-se o mesmo mapa que a previsão do cliente usa aqui (cfg.map)
const srv = spawn('node', [path.join(here, '../server.mjs')], { env: { ...process.env, PORT, VANTAGE_UDP: UDPP, VANTAGE_STATE: state, VANTAGE_MAP: cfg.map }, stdio: ['ignore', 'pipe', 'inherit'] });
srv.stdout.on('data', d => process.env.V && process.stdout.write('[srv] ' + d));
await new Promise(r => setTimeout(r, 600));

const delay = fn => { if (Math.random() < LOSS) return; setTimeout(fn, LAT / 2 + (Math.random() - 0.5) * JIT); };
const ws = new WebSocket(`ws://127.0.0.1:${PORT}/ws`);
ws.binaryType = 'arraybuffer';
const sock = dgram.createSocket('udp4');
let token = null, match = null, pid = 0, udpOk = false;
const key = crypto.randomBytes(16).toString('hex');
const res = { snaps: 0, checked: 0, mismatch: 0, maxErr: 0, shots: 0, dmgEvents: 0, buffer: [] };

ws.onopen = () => ws.send(JSON.stringify({ t: 'hello', pv: PV, key, name: 'NetTest' }));
ws.onmessage = e => {
  if (typeof e.data !== 'string') return delay(() => onSnap(Buffer.from(e.data)));
  const m = JSON.parse(e.data);
  if (m.t === 'welcome') { token = Buffer.from(m.udp.token, 'hex'); ws.send(JSON.stringify({ t: 'queue', mode: 'practice' })); }
  if (m.t === 'match') { match = m; pid = m.you; ws.send(JSON.stringify({ t: 'agent', key: 'kairo', lock: true })); }
  if (m.t === 'phase') { phase = m.phase; match.atk = m.atk; if (process.env.V) console.log('fase', m.phase); }
};
sock.on('message', msg => { if (msg[0] !== 0x56) return; if (msg[1] === T_BOUND) { udpOk = true; return; } delay(() => onSnap(msg.subarray(1))); });
const udpSend = body => { const b = Buffer.concat([Buffer.from([0x56]), token, body]); delay(() => sock.send(b, UDPP, '127.0.0.1')); };

// ---------- previsão ----------
let clientTick = 0, started = false;
const pred = newState();
const hist = new Map();   // tick -> { inp, st (depois do passo) }
let lastAck = 0;
function readSelf(b, o) {
  const s = newState();
  s.x = b.readFloatLE(o); s.y = b.readFloatLE(o + 4); s.z = b.readFloatLE(o + 8); s.vx = b.readFloatLE(o + 12); s.vy = b.readFloatLE(o + 16); s.vz = b.readFloatLE(o + 20); o += 24;
  const f = b[o++]; s.ground = !!(f & 1); s.crouch = !!(f & 2); s.scoped = !!(f & 4); s.canUse = !!(f & 8); s.lock = !!(f & 16);
  s.duck = b.readFloatLE(o); o += 4; s.prevBtn = b.readUInt16LE(o); o += 2; s.slot = b[o++];
  s.inv = [b.readInt8(o), b.readInt8(o + 1), b.readInt8(o + 2)]; o += 3;
  s.ammo = [b[o], b[o + 1], 0]; o += 2; s.res = [b.readUInt16LE(o), b.readUInt16LE(o + 2), 0]; o += 4;
  s.equipT = b.readUInt16LE(o); s.reloadT = b.readUInt16LE(o + 2); s.jumpT = b.readUInt16LE(o + 4); s.landT = b.readUInt16LE(o + 6); s.tagT = b.readUInt16LE(o + 8); o += 10;
  s.tagMul = b.readFloatLE(o); s.fireT = b.readFloatLE(o + 4); s.spray = b.readFloatLE(o + 8); s.shots = b.readUInt32LE(o + 12); o += 16;
  o += 2; // hp, armor
  return [s, o];
}
function onSnap(b) {
  if (b[0] !== T_SNAP) return;
  res.snaps++;
  const tick = b.readUInt32LE(1), ack = b.readUInt32LE(5), buffered = b.readInt8(9), hasSelf = b[10];
  res.buffer.push(buffered);
  let o = 11;
  if (!started && match) { started = true; clientTick = tick + Math.ceil((LAT / 1000) * cfg.tick) + 4; }
  // ajuste do relógio: manter 2 a 4 entradas à espera no servidor
  // nunca saltar números de tick: acelera com um passo extra ou abranda saltando um passo
  const target = 2 + Math.ceil(JIT / 2 / (1000 / cfg.tick));
  if (buffered < target && extra === 0) extra = 1; else if (buffered > target + 3 && extra === 0) extra = -1;
  if (hasSelf && ack > lastAck) {
    const [s] = readSelf(b, o);
    lastAck = ack;
    const h = hist.get(ack);
    if (h && h.st) {
      const err = Math.hypot(h.st.x - s.x, h.st.y - s.y, h.st.z - s.z);
      res.checked++; res.maxErr = Math.max(res.maxErr, err);
      const same = err < 1e-4 && h.st.ammo[h.st.slot] === s.ammo[s.slot] && h.st.slot === s.slot;
      if (!same) {
        res.mismatch++;
        if (process.env.V) console.log('corrige tick', ack, 'erro', err.toFixed(5), 'slot', h.st.slot, s.slot, 'ammo', h.st.ammo, s.ammo);
        // reconciliação: estado do servidor + reaplicar entradas seguintes
        copyState(s, pred);
        for (let t = ack + 1; t <= clientTick; t++) { const hh = hist.get(t); if (!hh) continue; stepLocal(hh.inp); hh.st = copyState(pred); }
      }
    }
    for (const t of hist.keys()) if (t < ack - 10) hist.delete(t);
  }
}
const ctx = () => ({ world, cfg, weapons, seed: match.seed, pid, events: [] });
let phase = 'select';
const buyMap = data(cfg.map).meta.buy;
function stepLocal(inp) { const c = ctx(); c.confine = phase === 'buy' ? buyMap[match.team === match.atk ? 'atk' : 'def'] : null; step(pred, inp, c); res.shots += c.events.length; }

let k = 0, extra = 0;
const iv = setInterval(() => {
  if (!match || !token) return;
  if (!udpOk && k % 16 === 0) udpSend(Buffer.from([T_BIND]));
  if (!started) return;
  let n = 1;
  if (extra > 0) { n = 2; extra = 0; } else if (extra < 0) { n = 0; extra = 0; }
  for (let r = 0; r < n; r++) tickOnce();
}, 1000 / cfg.tick);
function tickOnce() {
  k++;
  clientTick++;
  // padrão de jogo: andar em quadrado, saltar, agachar, disparar
  const ph = Math.floor(k / 128) % 4;
  const yaw = dYaw(qYaw(k * 0.01)), pitch = dPitch(qPitch(0));
  const inp = { tick: clientTick, mx: [1, 0, -1, 0][ph], mz: [0, 1, 0, -1][ph], yaw, pitch, btn: (k % 200 < 3 ? BTN.JUMP : 0) | (k % 300 > 250 ? BTN.CROUCH : 0) | (k % 90 < 20 ? BTN.FIRE : 0), slot: 0, lag: 0 };
  inp.mx = Math.round(inp.mx * 127) / 127; inp.mz = Math.round(inp.mz * 127) / 127;
  if (hist.has(clientTick)) return;
  stepLocal(inp);
  hist.set(clientTick, { inp, st: copyState(pred) });
  // envia as últimas 4 entradas (redundância contra perdas)
  const list = [];
  for (let t = clientTick - 3; t <= clientTick; t++) if (hist.has(t)) list.push([t, hist.get(t).inp]);
  const b = Buffer.alloc(1 + 5 + list.length * 15);
  b[0] = T_INPUT; b.writeUInt32LE(lastAck, 1); b[5] = list.length;
  let o = 6;
  for (const [t, i] of list) {
    b.writeUInt32LE(t, o); b.writeInt8(Math.round(i.mx * 127), o + 4); b.writeInt8(Math.round(i.mz * 127), o + 5);
    b.writeUInt16LE(qYaw(i.yaw), o + 6); b.writeInt16LE(qPitch(i.pitch), o + 8); b.writeUInt16LE(i.btn, o + 10); b[o + 12] = i.slot; b.writeUInt16LE(0, o + 13); o += 15;
  }
  if (udpOk) udpSend(b); else delay(() => ws.send(b));
}

setTimeout(() => {
  clearInterval(iv);
  const bufAvg = res.buffer.reduce((a, b) => a + b, 0) / Math.max(1, res.buffer.length);
  console.log(`latência ${LAT} ms ±${JIT / 2}, perdas ${(LOSS * 100).toFixed(0)}%  UDP: ${udpOk ? 'sim' : 'não'}`);
  console.log(`snapshots ${res.snaps}, verificados ${res.checked}, correções ${res.mismatch} (${(res.mismatch / Math.max(1, res.checked) * 100).toFixed(2)}%), maior erro ${res.maxErr.toFixed(5)} m, buffer médio ${bufAvg.toFixed(1)}`);
  srv.kill(); sock.close(); ws.close();
  const ok = udpOk && res.checked > 300 && res.mismatch / res.checked < 0.05;
  console.log(ok ? 'OK' : 'FALHA');
  process.exit(ok ? 0 : 1);
}, +(process.env.DUR || 28000));
