// VANTAGE - servidor do jogo (Node sem dependências).
//  - HTTP: /saude (estado) e /ws (WebSocket: mensagens JSON de controlo + tempo real em binário de reserva)
//  - UDP (porta VANTAGE_UDP): tempo real (entradas e snapshots) quando a rede deixa
//  - 128 ticks por segundo, partidas 5v5 com bots a completar as equipas
import http from 'node:http';
import dgram from 'node:dgram';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from './world.mjs';
import { Nav } from './nav.mjs';
import { Match, RANGE } from './match.mjs';
import { Bot } from './bots.mjs';
import { Profiles } from './profiles.mjs';
import { Parties, takeGroups, assignTeams } from './parties.mjs';
import { PV, T_INPUT, T_PING, T_PONG, T_BIND, T_BOUND, readInputs } from './proto.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const DATA = path.join(here, '..', 'game', 'data');
const PORT = +(process.env.PORT || 3260);
const UDP_PORT = +(process.env.VANTAGE_UDP || 7790);
const STATE = process.env.STATE_DIRECTORY || process.env.VANTAGE_STATE || path.join(here, '.state');
fs.mkdirSync(STATE, { recursive: true });

const cfg0 = JSON.parse(fs.readFileSync(path.join(DATA, 'config.json')));
// mapas da rotação (config.maps; sem a lista, só config.map). A impressão dos dados junta-os pela mesma ordem que o
// cliente (game/src/core/data.gd): config, armas, mapas..., agentes, skins.
const MAP_FILES = cfg0.maps && cfg0.maps.length ? cfg0.maps : [cfg0.map];
const files = ['config.json', 'weapons.json', ...MAP_FILES, 'agents.json', 'skins.json'];
const raw = Object.fromEntries(files.map(f => [f, fs.readFileSync(path.join(DATA, f))]));
const DATA_HASH = crypto.createHash('sha256').update(Buffer.concat(files.map(f => raw[f]))).digest('hex').slice(0, 16);
const cfg = JSON.parse(raw['config.json']);
// testes locais: VANTAGE_FAST=1 encurta a escolha de agente e a fase de compras (nunca em produção)
// testes/capturas: VANTAGE_LOADS=N muda a duração do ecrã VS
if (process.env.VANTAGE_LOADS) cfg.rounds.loadS = +process.env.VANTAGE_LOADS;
if (process.env.VANTAGE_FAST) { cfg.rounds.agentSelectS = 3; cfg.rounds.loadS = 1; cfg.rounds.buyS = 5; cfg.rounds.buyFirstS = 5; }
const weapons = []; for (const w of JSON.parse(raw['weapons.json']).list) weapons[w.id] = w;
const maps = MAP_FILES.map(f => JSON.parse(raw[f]));
const penTable = JSON.parse(raw['weapons.json']).pen;
const agents = JSON.parse(raw['agents.json']).list;
const skins = JSON.parse(raw['skins.json']);
// mapa de cada partida: rotação a começar num ao calhas (nunca o mesmo duas vezes seguidas com 2+ mapas);
// VANTAGE_MAP=KILN (nome ou ficheiro) fixa um mapa, para testes
const FORCE = (process.env.VANTAGE_MAP || '').toLowerCase();
let mapTurn = Math.floor(Math.random() * maps.length);
function nextMap() {
  if (FORCE) { const f = maps.find((m, i) => m.meta.name.toLowerCase() === FORCE || MAP_FILES[i].toLowerCase() === FORCE); if (f) return f; }
  return maps[mapTurn++ % maps.length];
}
const profiles = new Profiles(STATE, skins);
profiles.marketCfg = cfg.market || null;
// testes: VANTAGE_MARKET=1 abre o After Hours hoje (5 dias), para ver a loja fora das datas do evento
if (process.env.VANTAGE_MARKET && profiles.marketCfg) profiles.marketCfg = { ...profiles.marketCfg, start: new Date().toISOString().slice(0, 10), end: new Date(Date.now() + 5 * 86400000).toISOString().slice(0, 10) };
const log = (...a) => console.log(new Date().toISOString().slice(11, 19), ...a);

