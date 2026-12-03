// DISTRITO online server. Node only (no dependencies), hand-made WebSocket (RFC 6455, text frames).
// Rooms per district instance: presence, 10 Hz position snapshots, shots and hits relayed between real players,
// kill feed, chat (district / global / clan), a shared marketplace, clans and leaderboards.
// The game economy stays on each phone; the server keeps what players share. State in $STATE_DIRECTORY/state.json.
import http from 'node:http';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { W, GRENADE_MAX } from './armas.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PORT = +process.env.PORT || 3247;
const DIR = process.env.STATE_DIRECTORY || path.join(HERE, 'dados');
const FILE = path.join(DIR, 'state.json');
export const PROTO = 1;
const VER = 8;   // versão do servidor (o teste depois da instalação espera por esta)
const MAXC = 300, TICK_MS = 100;
// lugares por instância de distrito (cheia → abre-se outra, «riverside_1~2»); as missões juntam todas as instâncias.
// 40 e não 100 como no APB: com 60 bonecos animados o telemóvel já gasta mais 14 ms por fotograma (teste netload);
// o servidor aguenta 250 ligações com 17% de um núcleo (teste de carga).
const ROOM_CAP = +process.env.ROOM_CAP || 40, MISSION_EXTRA = 8;
const NAME = /^[A-Za-z0-9_.'-]{3,16}$/;
const KEY = /^[A-Za-z0-9_:|.,#+-]{1,96}$/;
const TAG = /^[A-Z0-9]{2,4}$/;
const now = () => Date.now();
const num = (v, a, b, d = 0) => (typeof v === 'number' && isFinite(v) ? Math.max(a, Math.min(b, v)) : d);
const str = (v, n) => (typeof v === 'string' ? v.replace(/[\u0000-\u001f\u007f]/g, '').slice(0, n) : '');
const rid = n => crypto.randomBytes(n).toString('base64url');

// ---------------------------------------------------------------- persistent state
// acc: key "tok|slot" -> {name, fac, rank, clan, st:{pk,pd,mis,win,arr,rank,threat}, inbox:[], last}
// clans: TAG -> {name, tag, owner, members:[key], t0, msg}
// mkt: id -> {id, seller, sname, key, price, t, end, fac}
let S = { acc: {}, clans: {}, mkt: {}, wars: [], t0: now(), stats: { joins: 0, kills: 0, sales: 0 } };
try { S = { ...S, ...JSON.parse(fs.readFileSync(FILE, 'utf8')) }; } catch (e) { }
let dirty = false;
const save = () => { if (!dirty) return; dirty = false; try { fs.mkdirSync(DIR, { recursive: true }); fs.writeFileSync(FILE + '.tmp', JSON.stringify(S)); fs.renameSync(FILE + '.tmp', FILE); } catch (e) { console.error('save', e.message); } };
setInterval(save, 15000);
for (const sig of ['SIGTERM', 'SIGINT']) process.on(sig, () => { dirty = true; save(); process.exit(0); });

// ---------------------------------------------------------------- WebSocket plumbing
const conns = new Map(); let nextId = 1;
const send = (c, o) => sendRaw(c, JSON.stringify(o));
const sendRaw = (c, txt) => {
  if (c.dead) return; const b = Buffer.from(txt); let h;
  if (b.length < 126) h = Buffer.from([0x81, b.length]);
  else if (b.length < 65536) { h = Buffer.alloc(4); h[0] = 0x81; h[1] = 126; h.writeUInt16BE(b.length, 2); }
  else { h = Buffer.alloc(10); h[0] = 0x81; h[1] = 127; h.writeBigUInt64BE(BigInt(b.length), 2); }
  try { c.sock.write(Buffer.concat([h, b])); } catch (e) { }
};
const online = () => [...conns.values()].filter(c => c.p);
const inRoom = (room, except) => online().filter(c => c.p.room === room && c !== except);
const bRoom = (room, o, except) => { for (const c of inRoom(room, except)) send(c, o); };
const baseOf = r => String(r || '').split('~')[0];
// instância para quem entra num distrito: a pedida (ao voltar a ligar ou ir ter com um amigo), a do grupo,
// a mais cheia que ainda tem lugar (gente junta) ou uma nova
function pickInstance(c, d) {
  const base = baseOf(d), n = r => inRoom(r, c).length;
  if (d !== base && /^~\d{1,3}$/.test(d.slice(base.length)) && n(d) < ROOM_CAP) return d;
  const g = groupOf(c);
  if (g) for (const id of g.ids) { const o = conns.get(id); if (o && o !== c && o.p && baseOf(o.p.room) === base && n(o.p.room) < ROOM_CAP) return o.p.room; }
  const insts = new Map();
  for (const o of online()) if (o !== c && o.p.room && baseOf(o.p.room) === base) insts.set(o.p.room, (insts.get(o.p.room) || 0) + 1);
  let best = '', bn = -1;
  for (const [r, k] of insts) if (k < ROOM_CAP && k > bn) { best = r; bn = k; }
  if (best) return best;
  for (let i = 1; ; i++) { const r = i === 1 ? base : base + '~' + i; if (!insts.has(r)) return r; }
}
// lista de quem está na sala: numa mensagem até ~200 KB; o resto (aspetos com muitos símbolos) vai um a um
function sendRoom(c, room, moved) {
  const all = inRoom(room, c).map(pub), first = []; let sz = 0;
  while (all.length && (first.length === 0 || sz + JSON.stringify(all[0]).length < 200000)) { const q = all.shift(); sz += JSON.stringify(q).length; first.push(q); }
  send(c, { t: 'room', d: room, pl: first, moved: !!moved });
  for (const q of all) send(c, { t: 'pj', ...q });
}
// muda alguém de instância (mesmo mapa) para jogar uma missão com quem está noutra
function moveTo(c, room, cap) {
  const p = c.p; if (p.room === room) return true;
  if (inRoom(room).length >= cap) return false;
  if (p.room) bRoom(p.room, { t: 'pl', id: c.id }, c);
  p.room = room;
  sendRoom(c, room, true);
  bRoom(room, { t: 'pj', ...pub(c) }, c);
  return true;
}
const bAll = o => { for (const c of online()) send(c, o); };
const byKey = k => online().find(c => c.p.key === k);

const srv = http.createServer((req, res) => {
  if (req.url === '/saude' || req.url === '/health') {
    const rooms = {}; for (const c of online()) if (c.p.room) rooms[c.p.room] = (rooms[c.p.room] || 0) + 1;
    res.writeHead(200, { 'content-type': 'application/json', 'access-control-allow-origin': '*', 'cache-control': 'no-store' });
    res.end(JSON.stringify({ ok: true, proto: PROTO, v: VER, online: online().length, rooms, accounts: Object.keys(S.acc).length, clans: Object.keys(S.clans).length, listings: Object.keys(S.mkt).length, missions: missions.size, groups: groups.size, stats: S.stats }));
    return;
  }
  res.writeHead(404); res.end();
});
srv.on('upgrade', (req, sock) => {
  const key = req.headers['sec-websocket-key'];
  if (!req.url.startsWith('/ws') || !key || conns.size >= MAXC) { sock.destroy(); return; }
  const acc = crypto.createHash('sha1').update(key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
  sock.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${acc}\r\n\r\n`);
  sock.setNoDelay(true);
  const c = { id: nextId++, sock, buf: Buffer.alloc(0), p: null, rate: 0, rt: now(), dead: false, seen: now() };
  conns.set(c.id, c);
  sock.on('data', d => { c.seen = now(); c.buf = Buffer.concat([c.buf, d]); if (c.buf.length > 1 << 17) return drop(c); for (;;) { const m = frame(c); if (m === null) break; if (m === false) return drop(c); } });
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
  const t = now(); if (t - c.rt > 1000) { c.rt = t; c.rate = 0; } if (++c.rate > 80) return true;
  let m; try { m = JSON.parse(data.toString('utf8')); } catch (e) { return true; }
  if (!m || typeof m !== 'object') return true;
  try { onMsg(c, m); } catch (e) { console.error('msg', m && m.t, e.stack); }
  return true;
};
const drop = c => {
  if (c.dead) return; c.dead = true; try { c.sock.destroy(); } catch (e) { }
  conns.delete(c.id);
  if (!c.p) return;
  const A = S.acc[c.p.key]; if (A) { A.last = now(); dirty = true; }
  if (c.p.room) bRoom(c.p.room, { t: 'pl', id: c.id });
  missionLeave(c);
  groupLeave(c);
  { const T = tradeOf(c); if (T) tradeEnd(T, 'left'); }
  clanPresence(c, false);
  friendPresence(c, false);
};
// dead sockets that never closed (phone lost signal)
setInterval(() => { const t = now(); for (const c of conns.values()) if (t - c.seen > 45000) drop(c); }, 10000);

// ---------------------------------------------------------------- helpers
const clanOf = A => (A && A.clan && S.clans[A.clan]) ? S.clans[A.clan] : null;
const tagOf = A => { const cl = clanOf(A); return cl ? cl.tag : ''; };
const pub = c => { const p = c.p, A = S.acc[p.key]; return { id: c.id, name: A.name, fac: p.fac, rank: p.rank, look: p.look, pri: p.pri, sec: p.sec, tag: tagOf(A), theme: p.theme, st: p.st }; };
const uniqueName = (want, key) => {
  const taken = n => Object.entries(S.acc).some(([k, a]) => k !== key && a.name.toLowerCase() === n.toLowerCase());
  if (!taken(want)) return want;
  for (let i = 0; i < 200; i++) { const n = (want.slice(0, 12) + '_' + Math.floor(Math.random() * 900 + 100)); if (!taken(n)) return n; }
  return want.slice(0, 10) + '_' + rid(3);
};
const inbox = (key, item) => {
  const A = S.acc[key]; if (!A) return;
  A.inbox = (A.inbox || []).concat([{ ...item, at: now() }]).slice(-60); dirty = true;
  const c = byKey(key); if (c) send(c, { t: 'inbox', l: A.inbox });
};
// postos no clã: líder, oficiais (podem expulsar membros, mudar a mensagem e declarar guerra) e membros
const clanRole = (cl, k) => k === cl.owner ? 'leader' : ((cl.officers || []).includes(k) ? 'officer' : 'member');
const warsOf = tag => (S.wars || []).filter(w => w.a === tag || w.b === tag);
const clanInfo = cl => ({ tag: cl.tag, name: cl.name, owner: S.acc[cl.owner] ? S.acc[cl.owner].name : '?', msg: cl.msg || '', t0: cl.t0,
  members: cl.members.filter(k => S.acc[k]).map(k => { const A = S.acc[k]; return { name: A.name, fac: A.fac, rank: (A.st && A.st.rank) || 1, on: !!byKey(k), own: k === cl.owner, role: clanRole(cl, k), pk: (A.st && A.st.pk) || 0, win: (A.st && A.st.win) || 0 }; }),
  turf: turfCount(cl.tag),
  wars: warsOf(cl.tag).map(w => { const us = w.a === cl.tag; const o = S.clans[us ? w.b : w.a]; return { vs: us ? w.b : w.a, name: o ? o.name : '?', us: us ? w.sa : w.sb, them: us ? w.sb : w.sa, end: w.end }; }) });
const clanSync = cl => { for (const k of cl.members) { const o = byKey(k); if (o) send(o, { t: 'clan', clan: clanInfo(cl) }); } };
const clanEvt = (cl, m) => { for (const k of cl.members) { const o = byKey(k); if (o) send(o, { t: 'cevt', m }); } };
// guerras acabam ao fim de 3 dias: avisa os dois clãs do resultado
setInterval(() => {
  const t = now(); const left = [];
  for (const w of S.wars || []) {
    if (t < w.end && S.clans[w.a] && S.clans[w.b]) { left.push(w); continue; }
    const A2 = S.clans[w.a], B2 = S.clans[w.b];
    const res = w.sa === w.sb ? `War [${w.a}] vs [${w.b}] ended in a draw, ${w.sa}–${w.sb}` : `War won by [${w.sa > w.sb ? w.a : w.b}], ${Math.max(w.sa, w.sb)}–${Math.min(w.sa, w.sb)}`;
    if (A2) clanEvt(A2, res); if (B2) clanEvt(B2, res);
    dirty = true;
  }
  S.wars = left;
}, 60000);
const clanPresence = (c, on) => {
  const A = S.acc[c.p.key], cl = clanOf(A); if (!cl) return;
  for (const k of cl.members) { const o = byKey(k); if (o && o !== c) send(o, { t: 'cpres', name: A.name, on }); }
};
const err = (c, e, ctx) => send(c, { t: 'err', e, ctx: ctx || '' });

// ---------------------------------------------------------------- market
const MKT_MAX_PER = 12, MKT_HOURS = [6, 12, 24, 48];
const mktExpire = () => {
  const t = now(); let ch = false;
  for (const [id, l] of Object.entries(S.mkt)) if (l.end < t) { delete S.mkt[id]; inbox(l.seller, { k: 'return', id: l.id, key: l.key, price: l.price }); ch = true; }
  if (ch) dirty = true;
};
setInterval(mktExpire, 30000);
const mktView = (l, key) => ({ id: l.id, key: l.key, price: l.price, end: l.end, seller: l.sname, fac: l.fac, mine: l.seller === key });

// ---------------------------------------------------------------- leaderboards
const LB = {
  rank: a => [(a.st.rank || 1) * 1e6 + (a.st.threat || 0) * 1e4 + (a.st.mis || 0), `R${a.st.rank || 1}`],
  pvp: a => [a.st.pk || 0, `${a.st.pk || 0} / ${a.st.pd || 0}`],
  missions: a => [a.st.win || 0, `${a.st.win || 0} won of ${a.st.mis || 0}`],
  arrests: a => [a.st.arr || 0, `${a.st.arr || 0}`],
};
const board = k => {
  if (k === 'clans') {
    return Object.values(S.clans).map(cl => { let pk = 0, w = 0; for (const m of cl.members) { const A = S.acc[m]; if (A && A.st) { pk += A.st.pk || 0; w += A.st.win || 0; } } const tb = turfCount(cl.tag); return { name: `[${cl.tag}] ${cl.name}`, v: pk * 3 + w + tb * 25, txt: `${cl.members.length} ${cl.members.length === 1 ? 'member' : 'members'} · ${pk} kills · ${w} wins${tb ? ` · ${tb} ${tb === 1 ? 'block' : 'blocks'}` : ''}` }; })
      .sort((a, b) => b.v - a.v).slice(0, 30);
  }
  const f = LB[k] || LB.rank;
  // contas de teste automático (ci_...) não entram nas tabelas
  return Object.entries(S.acc).filter(([k, a]) => !k.startsWith('ci_') && a.st && a.last && now() - a.last < 90 * 864e5).map(([, a]) => { const [v, txt] = f(a); return { name: (tagOf(a) ? `[${tagOf(a)}] ` : '') + a.name, fac: a.fac, v, txt }; })
    .filter(r => r.v > 0).sort((a, b) => b.v - a.v).slice(0, 30);
};

// ---------------------------------------------------------------- validação dos tiros (anti-batota)
// O telemóvel diz em quem acertou; o servidor só deixa passar o que a arma podia fazer: dano por bala com a queda
// à distância, cadência (rajadas incluídas) e tem de ter havido um disparo antes. Impossível = falta; muitas faltas
// em pouco tempo = tiros ignorados durante 10 min. Não há geometria do mapa aqui: tiros através de paredes passam.
const wbase = w => { const b = String(w || '').replace(/_(?:[123]|p)$/, ''); return W[b] ? b : ''; };
// dano máximo de uma bala à distância d (margem: +7 m das modificações de alcance e +5 m do atraso das posições)
const maxShot = (ws, d) => { const [dano, , , , q0, q1, qmin] = ws; if (q1 <= 0) return dano; const x = Math.max(0, d - 12); return dano * (x <= q0 ? 1 : x >= q1 ? qmin : 1 - (1 - qmin) * (x - q0) / (q1 - q0)); };
// dano (ou atordoamento) por segundo no máximo: rajadas a 0,075 s entre balas, +7% de cadência das modificações
const maxDps = ws => { const [dano, ch, rpm, rj, , , , est] = ws; return Math.max(dano, est) * ch * rj / ((rj - 1) * 0.075 + 60 / Math.max(1, rpm)) * 1.07; };
const dist3 = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
function strike(c, why) {
  const p = c.p, t = now();
  if (!p.bad || t - p.bad.t > 60000) p.bad = { n: 0, t };
  p.bad.n++;
  if (p.bad.n >= 25 && !(p.flag > t)) { p.flag = t + 600000; S.stats.flagged = (S.stats.flagged || 0) + 1; dirty = true; console.log('anti-batota:', S.acc[p.key] && S.acc[p.key].name, why); }
}
// devolve '' se o golpe é aceitável, senão a razão (as razões com '!' contam como falta)
function checkHit(c, v, m, d, sd) {
  const p = c.p, t = now();
  if (p.flag > t) return 'flagged';
  if (!p.st.p || !v.p.st.p) return 'no_pos';
  if ((v.p.st.f & 4) || v.p.st.hp <= 0) return 'target_dead';
  // regras de PvP: nos distritos de missões só com 3+ estrelas ou na mesma missão, em lados opostos
  if (p.mm) {
    const M = p.mid && missions.get(p.mid), opp = M && v.p.mid === p.mid && (M.att.has(c.id) !== M.att.has(v.id));
    if (!opp && (p.st.n || 0) < 3 && (v.p.st.n || 0) < 3) return 'pvp_rules';
  }
  const dd = dist3(p.st.p, v.p.st.p);
  if (m.v) {   // atropelamento
    if (!(p.st.f & 8) || dd > 14 || d > 5000) return '!car';
    if (t - (p.lastCar || 0) < 400) return '!car_rate';
    p.lastCar = t; return '';
  }
  if (m.g) {   // explosões (granadas, lança-granadas, carros a rebentar)
    if (d > Math.max(GRENADE_MAX, 1000) * 1.05 || dd > 60) return '!blast';
    const gb = p.gbud || (p.gbud = { v: 2800, t });
    gb.v = Math.min(2800, gb.v + (t - gb.t) / 1000 * 900); gb.t = t;
    if (gb.v < d) return '!blast_rate';
    gb.v -= d; return '';
  }
  const wb = wbase(m.w); if (!wb) return '!weapon';
  const ws = W[wb];
  if (dd > 330) return '!range';
  if (t - (p.lastShot || 0) > 2000) return '!no_shot';
  if (d > maxShot(ws, dd) * 1.1 + 1) return '!damage';
  if (sd > ws[7] * 1.1 + 1) return '!stun';
  // reserva: 2 disparos (ou 0,35 s de fogo nas automáticas) para os golpes que a rede junta
  const rate = maxDps(ws) * 1.2, cap = Math.max(Math.max(ws[0], ws[7]) * ws[1] * ws[3] * 2, rate * 0.35);
  const b = p.bud || (p.bud = { v: cap, t });
  b.v = Math.min(cap, b.v + (t - b.t) / 1000 * rate); b.t = t;
  if (b.v + 1 < d + sd) return '!rate';
  b.v -= d + sd; return '';
}

// ---------------------------------------------------------------- messages
const killPair = new Map();
setInterval(() => { const t = now(); for (const [k, v] of killPair) if (t - v > 60000) killPair.delete(k); }, 600000);
function onMsg(c, m) {
  const t = m.t;
  if (t === 'ping') return send(c, { t: 'pong', c: m.c });
  if (t === 'hi') {
    if (m.pv !== PROTO) return err(c, 'old_client');
    const tok = str(m.tok, 64); if (tok.length < 16) return err(c, 'bad_token');
    const key = tok + '|' + num(m.slot, 0, 9, 0);
    for (const o of online()) if (o.p.key === key && o !== c) drop(o);
    let name = str(m.name, 16); if (!NAME.test(name)) name = 'Player' + Math.floor(Math.random() * 9000 + 1000);
    let A = S.acc[key];
    if (!A) { A = S.acc[key] = { name: uniqueName(name, key), fac: 'crim', clan: '', st: {}, inbox: [], t0: now() }; S.stats.joins++; }
    else if (A.name !== name) A.name = uniqueName(name, key);
    A.fac = m.fac === 'enf' ? 'enf' : 'crim'; A.last = now(); dirty = true;
    c.p = { key, room: '', fac: A.fac, rank: num(m.rank, 1, 255, 1), look: lookOf(m.look), pri: str(m.pri, 24), sec: str(m.sec, 24), theme: themeOf(m.theme), st: {}, chat: 0, hits: { t: 0, d: 0 }, shots: 0 };
    send(c, { t: 'ok', id: c.id, name: A.name, proto: PROTO, online: online().length, clan: clanOf(A) ? clanInfo(clanOf(A)) : null, inbox: A.inbox || [], friends: friendList(A) });
    clanPresence(c, true);
    friendPresence(c, true);
    return;
  }
  if (!c.p) return;
  const p = c.p, A = S.acc[p.key];
  switch (t) {
    case 'room': {
      const want = str(m.d, 40);
      if (p.room) bRoom(p.room, { t: 'pl', id: c.id }, c);
      missionLeave(c);
      p.room = ''; p.st = {}; p.ready = false;
      if (!want) return;
      const room = pickInstance(c, want);
      p.room = room; p.soc = !!m.soc; p.mm = !!m.mm;
      sendRoom(c, room, false);
      bRoom(room, { t: 'pj', ...pub(c) }, c);
      { const tm = turfMap(room); if (tm && !p.soc) send(c, { t: 'turf', map: tm, z: turfView(tm) }); }
      return;
    }
    case 'st': {
      if (!p.room) return;
      const q = Array.isArray(m.p) ? m.p : [];
      const ad = Array.isArray(m.ad) ? m.ad : [], v = Array.isArray(m.v) ? m.v : [];
      p.st = { p: [num(q[0], -4000, 4000), num(q[1], -200, 600), num(q[2], -4000, 4000)], r: num(m.r, -10, 10), ad: [num(ad[0], -1, 1), num(ad[1], -1, 1), num(ad[2], -1, 1, -1)], v: [num(v[0], -60, 60), num(v[1], -60, 60), num(v[2], -60, 60)],
        f: num(m.f, 0, 255, 0) | 0, w: m.w === 'sec' ? 'sec' : 'pri', hp: num(m.hp, 0, 5000, 1000) | 0, n: num(m.n, 0, 5, 0) | 0, car: carOf(m.car), ts: num(m.ts, 0, 1e13, 0), at: now() };
      return;
    }
    case 'look': {
      p.look = lookOf(m.look); p.pri = str(m.pri, 24) || p.pri; p.sec = str(m.sec, 24) || p.sec; p.rank = num(m.rank, 1, 255, p.rank); p.theme = themeOf(m.theme);
      if (m.fac === 'enf' || m.fac === 'crim') { p.fac = m.fac; A.fac = m.fac; }
      if (p.room) bRoom(p.room, { t: 'pu', ...pub(c) }, c);
      return;
    }
    case 'shot': {
      if (!p.room || ++p.shots > 40) return;
      const o = Array.isArray(m.o) ? m.o : [], e = Array.isArray(m.e) ? m.e : [];
      p.lastShot = now();
      // o rasto e o som só interessam a quem está a menos de 160 m
      const so = [num(o[0], -4000, 4000), num(o[1], -200, 600), num(o[2], -4000, 4000)];
      const sm = JSON.stringify({ t: 'shot', id: c.id, o: so, e: [num(e[0], -4000, 4000), num(e[1], -200, 600), num(e[2], -4000, 4000)], w: str(m.w, 24) });
      for (const q of inRoom(p.room, c)) { const qp = q.p.st.p; if (!qp || Math.hypot(qp[0] - so[0], qp[2] - so[2]) < 160) sendRaw(q, sm); }
      return;
    }
    case 'hit': {
      const v = conns.get(num(m.to, 0, 1e9, 0)); if (!v || !v.p || v.p.room !== p.room || !p.room || p.soc) return;
      if (v.p.fac === p.fac) return;
      const d = num(m.d, 0, 6000, 0), sd = num(m.s, 0, 1500, 0); if (d <= 0 && sd <= 0) return;
      const why = checkHit(c, v, m, d, sd);
      if (why) { S.stats.rejected = (S.stats.rejected || 0) + 1; if (why[0] === '!') strike(c, why); if (process.env.HITLOG) console.log('hit rejeitado', why, m.w, d, sd); return; }
      v.p.lastHit = { by: c.id, t: now() };
      send(v, { t: 'hit', by: c.id, d, s: sd, w: str(m.w, 24), g: !!m.g, v: !!m.v });
      return;
    }
    case 'died': {
      // the victim's phone reports its own death; the killer is the last real player who hit it
      // só conta quem acertou mesmo (golpe aceite há menos de 15 s) ou, numa prisão, quem está ao lado
      const k = conns.get(num(m.by, 0, 1e9, 0));
      const near = k && k.p && k.p.st.p && p.st.p && dist3(k.p.st.p, p.st.p) < 6;
      const kp = k && k.p && k.p.room === p.room && !(k.p.flag > now()) && ((p.lastHit && p.lastHit.by === k.id && now() - p.lastHit.t < 15000) || (m.arr && near)) ? k : null;
      p.lastHit = null;
      A.st.pd = (A.st.pd || 0) + (kp ? 1 : 0);
      let counted = false, war = null;
      if (kp) {
        const pair = kp.p.key + '>' + p.key, last = killPair.get(pair) || 0;
        if (now() - last > 20000) { killPair.set(pair, now()); const KA = S.acc[kp.p.key]; KA.st.pk = (KA.st.pk || 0) + 1; S.stats.kills++; counted = true;
          // guerra de clãs: o abate conta para o clã de quem matou
          const ck = KA.clan, cv = A.clan;
          if (ck && cv && ck !== cv) for (const w of S.wars || []) {
            if ((w.a === ck && w.b === cv) || (w.a === cv && w.b === ck)) { if (w.a === ck) w.sa++; else w.sb++; war = { a: w.a, b: w.b, sa: w.sa, sb: w.sb }; }
          }
        }
      }
      dirty = true;
      if (p.room) {
        const kn = kp ? S.acc[kp.p.key].name : '';
        for (const o of inRoom(p.room)) send(o, { t: 'kill', k: kp ? kp.id : 0, kn, kfac: kp ? kp.p.fac : '', v: c.id, vn: A.name, vfac: p.fac, w: str(m.w, 24), arr: !!m.arr, ok: counted, war });
      }
      return;
    }
    case 'chat': {
      const msg = str(m.m, 140).trim(); if (!msg) return;
      const tt = now(); if (tt - p.chat < 1200) return err(c, 'slow_down', 'chat'); p.chat = tt;
      const out = { t: 'chat', ch: '', from: A.name, tag: tagOf(A), fac: p.fac, m: msg, at: tt };
      if (m.ch === 'c') { const cl = clanOf(A); if (!cl) return err(c, 'no_clan', 'chat'); out.ch = 'c'; for (const k of cl.members) { const o = byKey(k); if (o) send(o, out); } }
      else if (m.ch === 'p') { const g = groupOf(c); if (!g) return err(c, 'no_group', 'chat'); out.ch = 'p'; for (const id of g.ids) { const o = conns.get(id); if (o && o.p) send(o, out); } }
      else if (m.ch === 'g') { out.ch = 'g'; bAll(out); }
      else { if (!p.room) return; out.ch = 'd'; for (const o of inRoom(p.room)) send(o, out); }
      return;
    }
    case 'stats': {
      const s = m.s || {};
      A.st = { ...A.st, mis: num(s.mis, 0, 1e7, 0) | 0, win: num(s.win, 0, 1e7, 0) | 0, arr: num(s.arr, 0, 1e7, 0) | 0, rank: num(s.rank, 1, 255, 1) | 0, threat: num(s.threat, 0, 3, 0) | 0 };
      p.rank = A.st.rank; dirty = true;
      return;
    }
    case 'lb': return send(c, { t: 'lb', k: str(m.k, 12), rows: board(str(m.k, 12)) });
    case 'inbox_ok': { const n = num(m.n, 0, 100, 0) | 0; A.inbox = (A.inbox || []).slice(n); dirty = true; return; }
    // ------------- market
    case 'mlist': {
      mktExpire();
      const all = Object.values(S.mkt).filter(l => l.seller !== p.key).sort((a, b) => b.t - a.t).slice(0, 200).map(l => mktView(l, p.key));
      const mine = Object.values(S.mkt).filter(l => l.seller === p.key).map(l => mktView(l, p.key));
      return send(c, { t: 'mkt', l: all, mine });
    }
    case 'mpost': {
      const key = str(m.key, 96), price = num(m.price, 1, 5e6, 0) | 0, hrs = MKT_HOURS.includes(m.h) ? m.h : 24;
      if (!KEY.test(key) || price < 1) return err(c, 'bad_listing', 'mkt');
      if (Object.values(S.mkt).filter(l => l.seller === p.key).length >= MKT_MAX_PER) return err(c, 'too_many_listings', 'mkt');
      const id = rid(6);
      S.mkt[id] = { id, seller: p.key, sname: A.name, key, price, t: now(), end: now() + hrs * 3600e3, fac: p.fac };
      dirty = true;
      return send(c, { t: 'mpost', ok: true, l: mktView(S.mkt[id], p.key), cid: str(m.cid, 24) });
    }
    case 'mbuy': {
      const l = S.mkt[str(m.id, 16)];
      if (!l) return send(c, { t: 'mbuy', ok: false, id: str(m.id, 16), e: 'gone' });
      if (l.seller === p.key) return send(c, { t: 'mbuy', ok: false, id: l.id, e: 'own' });
      delete S.mkt[l.id]; S.stats.sales++; dirty = true;
      inbox(l.seller, { k: 'sold', id: l.id, key: l.key, price: l.price, buyer: A.name });
      return send(c, { t: 'mbuy', ok: true, id: l.id, key: l.key, price: l.price, seller: l.sname });
    }
    case 'mcancel': {
      const l = S.mkt[str(m.id, 16)];
      if (!l || l.seller !== p.key) return send(c, { t: 'mcancel', ok: false, id: str(m.id, 16) });
      delete S.mkt[l.id]; dirty = true;
      return send(c, { t: 'mcancel', ok: true, id: l.id, key: l.key });
    }
    // ------------- prontos para missões contra jogadores reais
    case 'ready': {
      const on = !!m.on && p.mm && !p.mid;
      if (on && !p.ready) p.readyAt = now();
      p.ready = on;
      return;
    }
    // ------------- missões: o anfitrião (líder dos atacantes) corre a missão e manda o estado; os outros mandam ações
    case 'mrel': {
      const M = missions.get(p.mid); if (!M) return;
      const d = m.d && typeof m.d === 'object' ? m.d : {};
      if (JSON.stringify(d).length > 6000) return;
      for (const id of M.ids) { if (id === c.id) continue; const o = conns.get(id); if (o && o.p) send(o, { t: 'mrel', mid: M.id, from: c.id, d }); }
      return;
    }
    case 'mquit': { missionLeave(c); return; }
    case 'mneed': {
      const M = missions.get(p.mid); if (!M || M.host !== c.id) return;
      if (m.side === 'att' || m.side === 'def') { M.need = m.side; M.needAt = now(); }
      return;
    }
    case 'witness': {
      // um agente real testemunha um criminoso real com crimes à vista: missão de perseguição (o agente é o anfitrião)
      const v = conns.get(num(m.id, 0, 1e9, 0));
      if (!v || !v.p || v.p.room !== p.room || !p.room || p.soc || p.mid || v.p.mid) return err(c, 'cant_witness', 'witness');
      if (p.fac !== 'enf' || v.p.fac !== 'crim' || !((v.p.st.f || 0) & 64)) return err(c, 'cant_witness', 'witness');
      const a = p.st.p, b = v.p.st.p; if (!a || !b || Math.hypot(a[0] - b[0], a[2] - b[2]) > 70) return err(c, 'too_far', 'witness');
      makeMission(p.room, freeTeam(c), freeTeam(v), 'enf', { kind: 'testemunho', alvo: v.id });
      S.stats.witness = (S.stats.witness || 0) + 1; dirty = true;
      return;
    }
    case 'mend': {
      const M = missions.get(p.mid); if (!M || M.host !== c.id) return;
      for (const id of M.ids) { const o = conns.get(id); if (o && o.p) { o.p.mid = ''; if (o !== c) send(o, { t: 'mend', mid: M.id, win: !!m.win }); } }
      missions.delete(M.id);
      return;
    }
    // ------------- grupos (até 4, mesma fação)
    case 'ginv': {
      const o = conns.get(num(m.id, 0, 1e9, 0)); if (!o || !o.p || o === c) return;
      if (o.p.fac !== p.fac) return err(c, 'other_faction', 'group');
      const g = groupOf(c) || newGroup(c);
      if (g.ids.length >= 4) return err(c, 'group_full', 'group');
      if (groupOf(o) && groupOf(o).ids.length > 1) return err(c, 'already_grouped', 'group');
      g.inv.add(o.id);
      send(o, { t: 'ginv', gid: g.id, from: c.id, name: A.name });
      return;
    }
    case 'gacc': {
      const g = groups.get(str(m.gid, 16)); if (!g || !g.inv.has(c.id)) return err(c, 'invite_gone', 'group');
      if (groupOf(c)) groupLeave(c);
      const lead = conns.get(g.ids[0]); if (!lead || !lead.p || lead.p.fac !== p.fac) return err(c, 'invite_gone', 'group');
      if (g.ids.length >= 4) return err(c, 'group_full', 'group');
      g.inv.delete(c.id); g.ids.push(c.id); p.gid = g.id;
      groupSync(g);
      return;
    }
    case 'gleave': { groupLeave(c); send(c, { t: 'group', g: null }); return; }
    // ------------- amigos
    case 'fadd': {
      const want = str(m.name, 16).toLowerCase(); if (!want) return;
      const k = Object.keys(S.acc).find(k2 => !k2.startsWith('ci_') && S.acc[k2].name.toLowerCase() === want);
      if (!k) return err(c, 'no_such_player', 'friends');
      if (k === p.key) return err(c, 'thats_you', 'friends');
      A.friends = [...new Set([...(A.friends || []), k])].slice(0, 100); dirty = true;
      return send(c, { t: 'friends', l: friendList(A) });
    }
    case 'fdel': {
      const want = str(m.name, 16).toLowerCase();
      A.friends = (A.friends || []).filter(k => !S.acc[k] || S.acc[k].name.toLowerCase() !== want); dirty = true;
      return send(c, { t: 'friends', l: friendList(A) });
    }
    case 'flist': return send(c, { t: 'friends', l: friendList(A) });
    case 'here': {
      if (!p.room) return send(c, { t: 'here', l: [] });
      // jogadores reais nesta sala (para convidar para o grupo ou juntar aos amigos)
      return send(c, { t: 'here', l: inRoom(p.room, c).map(o => ({ id: o.id, name: S.acc[o.p.key].name, fac: o.p.fac, tag: tagOf(S.acc[o.p.key]), rank: o.p.rank, g: (groupOf(o) ? groupOf(o).ids.length : 0) > 1 })) });
    }
    // ------------- clans
    case 'clist': {
      const q = str(m.q, 24).toLowerCase();
      const l = Object.values(S.clans).filter(cl => !q || cl.name.toLowerCase().includes(q) || cl.tag.toLowerCase().includes(q))
        .map(cl => ({ tag: cl.tag, name: cl.name, n: cl.members.length, on: cl.members.filter(k => byKey(k)).length, fac: S.acc[cl.owner] ? S.acc[cl.owner].fac : '' }))
        .sort((a, b) => b.on - a.on || b.n - a.n).slice(0, 40);
      return send(c, { t: 'clist', l });
    }
    case 'cinfo': { const cl = clanOf(A); return send(c, { t: 'clan', clan: cl ? clanInfo(cl) : null }); }
    case 'ccreate': {
      if (clanOf(A)) return err(c, 'already_in_clan', 'clan');
      const tag = str(m.tag, 4).toUpperCase(), name = str(m.name, 24).trim();
      if (!TAG.test(tag) || !/^[A-Za-z0-9 _.'&-]{3,24}$/.test(name)) return err(c, 'bad_clan', 'clan');
      if (S.clans[tag]) return err(c, 'tag_taken', 'clan');
      if (Object.values(S.clans).some(cl => cl.name.toLowerCase() === name.toLowerCase())) return err(c, 'name_taken', 'clan');
      S.clans[tag] = { tag, name, owner: p.key, members: [p.key], t0: now(), msg: '' }; A.clan = tag; dirty = true;
      send(c, { t: 'clan', clan: clanInfo(S.clans[tag]), made: true });
      if (p.room) bRoom(p.room, { t: 'pu', ...pub(c) }, c);
      return;
    }
    case 'cjoin': {
      if (clanOf(A)) return err(c, 'already_in_clan', 'clan');
      const cl = S.clans[str(m.tag, 4).toUpperCase()]; if (!cl) return err(c, 'no_such_clan', 'clan');
      if (cl.members.length >= 50) return err(c, 'clan_full', 'clan');
      cl.members.push(p.key); A.clan = cl.tag; dirty = true;
      for (const k of cl.members) { const o = byKey(k); if (o && o !== c) send(o, { t: 'cevt', m: `${A.name} joined the clan` }); }
      send(c, { t: 'clan', clan: clanInfo(cl), joined: true });
      if (p.room) bRoom(p.room, { t: 'pu', ...pub(c) }, c);
      return;
    }
    case 'cleave': {
      const cl = clanOf(A); if (!cl) return;
      cl.members = cl.members.filter(k => k !== p.key); cl.officers = (cl.officers || []).filter(k => k !== p.key); A.clan = '';
      if (!cl.members.length) { delete S.clans[cl.tag]; S.wars = (S.wars || []).filter(w => w.a !== cl.tag && w.b !== cl.tag); }
      else { if (cl.owner === p.key) cl.owner = cl.officers[0] || cl.members[0]; cl.officers = cl.officers.filter(k => k !== cl.owner); clanEvt(cl, `${A.name} left the clan`); clanSync(cl); }
      dirty = true;
      send(c, { t: 'clan', clan: null, left: true });
      if (p.room) bRoom(p.room, { t: 'pu', ...pub(c) }, c);
      return;
    }
    case 'cmsg': {
      const cl = clanOf(A); if (!cl || clanRole(cl, p.key) === 'member') return err(c, 'not_owner', 'clan');
      cl.msg = str(m.m, 160); dirty = true;
      return clanSync(cl);
    }
    case 'cpromote': case 'cdemote': case 'ckick': case 'ctransfer': {
      const cl = clanOf(A); if (!cl) return;
      const me = clanRole(cl, p.key), want = str(m.name, 16).toLowerCase();
      const k = cl.members.find(k2 => S.acc[k2] && S.acc[k2].name.toLowerCase() === want); if (!k || k === p.key) return;
      const them = clanRole(cl, k), T = S.acc[k];
      cl.officers = cl.officers || [];
      if (t === 'ckick') {
        if (me === 'member' || them === 'leader' || (me === 'officer' && them === 'officer')) return err(c, 'not_owner', 'clan');
        cl.members = cl.members.filter(x => x !== k); cl.officers = cl.officers.filter(x => x !== k); T.clan = '';
        const o = byKey(k); if (o) { send(o, { t: 'clan', clan: null, left: true }); send(o, { t: 'cevt', m: `You were removed from [${cl.tag}]` }); if (o.p.room) bRoom(o.p.room, { t: 'pu', ...pub(o) }, o); }
        clanEvt(cl, `${T.name} was removed from the clan`);
      } else {
        if (me !== 'leader') return err(c, 'not_owner', 'clan');
        if (t === 'cpromote' && them === 'member') { cl.officers.push(k); clanEvt(cl, `${T.name} is now an officer`); }
        if (t === 'cdemote' && them === 'officer') { cl.officers = cl.officers.filter(x => x !== k); clanEvt(cl, `${T.name} is a member again`); }
        if (t === 'ctransfer') { cl.owner = k; cl.officers = [...cl.officers.filter(x => x !== k), p.key]; clanEvt(cl, `${T.name} now leads the clan`); }
      }
      dirty = true; return clanSync(cl);
    }
    // ------------- trocas cara a cara (a menos de 6 m, na mesma sala)
    case 'tinv': {
      const o = conns.get(num(m.to, 0, 1e9, 0) | 0);
      if (!o || !o.p || o === c) return err(c, 'no_player', 'trade');
      if (tradeOf(c) || tradeOf(o)) return err(c, 'busy', 'trade');
      if (!near(c, o, 6)) return err(c, 'too_far', 'trade');
      tinvs.set(c.id + '>' + o.id, now());
      send(o, { t: 'tinv', from: c.id, name: A.name });
      return send(c, { t: 'tsent', to: o.id, name: S.acc[o.p.key].name });
    }
    case 'tacc': {
      const o = conns.get(num(m.from, 0, 1e9, 0) | 0), k = (o ? o.id : -1) + '>' + c.id, t0 = tinvs.get(k);
      tinvs.delete(k);
      if (!o || !o.p || !t0 || now() - t0 > 60000) return err(c, 'expired', 'trade');
      if (tradeOf(c) || tradeOf(o)) return err(c, 'busy', 'trade');
      if (!near(c, o, 8)) return err(c, 'too_far', 'trade');
      const T = { id: rid(6), a: o.id, b: c.id, off: { [o.id]: { items: [], cash: 0 }, [c.id]: { items: [], cash: 0 } }, ok: {} };
      trades.set(T.id, T); o.p.tid = T.id; p.tid = T.id;
      return tradeSync(T);
    }
    case 'tno': { tinvs.delete((num(m.from, 0, 1e9, 0) | 0) + '>' + c.id); const o = conns.get(num(m.from, 0, 1e9, 0) | 0); if (o) send(o, { t: 'tno', name: A.name }); return; }
    case 'toff': {
      const T = tradeOf(c); if (!T) return;
      const items = (Array.isArray(m.items) ? m.items : []).slice(0, 8).map(x => str(x, 96)).filter(x => KEY.test(x) && /^(mh|cor|roupa|carro):/.test(x));
      T.off[c.id] = { items: [...new Set(items)], cash: num(m.cash, 0, 5e6, 0) | 0 }; T.ok = {};
      return tradeSync(T);
    }
    case 'tok': {
      const T = tradeOf(c); if (!T) return;
      T.ok[c.id] = true;
      const a = conns.get(T.a), b = conns.get(T.b);
      if (!a || !b) return tradeEnd(T, 'left');
      if (!(T.ok[T.a] && T.ok[T.b])) return tradeSync(T);
      if (!near(a, b, 10)) return tradeEnd(T, 'too_far');
      trades.delete(T.id); a.p.tid = ''; b.p.tid = '';
      S.stats.trades = (S.stats.trades || 0) + 1; dirty = true;
      send(a, { t: 'tdone', give: T.off[a.id], get: T.off[b.id], with: S.acc[b.p.key].name });
      send(b, { t: 'tdone', give: T.off[b.id], get: T.off[a.id], with: S.acc[a.p.key].name });
      return;
    }
    case 'tcancel': { const T = tradeOf(c); if (T) tradeEnd(T, 'cancelled'); return; }
    case 'cwar': {
      const cl = clanOf(A); if (!cl || clanRole(cl, p.key) === 'member') return err(c, 'not_owner', 'clan');
      const tag = str(m.tag, 4).toUpperCase(), foe = S.clans[tag];
      if (!foe || tag === cl.tag) return err(c, 'no_such_clan', 'clan');
      if (warsOf(cl.tag).some(w => w.a === tag || w.b === tag)) return err(c, 'already_at_war', 'clan');
      if (warsOf(cl.tag).length >= 3 || warsOf(tag).length >= 3) return err(c, 'too_many_wars', 'clan');
      S.wars = S.wars || []; S.wars.push({ a: cl.tag, b: tag, sa: 0, sb: 0, t0: now(), end: now() + 3 * 864e5 }); dirty = true;
      clanEvt(cl, `War declared on [${tag}] ${foe.name} for 3 days: every kill between the clans counts`);
      clanEvt(foe, `[${cl.tag}] ${cl.name} declared war on your clan for 3 days`);
      clanSync(cl); clanSync(foe);
      return;
    }
  }
}

// look, theme and car are relayed as sent, within size limits (other phones only draw them)
function lookOf(v) {
  if (!v || typeof v !== 'object' || Array.isArray(v)) return {};
  return JSON.stringify(v).length < 60000 ? v : {};   // desenhos de símbolos (até 50 camadas) vêm dentro
}
function themeOf(v) {
  if (!v || typeof v !== 'object') return null;
  const s = JSON.stringify(v); return s.length < 3000 ? v : null;
}
function carOf(v) {
  if (!v || typeof v !== 'object') return null;
  const q = Array.isArray(v.p) ? v.p : [], r = Array.isArray(v.q) ? v.q : [];
  const pt = v.pt && typeof v.pt === 'object' && !Array.isArray(v.pt) && JSON.stringify(v.pt).length < 400 ? v.pt : {};
  return { m: str(v.m, 24), id: str(v.id, 24), c: str(v.c, 12), pt, p: [num(q[0], -4000, 4000), num(q[1], -200, 600), num(q[2], -4000, 4000)], q: [num(r[0], -1, 1), num(r[1], -1, 1), num(r[2], -1, 1), num(r[3], -1, 1, 1)], s: num(v.s, -100, 400, 0) };
}

// ---------------------------------------------------------------- territórios de clã
// Os mapas de missões dividem-se em blocos de 64 m. Um clã toma um bloco ficando lá (a pé e vivo) sem nenhum membro de
// outro clã: 90 pontos, 2 por segundo e por membro (até 3). O bloco fica do clã até outro o tomar ou ficar 7 dias sem visitas.
const TURF_CELL = 64, TURF_CAP = 90, TURF_IDLE = 7 * 864e5;
const turfProg = {};   // mapa -> bloco -> {tag, v}
const turfMap = r => { const b = baseOf(r); return (!b || b.startsWith('fc_') || b.startsWith('plaza')) ? '' : b.replace(/_(\d+|oc)$/, ''); };
const turfName = zid => { const [x, z] = zid.split(',').map(Number); return String.fromCharCode(65 + (((x + 8) % 26) + 26) % 26) + (z + 10); };
const turfCount = tag => { let n = 0; for (const own of Object.values(S.turf || {})) for (const o of Object.values(own)) if (o.tag === tag) n++; return n; };
const turfView = map => {
  const out = {};
  for (const [z, o] of Object.entries((S.turf || {})[map] || {})) out[z] = [o.tag, 0, ''];
  for (const [z, g] of Object.entries(turfProg[map] || {})) if (g.v > 0) { out[z] = out[z] || ['', 0, '']; out[z][1] = Math.min(99, Math.round(g.v / TURF_CAP * 100)); out[z][2] = g.tag; }
  return out;
};
const turfSend = map => { const z = turfView(map); for (const c of online()) if (c.p.room && !c.p.soc && turfMap(c.p.room) === map) send(c, { t: 'turf', map, z }); };
setInterval(() => {
  S.turf = S.turf || {};
  const t = now(), pres = {};
  for (const c of online()) {
    const p = c.p; if (!p.room || p.soc) continue;
    const map = turfMap(p.room), tag = tagOf(S.acc[p.key]); if (!map || !tag) continue;
    const st = p.st; if (!st || !st.p || t - (st.at || 0) > 5000 || (st.f & 4) || (st.f & 8)) continue;
    const zid = Math.floor(st.p[0] / TURF_CELL) + ',' + Math.floor(st.p[2] / TURF_CELL);
    const zm = (pres[map] = pres[map] || {}), zz = (zm[zid] = zm[zid] || {});
    zz[tag] = (zz[tag] || 0) + 1;
  }
  for (const map of new Set([...Object.keys(pres), ...Object.keys(turfProg), ...Object.keys(S.turf)])) {
    const own = S.turf[map] = S.turf[map] || {}, prog = turfProg[map] = turfProg[map] || {};
    let ch = false;
    for (const zid of new Set([...Object.keys(pres[map] || {}), ...Object.keys(prog)])) {
      const here = (pres[map] || {})[zid] || {}, tags = Object.keys(here), o = own[zid], g = prog[zid];
      if (o && here[o.tag]) o.seen = t;
      if (tags.length === 1 && (!o || o.tag !== tags[0])) {
        const tg = tags[0], add = 4 * Math.min(3, here[tg]);   // corre de 2 em 2 s: 2 pontos/s por membro
        if (!g || g.tag !== tg) prog[zid] = { tag: tg, v: add }; else g.v += add;
        ch = true;
        if (prog[zid].v >= TURF_CAP) {
          const old = o ? o.tag : '', zn = turfName(zid), mn = map[0].toUpperCase() + map.slice(1);
          own[zid] = { tag: tg, t, seen: t }; delete prog[zid]; dirty = true;
          if (S.clans[tg]) { clanEvt(S.clans[tg], `Your clan took block ${zn} in ${mn}`); clanSync(S.clans[tg]); }
          if (old && S.clans[old]) { clanEvt(S.clans[old], `[${tg}] took your block ${zn} in ${mn}`); clanSync(S.clans[old]); }
        }
      } else if (!tags.length && g) { g.v -= 4; if (g.v <= 0) delete prog[zid]; ch = true; }
      else if (g && o && tags.length === 1 && tags[0] === o.tag) { delete prog[zid]; ch = true; }   // o dono defendeu
    }
    for (const [zid, o] of Object.entries(own)) if (t - (o.seen || o.t) > TURF_IDLE || !S.clans[o.tag]) { delete own[zid]; ch = true; dirty = true; }
    if (ch) turfSend(map);
  }
}, 2000);

// ---------------------------------------------------------------- trocas
const trades = new Map(), tinvs = new Map();
const tradeOf = c => (c.p && c.p.tid && trades.has(c.p.tid)) ? trades.get(c.p.tid) : null;
const near = (a, b, d) => !!(a.p && b.p && a.p.room && a.p.room === b.p.room && a.p.st && b.p.st && a.p.st.p && b.p.st.p && Math.hypot(a.p.st.p[0] - b.p.st.p[0], a.p.st.p[2] - b.p.st.p[2]) <= d);
const tradeSync = T => {
  const nm = id => { const o = conns.get(id); return o && o.p ? S.acc[o.p.key].name : '?'; };
  const view = { id: T.id, a: T.a, b: T.b, na: nm(T.a), nb: nm(T.b), off: T.off, ok: T.ok };
  for (const id of [T.a, T.b]) { const o = conns.get(id); if (o) send(o, { t: 'trade', tr: view }); }
};
function tradeEnd(T, why) {
  trades.delete(T.id);
  for (const id of [T.a, T.b]) { const o = conns.get(id); if (o && o.p) { o.p.tid = ''; send(o, { t: 'trade', tr: null, why }); } }
}
setInterval(() => { const t = now(); for (const [k, v] of tinvs) if (t - v > 60000) tinvs.delete(k); }, 30000);

// ---------------------------------------------------------------- grupos
const groups = new Map();
const groupOf = c => (c.p && c.p.gid && groups.has(c.p.gid)) ? groups.get(c.p.gid) : null;
const newGroup = c => { const g = { id: rid(6), ids: [c.id], inv: new Set() }; groups.set(g.id, g); c.p.gid = g.id; return g; };
const groupSync = g => {
  const view = { id: g.id, lead: g.ids[0], members: g.ids.map(id => conns.get(id)).filter(o => o && o.p).map(o => ({ id: o.id, name: S.acc[o.p.key].name, fac: o.p.fac, room: o.p.room, rank: o.p.rank })) };
  for (const id of g.ids) { const o = conns.get(id); if (o && o.p) send(o, { t: 'group', g: view }); }
};
function groupLeave(c) {
  const g = groupOf(c); if (!g) return;
  g.ids = g.ids.filter(id => id !== c.id); c.p.gid = '';
  if (g.ids.length <= 1) { for (const id of g.ids) { const o = conns.get(id); if (o && o.p) { o.p.gid = ''; send(o, { t: 'group', g: null }); } } groups.delete(g.id); }
  else groupSync(g);
}

// ---------------------------------------------------------------- amigos
function friendList(A) {
  return (A.friends || []).filter(k => S.acc[k]).map(k => { const F = S.acc[k], o = byKey(k);
    return { name: F.name, fac: F.fac, tag: tagOf(F), on: !!o, room: o ? o.p.room : '', last: F.last || 0 }; })
    .sort((a, b) => (b.on - a.on) || a.name.localeCompare(b.name));
}
function friendPresence(c, on) {
  const A = S.acc[c.p.key]; if (!A) return;
  for (const o of online()) { if (o === c) continue; const B = S.acc[o.p.key]; if (B && (B.friends || []).includes(c.p.key)) send(o, { t: 'fpres', name: A.name, on }); }
}

// ---------------------------------------------------------------- missões entre jogadores reais
// Em cada sala de missões, de 3 em 3 s: grupos (ou jogadores sozinhos) prontos de uma fação contra os da outra.
const missions = new Map();
function missionLeave(c) {
  const M = missions.get(c.p.mid); c.p.mid = ''; if (!M) return;
  M.ids.delete(c.id); M.att.delete(c.id); M.def.delete(c.id);
  if (M.host === c.id || M.ids.size === 0) {
    for (const id of M.ids) { const o = conns.get(id); if (o && o.p) { o.p.mid = ''; send(o, { t: 'mabort', mid: M.id }); } }
    missions.delete(M.id);
  } else { const h = conns.get(M.host); if (h && h.p) send(h, { t: 'mleft', mid: M.id, id: c.id }); }
}
function makeMission(room, att, def, attFac, extra) {
  const M = { id: rid(5), host: att[0], ids: new Set([...att, ...def]), att: new Set(att), def: new Set(def), attFac, room, t0: now(), need: '', needAt: 0 };
  missions.set(M.id, M);
  const names = ids => ids.map(id => S.acc[conns.get(id).p.key].name);
  const msg = { t: 'mm', mid: M.id, host: M.host, ...extra, att: { fac: attFac, ids: att, names: names(att) }, def: { fac: attFac === 'crim' ? 'enf' : 'crim', ids: def, names: names(def) } };
  for (const id of M.ids) { const o = conns.get(id); o.p.mid = M.id; o.p.ready = false; send(o, msg); }
  return M;
}
// quem está livre no grupo de c (nesta sala), com c à frente
const freeTeam = c => { const g = groupOf(c); const ids = g ? g.ids.filter(id => { const o = conns.get(id); return o && o.p && o.p.room === c.p.room && !o.p.mid; }) : [c.id]; return [c.id, ...ids.filter(id => id !== c.id)]; };
setInterval(() => {
  const t = now();
  for (const M of missions.values()) if (t - M.t0 > 25 * 60e3) { for (const id of M.ids) { const o = conns.get(id); if (o && o.p) { o.p.mid = ''; send(o, { t: 'mabort', mid: M.id }); } } missions.delete(M.id); }
  // todas as instâncias do mesmo distrito entram no mesmo sorteio (como o APB desde 2024)
  const rooms = new Map();
  for (const c of online()) if (c.p.room && c.p.mm && c.p.ready && !c.p.mid) { const b = baseOf(c.p.room); if (!rooms.has(b)) rooms.set(b, []); rooms.get(b).push(c); }
  for (const [base, list] of rooms) {
    // equipas: o grupo inteiro (os que estão nesta sala e livres) se o líder estiver pronto; senão cada um sozinho
    const seen = new Set(), teams = { crim: [], enf: [] };
    for (const c of list.sort((a, b) => a.p.readyAt - b.p.readyAt)) {
      if (seen.has(c.id)) continue;
      const g = groupOf(c);
      let ids = [c.id];
      if (g) {
        const lead = conns.get(g.ids[0]);
        if (lead !== c && lead && lead.p && lead.p.room === c.p.room) continue;   // o líder decide pelo grupo
        ids = g.ids.filter(id => { const o = conns.get(id); return o && o.p && o.p.room === c.p.room && !o.p.mid; });
      }
      ids.forEach(id => seen.add(id));
      teams[c.p.fac].push(ids);
    }
    const roomOfTeam = ids => conns.get(ids[0]).p.room;
    const fits = (ids, room) => inRoom(room).length + ids.filter(id => conns.get(id).p.room !== room).length <= ROOM_CAP + MISSION_EXTRA;
    let tries = 0;
    while (teams.crim.length && teams.enf.length && tries++ < 50) {
      const cr = teams.crim.shift(), en = teams.enf.shift();
      const attFac = Math.random() < 0.5 ? 'crim' : 'enf';
      const att = attFac === 'crim' ? cr : en, def = attFac === 'crim' ? en : cr;
      // instâncias diferentes: a missão joga-se na do líder atacante (ou na dos defensores, se não houver lugar)
      let room = roomOfTeam(att);
      if (roomOfTeam(def) !== room && !fits(def, room)) { room = roomOfTeam(def); if (!fits(att, room)) { teams.crim.push(cr); teams.enf.push(en); continue; } }
      for (const id of [...att, ...def]) moveTo(conns.get(id), room, ROOM_CAP + MISSION_EXTRA);
      makeMission(room, att, def, attFac, {});
      S.stats.matches = (S.stats.matches || 0) + 1; dirty = true;
    }
    // reforços (como no APB): numa missão desequilibrada desta sala entra um grupo pronto do lado com menos gente
    for (const M of missions.values()) {
      if (baseOf(M.room) !== base) continue;
      const na = M.att.size, nd = M.def.size; if (!na || !nd) continue;
      // lado com menos gente; com os lados iguais, o lado que o anfitrião pediu (a perder por 2 fases ou mais), até 8 por lado
      let side = '', maxN = 0;
      if (na !== nd) { side = na < nd ? 'att' : 'def'; maxN = Math.abs(na - nd); }
      else if (M.need && t - M.needAt < 20000) { side = M.need; maxN = Math.min(4, 8 - M[side].size); }
      if (!side || maxN <= 0) continue;
      const fac = side === 'att' ? M.attFac : (M.attFac === 'crim' ? 'enf' : 'crim');
      const pool = teams[fac], i = pool.findIndex(ids => ids.length <= maxN && fits(ids, M.room));
      if (i < 0) continue;
      const joiners = pool.splice(i, 1)[0];
      for (const id of joiners) moveTo(conns.get(id), M.room, ROOM_CAP + MISSION_EXTRA);
      const names = ids => ids.map(id => S.acc[conns.get(id).p.key].name);
      for (const id of joiners) { M.ids.add(id); M[side].add(id); }
      const full = { t: 'mm', mid: M.id, host: M.host, join: true,
        att: { fac: M.attFac, ids: [...M.att], names: names([...M.att]) }, def: { fac: M.attFac === 'crim' ? 'enf' : 'crim', ids: [...M.def], names: names([...M.def]) } };
      for (const id of joiners) { const o = conns.get(id); o.p.mid = M.id; o.p.ready = false; send(o, full); }
      for (const id of M.ids) { if (joiners.includes(id)) continue; const o = conns.get(id); if (o && o.p) send(o, { t: 'mjoin', mid: M.id, side, ids: joiners, names: names(joiners) }); }
      M.need = ''; S.stats.backups = (S.stats.backups || 0) + 1; dirty = true;
    }
  }
}, 3000);

// ---------------------------------------------------------------- snapshots (10 Hz per room)
// Cada estado é convertido em texto uma vez por volta. Quem está perto (ou na mesma missão/grupo) vai a 10 Hz;
// a 70–150 m a ~3 Hz; mais longe a 1 Hz (no telemóvel, os de longe esperam mais antes de mexer, sem saltos).
// Os dados fixos do carro (modelo, cor, peças) só vão de segundo a segundo; o resto do tempo só posição e rotação.
let snapTick = 0;
setInterval(() => {
  snapTick++;
  const rooms = new Map();
  for (const c of online()) { if (!c.p.room) continue; if (!rooms.has(c.p.room)) rooms.set(c.p.room, []); rooms.get(c.p.room).push(c); }
  const t = now();
  for (const list of rooms.values()) {
    if (list.length < 2) { for (const c of list) c.p.shots = 0; continue; }
    const live = list.filter(c => c.p.st.p && t - c.p.st.at < 3000);
    const txt = new Map();
    for (const c of live) {
      const s = c.p.st; let car = s.car;
      if (car && (snapTick + c.id) % 10 !== 0) car = { p: car.p, q: car.q, s: car.s };
      // a direção da mira só interessa quando aponta (bandeira 2); sem ela o telemóvel usa a rotação
      txt.set(c.id, JSON.stringify([c.id, s.p, s.r, (s.f & 2) ? s.ad : 0, s.v, s.f, s.w, s.hp, s.n, car, s.ts]));
    }
    for (const c of list) {
      c.p.shots = 0;
      // telemóvel com a rede lenta: não acumular estados velhos no servidor (salta esta volta; muito atrás → corta)
      const wl = c.sock.writableLength || 0;
      if (wl > 4 << 20) { drop(c); continue; }
      if (wl > 256 << 10) continue;
      const me = c.p.st.p, g = c.p.gid, mid = c.p.mid, parts = [];
      for (const o of live) {
        if (o === c) continue;
        let every = 1;
        if (me && !(mid && o.p.mid === mid) && !(g && o.p.gid === g)) {
          const d = Math.hypot(me[0] - o.p.st.p[0], me[2] - o.p.st.p[2]);
          every = d < 70 ? 1 : d < 150 ? 3 : 10;
        }
        if (every === 1 || (snapTick + o.id) % every === 0) parts.push(txt.get(o.id));
      }
      if (parts.length) sendRaw(c, '{"t":"s","l":[' + parts.join(',') + '],"at":' + t + '}');
    }
  }
}, TICK_MS);

srv.listen(PORT, '127.0.0.1', () => console.log('DISTRITO server on', PORT, 'proto', PROTO));
