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
export const PROTO = 4;
const CITY = JSON.parse(fs.readFileSync(path.join(HERE, 'city.json'), 'utf8'));
const CAT = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'game', 'data', 'items.json'), 'utf8'));
// street clutter shared with the client (game/data/clutter.json): skips, bins, bags and boxes are searchable,
// indexed in file order among those kinds
const JUNK_KINDS = new Set(['dumpster', 'wheelie_bin', 'trash_bags', 'boxes']);
let JUNK = [];
try { JUNK = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'game', 'data', 'clutter.json'), 'utf8')).filter(e => JUNK_KINDS.has(e[0])).map(e => [e[0], e[1], e[3]]); } catch (e) { }
const IT = CAT.items, OUTFITS = CAT.outfits, CARS = CAT.cars;
const UNITS = Object.fromEntries(CITY.units.map(u => [u.id, u]));
const BLD = CITY.buildings;
const GRACE_MS = 15 * 60e3, MAXP = 80, DAY_MS = 24 * 60e3;
// tests: dev accounts start rich unless TURF_NEWBIE (play as a new player); TURF_GROWX speeds plants up
const DEV_RICH = !!process.env.TURF_DEV && !process.env.TURF_NEWBIE;
const GROWX = process.env.TURF_DEV ? Math.max(1, +process.env.TURF_GROWX || 1) : 1;
const NAME = /^[A-Za-z0-9_ .'-]{3,16}$/;
const now = () => Date.now();
const rnd = (a, b) => a + Math.random() * (b - a);
const irnd = (a, b) => Math.floor(rnd(a, b + 1));
const num = (v, a, b, d = 0) => (typeof v === 'number' && isFinite(v) ? Math.max(a, Math.min(b, v)) : d);
const rid = n => crypto.randomBytes(n).toString('base64url');
const d2 = (a, b) => Math.hypot(a[0] - b[0], a[2] - b[2]);

// ---------------------------------------------------------------- persistent state
let S = { acc: {}, claims: {}, btc: { p: 3000, h: [] }, t0: now(), drops: {}, stats: { joins: 0 }, gangs: {}, turf: {} };
try { S = { ...S, ...JSON.parse(fs.readFileSync(FILE, 'utf8')) }; } catch (e) { }
S.gangs = S.gangs || {}; S.turf = S.turf || {};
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
  pickpocket: ['Light Fingers', 'Pick a pocket without being noticed', 40],
  contracts: ['Day Shift', 'Finish all three contracts in a day', 120],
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
  getaway: ['Clean Getaway', 'Lose the police after a crime', 80],
  gunsmith: ['Gunsmith', 'Craft a gun at a workbench', 200],
  crew: ['Crew', 'Join or found a gang', 80],
  turf: ['Corner Office', 'Take a block for your gang', 250],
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
  if (req.url.startsWith('/vip/')) return vipHttp(req, res);
  if (req.url === '/seal.pub') { res.writeHead(200, { 'content-type': 'text/plain' }); res.end(SEAL.pub); return; }
  if (req.url === '/crash' && req.method === 'POST') return crashPost(req, res);
  if (req.url === '/crash') {
    res.writeHead(200, { 'content-type': 'application/json', 'cache-control': 'no-store' });
    res.end(JSON.stringify(CRASH.slice(-15).reverse(), null, 1));
    return;
  }
  if (req.url === '/perf') {   // how the game runs on players' phones (anonymous: device, frame rate, slow places)
    res.writeHead(200, { 'content-type': 'application/json', 'access-control-allow-origin': '*', 'cache-control': 'no-store' });
    res.end(JSON.stringify(perfSummary(), null, 1));
    return;
  }
  if (req.url.startsWith('/admin/vip') && process.env.TURF_ADMIN_KEY) {
    const q = new URL(req.url, 'http://x').searchParams;
    const keyOk = q.get('key') && crypto.timingSafeEqual(crypto.createHash('sha256').update(q.get('key')).digest(), crypto.createHash('sha256').update(process.env.TURF_ADMIN_KEY).digest());
    const A = keyOk && Object.values(S.acc).find(a => a.name.toLowerCase() === String(q.get('name') || '').toLowerCase());
    if (!A) { res.writeHead(keyOk ? 404 : 403); res.end(); return; }
    const days = Math.max(-3650, Math.min(3650, Number(q.get('days')) || 30));
    A.vip = Math.max(now(), A.vip || 0) + days * 864e5; dirty = true;
    const c = byTok(Object.keys(S.acc).find(k => S.acc[k] === A)); if (c) { send(c, { t: 'toast', k: 'good', m: 'VIP activated' }); pushMe(c); }
    res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify({ ok: true, name: A.name, vip: A.vip })); return;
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
  if (A) { A.last = now(); A.pos = [p.x, p.y, p.z]; A.hp = p.hp; if (p.wanted) A.wanted = { left: Math.max(0, p.wanted.until - now()), why: p.wanted.why, lvl: p.wanted.lvl || 1 }; else delete A.wanted; dirty = true; }
  for (const [u, cl] of Object.entries(S.claims)) if (cl.o === p.tok) cl.off = now();
  if (p.duty) A && dutyOff(c, true);
  bcast({ t: 'left', id: c.id });
};

// ---------------------------------------------------------------- helpers
const meMsg = c => {
  const p = c.p, A = S.acc[p.tok];
  return { t: 'me', cash: A.cash, bank: A.bank, btc: +A.btc.toFixed(6), xp: A.xp, lvl: A.lvl, inv: A.inv, stash: A.stash, cars: A.cars, outfits: A.outfits, look: A.look, wd: A.wd || {}, vip: vipOn(A) ? A.vip : 0, vipPay: PAY.on ? { price: PAY.label, days: VIP_DAYS } : null, crewBlocks: crewBlocks(A),
    ach: Object.keys(A.ach), name: A.name, hp: p.hp, wanted: p.wanted ? { left: Math.round((p.wanted.until - now()) / 1000), why: p.wanted.why, lvl: p.wanted.lvl || 1 } : null, pol: polPub(p),
    duty: !!p.duty, jail: p.jail ? Math.round((p.jail - now()) / 1000) : 0, job: A.job || null, stats: A.stats, daily: contractPub(A),
    gang: A.gang && S.gangs[A.gang] ? { id: A.gang, rank: S.gangs[A.gang].m[p.tok] || 'member' } : null };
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
const stat = (A, k, n = 1) => { A.stats[k] = (A.stats[k] || 0) + n; contractTick(A, k); };

// --- daily contracts: three tasks a day (progress = a stats counter since the task was handed out)
const CONTRACTS = [
  { k: 'deliveries', t: 'Deliver %n packages', n: [2, 3], pay: 60, lvl: 1 },
  { k: 'searches', t: 'Search %n bins, skips or bags', n: [5, 8], pay: 14, lvl: 1 },
  { k: 'bags', t: 'Sell %n bags on the street', n: [4, 8], pay: 22, lvl: 1 },
  { k: 'harvests', t: 'Harvest %n plants', n: [1, 3], pay: 70, lvl: 1 },
  { k: 'pickpockets', t: 'Pick %n pockets', n: [2, 4], pay: 30, lvl: 1 },
  { k: 'banked', t: 'Put $%n in the bank', n: [300, 800], pay: 0.15, lvl: 1 },
  { k: 'bets', t: 'Play %n rounds at the casino', n: [5, 10], pay: 8, lvl: 2 },
  { k: 'escapes', t: 'Lose the police after a crime', n: [1, 1], pay: 90, lvl: 2 },
  { k: 'crafted', t: 'Craft %n things at a workbench', n: [1, 2], pay: 90, lvl: 3 },
  { k: 'blocks', t: 'Help your crew take a block', n: [1, 1], pay: 300, lvl: 5, crew: true },
];
const today = () => new Date().toISOString().slice(0, 10);
const contractsFor = A => {
  if (A.daily && A.daily.d === today()) return A.daily;
  const pool = CONTRACTS.filter(x => (A.lvl || 1) >= x.lvl && (!x.crew || A.gang)).sort(() => Math.random() - 0.5).slice(0, 3);
  const k = 1 + 0.08 * ((A.lvl || 1) - 1);
  A.daily = { d: today(), all: false, list: pool.map(x => {
    let n = irnd(x.n[0], x.n[1]); if (x.k === 'banked') n = Math.round(n / 50) * 50;
    const t = n === 1 ? x.t.replace(/(package|plant|bag|pocket|thing|round)s\b/, '$1') : x.t;
    return { k: x.k, t: t.replace('%n', n), n, base: (A.stats || {})[x.k] || 0, pay: Math.round(x.pay * n * k / 5) * 5, xp: Math.round(40 + 6 * (A.lvl || 1)), done: false };
  }) };
  dirty = true;
  return A.daily;
};
const contractPub = A => { const D = contractsFor(A); return { d: D.d, list: D.list.map(x => ({ k: x.k, t: x.t, n: x.n, have: Math.min(x.n, ((A.stats || {})[x.k] || 0) - x.base), pay: x.pay, done: x.done })) }; };
function contractTick(A, key) {
  if (!A.daily || A.daily.d !== today()) return;
  for (const x of A.daily.list) {
    if (x.done || x.k !== key || ((A.stats || {})[key] || 0) - x.base < x.n) continue;
    x.done = true; A.cash += x.pay;
    const c = online().find(o => S.acc[o.p.tok] === A);
    if (c) { send(c, { t: 'contract', m: x.t, pay: x.pay }); addXp(c, x.xp, 'Contract done'); } else A.xp += x.xp;
    if (!A.daily.all && A.daily.list.every(y => y.done)) {
      A.daily.all = true; A.cash += 150;
      if (c) { send(c, { t: 'contract', m: 'All of today\'s contracts', pay: 150, all: true }); ach(c, 'contracts'); }
    }
    dirty = true;
  }
}
const wanted = (c, secs, why) => {
  const p = c.p; const until = now() + secs * 1000;
  const lvl = Math.max(HEAT[why] || 2, p.wanted ? p.wanted.lvl || 1 : 1);
  p.wanted = { until: Math.max(until, p.wanted ? p.wanted.until : 0), why, lvl };
  send(c, { t: 'toast', k: 'wanted', m: `WANTED — ${why}` });
  for (const pc of online()) if (pc.p.duty) send(pc, { t: 'alert', k: 'crime', id: c.id, name: p.name, why, pos: [Math.round(p.x), Math.round(p.z)] });
  dispatch(c);
  pushMe(c);
};

// ---------------------------------------------------------------- city police (NPC officers)
// With no player cops on duty, a wanted player gets a patrol car sent after them. The chased player's phone runs
// the officers (like pedestrians and traffic) and reports what happens; the server decides when they come, how
// hard they hit and what getting caught costs. Being seen keeps you wanted; losing them ends it soon after.
const HEAT = { Pickpocketing: 1, mugging: 1, Burglary: 2, 'Breaking and entering': 2, 'Drug dealing': 2, Assault: 2, Shooting: 3, 'Assaulting an officer': 3 };
const RESPONSE = { downtown: 8, midtown: 12, residential: 16, industrial: 21 };   // seconds before the first car turns up
const dutyOnline = () => online().some(x => x.p.duty);
const districtAt = (x, z) => {
  let best = null, bd = 1e9;
  for (const b of CITY.blocks) { const d = Math.hypot(x - (b.rect[0] + b.rect[2]) / 2, z - (b.rect[1] + b.rect[3]) / 2); if (d < bd) { bd = d; best = b; } }
  return best ? best.district : 'midtown';
};
const polPub = p => p.pol ? { lvl: p.pol.lvl, eta: Math.max(0, Math.round((p.pol.at - now()) / 1000)), lost: p.pol.lost ? 1 : 0, n: p.pol.n } : null;
function dispatch(c) {
  const p = c.p; if (!p.wanted || p.jail || p.alive === false || dutyOnline()) return;
  const lvl = p.wanted.lvl || 1;
  if (p.pol && !p.pol.lost) { if (lvl > p.pol.lvl) { p.pol.lvl = lvl; pushMe(c); } return; }
  const eta = RESPONSE[districtAt(p.x, p.z)] || 14;
  p.polN = (p.polN || 0) + 1;
  p.pol = { lvl, t0: now(), at: now() + eta * 1000, seen: now(), lost: 0, n: p.polN };
  pushMe(c);
}
const COPS = 'Port Calder PD';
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
    return [c.id, +p.x.toFixed(2), +p.y.toFixed(2), +p.z.toFixed(2), +p.yaw.toFixed(2), p.an | 0, fl, p.held || '', p.veh || null, gangOf(c) || ''];
  });
  if (rows.length) bcast({ t: 's', p: rows });
}, 1000 / POS_HZ);