const conns = new Set();
const byToken = new Map();
const matches = new Map();
let queue = [];
// grupos por código: se alguém entra ou sai, o grupo sai da fila (o líder volta a procurar)
const parties = new Parties(5, p => {
  const had = queue.some(q => q.group === p.code);
  queue = queue.filter(q => q.group !== p.code);
  if (had) for (const m of p.members) if (!m.closed) m.json({ t: 'queue', state: 'idle', why: 'The party changed.' });
});
let mid = 1;

// ---------------- ligação de um jogador ----------------
class Conn {
  constructor(sock, ip) {
    this.sock = sock; this.ip = ip; this.buf = Buffer.alloc(0); this.frag = null;
    this.token = crypto.randomBytes(8); this.tokenHex = this.token.toString('hex');
    this.udp = null; this.udpLast = 0; this.profile = null; this.match = null; this.player = null;
    this.msgs = 0; this.msgT = Date.now(); this.alive = Date.now();
    byToken.set(this.tokenHex, this); conns.add(this);
  }
  frame(op, data) {
    let h;
    if (data.length < 126) h = Buffer.from([0x80 | op, data.length]);
    else if (data.length < 65536) { h = Buffer.alloc(4); h[0] = 0x80 | op; h[1] = 126; h.writeUInt16BE(data.length, 2); }
    else { h = Buffer.alloc(10); h[0] = 0x80 | op; h[1] = 127; h.writeBigUInt64BE(BigInt(data.length), 2); }
    try { this.sock.write(Buffer.concat([h, data])); } catch (e) { }
  }
  json(o) { this.frame(1, Buffer.from(JSON.stringify(o))); }
  realtime(buf) {
    if (this.udp && Date.now() - this.udpLast < 1500) {
      const out = Buffer.allocUnsafe(buf.length + 1); out[0] = 0x56; buf.copy(out, 1);
      udp.send(out, this.udp.port, this.udp.address);
    } else this.frame(2, buf);
  }
  onData(chunk) {
    this.buf = Buffer.concat([this.buf, chunk]);
    for (;;) {
      if (this.buf.length < 2) return;
      const b0 = this.buf[0], b1 = this.buf[1];
      let len = b1 & 127, o = 2;
      if (len === 126) { if (this.buf.length < 4) return; len = this.buf.readUInt16BE(2); o = 4; }
      else if (len === 127) { if (this.buf.length < 10) return; len = Number(this.buf.readBigUInt64BE(2)); o = 10; }
      if (len > 1 << 20) return this.close();
      const masked = (b1 & 128) !== 0;
      if (this.buf.length < o + (masked ? 4 : 0) + len) return;
      let data = this.buf.subarray(o + (masked ? 4 : 0), o + (masked ? 4 : 0) + len);
      if (masked) { const m = this.buf.subarray(o, o + 4); data = Buffer.from(data); for (let i = 0; i < data.length; i++) data[i] ^= m[i & 3]; }
      this.buf = this.buf.subarray(o + (masked ? 4 : 0) + len);
      const op = b0 & 15, fin = (b0 & 128) !== 0;
      if (op === 8) return this.close();
      if (op === 9) { this.frame(10, data); continue; }
      if (op === 10) continue;
      if (op === 0 && this.frag) { this.frag.data.push(data); if (fin) { const d = Buffer.concat(this.frag.data); const fop = this.frag.op; this.frag = null; this.onMsg(fop, d); } continue; }
      if (!fin) { this.frag = { op, data: [data] }; continue; }
      this.onMsg(op, data);
    }
  }
  onMsg(op, data) {
    this.alive = Date.now();
    if (op === 2) { try { onRealtime(this, data); } catch (e) { log('erro tempo real', e.stack); } return; }
    if (op !== 1) return;
    const now = Date.now();
    if (now - this.msgT > 1000) { this.msgT = now; this.msgs = 0; }
    if (++this.msgs > 60) return;
    let m; try { m = JSON.parse(data.toString()); } catch (e) { return; }
    if (!m || typeof m !== 'object' || Array.isArray(m)) return;   // "null", "5", "[]": não são mensagens
    try { onJson(this, m); } catch (e) { log('erro', e.stack); }
  }
  close() {
    if (this.closed) return; this.closed = true;
    try { this.sock.destroy(); } catch (e) { }
    conns.delete(this); byToken.delete(this.tokenHex);
    queue = queue.filter(q => q.conn !== this);
    parties.leave(this);
    if (this.match && this.player) {
      const p = this.player, m = this.match;
      p.conn = null; p.bot = new Bot(m, p.pid);
      m.broadcast({ t: 'notice', text: p.name + ' disconnected', sub: 'A bot has taken over' });
      if (!m.humans().length) endMatch(m, null);
    }
  }
}

