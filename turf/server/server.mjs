// TURF game server. Node only (no dependencies), hand-made WebSocket (RFC 6455, text frames).
// Authoritative for money, items, claims, plants, miners, police, casino and loot. Positions come from clients
// (clamped). State is saved to $STATE_DIRECTORY/state.json.
import http from 'node:http';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PORT = +process.env.PORT || 3200;
const DIR = process.env.STATE_DIRECTORY || path.join(HERE, 'dados');
const FILE = path.join(DIR, 'state.json');
export const PROTO = 3;
const CITY = JSON.parse(fs.readFileSync(path.join(HERE, 'city.json'), 'utf8'));
const CAT = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'game', 'data', 'items.json'), 'utf8'));
const IT = CAT.items, OUTFITS = CAT.outfits, CARS = CAT.cars;
const UNITS = Object.fromEntries(CITY.units.map(u => [u.id, u]));
const BLD = CITY.buildings;
const GRACE_MS = 15 * 60e3, MAXP = 80, DAY_MS = 24 * 60e3;
const NAME = /^[A-Za-z0-9_ .'-]{3,16}$/;
const now = () => Date.now();
const rnd = (a, b) => a + Math.random() * (b - a);
const irnd = (a, b) => Math.floor(rnd(a, b + 1));
const num = (v, a, b, d = 0) => (typeof v === 'number' && isFinite(v) ? Math.max(a, Math.min(b, v)) : d);
const rid = n => crypto.randomBytes(n).toString('base64url');
const d2 = (a, b) => Math.hypot(a[0] - b[0], a[2] - b[2]);

// ---------------------------------------------------------------- persistent state
let S = { acc: {}, claims: {}, btc: { p: 3000, h: [] }, t0: now(), drops: {}, stats: { joins: 0 } };
try { S = { ...S, ...JSON.parse(fs.readFileSync(FILE, 'utf8')) }; } catch (e) { }
let dirty = false;
const save = () => { if (!dirty) return; dirty = false; try { fs.mkdirSync(DIR, { recursive: true }); fs.writeFileSync(FILE + '.tmp', JSON.stringify(S)); fs.renameSync(FILE + '.tmp', FILE); } catch (e) { console.error('save', e.message); } };
setInterval(save, 15000);
for (const sig of ['SIGTERM', 'SIGINT']) process.on(sig, () => { dirty = true; save(); process.exit(0); });

// ---------------------------------------------------------------- levels, xp, achievements
export const xpFor = l => Math.round(120 * Math.pow(l - 1, 1.6));
const levelOf = xp => { let l = 1; while (l < 50 && xp >= xpFor(l + 1)) l++; return l; };
const ACH = {
  first_claim: ['Keys to the City', 'Claim your first place', 50],
  penthouse: ['Top Floor', 'Claim a penthouse', 150],
  first_harvest: ['Green Thumb', 'Harvest your first plant', 60],
  first_deal: ['Corner Boy', 'Sell to someone on the street', 60],
  deals_50: ['Kingpin', 'Make 50 street sales', 400],
  miner: ['Proof of Work', 'Collect crypto from a miner', 60],
  bank_10k: ['Savings Account', 'Have $10,000 in the bank', 150],
  bank_100k: ['Old Money', 'Have $100,000 in the bank', 600],
  jackpot: ['Jackpot', 'Hit three sevens on a slot machine', 300],
  high_roller: ['High Roller', 'Win $1,000 in a single casino bet', 200],
  first_arrest: ['To Serve', 'Make an arrest as a police officer', 120],
  break_in: ['Uninvited', 'Pick a lock on a claimed door', 80],
  first_car: ['Wheels', 'Buy your first car', 100],
  courier_10: ['Signed, Sealed', 'Deliver 10 courier packages', 120],
  jailbird: ['Jailbird', 'Get arrested', 20],
};

// ---------------------------------------------------------------- WebSocket plumbing
const conns = new Map(); let nextId = 1;
const send = (c, o) => {
  if (c.dead) return; const b = Buffer.from(JSON.stringify(o)); let h;
  if (b.length < 126) h = Buffer.from([0x81, b.length]);
  else if (b.length < 65536) { h = Buffer.alloc(4); h[0] = 0x81; h[1] = 126; h.writeUInt16BE(b.length, 2); }
  else { h = Buffer.alloc(10); h[0] = 0x81; h[1] = 127; h.writeBigUInt64BE(BigInt(b.length), 2); }
  try { c.sock.write(Buffer.concat([h, b])); } catch (e) { }
};
const bcast = (o, pred = () => true) => { for (const c of conns.values()) if (c.p && pred(c)) send(c, o); };
const online = () => [...conns.values()].filter(c => c.p);
const byTok = tok => online().find(c => c.p.tok === tok);
const byId = id => { const c = conns.get(id); return c && c.p ? c : null; };

const srv = http.createServer((req, res) => {
  if (req.url === '/saude' || req.url === '/health') {
    res.writeHead(200, { 'content-type': 'application/json', 'access-control-allow-origin': '*', 'cache-control': 'no-store' });
    res.end(JSON.stringify({ ok: true, online: online().length, claims: Object.keys(S.claims).length, accounts: Object.keys(S.acc).length, btc: Math.round(S.btc.p), proto: PROTO }));
    return;
  }
  res.writeHead(404); res.end();
});
srv.on('upgrade', (req, sock) => {
  const key = req.headers['sec-websocket-key'];
  if (!req.url.startsWith('/ws') || !key || conns.size >= MAXP * 2) { sock.destroy(); return; }
  const acc = crypto.createHash('sha1').update(key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
  sock.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${acc}\r\n\r\n`);
  sock.setNoDelay(true);
  const c = { id: nextId++, sock, buf: Buffer.alloc(0), p: null, rate: 0, rt: now(), dead: false };
  conns.set(c.id, c);
  sock.on('data', d => { c.buf = Buffer.concat([c.buf, d]); if (c.buf.length > 1 << 17) return drop(c); for (;;) { const m = frame(c); if (m === null) break; if (m === false) return drop(c); } });
  sock.on('close', () => drop(c)); sock.on('error', () => drop(c));
});
const frame = c => {
  const b = c.buf; if (b.length < 2) return null;
  const op = b[0] & 15, masked = b[1] & 128; let len = b[1] & 127, o = 2;
  if (len === 126) { if (b.length < 4) return null; len = b.readUInt16BE(2); o = 4; }
  else if (len === 127) { if (b.length < 10) return null; const L = b.readBigUInt64BE(2); if (L > 65536n) return false; len = Number(L); o = 10; }
  if (len > 65536 || !masked) return false; if (b.length < o + 4 + len) return null;
  const mk = b.subarray(o, o + 4), data = Buffer.from(b.subarray(o + 4, o + 4 + len));
  for (let i = 0; i < len; i++) data[i] ^= mk[i & 3];
  c.buf = b.subarray(o + 4 + len);
  if (op === 8) return false;
  if (op === 9) { try { c.sock.write(Buffer.concat([Buffer.from([0x8a, data.length]), data])); } catch (e) { } return true; }
  if (op !== 1) return true;
  const t = now(); if (t - c.rt > 1000) { c.rt = t; c.rate = 0; } if (++c.rate > 120) return true;
  let m; try { m = JSON.parse(data.toString('utf8')); } catch (e) { return true; }
  try { onMsg(c, m); } catch (e) { console.error('msg', m && m.t, e.stack); }
  return true;
};
const drop = c => {
  if (c.dead) return; c.dead = true; try { c.sock.destroy(); } catch (e) { }
  conns.delete(c.id);
  const p = c.p; if (!p) return;
  const A = S.acc[p.tok];
  if (A) { A.last = now(); A.pos = [p.x, p.y, p.z]; A.hp = p.hp; if (p.wanted) A.wanted = { left: Math.max(0, p.wanted.until - now()), why: p.wanted.why }; else delete A.wanted; dirty = true; }
  for (const [u, cl] of Object.entries(S.claims)) if (cl.o === p.tok) cl.off = now();
  if (p.duty) A && dutyOff(c, true);
  bcast({ t: 'left', id: c.id });
};

// ---------------------------------------------------------------- helpers
const meMsg = c => {
  const p = c.p, A = S.acc[p.tok];
  return { t: 'me', cash: A.cash, bank: A.bank, btc: +A.btc.toFixed(6), xp: A.xp, lvl: A.lvl, inv: A.inv, stash: A.stash, cars: A.cars, outfits: A.outfits, look: A.look,
    ach: Object.keys(A.ach), name: A.name, hp: p.hp, wanted: p.wanted ? { left: Math.round((p.wanted.until - now()) / 1000), why: p.wanted.why } : null,
    duty: !!p.duty, jail: p.jail ? Math.round((p.jail - now()) / 1000) : 0, job: A.job || null, stats: A.stats };
};
const pushMe = c => send(c, meMsg(c));
const invN = (A, k) => A.inv[k] || 0;
const invAdd = (A, k, n) => { A.inv[k] = (A.inv[k] || 0) + n; if (A.inv[k] <= 0) delete A.inv[k]; dirty = true; };
const invSlots = A => Object.keys(A.inv).length;
const MAX_SLOTS = 16;
const canCarry = (A, k) => A.inv[k] != null || invSlots(A) < MAX_SLOTS;
const addXp = (c, n, why) => {
  const A = S.acc[c.p.tok]; A.xp += Math.round(n); const l = levelOf(A.xp);
  if (l > A.lvl) { A.lvl = l; send(c, { t: 'lvl', lvl: l }); bcast({ t: 'feed', m: `${A.name} reached level ${l}` }, x => x !== c); }
  if (why) send(c, { t: 'xp', n: Math.round(n), why });
  dirty = true;
};
const ach = (c, k) => {
  const A = S.acc[c.p.tok]; if (A.ach[k] || !ACH[k]) return;
  A.ach[k] = now(); send(c, { t: 'ach', k, name: ACH[k][0], desc: ACH[k][1] }); addXp(c, ACH[k][2]);
};
const stat = (A, k, n = 1) => { A.stats[k] = (A.stats[k] || 0) + n; };
const wanted = (c, secs, why) => {
  const p = c.p; const until = now() + secs * 1000;
  p.wanted = { until: Math.max(until, p.wanted ? p.wanted.until : 0), why };
  send(c, { t: 'toast', k: 'wanted', m: `WANTED — ${why}` });
  for (const pc of online()) if (pc.p.duty) send(pc, { t: 'alert', k: 'crime', id: c.id, name: p.name, why, pos: [Math.round(p.x), Math.round(p.z)] });
  pushMe(c);
};
// which building the player stands in (local frame test), cached per move
const bldAt = (x, z, margin = 0) => {
  for (const [id, b] of Object.entries(BLD)) {
    const a = -b.rot * Math.PI / 180, dx = x - b.x, dz = z - b.z;
    const lx = dx * Math.cos(a) + dz * Math.sin(a), lz = -dx * Math.sin(a) + dz * Math.cos(a);
    if (Math.abs(lx) <= b.w / 2 + margin && Math.abs(lz) <= b.d / 2 + margin) return id;
  }
  return null;
};
const inShop = (c, kind, margin = 1.5) => { const id = bldAt(c.p.x, c.p.z, margin); return id && BLD[id].shop === kind; };
const SAFE = new Set(['casino', 'bank', 'clothing', 'food', 'market', 'hardware', 'electronics', 'growshop', 'pawn', 'cars', 'jobs', 'bar', 'lockup', 'hospital']);
const inSafe = c => { const id = c.p.inB; return !!(id && BLD[id].shop && SAFE.has(BLD[id].shop)); };
const nearUnit = (c, u, r = 30) => { const U = UNITS[u]; return U && Math.hypot(c.p.x - U.wpos[0], c.p.z - U.wpos[2]) < r && Math.abs(c.p.y - U.wpos[1]) < 6; };
const ownsClaim = (c, u) => S.claims[u] && S.claims[u].o === c.p.tok;
const claimPub = (u, cl) => ({ u, n: cl.n, id: (byTok(cl.o) || {}).id || 0, open: cl.open ? Math.max(0, Math.round((cl.open - now()) / 1000)) : 0, pl: cl.placed });

// ---------------------------------------------------------------- simulation ticks
const POS_HZ = 10;
setInterval(() => {   // snapshots
  const rows = online().filter(c => c.p.alive !== false).map(c => {
    const p = c.p; const fl = (p.duty ? 1 : 0) | (p.wanted ? 2 : 0) | (p.jail ? 4 : 0) | (inSafe(c) ? 8 : 0);
    return [c.id, +p.x.toFixed(2), +p.y.toFixed(2), +p.z.toFixed(2), +p.yaw.toFixed(2), p.an | 0, fl, p.held || '', p.veh || null];
  });
  if (rows.length) bcast({ t: 's', p: rows });
}, 1000 / POS_HZ);

setInterval(() => {   // world tick (1 s)
  const t = now();
  // wanted and jail timers, police pay
  for (const c of online()) {
    const p = c.p, A = S.acc[p.tok];
    if (p.wanted && t > p.wanted.until) { p.wanted = null; send(c, { t: 'toast', k: 'ok', m: 'You are no longer wanted' }); pushMe(c); }
    if (p.jail && t > p.jail) { p.jail = 0; send(c, { t: 'released' }); pushMe(c); }
    if (p.duty && t - (p.dutyPay || 0) > 60e3) { p.dutyPay = t; A.cash += CAT.jobs[p.duty].pay_min; addXp(c, 6); pushMe(c); }
    if (p.hp < 100 && p.alive !== false && t - (p.hurtAt || 0) > 8000) p.hp = Math.min(100, p.hp + 1);
  }
  // claims: grace period and reset; plants and miners
  for (const [u, cl] of Object.entries(S.claims)) {
    const owner = byTok(cl.o);
    if (!owner && cl.off && t - cl.off > GRACE_MS) { resetClaim(u, 'expired'); continue; }
    if (cl.open && t > cl.open) { cl.open = 0; bcast({ t: 'cl', ...claimPub(u, cl) }); }
    for (const it of cl.placed) {
      if (it.k === 'pot' && it.g && !it.g.ready) {
        const g = it.g; const def = IT[g.seed].grow;
        if (g.water > 0) {
          const lamp = cl.placed.some(o => o.k === 'grow_lamp' && Math.hypot(o.x - it.x, o.z - it.z) < 1.6);
          g.prog = Math.min(1, g.prog + (lamp ? 1.35 : 1) / def.time);
          g.water = Math.max(0, g.water - 1 / 240);
          if (g.prog >= 1) { g.ready = true; if (owner) send(owner, { t: 'toast', k: 'ok', m: `${IT[g.seed].name.replace(' Seeds', '')} is ready to harvest` }); }
          dirty = true;
        }
      }
      if (IT[it.k] && IT[it.k].hash && owner) {      // miners only run while the owner is online
        it.btc = (it.btc || 0) + IT[it.k].hash * 2.04e-5;
        dirty = true;
      }
    }
  }
  // loot bags expire
  for (const [id, d] of Object.entries(S.drops)) if (t - d.t > 6 * 60e3) { delete S.drops[id]; bcast({ t: 'drop', id, gone: 1 }); }
}, 1000);

setInterval(() => {   // claims and plants to clients every 5 s (state of things you can see)
  const out = Object.entries(S.claims).map(([u, cl]) => claimPub(u, cl));
  bcast({ t: 'claims', c: out });
}, 5000);

setInterval(() => {   // bitcoin price: mean-reverting random walk with occasional news shocks
  const b = S.btc; const mean = 3000;
  let r = (mean - b.p) / mean * 0.02 + (Math.random() - 0.5) * 0.03;
  if (Math.random() < 0.01) { r += (Math.random() < 0.5 ? -1 : 1) * rnd(0.06, 0.15); bcast({ t: 'feed', m: r > 0 ? 'Crypto rally: Bitcoin jumps' : 'Crypto sell-off: Bitcoin slides' }); }
  b.p = Math.max(400, Math.min(12000, b.p * (1 + r)));
  b.h.push(Math.round(b.p)); if (b.h.length > 90) b.h.shift();
  bcast({ t: 'btc', p: Math.round(b.p) });
  dirty = true;
}, 10000);

function resetClaim(u, why) {
  const cl = S.claims[u]; if (!cl) return;
  const A = S.acc[cl.o];
  if (A) for (const it of cl.placed) { invAdd(A, it.k, 1); if (it.btc) A.btc += it.btc; }
  delete S.claims[u]; dirty = true;
  bcast({ t: 'cl', u, n: null, id: 0, pl: [] });
  const oc = byTok(cl.o); if (oc) { send(oc, { t: 'toast', k: 'info', m: `${UNITS[u].label} released — items back in your pockets` }); pushMe(oc); }
}

// ---------------------------------------------------------------- message handlers
const H = {};
function onMsg(c, m) {
  if (!m || typeof m.t !== 'string') return;
  if (m.t === 'hello') return hello(c, m);
  if (!c.p) return;
  if (m.t === 'st') return moveMsg(c, m);
  const f = H[m.t]; if (!f) return;
  if (c.p.jail && !['chat', 'ping'].includes(m.t)) return reply(c, m, 'You are in jail');
  if (c.p.alive === false && m.t !== 'respawn') return reply(c, m, 'You are down');
  const r = f(c, m, S.acc[c.p.tok]);
  if (typeof r === 'string') reply(c, m, r);
}
const reply = (c, m, err, extra = {}) => send(c, { t: 'r', rid: m.rid | 0, ok: !err, e: err || undefined, ...extra });
const ok = (c, m, extra = {}) => { reply(c, m, null, extra); pushMe(c); };

function hello(c, m) {
  if (c.p) return;
  if ((m.pv | 0) !== PROTO) { send(c, { t: 'err', e: 'update', m: 'A new version of TURF is available. Please update.' }); return; }
  let tok = typeof m.tok === 'string' && /^[A-Za-z0-9_-]{16,64}$/.test(m.tok) ? m.tok : null;
  let A = tok && S.acc[tok];
  const name = String(m.name || '').trim(), pass = String(m.pass || '');
  if (!A && name && pass) {   // log in with name + password (new phone, reinstall)
    const hit = Object.entries(S.acc).find(([, a]) => a.name.toLowerCase() === name.toLowerCase());
    if (hit) {
      const [t2, a2] = hit;
      if (!a2.ph || !checkPass(pass, a2.ph)) { send(c, { t: 'err', e: 'login', m: 'Wrong name or password' }); return; }
      tok = t2; A = a2;
    }
  }
  if (!A) {
    if (!NAME.test(name)) { send(c, { t: 'err', e: 'name', m: 'Name must be 3-16 letters or numbers' }); return; }
    if (pass.length < 4) { send(c, { t: 'err', e: 'pass', m: 'Pick a password with at least 4 characters' }); return; }
    if (Object.values(S.acc).some(a => a.name.toLowerCase() === name.toLowerCase())) { send(c, { t: 'err', e: 'taken', m: 'That name is taken' }); return; }
    tok = rid(24);
    const look = cleanLook(m.look);
    A = S.acc[tok] = { name, ph: hashPass(pass), look, cash: process.env.TURF_DEV ? 60000 : 400, bank: 0, btc: 0, xp: process.env.TURF_DEV ? 20000 : 0, lvl: process.env.TURF_DEV ? 20 : 1, inv: { phone: 1, watering_can: 1 }, stash: {}, cars: [], outfits: [look.skin], ach: {}, stats: {}, created: now(), last: now() };
    S.stats.joins++;
  }
  if (byTok(tok)) { send(c, { t: 'err', e: 'dup', m: 'This character is already online' }); return; }
  const sp = CITY.spawn || [0, 0];
  const pos = A.pos && !A.dead ? A.pos : [sp[0] + rnd(-2, 2), 0.2, sp[1] + rnd(-2, 2)];
  c.p = { tok, name: A.name, look: A.look, x: pos[0], y: pos[1], z: pos[2], yaw: 0, an: 0, hp: A.hp > 0 ? A.hp : 100, alive: true,
    wanted: A.wanted && A.wanted.left > 0 ? { until: now() + A.wanted.left, why: A.wanted.why } : null, jail: 0, duty: null, held: '', lastMove: now(), inB: null };
  for (const cl of Object.values(S.claims)) if (cl.o === tok) cl.off = null;
  A.last = now(); dirty = true;
  const players = online().filter(x => x !== c).map(x => ({ id: x.id, name: x.p.name, look: x.p.look }));
  send(c, { t: 'ok', id: c.id, tok, pos, players, claims: Object.entries(S.claims).map(([u, cl]) => claimPub(u, cl)),
    btc: Math.round(S.btc.p), btch: S.btc.h, day: { t0: S.t0, len: DAY_MS, now: now() },
    drops: Object.entries(S.drops).map(([id, d]) => ({ id, p: d.p })), xpTable: Array.from({ length: 51 }, (_, i) => xpFor(i)) });
  pushMe(c);
  bcast({ t: 'join', id: c.id, name: A.name, look: A.look }, x => x !== c);
}
const hashPass = p => { const salt = crypto.randomBytes(12).toString('base64url'); return salt + '$' + crypto.scryptSync(p, salt, 32).toString('base64url'); };
const checkPass = (p, h) => { const [salt, v] = String(h).split('$'); if (!salt || !v) return false; const a = crypto.scryptSync(p, salt, 32); const b = Buffer.from(v, 'base64url'); return a.length === b.length && crypto.timingSafeEqual(a, b); };
const cleanLook = l => {
  const L = l && typeof l === 'object' ? l : {};
  return { skin: OUTFITS[L.skin] && OUTFITS[L.skin].price === 0 ? L.skin : 'humanMaleA', h: num(L.h, 0.9, 1.1, 1) };
};

function moveMsg(c, m) {
  const p = c.p; if (p.alive === false || p.jail) return;
  const x = num(m.p && m.p[0], -400, 400, p.x), y = num(m.p && m.p[1], -5, 60, p.y), z = num(m.p && m.p[2], -300, 300, p.z);
  const dt = Math.max(0.05, (now() - p.lastMove) / 1000); p.lastMove = now();
  const maxv = (m.veh ? 70 : 12) * dt + 2;
  const d = Math.hypot(x - p.x, z - p.z);
  if (d > maxv && !p.tp && !process.env.TURF_DEV) { send(c, { t: 'pos', p: [p.x, p.y, p.z] }); return; }   // too fast: put back
  p.tp = false;
  p.x = x; p.y = y; p.z = z; p.yaw = num(m.y, -10, 10, 0); p.an = num(m.a, 0, 63, 0) | 0;
  p.held = typeof m.h === 'string' && (IT[m.h] || m.h === '') ? m.h : '';
  p.veh = m.veh && typeof m.veh === 'object' && CARS[m.veh.k] ? { k: m.veh.k, q: Array.isArray(m.veh.q) ? m.veh.q.slice(0, 4).map(v => +num(v, -1, 1).toFixed(3)) : [0, 0, 0, 1], v: +num(m.veh.v, -80, 80).toFixed(1), c: num(m.veh.c, 0, 15) | 0 } : null;
  p.inB = bldAt(x, z, 0.2);
}

// --- claims and doors
H.claim = (c, m, A) => {
  const U = UNITS[m.u]; if (!U) return 'No such place';
  if (S.claims[m.u]) return S.claims[m.u].o === c.p.tok ? 'Already yours' : 'Someone already claimed this';
  if (!nearUnit(c, m.u, 6)) return 'Get closer to the door';
  const mine = Object.values(S.claims).filter(cl => cl.o === c.p.tok).length;
  if (mine >= 2) return 'You can hold 2 places at once';
  if (A.cash < U.price) return `You need $${U.price} in cash`;
  A.cash -= U.price;
  S.claims[m.u] = { o: c.p.tok, n: A.name, t: now(), off: null, open: 0, placed: [] };
  stat(A, 'claims'); ach(c, 'first_claim'); if (U.type === 'penthouse') ach(c, 'penthouse');
  addXp(c, 10 + U.price / 10, 'Claimed ' + U.label);
  bcast({ t: 'cl', ...claimPub(m.u, S.claims[m.u]) });
  ok(c, m); dirty = true;
};
H.unclaim = (c, m) => { if (!ownsClaim(c, m.u)) return 'Not yours'; resetClaim(m.u, 'released'); ok(c, m); };
H.door = (c, m) => {
  const id = String(m.d || '').slice(0, 40);
  if (id.startsWith('d_u')) {
    const u = id.slice(2); const cl = S.claims[u];
    if (cl && cl.o !== c.p.tok && !(cl.open > now())) return 'Locked';
  }
  bcast({ t: 'door', d: id, o: m.o ? 1 : 0, by: c.id });
  reply(c, m, null);
};

// --- placing furniture and equipment
H.place = (c, m, A) => {
  const cl = S.claims[m.u]; if (!cl || cl.o !== c.p.tok) return 'You can only place things in your own place';
  const d = IT[m.k]; if (!d || !d.place) return 'Can\'t place that';
  if (invN(A, m.k) < 1) return 'You don\'t have that';
  if (cl.placed.length >= 40) return 'This place is full';
  if (!nearUnit(c, m.u, 40)) return 'Too far';
  const it = { id: rid(6), k: m.k, x: +num(m.x, -30, 30).toFixed(2), y: +num(m.y, -1, 10).toFixed(2), z: +num(m.z, -30, 30).toFixed(2), r: +num(m.r, -7, 7).toFixed(2) };
  if (m.k === 'pot') it.g = null;
  cl.placed.push(it); invAdd(A, m.k, -1);
  bcast({ t: 'cl', ...claimPub(m.u, cl) });
  ok(c, m, { id: it.id }); dirty = true;
};
const findPlaced = (m) => { const cl = S.claims[m.u]; if (!cl) return [null, null]; return [cl, cl.placed.find(o => o.id === m.id)]; };
const canTouch = (c, cl) => cl.o === c.p.tok || cl.open > now() || (c.p.duty && cl.raid > now());
H.pickup = (c, m, A) => {
  const [cl, it] = findPlaced(m); if (!it) return 'Gone';
  if (!canTouch(c, cl)) return 'Not yours';
  if (!nearUnit(c, m.u, 40)) return 'Too far';
  if (!canCarry(A, it.k)) return 'Pockets full';
  cl.placed = cl.placed.filter(o => o !== it);
  invAdd(A, it.k, 1);
  if (it.g && it.g.ready) { const n = irnd(...IT[it.g.seed].grow.yield); invAdd(A, IT[it.g.seed].grow.product, n); }
  if (it.btc) { A.btc += it.btc; }
  if (cl.o !== c.p.tok) { const oc = byTok(cl.o); if (oc) send(oc, { t: 'alert', k: 'robbed', m: `${c.p.name} took your ${IT[it.k].name}` }); if (!c.p.duty) wanted(c, 120, 'Burglary'); }
  bcast({ t: 'cl', ...claimPub(m.u, cl) });
  ok(c, m); dirty = true;
};
H.plant = (c, m, A) => {
  const [cl, it] = findPlaced(m); if (!it || it.k !== 'pot') return 'No pot';
  if (cl.o !== c.p.tok) return 'Not yours';
  if (it.g) return 'Already planted';
  const sd = IT[m.seed]; if (!sd || !sd.grow) return 'Not a seed';
  if (invN(A, m.seed) < 1) return 'No seeds';
  if (A.lvl < (sd.grow.lvl || 1)) return `Requires level ${sd.grow.lvl}`;
  invAdd(A, m.seed, -1);
  it.g = { seed: m.seed, prog: 0, water: 0.5, ready: false, fert: false, t: now() };
  bcast({ t: 'cl', ...claimPub(m.u, cl) });
  addXp(c, 4); ok(c, m); dirty = true;
};
H.water = (c, m, A) => {
  const [cl, it] = findPlaced(m); if (!it || !it.g) return 'Nothing to water';
  if (cl.o !== c.p.tok) return 'Not yours';
  if (invN(A, 'watering_can') < 1) return 'You need a watering can';
  it.g.water = 1; bcast({ t: 'cl', ...claimPub(m.u, cl) }); addXp(c, 2); ok(c, m); dirty = true;
};
H.fert = (c, m, A) => {
  const [cl, it] = findPlaced(m); if (!it || !it.g || it.g.ready) return 'Nothing to feed';
  if (cl.o !== c.p.tok) return 'Not yours';
  if (it.g.fert) return 'Already fertilized';
  if (invN(A, 'fertilizer') < 1) return 'No fertilizer';
  invAdd(A, 'fertilizer', -1); it.g.fert = true; ok(c, m); dirty = true;
};
H.harvest = (c, m, A) => {
  const [cl, it] = findPlaced(m); if (!it || !it.g || !it.g.ready) return 'Not ready';
  if (!canTouch(c, cl)) return 'Not yours';
  const def = IT[it.g.seed].grow; const n = irnd(...def.yield) + (it.g.fert ? 1 : 0);
  if (!canCarry(A, def.product)) return 'Pockets full';
  invAdd(A, def.product, n); it.g = null;
  stat(A, 'harvests'); ach(c, 'first_harvest'); addXp(c, 12 + n * 3, `Harvested ${n} buds`);
  if (cl.o !== c.p.tok && !c.p.duty) wanted(c, 120, 'Burglary');
  bcast({ t: 'cl', ...claimPub(m.u, cl) });
  ok(c, m, { n, k: def.product }); dirty = true;
};
H.bag = (c, m, A) => {
  const bud = IT[m.k]; if (!bud || !bud.bag) return 'Can\'t bag that';
  const n = Math.min(invN(A, m.k), invN(A, 'baggies'), num(m.n, 1, 50, 1) | 0);
  if (n < 1) return invN(A, 'baggies') < 1 ? 'You need zip baggies' : 'Nothing to bag';
  if (!c.p.inB || !Object.entries(S.claims).some(([u, cl]) => cl.o === c.p.tok && UNITS[u].b === c.p.inB)) return 'Bag it at home';
  invAdd(A, m.k, -n); invAdd(A, 'baggies', -n); invAdd(A, bud.bag, n);
  addXp(c, n * 1.5); ok(c, m, { n }); dirty = true;
};
H.collect = (c, m, A) => {
  const [cl, it] = findPlaced(m); if (!it || !IT[it.k].hash) return 'Not a miner';
  if (!canTouch(c, cl)) return 'Not yours';
  const got = it.btc || 0; if (got <= 0) return 'Nothing mined yet';
  it.btc = 0; A.btc += got; stat(A, 'btc', got); ach(c, 'miner');
  if (cl.o !== c.p.tok && !c.p.duty) wanted(c, 120, 'Burglary');
  addXp(c, 5 + got * S.btc.p / 40, null); ok(c, m, { btc: got }); dirty = true;
};
H.sellbtc = (c, m, A) => {
  if (!(inShop(c, 'bank') || inShop(c, 'electronics'))) return 'Use an exchange terminal';
  const amt = Math.min(A.btc, num(m.n, 0, 1e6, A.btc)); if (amt <= 0) return 'No crypto';
  const usd = Math.floor(amt * S.btc.p * 0.98);
  A.btc -= amt; A.bank += usd; stat(A, 'earned', usd);
  ok(c, m, { usd }); dirty = true; checkBank(c, A);
};

// --- lockpicking and raids
const PICK = new Map();
H.pick_start = (c, m, A) => {
  const cl = S.claims[m.u]; if (!cl) return 'This door isn\'t locked';
  if (cl.o === c.p.tok) return 'It\'s your door';
  const tool = m.tool === 'crowbar' ? 'crowbar' : 'lockpick';
  if (invN(A, tool) < 1) return tool === 'crowbar' ? 'You need a crowbar' : 'You need a lockpick';
  if (!nearUnit(c, m.u, 4)) return 'Get to the door';
  if (inShop(c, 'police')) return 'Not here';
  PICK.set(c.id, { u: m.u, t: now(), tool });
  const oc = byTok(cl.o); if (oc) send(oc, { t: 'alert', k: 'breakin', m: `Someone is breaking into your ${UNITS[m.u].label}!`, u: m.u });
  reply(c, m, null, { secs: tool === 'crowbar' ? 5 : 8 });
};
H.pick_end = (c, m, A) => {
  const P = PICK.get(c.id); PICK.delete(c.id);
  if (!P || P.u !== m.u) return 'Interrupted';
  const need = P.tool === 'crowbar' ? 4600 : 7400;
  if (now() - P.t < need) return 'Too quick';
  const cl = S.claims[m.u]; if (!cl) return 'Door already open';
  if (P.tool === 'lockpick') invAdd(A, 'lockpick', -1);
  wanted(c, 180, 'Breaking and entering');
  if (Math.random() > (P.tool === 'crowbar' ? 0.8 : 0.6)) return 'The lock held';
  cl.open = now() + 90e3; stat(A, 'breakins'); ach(c, 'break_in'); addXp(c, 20);
  bcast({ t: 'cl', ...claimPub(m.u, cl) });
  ok(c, m); dirty = true;
};
H.raid = (c, m) => {   // police with a warrant: the owner is wanted
  if (!c.p.duty) return 'Police only';
  const cl = S.claims[m.u]; if (!cl) return 'Nothing to raid';
  const oc = byTok(cl.o);
  if (!(oc && oc.p.wanted) && !(cl.reported > now() - 10 * 60e3)) return 'No warrant: the owner isn\'t wanted';
  if (!nearUnit(c, m.u, 4)) return 'Get to the door';
  cl.open = now() + 120e3; cl.raid = now() + 120e3;
  if (oc) send(oc, { t: 'alert', k: 'raid', m: 'Police are raiding your place!' });
  bcast({ t: 'cl', ...claimPub(m.u, cl) }); ok(c, m); dirty = true;
};
H.seize = (c, m, A) => {   // police take illegal stuff during a raid (destroyed, paid a bounty)
  const [cl, it] = findPlaced(m); if (!it || !c.p.duty || !(cl.raid > now())) return 'No warrant';
  if (it.k !== 'pot' || !it.g) return 'Nothing illegal there';
  it.g = null; A.cash += 60; addXp(c, 15, 'Seized a plant');
  bcast({ t: 'cl', ...claimPub(m.u, cl) }); ok(c, m); dirty = true;
};

// --- street dealing (NPC buyers are client-side people; the server rolls the outcome)
const DEAL_SEEN = new Map();  // npc id -> time
H.deal = (c, m, A) => {
  const k = m.k; const d = IT[k]; if (!d || !d.street) return 'They want a bag, not that';
  if (invN(A, k) < 1) return 'You have none';
  if (c.p.inB) return 'Deal outside';
  if (c.p.veh) return 'Get out of the car';
  const npc = String(m.npc || '').slice(0, 24); if (!npc) return 'No one there';
  const t = now(); if (t - (c.p.lastDeal || 0) < 4000) return 'Slow down';
  if (DEAL_SEEN.has(npc) && t - DEAL_SEEN.get(npc) < 10 * 60e3) return 'They already bought from someone';
  c.p.lastDeal = t; DEAL_SEEN.set(npc, t);
  // more police online and dealing in daylight raise the snitch odds
  const cops = online().filter(x => x.p.duty).length;
  const day = ((t - S.t0) % DAY_MS) / DAY_MS; const daylight = day > 0.25 && day < 0.75;
  const recent = (c.p.deals || []).filter(x => t - x < 120e3).length;
  let snitch = 0.07 + cops * 0.02 + (daylight ? 0.03 : 0) + recent * 0.015;
  if (Math.random() < 0.18) return reply(c, m, 'Not interested', { mood: 'no' });
  const n = Math.min(invN(A, k), irnd(1, 3));
  const each = irnd(d.street[0], d.street[1]);
  invAdd(A, k, -n); A.cash += n * each; stat(A, 'deals'); stat(A, 'earned', n * each);
  c.p.deals = [...(c.p.deals || []).filter(x => t - x < 120e3), t];
  addXp(c, 6 + n * 3, `Sold ${n} × $${each}`);
  ach(c, 'first_deal'); if ((A.stats.deals || 0) >= 50) ach(c, 'deals_50');
  const snitched = Math.random() < snitch;
  if (snitched) { wanted(c, 150, 'Drug dealing'); for (const [u, cl] of Object.entries(S.claims)) if (cl.o === c.p.tok) cl.reported = t; }
  ok(c, m, { n, each, snitched }); dirty = true;
};

// --- money: bank (safe) vs cash (dropped when you die)
const checkBank = (c, A) => { if (A.bank >= 10000) ach(c, 'bank_10k'); if (A.bank >= 100000) ach(c, 'bank_100k'); };
H.deposit = (c, m, A) => {
  if (!inShop(c, 'bank')) return 'Go to the bank';
  const n = Math.floor(Math.min(A.cash, num(m.n, 0, 1e9, A.cash))); if (n <= 0) return 'No cash';
  A.cash -= n; A.bank += n; checkBank(c, A); ok(c, m); dirty = true;
};
H.withdraw = (c, m, A) => {
  if (!inShop(c, 'bank')) return 'Go to the bank';
  const n = Math.floor(Math.min(A.bank, num(m.n, 0, 1e9, 0))); if (n <= 0) return 'Nothing to withdraw';
  A.bank -= n; A.cash += n; ok(c, m); dirty = true;
};
H.stash = (c, m, A) => {
  if (!inShop(c, 'lockup')) return 'Go to a SafeKeep locker';
  const k = m.k; const n = Math.min(invN(A, k), num(m.n, 1, 999, 1) | 0);
  if (!IT[k] || n < 1 || IT[k].keep) return 'Nothing to store';
  if (Object.keys(A.stash).length >= 40 && !A.stash[k]) return 'Locker full';
  invAdd(A, k, -n); A.stash[k] = (A.stash[k] || 0) + n; ok(c, m); dirty = true;
};
H.unstash = (c, m, A) => {
  if (!inShop(c, 'lockup')) return 'Go to a SafeKeep locker';
  const k = m.k; const n = Math.min(A.stash[k] || 0, num(m.n, 1, 999, 1) | 0);
  if (n < 1) return 'Not in your locker'; if (!canCarry(A, k)) return 'Pockets full';
  A.stash[k] -= n; if (A.stash[k] <= 0) delete A.stash[k]; invAdd(A, k, n); ok(c, m); dirty = true;
};

// --- shops
const BM = { stock: { pistol: 1, revolver: 0, smg: 0, ammo_9: 24, ammo_357: 6 }, t: now() };
setInterval(() => {   // the black market restocks slowly: guns are rare
  BM.stock.ammo_9 = Math.min(40, BM.stock.ammo_9 + irnd(4, 10)); BM.stock.ammo_357 = Math.min(18, BM.stock.ammo_357 + irnd(1, 4));
  if (Math.random() < 0.35) BM.stock.pistol = Math.min(2, BM.stock.pistol + 1);
  if (Math.random() < 0.18) BM.stock.revolver = Math.min(1, BM.stock.revolver + 1);
  if (Math.random() < 0.08) BM.stock.smg = Math.min(1, BM.stock.smg + 1);
}, 20 * 60e3);
const nearDealer = c => CITY.dealers.some(d => Math.hypot(c.p.x - d[0], c.p.z - d[1]) < 6);
H.stock = (c, m) => { reply(c, m, null, { stock: BM.stock }); };
H.buy = (c, m, A) => {
  const k = m.k; const d = IT[k]; if (!d || !d.price) return 'Not for sale';
  const n = Math.max(1, Math.min(num(m.n, 1, 50, 1) | 0, d.stack || 1));
  if (d.shop === 'blackmarket') { if (!nearDealer(c)) return 'Find the dealer'; if ((BM.stock[k] || 0) < n) return 'Out of stock'; }
  else if (!inShop(c, d.shop)) return 'Not sold here';
  if (A.lvl < (d.lvl || 1)) return `Requires level ${d.lvl}`;
  const cost = d.price * n; if (A.cash < cost) return `You need $${cost} in cash`;
  if (!canCarry(A, k)) return 'Pockets full';
  if (d.cat === 'melee' || d.cat === 'gun' || d.cat === 'tool') { if ((A.inv[k] || 0) + n > (d.stack || 1)) return 'You already have one'; }
  A.cash -= cost; invAdd(A, k, n); if (d.shop === 'blackmarket') BM.stock[k] -= n;
  stat(A, 'spent', cost); ok(c, m); dirty = true;
};
H.sell = (c, m, A) => {
  const k = m.k; const d = IT[k]; if (!d || !d.sell) return 'They won\'t buy that';
  if (!inShop(c, 'pawn')) return 'Go to the pawn shop';
  const n = Math.min(invN(A, k), num(m.n, 1, 999, 1) | 0); if (n < 1) return 'You have none';
  if (d.illegal && d.cat === 'drug') return 'Not here, are you crazy?';
  invAdd(A, k, -n); A.cash += d.sell * n; stat(A, 'earned', d.sell * n); ok(c, m, { got: d.sell * n }); dirty = true;
};
H.outfit = (c, m, A) => {
  const o = OUTFITS[m.k]; if (!o) return 'No such outfit';
  if (!A.outfits.includes(m.k)) {
    if (!inShop(c, 'clothing')) return 'Go to Threadline';
    if (A.lvl < (o.lvl || 1)) return `Requires level ${o.lvl}`;
    if (A.cash < o.price) return `You need $${o.price}`;
    A.cash -= o.price; A.outfits.push(m.k);
  }
  A.look.skin = m.k; c.p.look = A.look;
  bcast({ t: 'look', id: c.id, look: A.look }); ok(c, m); dirty = true;
};
H.eat = (c, m, A) => {
  const d = IT[m.k]; if (!d || !d.heal) return 'Not edible';
  if (invN(A, m.k) < 1) return 'You have none';
  invAdd(A, m.k, -1); c.p.hp = Math.min(100, c.p.hp + d.heal); ok(c, m); dirty = true;
};
H.buycar = (c, m, A) => {
  const k = m.k; const d = CARS[k]; if (!d || d.police) return 'Not for sale';
  if (!inShop(c, 'cars', 12)) return 'Go to Calder Motors';
  if (A.cars.includes(k)) return 'You own one already';
  if (A.lvl < (d.lvl || 1)) return `Requires level ${d.lvl}`;
  const pay = A.cash >= d.price ? 'cash' : (A.bank >= d.price ? 'bank' : null);
  if (!pay) return `You need $${d.price}`;
  A[pay] -= d.price; A.cars.push(k); ach(c, 'first_car'); addXp(c, 40); ok(c, m); dirty = true;
};
H.callcar = (c, m, A) => {
  const k = m.k; if (!(A.cars.includes(k) || (k === 'police' && c.p.duty))) return 'Not your car';
  if (now() - (c.p.carCall || 0) < 20000) return 'Wait a moment';
  c.p.carCall = now(); reply(c, m, null, { k });
};

// --- jobs
H.duty = (c, m, A) => {
  if (m.on) {
    if (!inShop(c, 'police')) return 'Report to CPD Precinct 4';
    if (c.p.wanted) return 'Wanted people can\'t serve';
    const job = A.lvl >= CAT.jobs.sergeant.lvl ? 'sergeant' : 'police';
    if (A.lvl < CAT.jobs.police.lvl) return `Police requires level ${CAT.jobs.police.lvl}`;
    c.p.duty = job; c.p.dutyPay = now(); A.inv.baton = 1; A.inv.police_pistol = 1; A.inv.ammo_9 = (A.inv.ammo_9 || 0); A.policeAmmo = 30;
    bcast({ t: 'feed', m: `${A.name} is on duty` });
  } else dutyOff(c);
  ok(c, m); dirty = true;
};
function dutyOff(c, quiet) {
  const A = S.acc[c.p.tok]; c.p.duty = null; delete A.inv.baton; delete A.inv.police_pistol; A.policeAmmo = 0;
  if (!quiet) pushMe(c);
}
H.courier = (c, m, A) => {
  if (A.job && A.job.k === 'courier') {
    // deliver
    const t = A.job; if (Math.hypot(c.p.x - t.to[0], c.p.z - t.to[1]) > 6) return 'Wrong address';
    const pay = irnd(...CAT.jobs.courier.pay) + Math.round(t.dist / 12);
    A.cash += pay; delete A.inv.package; A.job = null; stat(A, 'deliveries'); stat(A, 'earned', pay);
    if (A.stats.deliveries >= 10) ach(c, 'courier_10');
    addXp(c, 14 + t.dist / 25, `Delivered: $${pay}`); ok(c, m, { pay }); dirty = true; return;
  }
  if (!inShop(c, 'jobs')) return 'Pick up work at the City Job Center';
  const pool = CITY.units.filter(u => u.type === 'townhouse' || u.type === 'warehouse');
  const u = pool[irnd(0, pool.length - 1)];
  const dist = Math.hypot(u.wpos[0] - c.p.x, u.wpos[2] - c.p.z);
  A.job = { k: 'courier', to: [u.wpos[0], u.wpos[2]], label: u.label + ' · ' + u.id, dist, t: now() };
  A.inv.package = 1; ok(c, m, { to: A.job.to }); dirty = true;
};

// --- casino (server RNG, real odds)
const SYMS = ['cherry', 'lemon', 'bell', 'bar', 'seven', 'diamond'];
const SW = [32, 26, 18, 12, 4, 8];   // reel weights
const PAY3 = { cherry: 5, lemon: 8, bell: 15, bar: 30, seven: 100, diamond: 50 };
const pickSym = () => { let r = Math.random() * SW.reduce((a, b) => a + b); for (let i = 0; i < SYMS.length; i++) { r -= SW[i]; if (r < 0) return SYMS[i]; } return SYMS[0]; };
const BETS = [5, 10, 25, 50, 100, 250, 500];
H.slot = (c, m, A) => {
  if (!inShop(c, 'casino')) return 'Casino only';
  const bet = BETS.includes(m.bet) ? m.bet : 0; if (!bet) return 'Bad bet';
  if (A.cash < bet) return 'Not enough cash';
  const r = [pickSym(), pickSym(), pickSym()];
  let mult = 0;
  if (r[0] === r[1] && r[1] === r[2]) mult = PAY3[r[0]];
  else if (r.filter(s => s === 'cherry').length === 2) mult = 2;
  else if (r.filter(s => s === 'diamond').length === 2) mult = 3;
  const win = bet * mult; A.cash += win - bet; stat(A, 'gambled', bet);
  if (r.every(s => s === 'seven')) { ach(c, 'jackpot'); bcast({ t: 'feed', m: `${A.name} hit the jackpot: $${win}!` }); }
  if (win - bet >= 1000) ach(c, 'high_roller');
  addXp(c, bet / 25); ok(c, m, { r, win }); dirty = true;
};
const RED = new Set([1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36]);
H.roulette = (c, m, A) => {
  if (!inShop(c, 'casino')) return 'Casino only';
  const bets = Array.isArray(m.bets) ? m.bets.slice(0, 12) : [];
  let total = 0; for (const b of bets) { if (!BETS.includes(b.a)) return 'Bad bet'; total += b.a; }
  if (!total) return 'Place a bet'; if (A.cash < total) return 'Not enough cash';
  const n = irnd(0, 36); let win = 0;
  for (const b of bets) {
    const v = b.v; let hit = false, pay = 0;
    if (b.t === 'n') { hit = n === (v | 0); pay = 36; }
    else if (b.t === 'red') { hit = RED.has(n); pay = 2; } else if (b.t === 'black') { hit = n > 0 && !RED.has(n); pay = 2; }
    else if (b.t === 'even') { hit = n > 0 && n % 2 === 0; pay = 2; } else if (b.t === 'odd') { hit = n % 2 === 1; pay = 2; }
    else if (b.t === 'low') { hit = n >= 1 && n <= 18; pay = 2; } else if (b.t === 'high') { hit = n >= 19; pay = 2; }
    else if (b.t === 'doz') { hit = n > 0 && Math.ceil(n / 12) === (v | 0); pay = 3; }
    if (hit) win += b.a * pay;
  }
  A.cash += win - total; stat(A, 'gambled', total);
  if (win - total >= 1000) ach(c, 'high_roller');
  addXp(c, total / 25); ok(c, m, { n, win }); dirty = true;
};
const BJ = new Map();
const card = () => irnd(1, 13);
const bjVal = h => { let v = 0, aces = 0; for (const x of h) { const p = x === 1 ? 11 : Math.min(10, x); if (x === 1) aces++; v += p; } while (v > 21 && aces) { v -= 10; aces--; } return v; };
H.bj = (c, m, A) => {
  if (!inShop(c, 'casino')) return 'Casino only';
  let g = BJ.get(c.id);
  if (m.a === 'deal') {
    if (g && !g.done) return 'Finish your hand';
    const bet = BETS.includes(m.bet) ? m.bet : 0; if (!bet) return 'Bad bet'; if (A.cash < bet) return 'Not enough cash';
    A.cash -= bet; g = { bet, p: [card(), card()], d: [card(), card()], done: false }; BJ.set(c.id, g);
    if (bjVal(g.p) === 21) return bjEnd(c, m, A, g);
    return ok(c, m, { p: g.p, d: [g.d[0]], v: bjVal(g.p) });
  }
  if (!g || g.done) return 'No hand';
  if (m.a === 'hit') { g.p.push(card()); if (bjVal(g.p) > 21) return bjEnd(c, m, A, g); return ok(c, m, { p: g.p, d: [g.d[0]], v: bjVal(g.p) }); }
  if (m.a === 'double') { if (g.p.length !== 2 || A.cash < g.bet) return 'Can\'t double'; A.cash -= g.bet; g.bet *= 2; g.p.push(card()); return bjEnd(c, m, A, g); }
  if (m.a === 'stand') return bjEnd(c, m, A, g);
};
function bjEnd(c, m, A, g) {
  g.done = true; const pv = bjVal(g.p);
  if (pv <= 21 && !(pv === 21 && g.p.length === 2)) while (bjVal(g.d) < 17) g.d.push(card());
  const dv = bjVal(g.d); let win = 0, res;
  if (pv > 21) res = 'bust';
  else if (pv === 21 && g.p.length === 2 && !(dv === 21 && g.d.length === 2)) { win = Math.floor(g.bet * 2.5); res = 'blackjack'; }
  else if (dv > 21 || pv > dv) { win = g.bet * 2; res = 'win'; }
  else if (pv === dv) { win = g.bet; res = 'push'; } else res = 'lose';
  A.cash += win; stat(A, 'gambled', g.bet); if (win - g.bet >= 1000) ach(c, 'high_roller');
  addXp(c, g.bet / 25); ok(c, m, { p: g.p, d: g.d, v: pv, dv, res, win }); dirty = true;
}

// --- combat, death, loot, arrests
H.hit = (c, m, A) => {
  const t = byId(m.id); if (!t || t === c || t.p.alive === false || t.p.jail) return 'No target';
  const w = IT[m.w]; if (!w || !(w.cat === 'melee' || w.cat === 'gun')) return 'No weapon';
  if (m.w !== 'fists' && invN(A, m.w) < 1) return 'You don\'t have that';
  if (inSafe(c) || inSafe(t)) return 'Safe zone';
  const dist = Math.hypot(c.p.x - t.p.x, c.p.z - t.p.z);
  if (dist > (w.range || 2) + 1.5) return 'Too far';
  const tt = now(); if (tt - (c.p.lastHit || 0) < (w.rate || 0.5) * 900) return 'Too fast';
  c.p.lastHit = tt;
  if (w.cat === 'gun') {
    if (w.police) { if ((A.policeAmmo | 0) < 1) return 'Out of ammo'; A.policeAmmo--; }
    else { if (invN(A, w.ammo) < 1) return 'Out of ammo'; invAdd(A, w.ammo, -1); }
  }
  // police can only hurt wanted people; hurting anyone who isn't wanted makes you wanted
  if (c.p.duty && !t.p.wanted) return 'They aren\'t wanted — you can\'t use force';
  if (!c.p.duty && !t.p.wanted) wanted(c, w.cat === 'gun' ? 300 : 150, w.cat === 'gun' ? 'Shooting' : 'Assault');
  const dmg = Math.round((w.dmg || 10) * (m.head ? 1.6 : 1));
  t.p.hp -= dmg; t.p.hurtAt = tt;
  send(t, { t: 'hurt', by: c.id, dmg, hp: t.p.hp });
  if (t.p.hp <= 0) down(t, c);
  reply(c, m, null, { dmg, hp: Math.max(0, t.p.hp) });
};
function down(t, by) {
  const A = S.acc[t.p.tok];
  if (by && by.p.duty && t.p.wanted) return arrest(t, by);
  t.p.alive = false; t.p.hp = 0;
  // extraction rule: everything you carry (cash and items, except the phone) is dropped in a bag
  const it = {}; for (const [k, n] of Object.entries(A.inv)) if (!IT[k] || !IT[k].keep) { it[k] = n; delete A.inv[k]; }
  const id = rid(6);
  S.drops[id] = { p: [t.p.x, t.p.y, t.p.z], cash: A.cash, it, t: now(), who: A.name };
  A.cash = 0; A.job = null; stat(A, 'deaths');
  bcast({ t: 'drop', id, p: S.drops[id].p });
  bcast({ t: 'died', id: t.id, by: by ? by.id : 0 });
  send(t, { t: 'down', by: by ? by.p.name : null });
  pushMe(t); dirty = true;
}
H.respawn = (c, m) => {
  if (c.p.alive !== false) return 'You are not down';
  const sp = CITY.spawn; c.p.alive = true; c.p.hp = 60; c.p.wanted = null; c.p.tp = true;
  c.p.x = sp[0]; c.p.z = sp[1]; c.p.y = 0.2;
  send(c, { t: 'pos', p: [c.p.x, c.p.y, c.p.z] }); pushMe(c); ok(c, m);
};
H.loot = (c, m, A) => {
  const d = S.drops[m.id]; if (!d) return 'Gone';
  if (Math.hypot(c.p.x - d.p[0], c.p.z - d.p[2]) > 3) return 'Too far';
  A.cash += d.cash; for (const [k, n] of Object.entries(d.it)) invAdd(A, k, n);
  delete S.drops[m.id]; bcast({ t: 'drop', id: m.id, gone: 1 });
  ok(c, m, { cash: d.cash }); dirty = true;
};
H.arrest = (c, m, A) => {
  if (!c.p.duty) return 'Police only';
  const t = byId(m.id); if (!t || !t.p.wanted) return 'They aren\'t wanted';
  if (Math.hypot(c.p.x - t.p.x, c.p.z - t.p.z) > 3) return 'Get closer';
  arrest(t, c); ok(c, m);
};
function arrest(t, cop) {
  const A = S.acc[t.p.tok], C = S.acc[cop.p.tok];
  // illegal items are seized, a fine is taken from cash, time in a cell depends on the crime
  let seized = 0; for (const k of Object.keys(A.inv)) if (IT[k] && IT[k].illegal) { seized += A.inv[k]; delete A.inv[k]; }
  const fine = Math.floor(A.cash * 0.15); A.cash -= fine;
  const secs = 60 + Math.min(180, seized * 6);
  const st = BLD[Object.keys(BLD).find(id => BLD[id].shop === 'police')];
  t.p.jail = now() + secs * 1000; t.p.wanted = null; t.p.hp = Math.max(t.p.hp, 30); t.p.alive = true; t.p.tp = true;
  const jx = st.x, jz = st.z; t.p.x = jx; t.p.z = jz; t.p.y = 0.2;
  send(t, { t: 'jailed', secs, fine, seized, by: cop.p.name });
  stat(A, 'arrested'); ach(t, 'jailbird');
  C.cash += 80 + fine; stat(C, 'arrests'); ach(cop, 'first_arrest'); addXp(cop, 40 + seized * 2, `Arrested ${t.p.name}`);
  bcast({ t: 'feed', m: `${cop.p.name} arrested ${t.p.name}` });
  pushMe(t); pushMe(cop); dirty = true;
}

// --- chat
H.chat = (c, m) => {
  const txt = String(m.m || '').replace(/[\u0000-\u001f]/g, '').trim().slice(0, 140); if (!txt) return 'Say something first';
  const tt = now(); if (tt - (c.p.lastChat || 0) < 900) return 'Slow down'; c.p.lastChat = tt;
  // local chat: 40 m
  bcast({ t: 'chat', id: c.id, n: c.p.name, m: txt }, x => Math.hypot(x.p.x - c.p.x, x.p.z - c.p.z) < 40);
  reply(c, m, null);
};
H.ping = (c, m) => reply(c, m, null, { t0: m.t0 });

export function start() { srv.listen(PORT, '127.0.0.1', () => console.log(`turf server on ${PORT}, ${CITY.units.length} units`)); }
export { S, H, srv };
if (process.argv[1] && process.argv[1].endsWith('server.mjs')) start();