setInterval(() => {   // world tick (1 s)
  const t = now();
  // wanted and jail timers, police pay
  for (const c of online()) {
    const p = c.p, A = S.acc[p.tok];
    if (p.wanted && t > p.wanted.until) { p.wanted = null; p.pol = null; send(c, { t: 'toast', k: 'ok', m: 'You are no longer wanted' }); pushMe(c); }
    // hiding indoors while officers wait outside: the clock stops (they give up after a while and say so)
    if (p.wanted && p.pol && !p.pol.lost && p.inB && t - p.pol.seen < 45000) p.wanted.until += 1000;
    // wanted with nobody coming (a player cop went off duty, or you reconnected): send a car now
    if (p.wanted && !p.pol && !p.jail && p.alive !== false) dispatch(c);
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
          g.prog = Math.min(1, g.prog + GROWX * (lamp ? 1.35 : 1) / def.time);
          g.water = Math.max(0, g.water - GROWX / 300);
          if (g.water <= 0 && g.prog < 1 && owner) send(owner, { t: 'toast', k: 'bad', m: `Your ${IT[g.seed].name.replace(' Seeds', '')} is dry — water it to keep it growing` });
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
  if (m.t === 'perf' || m.t === 'npcp') return f(c, m, S.acc[c.p.tok]);
  if (c.p.jail && !['chat', 'ping', 'dev_wanted'].includes(m.t)) return reply(c, m, 'You are in jail');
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
    A = S.acc[tok] = { name, ph: hashPass(pass), look, wd: {}, cash: DEV_RICH ? 60000 : 400, bank: 0, btc: 0, xp: DEV_RICH ? 20000 : 0, lvl: DEV_RICH ? 20 : 1, inv: { phone: 1, watering_can: 1 }, stash: {}, cars: [], outfits: [look.skin], ach: {}, stats: {}, created: now(), last: now() };
    S.stats.joins++;
  }
  if (byTok(tok)) { send(c, { t: 'err', e: 'dup', m: 'This character is already online' }); return; }
  migrateLook(A); A.wd = A.wd || {};
  if (A.gang && !S.gangs[A.gang]) delete A.gang;
  A.look = cleanLook(A.look, (k, id) => usable(A, k, id));
  const sp = CITY.spawn || [0, 0];
  const pos = A.pos && !A.dead ? A.pos : [sp[0] + rnd(-2, 2), 0.2, sp[1] + rnd(-2, 2)];
  c.p = { tok, name: A.name, look: A.look, x: pos[0], y: pos[1], z: pos[2], yaw: 0, an: 0, hp: A.hp > 0 ? A.hp : 100, alive: true,
    wanted: A.wanted && A.wanted.left > 0 ? { until: now() + A.wanted.left, why: A.wanted.why, lvl: A.wanted.lvl || 1 } : null, jail: 0, duty: null, held: '', lastMove: now(), inB: null };
  for (const cl of Object.values(S.claims)) if (cl.o === tok) cl.off = null;
  A.last = now(); dirty = true;
  if (A.gang && !S.gangs[A.gang]) delete A.gang;
  const players = online().filter(x => x !== c).map(x => ({ id: x.id, name: x.p.name, look: x.p.look }));
  send(c, { t: 'ok', id: c.id, tok, pos, players, claims: Object.entries(S.claims).map(([u, cl]) => claimPub(u, cl)),
    btc: Math.round(S.btc.p), btch: S.btc.h, day: { t0: S.t0, len: DAY_MS, now: now() },
    drops: Object.entries(S.drops).map(([id, d]) => ({ id, p: d.p })), xpTable: Array.from({ length: 51 }, (_, i) => xpFor(i)),
    gangs: Object.values(S.gangs).map(gangPub), turf: turfList() });
  pushMe(c);
  bcast({ t: 'join', id: c.id, name: A.name, look: A.look }, x => x !== c);
}
const hashPass = p => { const salt = crypto.randomBytes(12).toString('base64url'); return salt + '$' + crypto.scryptSync(p, salt, 32).toString('base64url'); };
const checkPass = (p, h) => { const [salt, v] = String(h).split('$'); if (!salt || !v) return false; const a = crypto.scryptSync(p, salt, 32); const b = Buffer.from(v, 'base64url'); return a.length === b.length && crypto.timingSafeEqual(a, b); };
// ---------------------------------------------------------------- wardrobe (look v2: body, skin, hair, worn items + paints)
const WEAR = CAT.wear || {}, PAINT = CAT.paints || {}, HAIR = CAT.hair || {}, HAIRC = CAT.hair_colors || {}, TONES = CAT.skin_tones || ['#c08460'];
const SLOTS = ['top', 'legs', 'feet', 'head', 'face', 'neck', 'hands'];
const KINDS = { w: WEAR, p: PAINT, h: HAIR, c: HAIRC };
const VIP_PRICE = 25000, VIP_DAYS = 30;
const vipOn = A => (A.vip || 0) > now();
const isFreeDef = d => !d.price && !d.lvl && !d.ach && !d.vip && !d.crew && !d.turf;
const owns = (A, kind, id) => {
  const d = (KINDS[kind] || {})[id]; if (!d) return false;
  if (d.vip) return vipOn(A);
  return isFreeDef(d) || !!(A.wd && A.wd[kind + ':' + id]);
};
// what the player may wear right now (crew colours only while in a crew)
const usable = (A, kind, id) => owns(A, kind, id) && !(kind === 'p' && (PAINT[id] || {}).crew && !(A.gang && S.gangs[A.gang]));
const defaultLook = (b = 'm') => ({ v: 2, b, sk: 3, hr: b === 'm' ? 'buzz' : 'long', hc: 'darkbrown', bd: 0,
  w: { top: ['tee', 'white'], legs: ['jeans', 'denim'], feet: ['sneakers', 'white'] }, skin: b === 'f' ? 'humanFemaleA' : 'humanMaleA' });
const crewBlocks = A => A.gang ? Object.values(S.turf).filter(t => t.g === A.gang).length : 0;
// clean a look sent by a client or loaded from disk; may(kind, id) says what this account can use
const cleanLook = (l, may = (k, id) => isFreeDef((KINDS[k] || {})[id] || { vip: 1 })) => {
  const L = l && typeof l === 'object' ? l : {};
  const o = defaultLook(L.b === 'f' ? 'f' : 'm');
  o.sk = Math.max(0, Math.min(TONES.length - 1, num(L.sk, 0, TONES.length - 1, 3) | 0));
  if (typeof L.hr === 'string' && HAIR[L.hr] && may('h', L.hr)) o.hr = L.hr;
  if (typeof L.hc === 'string' && HAIRC[L.hc] && may('c', L.hc)) o.hc = L.hc;
  o.bd = o.b === 'm' && L.bd ? 1 : 0;
  const w = L.w && typeof L.w === 'object' ? L.w : {};
  for (const slot of SLOTS) {
    const e = w[slot];
    if (!Array.isArray(e) || !e.length || e[0] === '' || e[0] === null) {
      if (e === null || (Array.isArray(e) && (e[0] === '' || e[0] === null))) delete o.w[slot];   // taken off
      continue;
    }
    const item = String(e[0]), paint = String(e[1] || 'black');
    const d = WEAR[item];
    if (!d || d.slot !== slot || !may('w', item)) continue;
    o.w[slot] = [item, PAINT[paint] && may('p', paint) ? paint : 'black'];
  }
  if (!o.w.legs) o.w.legs = ['jeans', 'denim'];                       // never walk around in underwear
  if (o.b === 'f' && !o.w.top) o.w.top = ['tee', 'white'];
  return o;
};
// old saves: a Kenney skin name -> a v2 look; paid outfits are refunded once
const migrateLook = A => {
  if (A.look && A.look.v === 2) return;
  const old = A.look && A.look.skin || 'humanMaleA';
  A.look = defaultLook(OUTFITS[old] && OUTFITS[old].sex === 'f' ? 'f' : 'm');
  A.wd = A.wd || {};
  if (!A.refunded) {
    const back = (A.outfits || []).reduce((s, k) => s + ((OUTFITS[k] || {}).price || 0), 0);
    if (back > 0) A.bank += back;
    A.refunded = back || 1;
  }
};
const lockWhy = (A, d) => {
  if (d.vip) return 'VIP only';
  if (d.lvl && A.lvl < d.lvl) return `Requires level ${d.lvl}`;
  if (d.ach && !A.ach[d.ach]) return `Unlock it: ${(ACH[d.ach] || ['an achievement'])[0]}`;
  if (d.crew && !(A.gang && S.gangs[A.gang])) return 'Join a crew first';
  if (d.turf && crewBlocks(A) < d.turf) return `Your crew must hold ${d.turf} blocks`;
  return '';
};
// a look change goes to everyone
const setLook = (c, A, L) => { A.look = L; c.p.look = L; bcast({ t: 'look', id: c.id, look: L }); dirty = true; };
const relook = c => {
  const A = S.acc[c.p.tok]; const L = cleanLook(A.look, (k, id) => usable(A, k, id));
  if (JSON.stringify(L) !== JSON.stringify(A.look)) setLook(c, A, L);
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
const PICK_SECS = { lockpick: 8, crowbar: 5, fire_axe: 4, sledgehammer: 3 };
const PICK_ODDS = { lockpick: 0.6, crowbar: 0.8, fire_axe: 0.9, sledgehammer: 0.95 };
H.pick_start = (c, m, A) => {
  const cl = S.claims[m.u]; if (!cl) return 'This door isn\'t locked';
  if (cl.o === c.p.tok) return 'It\'s your door';
  // heavy tools (fire axe, sledgehammer) smash the door; a crowbar pries it; a lockpick is slow but quieter
  const tool = (m.tool && IT[m.tool] && IT[m.tool].breach) ? m.tool : (m.tool === 'crowbar' ? 'crowbar' : 'lockpick');
  if (invN(A, tool) < 1) return tool === 'lockpick' ? 'You need a lockpick' : `You need a ${IT[tool].name.toLowerCase()}`;
  if (!nearUnit(c, m.u, 4)) return 'Get to the door';
  if (inShop(c, 'police')) return 'Not here';
  PICK.set(c.id, { u: m.u, t: now(), tool });
  const oc = byTok(cl.o); if (oc) send(oc, { t: 'alert', k: 'breakin', m: `Someone is breaking into your ${UNITS[m.u].label}!`, u: m.u });
  reply(c, m, null, { secs: PICK_SECS[tool] || 8 });
};
H.pick_end = (c, m, A) => {
  const P = PICK.get(c.id); PICK.delete(c.id);
  if (!P || P.u !== m.u) return 'Interrupted';
  const need = (PICK_SECS[P.tool] || 8) * 1000 - 600;
  if (now() - P.t < need) return 'Too quick';
  const cl = S.claims[m.u]; if (!cl) return 'Door already open';
  if (P.tool === 'lockpick') invAdd(A, 'lockpick', -1);
  wanted(c, 180, 'Breaking and entering');
  if (Math.random() > (PICK_ODDS[P.tool] || 0.6)) return 'The lock held';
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
  let each = irnd(d.street[0], d.street[1]);
  const blk = blockAt(c.p.x, c.p.z); const onTurf = blk && gangOf(c) && S.turf[blk.id] && S.turf[blk.id].g === gangOf(c);
  if (onTurf) each = Math.round(each * 1.15);      // your crew's corner: customers pay more
  invAdd(A, k, -n); A.cash += n * each; stat(A, 'deals'); stat(A, 'bags', n); stat(A, 'earned', n * each);
  c.p.deals = [...(c.p.deals || []).filter(x => t - x < 120e3), t];
  addXp(c, 6 + n * 3, `Sold ${n} × $${each}`);
  ach(c, 'first_deal'); if ((A.stats.deals || 0) >= 50) ach(c, 'deals_50');
  const snitched = Math.random() < snitch;
  if (snitched) { wanted(c, 150, 'Drug dealing'); for (const [u, cl] of Object.entries(S.claims)) if (cl.o === c.p.tok) cl.reported = t; }
  ok(c, m, { n, each, snitched, turf: !!onTurf }); dirty = true;
};

// --- money: bank (safe) vs cash (dropped when you die)
const checkBank = (c, A) => { if (A.bank >= 10000) ach(c, 'bank_10k'); if (A.bank >= 100000) ach(c, 'bank_100k'); };
H.deposit = (c, m, A) => {
  if (!inShop(c, 'bank')) return 'Go to the bank';
  const n = Math.floor(Math.min(A.cash, num(m.n, 0, 1e9, A.cash))); if (n <= 0) return 'No cash';
  A.cash -= n; A.bank += n; stat(A, 'banked', n); checkBank(c, A); ok(c, m); dirty = true;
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
const BM = { stock: { pistol: 1, revolver: 0, smg: 0, ammo_9: 24, ammo_357: 6, shells: 12, knuckles: 2, switchblade: 1, spring_kit: 2, bp_zip: 0 }, t: now() };
setInterval(() => {   // the black market restocks slowly: guns are rare
  BM.stock.ammo_9 = Math.min(40, BM.stock.ammo_9 + irnd(4, 10)); BM.stock.ammo_357 = Math.min(18, BM.stock.ammo_357 + irnd(1, 4));
  if (Math.random() < 0.35) BM.stock.pistol = Math.min(2, BM.stock.pistol + 1);
  if (Math.random() < 0.18) BM.stock.revolver = Math.min(1, BM.stock.revolver + 1);
  if (Math.random() < 0.08) BM.stock.smg = Math.min(1, BM.stock.smg + 1);
  BM.stock.shells = Math.min(24, BM.stock.shells + irnd(2, 6));
  BM.stock.knuckles = Math.min(3, BM.stock.knuckles + (Math.random() < 0.5 ? 1 : 0));
  BM.stock.switchblade = Math.min(2, BM.stock.switchblade + (Math.random() < 0.4 ? 1 : 0));
  if (Math.random() < 0.3) BM.stock.spring_kit = Math.min(3, BM.stock.spring_kit + 1);
  if (Math.random() < 0.06) BM.stock.bp_zip = 1;     // a blueprint shows up now and then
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
// pickpocketing: crouched behind a pedestrian; quieter than mugging, smaller take, they may notice
const PICKED = new Map();
H.pickpocket = (c, m, A) => {
  const p = c.p; if (p.jail || p.alive === false) return 'Not now';
  if (p.veh) return 'Get out of the car';
  if (typeof m.npc !== 'string' || !m.npc || m.npc.length > 40) return 'Nobody there';
  const t = now(); if (t - (p.lastPick || 0) < 6000) return 'Easy, wait a moment';
  if (PICKED.has(m.npc) && t - PICKED.get(m.npc) < 15 * 60e3) return 'Their pockets are empty';
  p.lastPick = t; PICKED.set(m.npc, t);
  if (PICKED.size > 5000) for (const [k, v] of PICKED) if (t - v > 15 * 60e3) PICKED.delete(k);
  const day = ((t - S.t0) % DAY_MS) / DAY_MS; const night = !(day > 0.25 && day < 0.75);
  if (Math.random() > (night ? 0.8 : 0.68)) { wanted(c, 60, 'Pickpocketing'); addXp(c, 2); pushMe(c); return ok(c, m, { caught: true }); }
  const cash = irnd(6, 38); A.cash += cash; const got = {};
  const r = Math.random();
  if (r < 0.04) got.watch = 1; else if (r < 0.1) got.lockpick = 1; else if (r < 0.18) got.broken_phone = 1;
  for (const [k, n] of Object.entries(got)) if (canCarry(A, k)) invAdd(A, k, n); else delete got[k];
  stat(A, 'pickpockets'); stat(A, 'earned', cash); addXp(c, 6, 'Lifted a wallet'); ach(c, 'pickpocket');
  ok(c, m, { cash, got }); dirty = true;
};
// knocked-out pedestrian: the client asks, the server decides how much (and whether someone saw it)
H.mug = (c, m, A) => {
  const p = c.p; if (p.jail || p.alive === false) return 'Not now';
  if (typeof m.npc !== 'string' || m.npc.length > 40) return 'Nobody there';
  if ((p.lastMug || 0) > now() - 20000) return 'Lie low a moment';
  p.lastMug = now();
  const got = 8 + Math.floor(Math.random() * 53);
  A.cash += got; stat(A, 'mugged', got);
  if (Math.random() < 0.4) wanted(c, 60, 'mugging');
  ok(c, m, { got }); dirty = true;
};
H.outfit = () => 'Update TURF to change clothes';
// buy a wardrobe entry: k = "w:hoodie" | "p:camo" | "h:buns" | "c:dye_red"
H.wd_buy = (c, m, A) => {
  const [kind, id] = String(m.k || '').split(':'); const d = (KINDS[kind] || {})[id];
  if (!d) return 'Unknown item';
  if (owns(A, kind, id)) return 'Already yours';
  if (!inShop(c, 'clothing')) return 'Buy it at Threadline';
  const why = lockWhy(A, d); if (why) return why;
  const price = d.price | 0; if (A.cash < price) return `You need $${price}`;
  A.cash -= price; A.wd[kind + ':' + id] = now(); stat(A, 'spent_clothes', price);
  ok(c, m); dirty = true;
};
// wear a look: anything you own, anywhere
H.look = (c, m, A) => {
  if (!m.look || typeof m.look !== 'object') return 'Bad look';
  const L = cleanLook(m.look, (k, id) => usable(A, k, id));
  setLook(c, A, L); ok(c, m, { look: L });
};
// real-money VIP: a one-time link to the checkout page (opened in the phone's browser)
H.vip_link = (c, m, A) => {
  if (!PAY.on) return 'Coming soon';
  if (!A.pid) { A.pid = rid(9); dirty = true; }
  const t = rid(18); BUY.set(t, { pid: A.pid, exp: now() + 30 * 60e3 });
  for (const [k, v] of BUY) if (v.exp < now()) BUY.delete(k);
  ok(c, m, { url: `${PUBLIC_URL}/vip/pay?t=${t}` });
};
H.vip_buy = (c, m, A) => {
  if (!inShop(c, 'clothing')) return 'Get VIP at Threadline';
  if (A.cash < VIP_PRICE) return `VIP costs $${VIP_PRICE}`;
  A.cash -= VIP_PRICE; A.vip = Math.max(now(), A.vip || 0) + VIP_DAYS * 864e5;
  ok(c, m, { vip: A.vip }); dirty = true;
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
  const win = bet * mult; A.cash += win - bet; stat(A, 'gambled', bet); stat(A, 'bets');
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
  A.cash += win - total; stat(A, 'gambled', total); stat(A, 'bets');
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
  A.cash += win; stat(A, 'gambled', g.bet); stat(A, 'bets'); if (win - g.bet >= 1000) ach(c, 'high_roller');
  addXp(c, g.bet / 25); ok(c, m, { p: g.p, d: g.d, v: pv, dv, res, win }); dirty = true;
}

// --- gangs and turf: crews hold city blocks by standing their ground in them
const GANG_COLS = 8, GANG_MAX = 12, GANG_COST = 1500;
const gangOf = c => { const A = S.acc[c.p.tok]; return A && A.gang && S.gangs[A.gang] ? A.gang : null; };
const gangPub = g => ({ id: g.id, name: g.name, tag: g.tag, col: g.col, n: Object.keys(g.m).length, blocks: Object.values(S.turf).filter(t => t.g === g.id).length });
const turfList = () => CITY.blocks.map(b => { const T = S.turf[b.id] || {}; return { b: b.id, g: T.g || null, p: Math.round(T.p || 0), cap: T.cap || null, c: Math.round(T.c || 0) }; });
const blockAt = (x, z) => CITY.blocks.find(b => x >= b.rect[0] && x <= b.rect[2] && z >= b.rect[1] && z <= b.rect[3]) || null;
const gangSend = (gid, o) => { for (const pc of online()) if (gangOf(pc) === gid) send(pc, o); };
const gangInfo = g => ({ ...gangPub(g), bank: g.bank | 0, boss: (S.acc[g.boss] || {}).name || '?',
  members: Object.entries(g.m).map(([tok, rank]) => ({ name: (S.acc[tok] || {}).name || '?', rank, on: !!byTok(tok), lvl: (S.acc[tok] || {}).lvl || 1 })) });
const GINV = new Map();   // invited tok -> { g, until }
const TAG = /^[A-Z0-9]{2,4}$/;
const gangBcast = g => bcast({ t: 'gang', g: g ? gangPub(g) : null });
H.gang_create = (c, m, A) => {
  if (gangOf(c)) return 'You are already in a crew';
  if (A.lvl < 5) return 'Requires level 5';
  const name = String(m.name || '').trim().replace(/\s+/g, ' '), tag = String(m.tag || '').trim().toUpperCase();
  if (!/^[A-Za-z0-9 '&.-]{3,20}$/.test(name)) return 'Crew name: 3-20 letters or numbers';
  if (!TAG.test(tag)) return 'Tag: 2-4 letters or numbers';
  if (Object.values(S.gangs).some(g => g.tag === tag || g.name.toLowerCase() === name.toLowerCase())) return 'That name or tag is taken';
  if (A.cash < GANG_COST) return `Founding a crew costs $${GANG_COST} in cash`;
  A.cash -= GANG_COST;
  const id = 'g' + rid(5);
  S.gangs[id] = { id, name, tag, col: num(m.col, 0, GANG_COLS - 1, 0) | 0, boss: c.p.tok, m: { [c.p.tok]: 'boss' }, bank: 0, t: now() };
  A.gang = id; ach(c, 'crew'); addXp(c, 40, 'Founded ' + name);
  gangBcast(S.gangs[id]); bcast({ t: 'feed', m: `${A.name} founded the crew ${name} [${tag}]` });
  ok(c, m, { g: gangInfo(S.gangs[id]) }); dirty = true;
};
H.gang_info = (c, m, A) => {
  const g = S.gangs[gangOf(c)];
  reply(c, m, null, { g: g ? gangInfo(g) : null, gangs: Object.values(S.gangs).map(gangPub), turf: turfList(), inv: (GINV.get(c.p.tok) && GINV.get(c.p.tok).until > now() && S.gangs[GINV.get(c.p.tok).g]) ? gangPub(S.gangs[GINV.get(c.p.tok).g]) : null });
};
H.gang_invite = (c, m, A) => {
  const g = S.gangs[gangOf(c)]; if (!g) return 'You are not in a crew';
  if (!['boss', 'lt'].includes(g.m[c.p.tok])) return 'Only the boss and lieutenants invite';
  if (Object.keys(g.m).length >= GANG_MAX) return `A crew holds ${GANG_MAX} people`;
  const t = byId(m.id) || online().find(x => x.p.name.toLowerCase() === String(m.name || '').toLowerCase());
  if (!t || t === c) return 'They are not online';
  if (gangOf(t)) return 'They are already in a crew';
  if (S.acc[t.p.tok].lvl < 2) return 'They need level 2';
  GINV.set(t.p.tok, { g: g.id, until: now() + 5 * 60e3 });
  send(t, { t: 'ginv', g: gangPub(g), from: c.p.name });
  ok(c, m);
};
H.gang_join = (c, m, A) => {
  if (gangOf(c)) return 'You are already in a crew';
  const iv = GINV.get(c.p.tok); if (!iv || iv.until < now() || iv.g !== m.g) return 'The invite expired';
  const g = S.gangs[iv.g]; if (!g) return 'That crew is gone';
  if (Object.keys(g.m).length >= GANG_MAX) return 'The crew is full';
  GINV.delete(c.p.tok);
  g.m[c.p.tok] = 'member'; A.gang = g.id; ach(c, 'crew');
  gangSend(g.id, { t: 'gchat', n: '', m: `${A.name} joined the crew` });
  gangBcast(g); ok(c, m, { g: gangInfo(g) }); dirty = true;
};
const leaveGang = (tok) => {
  const A = S.acc[tok]; const g = A && S.gangs[A.gang]; if (!g) return;
  delete g.m[tok]; delete A.gang;
  const rest = Object.keys(g.m);
  if (!rest.length) {   // last one out: the crew is gone, its turf is free
    for (const t of Object.values(S.turf)) { if (t.g === g.id) { t.g = null; t.p = 0; } if (t.cap === g.id) { t.cap = null; t.c = 0; } }
    delete S.gangs[g.id]; bcast({ t: 'gang', del: g.id }); bcast({ t: 'turfall', turf: turfList() });
  } else {
    if (g.boss === tok) { g.boss = rest.find(k => g.m[k] === 'lt') || rest[0]; g.m[g.boss] = 'boss'; }
    gangSend(g.id, { t: 'gchat', n: '', m: `${A.name} left the crew` });
    gangBcast(g);
  }
  dirty = true;
};
H.gang_leave = (c, m) => { if (!gangOf(c)) return 'You are not in a crew'; leaveGang(c.p.tok); relook(c); ok(c, m); };
const memberTok = (g, name) => Object.keys(g.m).find(k => (S.acc[k] || {}).name && S.acc[k].name.toLowerCase() === String(name || '').toLowerCase());
H.gang_kick = (c, m) => {
  const g = S.gangs[gangOf(c)]; if (!g) return 'You are not in a crew';
  const tok = memberTok(g, m.name); if (!tok || tok === c.p.tok) return 'Not in your crew';
  const me = g.m[c.p.tok], them = g.m[tok];
  if (!(me === 'boss' || (me === 'lt' && them === 'member'))) return 'You can\'t kick them';
  leaveGang(tok); const t = byTok(tok); if (t) { send(t, { t: 'toast', k: 'bad', m: `You were kicked from ${g.name}` }); relook(t); pushMe(t); }
  ok(c, m);
};
H.gang_rank = (c, m) => {
  const g = S.gangs[gangOf(c)]; if (!g || g.m[c.p.tok] !== 'boss') return 'Only the boss';
  const tok = memberTok(g, m.name); if (!tok || tok === c.p.tok) return 'Not in your crew';
  if (m.boss) { g.m[g.boss] = 'lt'; g.boss = tok; g.m[tok] = 'boss'; }
  else g.m[tok] = g.m[tok] === 'lt' ? 'member' : 'lt';
  const t = byTok(tok); if (t) pushMe(t);
  ok(c, m, { g: gangInfo(g) }); dirty = true;
};
H.gang_chat = (c, m, A) => {
  const g = gangOf(c); if (!g) return 'You are not in a crew';
  const txt = String(m.m || '').replace(/[\u0000-\u001f]/g, '').trim().slice(0, 140); if (!txt) return 'Say something first';
  const tt = now(); if (tt - (c.p.lastChat || 0) < 900) return 'Slow down'; c.p.lastChat = tt;
  gangSend(g, { t: 'gchat', n: A.name, m: txt }); reply(c, m, null);
};
H.gang_bank = (c, m, A) => {   // n > 0 puts cash in, n < 0 takes it out (boss)
  const g = S.gangs[gangOf(c)]; if (!g) return 'You are not in a crew';
  const n = num(m.n, -1e7, 1e7, 0) | 0; if (!n) return 'How much?';
  if (n > 0) { if (A.cash < n) return 'Not enough cash'; A.cash -= n; g.bank = (g.bank | 0) + n; }
  else { if (g.m[c.p.tok] !== 'boss') return 'Only the boss takes money out'; if ((g.bank | 0) < -n) return 'The crew bank is short'; g.bank += n; A.cash -= n; }
  gangSend(g.id, { t: 'gchat', n: '', m: `${A.name} ${n > 0 ? 'put' : 'took'} $${Math.abs(n)} ${n > 0 ? 'in' : 'from'} the crew bank` });
  ok(c, m, { bank: g.bank }); dirty = true;
};
// turf tick: a block moves towards the only crew standing in it; contested blocks freeze
const TURF_TICK = 2000, CAP_RATE = 2.6 * (process.env.TURF_FAST ? 10 : 1);   // ~75 s alone, faster with 2-3 people
setInterval(() => {
  const here = {};
  for (const pc of online()) {
    const g = gangOf(pc); if (!g || pc.p.alive === false || pc.p.jail || pc.p.veh) continue;
    const b = blockAt(pc.p.x, pc.p.z); if (!b) continue;
    (here[b.id] = here[b.id] || {})[g] = ((here[b.id] || {})[g] || 0) + 1;
  }
  for (const b of CITY.blocks) {
    const T = S.turf[b.id] = S.turf[b.id] || { g: null, p: 0, cap: null, c: 0 };
    const crews = Object.keys(here[b.id] || {});
    const before = JSON.stringify([T.g, Math.round(T.p), T.cap, Math.round(T.c || 0)]);
    if (crews.length === 1) {
      const g = crews[0], n = Math.min(3, here[b.id][g]), r = CAP_RATE * (1 + (n - 1) * 0.6);
      if (T.g === g) {   // holding your own block: it firms up and any attack is pushed back
        T.p = Math.min(100, T.p + r);
        if (T.cap) { T.c = Math.max(0, (T.c || 0) - r); if (T.c <= 0) { T.cap = null; T.c = 0; } }
      } else {
        if (T.cap !== g) { T.cap = g; T.c = 0; if (T.g && S.gangs[T.g]) gangSend(T.g, { t: 'alert', k: 'turf', m: `${S.gangs[g].name} is moving on your block in ${b.district}!` }); }
        if (T.g && T.p > 0) T.p = Math.max(0, T.p - r);   // first wear the owner's hold down
        else {
          T.c = (T.c || 0) + r;
          if (T.c >= 100) {
            const old = T.g; T.g = g; T.p = 25; T.cap = null; T.c = 0;
            bcast({ t: 'feed', m: `${S.gangs[g].name} [${S.gangs[g].tag}] took a block in ${b.district}` + (old && S.gangs[old] ? ` from ${S.gangs[old].name}` : '') });
            for (const pc of online()) if (gangOf(pc) === g && (blockAt(pc.p.x, pc.p.z) || {}).id === b.id) { addXp(pc, 60, 'Took the block'); ach(pc, 'turf'); stat(S.acc[pc.p.tok], 'blocks'); }
            gangBcast(S.gangs[g]); if (old && S.gangs[old]) gangBcast(S.gangs[old]);
          }
        }
      }
    } else if (crews.length === 0) {   // nobody there: an attack fades, the owner's hold slowly returns
      if (T.cap) { T.c = Math.max(0, (T.c || 0) - 0.8); if (T.c <= 0) { T.cap = null; T.c = 0; } }
      else if (T.g && T.p < 100) T.p = Math.min(100, T.p + 0.4);
    }
    if (JSON.stringify([T.g, Math.round(T.p), T.cap, Math.round(T.c || 0)]) !== before) { bcast({ t: 'turf', b: b.id, g: T.g, p: Math.round(T.p), cap: T.cap, c: Math.round(T.c || 0), war: crews.length > 1 }); dirty = true; }
  }
}, TURF_TICK);
// held blocks pay the crew bank while someone from the crew is around
setInterval(() => {
  for (const g of Object.values(S.gangs)) {
    if (!online().some(pc => gangOf(pc) === g.id)) continue;
    const n = Object.values(S.turf).filter(t => t.g === g.id).length; if (!n) continue;
    g.bank = (g.bank | 0) + n * 30; dirty = true;
    gangSend(g.id, { t: 'gchat', n: '', m: `Your ${n} block${n > 1 ? 's' : ''} paid $${n * 30} into the crew bank` });
  }
}, 10 * 60e3);

// --- searching bins and furniture (scrap, valuables, rare parts and blueprints)
// loot tables: [item, chance, min, max]; cash rows use '$'
const LOOT = {
  bin: [['scrap_metal', 0.5, 1, 3], ['charcoal', 0.1, 1, 2], ['soda', 0.08, 1, 1], ['chips', 0.06, 1, 1], ['lockpick', 0.05, 1, 1], ['spring_kit', 0.03, 1, 1], ['bp_zip', 0.005, 1, 1]],
  trash_can: [['scrap_metal', 0.4, 1, 2], ['soda', 0.1, 1, 1], ['chips', 0.08, 1, 1], ['$', 0.12, 2, 15]],
  closet: [['watch', 0.1, 1, 1], ['necklace', 0.06, 1, 1], ['$', 0.3, 10, 60], ['bandage', 0.08, 1, 2]],
  nightstand: [['watch', 0.08, 1, 1], ['lockpick', 0.08, 1, 2], ['$', 0.3, 5, 40], ['ammo_9', 0.03, 3, 8], ['bp_zip', 0.01, 1, 1]],
  desk: [['laptop', 0.15, 1, 1], ['spring_kit', 0.06, 1, 1], ['$', 0.25, 5, 50], ['bp_zip', 0.02, 1, 1], ['bp_katana', 0.006, 1, 1]],
  bookshelf: [['$', 0.2, 5, 80], ['bp_katana', 0.004, 1, 1], ['bp_sawnoff', 0.003, 1, 1]],
  crates: [['scrap_metal', 0.5, 2, 4], ['spring_kit', 0.1, 1, 1], ['gunpowder', 0.05, 1, 2], ['charcoal', 0.15, 1, 3], ['shells', 0.04, 2, 4], ['bp_sawnoff', 0.012, 1, 1], ['bp_katana', 0.01, 1, 1]],
  workbench: [['scrap_metal', 0.45, 1, 3], ['spring_kit', 0.08, 1, 1], ['gunpowder', 0.04, 1, 1]],
  dumpster: [['scrap_metal', 0.5, 1, 3], ['copper_wire', 0.35, 1, 2], ['broken_phone', 0.1, 1, 1], ['$', 0.25, 3, 18], ['lockpick', 0.05, 1, 1], ['spring_kit', 0.02, 1, 1], ['watch', 0.01, 1, 1], ['bp_zip', 0.004, 1, 1]],
  wheelie_bin: [['soda', 0.12, 1, 1], ['chips', 0.1, 1, 1], ['copper_wire', 0.18, 1, 1], ['broken_phone', 0.08, 1, 1], ['$', 0.22, 2, 12], ['scrap_metal', 0.3, 1, 2]],
  trash_bags: [['chips', 0.2, 1, 1], ['soda', 0.15, 1, 1], ['broken_phone', 0.08, 1, 1], ['copper_wire', 0.15, 1, 1], ['$', 0.3, 1, 10]],
  boxes: [['scrap_metal', 0.45, 1, 3], ['charcoal', 0.2, 1, 2], ['copper_wire', 0.2, 1, 2], ['spring_kit', 0.03, 1, 1]],
};
const SEARCHED = new Map();   // "who|what" -> when it can be searched again
const roll = (table, k = 1) => {
  const got = {}; let cash = 0;
  for (const [it, ch, a, b] of table) if (Math.random() < ch * k) { if (it === '$') cash += irnd(a, b); else got[it] = (got[it] || 0) + irnd(a, b); }
  return [got, cash];
};
H.search = (c, m, A) => {
  if (c.p.jail || c.p.alive === false) return 'Not now';
  const t = now();
  let key, table, k = 1, claim = null, unit = null;
  if (m.bin != null) {
    const i = num(m.bin, 0, 1e6) | 0, b = CITY.bins[i]; if (!b) return 'Nothing there';
    if (Math.hypot(c.p.x - b[0], c.p.z - b[1]) > 3) return 'Get closer';
    key = 'b' + i; table = LOOT.bin;
  } else if (m.junk != null) {
    const i = num(m.junk, 0, 1e6) | 0, j = JUNK[i]; if (!j) return 'Nothing there';
    if (Math.hypot(c.p.x - j[1], c.p.z - j[2]) > 3.2) return 'Get closer';
    key = 'j' + i; table = LOOT[j[0]] || LOOT.bin;
  } else {
    const i = num(m.i, 0, 1e6) | 0, ct = CITY.containers[i]; if (!ct) return 'Nothing there';
    const [u, kind, x, z] = ct; unit = u;
    if (Math.hypot(c.p.x - x, c.p.z - z) > 3.2) return 'Get closer';
    claim = S.claims[u];
    if (claim && claim.o === c.p.tok) return 'It\'s your place';
    if (claim && !(claim.open > t) && !(c.p.duty && claim.raid > t)) return 'Locked';
    key = 'c' + i; table = LOOT[kind] || LOOT.closet;
    k = claim ? 1.5 : 0.45;      // empty flats were mostly cleared out; lived-in places have the good stuff
  }
  const wk = c.p.tok + '|' + key;
  if ((SEARCHED.get(wk) || 0) > t) return 'Already searched';
  if ((c.p.lastSearch || 0) > t - 5000) return 'Easy, one at a time';
  SEARCHED.set(wk, t + (m.bin != null || m.junk != null ? 6 : 25) * 60e3);
  c.p.lastSearch = t;
  const [got, cash] = roll(table, k);
  const kept = {};
  for (const [it, n] of Object.entries(got)) { if (canCarry(A, it)) { invAdd(A, it, n); kept[it] = n; } }
  if (cash) A.cash += cash;
  if (claim && !c.p.duty) {
    wanted(c, 150, 'Burglary');
    const oc = byTok(claim.o); if (oc) send(oc, { t: 'alert', k: 'robbed', m: `${c.p.name} is going through your ${UNITS[unit].label}` });
  }
  stat(A, 'searches');
  if (Object.keys(kept).length || cash) addXp(c, 3);
  pushMe(c);
  ok(c, m, { got: kept, cash }); dirty = true;
};

// --- crafting at a workbench (your own place, placed or built in)
const RECIPES = CAT.recipes || {};
const CRAFT = new Map();      // conn id -> { r, t }
const atBench = (c) => {
  for (const [u, cl] of Object.entries(S.claims)) {
    if (cl.o !== c.p.tok || !nearUnit(c, u, 40)) continue;
    const U = UNITS[u], b = BLD[U.b]; if (!b) continue;
    const a = b.rot * Math.PI / 180;
    for (const it of cl.placed) {
      if (it.k !== 'workbench') continue;
      const wx = b.x + it.x * Math.cos(a) + it.z * Math.sin(a), wz = b.z - it.x * Math.sin(a) + it.z * Math.cos(a);
      if (Math.hypot(c.p.x - wx, c.p.z - wz) < 3.2) return u;
    }
    for (const ct of CITY.containers) if (ct[0] === u && ct[1] === 'workbench' && Math.hypot(c.p.x - ct[2], c.p.z - ct[3]) < 3.2) return u;
  }
  return null;
};
const craftCheck = (c, A, r) => {
  const R = RECIPES[r]; if (!R) return 'Unknown recipe';
  if (A.lvl < (R.lvl || 1)) return `Requires level ${R.lvl}`;
  if (R.bp && invN(A, R.bp) < 1) return `You need the ${IT[R.bp].name}`;
  for (const [k, n] of Object.entries(R.in)) if (invN(A, k) < n) return `Not enough ${IT[k].name}`;
  if (!atBench(c)) return 'Use a workbench in your own place';
  const out = R.out[0]; if (!canCarry(A, out)) return 'Pockets full';
  if ((IT[out].cat === 'melee' || IT[out].cat === 'gun') && invN(A, out) >= 1) return 'You already have one';
  return null;
};
H.craft_start = (c, m, A) => {
  const e = craftCheck(c, A, m.r); if (e) return e;
  CRAFT.set(c.id, { r: m.r, t: now() });
  reply(c, m, null, { secs: RECIPES[m.r].time });
};
H.craft = (c, m, A) => {
  const P = CRAFT.get(c.id); CRAFT.delete(c.id);
  if (!P || P.r !== m.r) return 'Interrupted';
  const R = RECIPES[m.r];
  if (now() - P.t < R.time * 1000 - 800) return 'Too quick';
  const e = craftCheck(c, A, m.r); if (e) return e;
  const okRoll = Math.random() < (R.chance || 1);
  for (const [k, n] of Object.entries(R.in)) invAdd(A, k, -(okRoll ? n : Math.ceil(n / 2)));
  if (!okRoll) { addXp(c, Math.round(R.xp / 4)); pushMe(c); return reply(c, m, 'It broke apart. Half the materials are lost.'); }
  invAdd(A, R.out[0], R.out[1]); stat(A, 'crafted');
  addXp(c, R.xp, 'Crafted ' + IT[R.out[0]].name);
  if (IT[R.out[0]].cat === 'gun') ach(c, 'gunsmith');
  pushMe(c); ok(c, m, { k: R.out[0], n: R.out[1] }); dirty = true;
};

// --- combat, death, loot, arrests
H.hit = (c, m, A) => {
  const t = byId(m.id); if (!t || t === c || t.p.alive === false || t.p.jail) return 'No target';
  const w = IT[m.w]; if (!w || !(w.cat === 'melee' || w.cat === 'gun')) return 'No weapon';
  if (m.w !== 'fists' && invN(A, m.w) < 1) return 'You don\'t have that';
  if (inSafe(c) || inSafe(t)) return 'Safe zone';
  if (gangOf(c) && gangOf(c) === gangOf(t)) return 'Same crew';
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
  let dmg = Math.round((w.dmg || 10) * (m.head ? 1.6 : 1));
  if (w.ammo === 'shells') dmg = Math.round(dmg * Math.max(0.2, 1 - dist / (w.range || 16)));   // shotgun: falls off fast
  t.p.hp -= dmg; t.p.hurtAt = tt;
  send(t, { t: 'hurt', by: c.id, dmg, hp: t.p.hp });
  if (t.p.hp <= 0) down(t, c);
  reply(c, m, null, { dmg, hp: Math.max(0, t.p.hp) });
};
function down(t, by) {
  const A = S.acc[t.p.tok];
  if (by && by.p.duty && t.p.wanted) return arrest(t, by);
  t.p.alive = false; t.p.hp = 0; t.p.pol = null;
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
  const sp = CITY.spawn; c.p.alive = true; c.p.hp = 60; c.p.wanted = null; c.p.pol = null; c.p.tp = true;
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
// cop = the arresting player, or null for the city police (NPC officers); shot = brought down by their fire
function arrest(t, cop, shot = false, gaveUp = false) {
  const A = S.acc[t.p.tok], C = cop ? S.acc[cop.p.tok] : null;
  // illegal items are seized, a fine is taken from cash, time in a cell depends on the crime
  let seized = 0; for (const k of Object.keys(A.inv)) if (IT[k] && IT[k].illegal) { seized += A.inv[k]; delete A.inv[k]; }
  const lvl = t.p.wanted ? t.p.wanted.lvl || 1 : 1;
  const fine = Math.floor(A.cash * (0.1 + 0.05 * lvl) * (gaveUp ? 0.5 : 1)); A.cash -= fine;
  const secs = Math.round((30 + 30 * lvl + Math.min(180, seized * 6)) * (gaveUp ? 0.5 : 1));
  const st = BLD[Object.keys(BLD).find(id => BLD[id].shop === 'police')];
  t.p.jail = now() + secs * 1000; t.p.wanted = null; t.p.pol = null; t.p.hp = Math.max(t.p.hp, 30); t.p.alive = true; t.p.tp = true;
  const jx = st.x, jz = st.z; t.p.x = jx; t.p.z = jz; t.p.y = 0.2;
  send(t, { t: 'jailed', secs, fine, seized, by: cop ? cop.p.name : COPS, shot, gaveUp });
  stat(A, 'arrested'); ach(t, 'jailbird');
  if (cop) { C.cash += 80 + fine; stat(C, 'arrests'); ach(cop, 'first_arrest'); addXp(cop, 40 + seized * 2, `Arrested ${t.p.name}`); pushMe(cop); }
  bcast({ t: 'feed', m: `${cop ? cop.p.name : 'Police'} arrested ${t.p.name}` });
  pushMe(t); dirty = true;
}
// what the officers chasing you did (reported by your phone, checked against the pursuit the server sent)
H.npcpol = (c, m, A) => {
  const p = c.p, P = p.pol, t = now();
  if (!P || !p.wanted) return 'Nobody is after you';
  switch (m.k) {
    case 'seen':      // in sight of an officer: still wanted for at least 20 s
      P.seen = t; if (!P.lost) p.wanted.until = Math.max(p.wanted.until, t + 20000);
      return reply(c, m, null);
    case 'lost':      // out of sight long enough: they give up, the heat dies down
      if (P.lost) return reply(c, m, null);
      if (t - P.t0 < 8000) return 'Too soon';
      P.lost = t; p.wanted.until = Math.min(p.wanted.until, t + 12000);
      stat(A, 'escapes'); ach(c, 'getaway'); addXp(c, 10 + 10 * P.lvl, 'Lost the police');
      return ok(c, m);
    case 'caught':
      if (P.lost) return 'They gave up';
      if (t - P.t0 < 3000) return 'Too soon';
      if (inSafe(c)) return 'Safe zone';
      arrest(c, null); return reply(c, m, null);
    case 'surrender':  // hands up: half the fine and the time
      if (P.lost) return 'They gave up';
      if (t - P.t0 < 3000) return 'Too soon';
      arrest(c, null, false, true); return reply(c, m, null);
    case 'hurt': {    // shot by an officer (only once the heat is at its worst)
      const dmg = num(m.dmg, 0, 14, 0) | 0;
      if (P.lvl < 3 || P.lost || !dmg) return 'No';
      if (t - (P.hurtAt || 0) < 450) return 'Too fast';
      if (inSafe(c)) return 'Safe zone';
      P.hurtAt = t; p.hp -= dmg; p.hurtAt = t;
      send(c, { t: 'hurt', by: 0, dmg, hp: Math.max(0, p.hp) });
      if (p.hp <= 0) { p.hp = 1; arrest(c, null, true); }
      return reply(c, m, null);
    }
    case 'hit':       // you hit an officer
      if (t - (P.hitAt || 0) < 4000) return reply(c, m, null);
      P.hitAt = t; wanted(c, 240, 'Assaulting an officer');
      return reply(c, m, null);
  }
  return 'Unknown';
};
// --- performance reports from phones (every minute while playing): kept in perf.jsonl and summarised at /perf
const PERF = [];
const PERF_FILE = path.join(DIR, 'perf.jsonl');
try {
  const lines = fs.readFileSync(PERF_FILE, 'utf8').trim().split('\n').slice(-3000);
  for (const l of lines) { try { PERF.push(JSON.parse(l)); } catch (e) { } }
} catch (e) { }
let perfN = 0;
H.perf = (c, m) => {
  const t = now(); if (t - (c.p.lastPerf || 0) < 30000) return; c.p.lastPerf = t;
  const s = v => String(v == null ? '' : v).replace(/[\u0000-\u001f]/g, '').slice(0, 80);
  const r = { t, v: s(m.v), dev: s(m.dev), gpu: s(m.gpu), os: s(m.os), cores: num(m.cores, 0, 64, 0) | 0, mem: num(m.mem, 0, 64, 0),
    scr: s(m.scr), q: num(m.q, 0, 4, 0) | 0, sc: +num(m.sc, 0.2, 2, 1).toFixed(2), fps: num(m.fps, 0, 500, 0) | 0, low: num(m.low, 0, 500, 0) | 0,
    spk: num(m.spk, 0, 100000, 0) | 0, worst: num(m.worst, 0, 60000, 0) | 0, wat: s(m.wat), at: s(m.at), in: m.in ? 1 : 0,
    dr: num(m.dr, 0, 1e5, 0) | 0, tr: +num(m.tr, 0, 100, 0).toFixed(2), n: online().length };
  PERF.push(r); if (PERF.length > 3000) PERF.shift();
  try {
    fs.mkdirSync(DIR, { recursive: true }); fs.appendFileSync(PERF_FILE, JSON.stringify(r) + '\n');
    if (++perfN % 500 === 0 && fs.statSync(PERF_FILE).size > 20e6) fs.renameSync(PERF_FILE, PERF_FILE + '.old');
  } catch (e) { }
};
// --- crash reports: sent by the phone on the start after a run that didn't close cleanly (stage it reached,
// memory, graphics, device and the end of its log). Kept in crash.jsonl, the last ones shown at /crash.
const CRASH = [];
const CRASH_FILE = path.join(DIR, 'crash.jsonl');
try { for (const l of fs.readFileSync(CRASH_FILE, 'utf8').trim().split('\n').slice(-200)) { try { CRASH.push(JSON.parse(l)); } catch (e) { } } } catch (e) { }
const crashIp = new Map();
function crashPost(req, res) {
  const ip = String(req.headers['x-forwarded-for'] || req.socket.remoteAddress || '').split(',')[0];
  const w = crashIp.get(ip) || []; const t = now(); const recent = w.filter(x => t - x < 3600e3);
  if (recent.length >= 12) { res.writeHead(429); res.end(); return; }
  recent.push(t); crashIp.set(ip, recent);
  const chunks = []; let size = 0;
  req.on('data', d => { size += d.length; if (size < 96e3) chunks.push(d); });
  req.on('end', () => {
    let j = null; try { j = JSON.parse(Buffer.concat(chunks).toString('utf8')); } catch (e) { }
    if (!j || typeof j !== 'object') { res.writeHead(400); res.end(); return; }
    const s = (v, n = 120) => String(v == null ? '' : v).slice(0, n);
    const last = j.last && typeof j.last === 'object' ? j.last : {};
    const r = { t, v: s(j.v), dev: s(j.dev), gpu: s(j.gpu), os: s(j.os), ram: +j.ram || 0, scr: s(j.scr),
      last: { v: s(last.v), stage: s(last.stage), where: s(last.where), mem: +last.mem || 0, vmem: +last.vmem || 0, q: +last.q || 0, sc: +last.sc || 0, t: +last.t || 0 },
      log: s(j.log, 8000).split('\n').slice(-80).join('\n') };
    CRASH.push(r); if (CRASH.length > 200) CRASH.shift();
    try { fs.mkdirSync(DIR, { recursive: true }); fs.appendFileSync(CRASH_FILE, JSON.stringify(r) + '\n'); } catch (e) { }
    res.writeHead(200, { 'content-type': 'application/json' }); res.end('{"ok":true}');
  });
}
function perfSummary() {
  const recent = PERF.filter(r => now() - r.t < 14 * 864e5);
  const by = {};
  for (const r of recent) (by[r.dev + ' · ' + r.gpu] = by[r.dev + ' · ' + r.gpu] || []).push(r);
  const pct = (a, q) => { const b = a.slice().sort((x, y) => x - y); return b.length ? b[Math.min(b.length - 1, Math.floor(b.length * q))] : 0; };
  const devices = Object.entries(by).map(([k, rs]) => {
    const places = {};
    for (const r of rs) (places[r.at] = places[r.at] || []).push(r.fps);
    return { device: k, os: rs[rs.length - 1].os, ram_gb: rs[rs.length - 1].mem, screen: rs[rs.length - 1].scr, version: rs[rs.length - 1].v, reports: rs.length,
      fps_median: pct(rs.map(r => r.fps), 0.5), fps_p10: pct(rs.map(r => r.fps), 0.1), low1_median: pct(rs.map(r => r.low), 0.5),
      spikes_per_min: +(rs.reduce((a, r) => a + r.spk, 0) / rs.length).toFixed(1), quality: [...new Set(rs.map(r => r.q))], scale: [...new Set(rs.map(r => r.sc))],
      draws: pct(rs.map(r => r.dr), 0.5), mtris: pct(rs.map(r => r.tr), 0.5),
      worst_frames: rs.slice().sort((a, b) => b.worst - a.worst).slice(0, 5).map(r => ({ ms: r.worst, at: r.wat })),
      slowest_places: Object.entries(places).map(([p, f]) => ({ at: p, fps: Math.round(f.reduce((a, b) => a + b, 0) / f.length), n: f.length })).sort((a, b) => a.fps - b.fps).slice(0, 6),
      last: new Date(rs[rs.length - 1].t).toISOString() };
  }).sort((a, b) => b.reports - a.reports);
  return { days: 14, reports: recent.length, devices };
}

// ---------------------------------------------------------------- real-money VIP (Stripe Checkout: card, MB WAY, Multibanco)
// Secrets never sit in the repo in the clear: the server makes an RSA key pair on first run (private half in the state
// folder), shows the public half at /seal.pub, and reads turf/server/secrets.sealed.json (values sealed with it).
// With a Stripe key the server creates its own webhook endpoint and keeps that signing secret in the state folder.
const PUBLIC_URL = process.env.TURF_PUBLIC_URL || 'https://turf.2-31-13-85.sslip.io/srv';
const SEAL = (() => {
  const f = path.join(DIR, 'seal.pem');
  try { const priv = fs.readFileSync(f, 'utf8'); return { priv, pub: crypto.createPublicKey(priv).export({ type: 'spki', format: 'pem' }) }; } catch (e) { }
  const { privateKey, publicKey } = crypto.generateKeyPairSync('rsa', { modulusLength: 3072 });
  const priv = privateKey.export({ type: 'pkcs8', format: 'pem' });
  try { fs.mkdirSync(DIR, { recursive: true }); fs.writeFileSync(f, priv, { mode: 0o600 }); } catch (e) { console.error('seal', e.message); }
  return { priv, pub: publicKey.export({ type: 'spki', format: 'pem' }) };
})();
const unseal = v => { try { return crypto.privateDecrypt({ key: SEAL.priv, padding: crypto.constants.RSA_PKCS1_OAEP_PADDING, oaepHash: 'sha256' }, Buffer.from(v, 'base64')).toString('utf8'); } catch (e) { return ''; } };
const SECRETS = (() => { try { const j = JSON.parse(fs.readFileSync(path.join(HERE, 'secrets.sealed.json'), 'utf8')); return Object.fromEntries(Object.entries(j).map(([k, v]) => [k, unseal(String(v))])); } catch (e) { return {}; } })();
const STRIPE_KEY = process.env.STRIPE_SECRET_KEY || SECRETS.STRIPE_SECRET_KEY || '';
const VIP_CENTS = Math.max(50, +(process.env.TURF_VIP_EUR_CENTS || SECRETS.TURF_VIP_EUR_CENTS || 299));
const PAY = { on: false, label: (VIP_CENTS / 100).toFixed(2).replace('.', ',') + ' €', whsec: process.env.STRIPE_WEBHOOK_SECRET || '' };
const BUY = new Map();   // one-time checkout link token -> { pid, exp }
S.paid = S.paid || {};
const stripe = async (method, p, form) => {
  const body = form ? new URLSearchParams(form).toString() : undefined;
  const r = await fetch('https://api.stripe.com/v1/' + p, { method, headers: { authorization: 'Bearer ' + STRIPE_KEY, 'content-type': 'application/x-www-form-urlencoded', 'stripe-version': '2025-10-29.clover' }, body });
  const j = await r.json(); if (!r.ok) throw new Error((j.error && j.error.message) || r.status); return j;
};
async function payInit() {
  if (process.env.TURF_DEV && process.env.TURF_PAY_TEST) { PAY.on = true; PAY.whsec = process.env.STRIPE_WEBHOOK_SECRET || 'whsec_test'; return; }
  if (!STRIPE_KEY) return;
  const f = path.join(DIR, 'stripe-webhook.json'), hook = PUBLIC_URL + '/vip/stripe';
  try { const w = JSON.parse(fs.readFileSync(f, 'utf8')); if (w.url === hook && w.secret && w.key === STRIPE_KEY.slice(-6)) PAY.whsec = PAY.whsec || w.secret; } catch (e) { }
  try {
    if (!PAY.whsec) {   // our own endpoint: the signing secret is only shown when it's created
      const list = await stripe('GET', 'webhook_endpoints?limit=100');
      for (const e of list.data || []) if (e.url === hook) await stripe('DELETE', 'webhook_endpoints/' + e.id);
      const e = await stripe('POST', 'webhook_endpoints', { url: hook, 'enabled_events[0]': 'checkout.session.completed', 'enabled_events[1]': 'checkout.session.async_payment_succeeded', description: 'TURF VIP' });
      PAY.whsec = e.secret; fs.writeFileSync(f, JSON.stringify({ url: hook, secret: e.secret, key: STRIPE_KEY.slice(-6) }), { mode: 0o600 });
    }
    PAY.on = true; console.log('vip payments on');
  } catch (e) { console.error('stripe', e.message); }
}
payInit();
const page = (title, msg) => `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${title}</title>
<body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#0d0f14;color:#e9edf5;font:17px/1.5 system-ui,sans-serif;text-align:center">
<main style="padding:32px;max-width:420px"><p style="letter-spacing:.2em;color:#f2c94c;font-weight:700;margin:0 0 8px">TURF</p><h1 style="margin:0 0 12px;font-size:30px">${title}</h1><p style="color:#a9b1c3;margin:0">${msg}</p>
<p style="margin-top:48px;font-size:12px;color:#5d6577">feito por <a href="https://dinissousa.pt" style="color:#5d6577">dinissousa.pt</a></p></main></body></html>`;
function grantVip(pid, sid, amount) {
  if (S.paid[sid]) return; const tok = Object.keys(S.acc).find(k => S.acc[k].pid === pid); if (!tok) return;
  const A = S.acc[tok]; S.paid[sid] = { pid, t: now(), amount };
  A.vip = Math.max(now(), A.vip || 0) + VIP_DAYS * 864e5; stat(A, 'vip_paid'); dirty = true;
  const c = byTok(tok); if (c) { send(c, { t: 'toast', k: 'good', m: 'VIP activated — thank you!' }); pushMe(c); }
}
async function vipHttp(req, res) {
  const u = new URL(req.url, 'http://x');
  const html = (code, t, m) => { res.writeHead(code, { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' }); res.end(page(t, m)); };
  if (u.pathname === '/vip/pay') {
    const b = BUY.get(u.searchParams.get('t') || '');
    if (!PAY.on) return html(503, 'Coming soon', 'Paying for VIP with real money isn\'t open yet.');
    if (!b || b.exp < now()) return html(410, 'Link expired', 'Open VIP again from the game to get a new link.');
    try {
      const sess = await stripe('POST', 'checkout/sessions', { mode: 'payment', 'line_items[0][quantity]': '1', 'line_items[0][price_data][currency]': 'eur',
        'line_items[0][price_data][unit_amount]': String(VIP_CENTS), 'line_items[0][price_data][product_data][name]': `TURF VIP · ${VIP_DAYS} days`,
        'line_items[0][price_data][product_data][description]': 'Gold, chrome, holo and neon paints and VIP hair colours in TURF. Starts right away.',
        'metadata[pid]': b.pid, client_reference_id: b.pid, success_url: PUBLIC_URL + '/vip/ok', cancel_url: PUBLIC_URL + '/vip/cancel', locale: 'auto' });
      res.writeHead(303, { location: sess.url, 'cache-control': 'no-store' }); res.end(); return;
    } catch (e) { console.error('checkout', e.message); return html(502, 'Something went wrong', 'The payment page didn\'t open. Try again in a minute.'); }
  }
  if (u.pathname === '/vip/ok') return html(200, 'Payment received', 'VIP turns on in the game as soon as the payment is confirmed (Multibanco can take a while). You can go back to TURF.');
  if (u.pathname === '/vip/cancel') return html(200, 'No payment made', 'Nothing was charged. You can go back to TURF.');
  if (u.pathname === '/vip/stripe' && req.method === 'POST') {
    const chunks = []; let size = 0;
    req.on('data', d => { size += d.length; if (size < 1e6) chunks.push(d); });
    req.on('end', () => {
      const raw = Buffer.concat(chunks).toString('utf8');
      const sig = String(req.headers['stripe-signature'] || ''); const t = (sig.match(/t=(\d+)/) || [])[1];
      const v1 = [...sig.matchAll(/v1=([0-9a-f]+)/g)].map(x => x[1]);
      const want = PAY.whsec && t ? crypto.createHmac('sha256', PAY.whsec).update(`${t}.${raw}`).digest('hex') : '';
      const good = want && Math.abs(now() / 1000 - +t) < 300 && v1.some(v => v.length === want.length && crypto.timingSafeEqual(Buffer.from(v), Buffer.from(want)));
      if (!good) { res.writeHead(400); res.end(); return; }
      try {
        const ev = JSON.parse(raw); const o = ev.data && ev.data.object || {};
        const paid = (ev.type === 'checkout.session.completed' && o.payment_status === 'paid') || ev.type === 'checkout.session.async_payment_succeeded';
        if (paid && o.metadata && o.metadata.pid) grantVip(String(o.metadata.pid), String(o.id), o.amount_total | 0);
      } catch (e) { }
      res.writeHead(200, { 'content-type': 'application/json' }); res.end('{"received":true}');
    });
    return;
  }
  res.writeHead(404); res.end();
}

// tests only (TURF_DEV): make yourself wanted, or walk out of jail
if (process.env.TURF_DEV) H.dev_wanted = (c, m) => {
  if (m.free) { c.p.jail = 0; c.p.wanted = null; c.p.pol = null; send(c, { t: 'released' }); return ok(c, m); }
  wanted(c, num(m.secs, 5, 600, 60), String(m.why || 'Burglary')); ok(c, m);
};
// the chasing phone shares where its officers are, so people nearby see the chase too
// rows: [kind 0 car | 1 officer, x, y, z, yaw, anim or light flags]
H.npcp = (c, m) => {
  if (!Array.isArray(m.u)) return;
  const u = c.p.pol && !c.p.pol.lost ? m.u.slice(0, 6).filter(r => Array.isArray(r) && r.length >= 6 && r.slice(1, 5).every(v => typeof v === 'number' && isFinite(v))).map(r => [num(r[0], 0, 1, 0) | 0, +num(r[1], -400, 400).toFixed(1), +num(r[2], -5, 60).toFixed(2), +num(r[3], -300, 300).toFixed(1), +num(r[4], -10, 10).toFixed(2), num(r[5], 0, 63, 0) | 0]) : [];
  bcast({ t: 'npcp', id: c.id, u }, x => x !== c && Math.hypot(x.p.x - c.p.x, x.p.z - c.p.z) < 170);
};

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