// ---------------- mensagens JSON ----------------
function onJson(c, m) {
  if (m.t === 'ping') return c.json({ t: 'pong', c: m.c, s: Date.now(), tick: c.match ? c.match.tick : 0 });
  if (m.t === 'hello') {
    if (m.pv !== PV) return c.json({ t: 'error', code: 'version', msg: 'Update required' });
    const p = profiles.get(m.key);
    if (!p) return c.json({ t: 'error', code: 'key', msg: 'Invalid key' });
    for (const o of conns) if (o !== c && o.profile === p) o.close();
    c.profile = p;
    if (m.name && p.name === 'Agent') profiles.setName(p, m.name);
    c.json({ t: 'welcome', profile: profiles.pub(p), udp: { port: UDP_PORT, token: c.tokenHex }, data: DATA_HASH, dataOk: m.data === DATA_HASH, tick: cfg.tick });
    // voltar a uma partida a decorrer
    for (const mt of matches.values()) for (const pl of mt.players.values()) if (pl.profile === p && !mt.over) {
      pl.conn = c; pl.bot = null; c.match = mt; c.player = pl;
      c.json(mt.info(pl)); c.json(mt.econMsg(pl));
      mt.broadcast({ t: 'notice', text: pl.name + ' reconnected' });
    }
    return;
  }
  const p = c.profile; if (!p) return;
  switch (m.t) {
    case 'name': return c.json({ t: 'name', ok: profiles.setName(p, m.name), profile: profiles.pub(p) });
    case 'profile': return c.json({ t: 'profile', profile: profiles.pub(p) });
    case 'store': return c.json(profiles.storefront(p));
    case 'reveal': { profiles.marketReveal(p, m.i | 0); return c.json(profiles.storefront(p)); }
    case 'purchase': { const r = profiles.purchase(p, m.what); c.json({ t: 'purchase', ...r, profile: profiles.pub(p) }); return; }
    case 'equip': return c.json({ t: 'equip', ok: profiles.equip(p, m.weapon, m.skin, m.lv), profile: profiles.pub(p) });
    case 'seen': return c.json({ t: 'seen', ok: profiles.markSeen(p, m.ids), profile: profiles.pub(p) });
    case 'chroma': { const r = profiles.unlockVariant(p, m.skin, m.v); return c.json({ t: 'chroma', skin: m.skin, v: m.v, ...r, profile: profiles.pub(p) }); }
    case 'level': { const r = profiles.unlockLevel(p, m.skin, m.lv); return c.json({ t: 'level', skin: m.skin, lv: m.lv, ...r, profile: profiles.pub(p) }); }
    case 'career': return c.json(profiles.career(p));
    // passe de temporada: escalão, XP e missões semanais (os prémios já foram dados no servidor ao chegar ao escalão)
    case 'pass': return c.json({ t: 'pass', pass: profiles.passPub(p), weekly: profiles.weeklies(p), profile: profiles.pub(p) });
    // cartão de jogador e título (validados: padrão ou ganhos na mestria do agente)
    // acessórios: comprar (Prism) e equipar sprays na roda e buddies nas armas
    case 'cosbuy': { const r = profiles.buyCosmetic(p, m.id); return c.json({ t: 'cosbuy', id: m.id, ...r, profile: profiles.pub(p) }); }
    case 'cosequip': {
      const r = m.kind === 'spray' ? profiles.equipSpray(p, m.slot, m.id) : m.kind === 'buddy' ? profiles.equipBuddy(p, m.weapon, m.id) : { ok: false, why: 'Unknown item' };
      return c.json({ t: 'cosequip', kind: m.kind, ...r, profile: profiles.pub(p) });
    }
    case 'identity': { const r = profiles.setIdentity(p, { card: m.card, title: m.title }); return c.json({ t: 'identity', ...r, profile: profiles.pub(p) }); }
    case 'queue': {
      if (c.match) return;
      // jogo personalizado (Custom do Valorant): o grupo (ou só eu) entra já, no mapa e modo escolhidos, com ou sem bots;
      // equipas juntas ou divididas; não conta para XP, RR nem desafios
      if (m.mode === 'custom') {
        const pt0 = parties.of(c), members = pt0 && pt0.members.length > 1 ? pt0.members : [c];
        if (members.length > 1 && !parties.isLeader(c)) return c.json({ t: 'queue', state: 'idle', why: 'Only the party leader can start a custom game.' });
        if (members.some(x => x.match)) return c.json({ t: 'queue', state: 'idle', why: 'Someone in your party is still in a match.' });
        const game = ['unrated', 'swift', 'rush', 'tdm', 'deathmatch', 'escalation', 'replication'].includes(m.game) ? m.game : 'unrated';
        const split = !!m.split && members.length > 1;
        const bots = m.bots !== false || !split;   // sem adversários não há jogo: sem bots só com o grupo dividido
        queue = queue.filter(q => !members.includes(q.conn));
        makeMatch(members.map(x => ({ conn: x, since: Date.now() })), game, { map: typeof m.map === 'string' ? m.map : '', bots, split, custom: true });
        return;
      }
      const mode = ['practice', 'range', 'tdm', 'deathmatch', 'escalation', 'replication', 'swift', 'rush', 'comp'].includes(m.mode) ? m.mode : 'unrated';
      const pt = parties.of(c);
      if (pt && pt.members.length > 1) {
        // grupo: só o líder procura, e entram todos juntos (a Prática é a solo)
        if (!parties.isLeader(c)) return c.json({ t: 'queue', state: 'idle', why: 'Only the party leader can start the queue.' });
        if (mode === 'practice' || mode === 'range') return c.json({ t: 'queue', state: 'idle', why: (mode === 'range' ? 'The Range' : 'Practice') + ' is solo. Leave the party or pick another mode.' });
        if (pt.members.some(x => x.match)) return c.json({ t: 'queue', state: 'idle', why: 'Someone in your party is still in a match.' });
        queue = queue.filter(q => !pt.members.includes(q.conn));
        const since = Date.now();
        for (const x of pt.members) { queue.push({ conn: x, mode, since, group: pt.code }); x.json({ t: 'queue', state: 'searching', mode }); }
        return;
      }
      queue = queue.filter(q => q.conn !== c);
      queue.push({ conn: c, mode, since: Date.now() });
      c.json({ t: 'queue', state: 'searching', mode });
      return;
    }
    case 'unqueue': {
      const q0 = queue.find(q => q.conn === c);
      if (q0 && q0.group) {   // um sai da fila, sai o grupo todo
        for (const q of queue) if (q.group === q0.group && q.conn !== c) q.conn.json({ t: 'queue', state: 'idle', why: c.profile.name + ' cancelled the search.' });
        queue = queue.filter(q => q.group !== q0.group);
      } else queue = queue.filter(q => q.conn !== c);
      return c.json({ t: 'queue', state: 'idle' });
    }
    case 'friends': {
      // lista com o estado de cada um (offline / no menu / na fila / num jogo), adicionar por Nome#TAG, remover, convidar
      const connOf = q => { for (const x of conns) if (x.profile === q && !x.closed) return x; return null; };
      const list = () => c.json({ t: 'friends', list: profiles.friendList(p).map(q => {
        const x = connOf(q);
        const st = !x ? 'offline' : x.match ? 'in a match' : queue.some(e => e.conn === x) ? 'in queue' : 'online';
        return { id: q.id, name: q.name, tag: q.tag, level: q.level || 1, card: q.card || 'turf', state: st };
      }) });
      if (m.op === 'add') {
        const r = profiles.addFriend(p, m.who);
        if (!r.ok) return c.json({ t: 'friends', error: r.why });
        const x = connOf(r.friend);
        if (x) x.json({ t: 'friend_added', name: p.name, tag: p.tag });
        return list();
      }
      if (m.op === 'del') { profiles.removeFriend(p, String(m.id || '')); return list(); }
      if (m.op === 'invite') {
        const q = profiles.friendList(p).find(f => f.id === String(m.id || ''));
        const x = q && connOf(q);
        if (!x) return c.json({ t: 'friends', error: 'That friend is offline.' });
        if (x.match) return c.json({ t: 'friends', error: 'That friend is in a match.' });
        const pt = parties.create(c);
        x.json({ t: 'invite', from: p.name + '#' + p.tag, code: pt.code });
        return c.json({ t: 'friends', info: 'Invite sent to ' + q.name + '.' });
      }
      return list();
    }
    case 'party': {
      if (m.op === 'create') { parties.create(c); return; }
      if (m.op === 'join') { const r = parties.join(c, m.code); if (!r.ok) c.json({ t: 'party', error: r.why, ...(parties.of(c) ? {} : { code: null }) }); return; }
      if (m.op === 'leave') { queue = queue.filter(q => q.conn !== c); parties.leave(c); return; }
      const pt = parties.of(c);
      if (pt) parties.send(pt); else c.json({ t: 'party', code: null });
      return;
    }
  }
  const mt = c.match, pl = c.player;
  if (!mt || !pl) return;
  switch (m.t) {
    case 'agent': return mt.pickAgent(pl, m.key, !!m.lock);
    case 'buy': { const r = mt.buy(pl, m.item); if (r.ok) mt.teamEcon(pl.team); return c.json({ t: 'buy', item: m.item, ...r }); }
    case 'request': { const r = mt.request(pl, m.item ? String(m.item) : null); return c.json({ t: 'request', item: m.item || null, ...r }); }
    case 'buyfor': { const r = mt.buyFor(pl, m.pid, String(m.item || '')); return c.json({ t: 'buyfor', item: m.item, ...r }); }
    case 'chat': {
      const text = String(m.text || '').slice(0, 120); if (!text.trim()) return;
      for (const q of mt.players.values()) if (q.conn && (m.all || q === pl || !mt.hostile(pl, q))) q.conn.json({ t: 'chat', from: pl.pid, name: pl.name, text, all: !!m.all });
      return;
    }
    // chat de voz: blocos µ-law de 0,1 s; só para os colegas com ligação; limite de tamanho e de ritmo
    case 'vc': {
      const d = typeof m.d === 'string' ? m.d : '';
      if (!d || d.length > 1700) return;
      const now = Date.now();
      if (now - (pl.vcAt || 0) < 60) return;
      pl.vcAt = now;
      for (const q of mt.players.values()) if (q !== pl && q.conn && !mt.hostile(pl, q)) q.conn.json({ t: 'vc', from: pl.pid, d });   // Deathmatch: ninguém
      return;
    }
    // denúncia (como no Valorant, na tabela): fica numa linha em reports.jsonl para rever; uma por alvo e por partida
    case 'report': {
      const tg = mt.players.get(m.pid | 0);
      if (!tg || tg === pl || !tg.conn && !tg.profile) return void c.json({ t: 'reported', ok: false });
      pl.reported = pl.reported || new Set();
      if (pl.reported.has(tg.pid) || pl.reported.size >= 9) return void c.json({ t: 'reported', ok: false, why: 'Already reported' });
      pl.reported.add(tg.pid);
      const reason = ['cheating', 'abuse', 'afk', 'griefing', 'other'].includes(m.reason) ? m.reason : 'other';
      const row = { at: new Date().toISOString(), match: mt.id, map: mt.world.map.meta.name, mode: mt.modeName(), round: mt.round, reason,
        from: pl.profile ? pl.profile.id : null, fromName: pl.name, target: tg.profile ? tg.profile.id : null, targetName: tg.name };
      try { fs.appendFileSync(path.join(STATE, 'reports.jsonl'), JSON.stringify(row) + '\n'); } catch (e) { log('report', e.message); }
      return void c.json({ t: 'reported', ok: true });
    }
    case 'draw': { const r = mt.voteDraw(pl, m.yes !== false); if (!r.ok) c.json({ t: 'vote', kind: 'draw', error: r.why }); return; }
    case 'ff': { const r = mt.surrender(pl, m.yes !== false); if (!r.ok) c.json({ t: 'vote', error: r.why }); return; }
    // spray (lugar i da roda): o servidor valida e manda a todos; a resposta só vai a quem falhou
    case 'spray': { const r = mt.spray(pl, m.i | 0, null, { yaw: +m.yaw, pitch: +m.pitch }); if (!r.ok) c.json({ t: 'spray', ok: false, why: r.why }); return; }
    case 'mark': return void mt.teamPing(pl, String(m.kind || ''), +m.x, +m.y, +m.z);   // 'ping' já é a medição da latência
    case 'leave': { pl.conn = null; pl.bot = new Bot(mt, pl.pid); c.match = null; c.player = null; c.json({ t: 'left' }); if (!mt.humans().length) endMatch(mt, null); return; }
  }
}

// ---------------- tempo real ----------------
function onRealtime(c, buf, viaUdp) {
  if (!buf.length) return;
  const type = buf[0];
  if (type === T_INPUT && c.match && c.player) {
    const { inputs, ack } = readInputs(buf, 1);
    c.match.onInputs(c.player, inputs, ack);
  } else if (type === T_PING) {
    const out = Buffer.alloc(13); out[0] = T_PONG; buf.copy(out, 1, 1, 5); out.writeUInt32LE(c.match ? c.match.tick : 0, 5); out.writeUInt32LE(Date.now() % 0xffffffff, 9);
    if (viaUdp) { const o = Buffer.alloc(14); o[0] = 0x56; out.copy(o, 1); udp.send(o, c.udp.port, c.udp.address); } else c.frame(2, out);
  }
}

const udp = dgram.createSocket('udp4');
udp.on('message', (msg, rinfo) => {
  // [0x56][token 8 bytes][tipo][...]
  if (msg.length < 10 || msg[0] !== 0x56) return;
  const c = byToken.get(msg.subarray(1, 9).toString('hex'));
  if (!c) return;
  c.udp = { address: rinfo.address, port: rinfo.port }; c.udpLast = Date.now(); c.alive = Date.now();
  const body = msg.subarray(9);
  if (body[0] === T_BIND) { const o = Buffer.from([0x56, T_BOUND]); udp.send(o, rinfo.port, rinfo.address); return; }
  try { onRealtime(c, body, true); } catch (e) { log('erro tempo real (udp)', e.stack); }
});
udp.on('error', e => log('udp', e.message));
udp.bind(UDP_PORT, '0.0.0.0', () => log('UDP na porta', UDP_PORT));

// ---------------- matchmaking ----------------
function makeMatch(entries, mode, opts = {}) {
  const id = String(mid++);
  // cada jogo tem o seu mundo e a sua grelha (paredes de habilidades e portas mexem nas caixas dinâmicas)
  const pick = opts.map ? maps.find(mp => mp.meta.name.toLowerCase() === String(opts.map).toLowerCase()) : null;
  const mw = new World(pick || nextMap());
  const m = new Match({ id, world: mw, nav: new Nav(mw), cfg, weapons, agents, mode, penTable, onEnd: endMatch });
  if (opts.custom) m.custom = true;
  const size = cfg.match.teamSize;
  const teams = assignTeams(entries, cfg.match.teamSize);   // grupos sempre na mesma equipa
  entries.forEach((e, i) => {
    const team = opts.split ? i % 2 : opts.custom ? 0 : (teams.has(e) ? teams.get(e) : i % 2);   // personalizado: juntos ou divididos
    const pl = m.addPlayer({ name: e.conn.profile.name, conn: e.conn, profile: e.conn.profile, team });
    e.conn.match = m; e.conn.player = pl;
  });
  const names = ['Vesper', 'Rook', 'Juno', 'Kestrel', 'Onyx', 'Pike', 'Sable', 'Wren', 'Talon', 'Ivo', 'Moss', 'Rhea'];
  // nomes dos bots baralhados e sem repetir no mesmo jogo
  for (let i = names.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [names[i], names[j]] = [names[j], names[i]]; }
  let n = 0;
  // campo de tiro: só alvos na outra equipa (sem colegas bots)
  if (m.range) while (m.team(1).length < RANGE.targets) m.addPlayer({ name: 'Target ' + (m.team(1).length + 1), bot: true, team: 1 });
  else if (opts.bots !== false) for (const t of [0, 1]) while (m.team(t).length < size) m.addPlayer({ name: names[n++ % names.length] + ' (bot)', bot: true, team: t });
  matches.set(id, m);
  for (const pl of m.players.values()) if (pl.conn) { pl.conn.json({ t: 'queue', state: 'found' }); pl.conn.json(m.info(pl)); }
  log('partida', id, mode, mw.map.meta.name, entries.length, 'humanos');
  return m;
}
function endMatch(m, res) {
  if (!matches.has(m.id)) return;
  matches.delete(m.id);
  for (const pl of m.players.values()) {
    if (!pl.conn) continue;
    let rw = null;
    if (res && pl.profile) {
      rw = profiles.matchResult(pl.profile, res, pl.pid, pl.team, { map: m.world.map.meta.name, mode: m.range || m.custom ? 'practice' : m.modeName(), rounds: m.round });
    }
    pl.conn.json({ ...(res || { t: 'over', aborted: true }), you: pl.pid, team: pl.team, reward: rw, profile: pl.profile ? profiles.pub(pl.profile) : null });
    pl.conn.match = null; pl.conn.player = null;
  }
  log('fim da partida', m.id, res ? res.score.join('-') : 'abortada');
}
setInterval(() => {
  const now = Date.now();
  queue = queue.filter(q => !q.conn.closed && !q.conn.match);
  for (const mode of ['practice', 'range', 'unrated', 'tdm', 'deathmatch', 'escalation', 'replication', 'swift', 'rush', 'comp']) {
    const q = queue.filter(e => e.mode === mode);
    if (!q.length) continue;
    const wait = mode === 'practice' || mode === 'range' ? 0 : cfg.match.fillBotsAfterS * 1000;
    if (q.length >= cfg.match.teamSize * 2 || now - q[0].since >= wait) {
      const take = mode === 'range' ? [q[0]] : takeGroups(q, cfg.match.teamSize * 2);   // grupos inteiros; campo de tiro: um de cada vez
      queue = queue.filter(e => !take.includes(e));
      makeMatch(take, mode);
    } else for (const e of q) e.conn.json({ t: 'queue', state: 'searching', mode, waited: Math.round((now - e.since) / 1000), inQueue: q.length });
  }
  // ligações mortas
  for (const c of conns) if (now - c.alive > 20000) c.close();
}, 500).unref();

// ---------------- ciclo de 128 Hz ----------------
const TICK_MS = 1000 / cfg.tick;
let next = performance.now(), worst = 0, ticks = 0;
function loop() {
  const now = performance.now();
  let n = 0;
  while (now >= next && n < 8) {
    const a = performance.now();
    for (const m of matches.values()) { try { m.update(); } catch (e) { log('erro na partida', m.id, e.stack); endMatch(m, null); } }
    worst = Math.max(worst, performance.now() - a);
    next += TICK_MS; n++; ticks++;
  }
  if (now - next > 250) next = now;   // se ficou muito atrasado, não tenta recuperar
  setTimeout(loop, Math.max(0, Math.min(4, next - performance.now() - 0.3)));
}
loop();

// ---------------- HTTP / WebSocket ----------------
const srv = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  if (u.pathname === '/saude' || u.pathname === '/srv/saude') {
    res.writeHead(200, { 'content-type': 'application/json', 'cache-control': 'no-store' });
    res.end(JSON.stringify({ ok: true, proto: PV, data: DATA_HASH, udp: UDP_PORT, players: conns.size, queue: queue.length, matches: matches.size, worstTickMs: +worst.toFixed(2) }));
    worst = 0; return;
  }
  res.writeHead(200, { 'content-type': 'text/plain' }); res.end('VANTAGE game server');
});
srv.on('upgrade', (req, sock) => {
  const key = req.headers['sec-websocket-key'];
  if (!key || !/\/ws$/.test(new URL(req.url, 'http://x').pathname)) return sock.destroy();
  const acc = crypto.createHash('sha1').update(key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
  sock.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${acc}\r\n\r\n`);
  sock.setNoDelay(true);
  const c = new Conn(sock, req.headers['x-forwarded-for'] || sock.remoteAddress);
  sock.on('data', d => c.onData(d));
  sock.on('close', () => c.close());
  sock.on('error', () => c.close());
});
srv.listen(PORT, '127.0.0.1', () => log('VANTAGE na porta', PORT, 'dados', DATA_HASH));
process.on('SIGTERM', () => { profiles.dirty = true; profiles.save(); process.exit(0); });
