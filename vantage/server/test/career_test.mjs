// Carreira (histórico de partidas) e itens novos da coleção (ponto amarelo até o jogador os ver).
// 1) Profiles: compra marca a skin como nova, 'seen' tira-a, tudo fica gravado no disco.
// 2) Fim de uma partida real (Match.finish): a entrada do histórico tem vitória/derrota, resultado, mapa, agente e K/D/A.
// 3) Servidor real: mensagens 'career' e 'seen' por WebSocket e gravação ao sair (SIGTERM).
// Uso: node test/career_test.mjs
import { spawn } from 'node:child_process';
import crypto from 'node:crypto';
import dgram from 'node:dgram';
import net from 'node:net';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Profiles } from '../profiles.mjs';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match } from '../match.mjs';
import { PV } from '../proto.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), skins = J('skins.json');
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const map = J(cfg.map), agents = J('agents.json').list;
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'career-'));

// ---------- 1) itens novos ----------
{
  const dir = tmp();
  const pr = new Profiles(dir, skins);
  const key = 'c'.repeat(32);
  const p = pr.get(key);
  ok(Array.isArray(p.fresh) && p.fresh.length === 0 && pr.pub(p).fresh.length === 0, 'perfil novo sem itens novos');
  p.prism = 999999;
  const sf = pr.storefront(p);
  const offer = sf.daily[0] || (sf.featured && sf.featured.items[0]);
  ok(!!offer, 'há uma oferta para comprar');
  const r = pr.purchase(p, offer.id);
  ok(r.ok, 'compra: ' + JSON.stringify(r));
  ok(pr.pub(p).fresh.includes(offer.id), 'skin comprada aparece como nova');
  // skin nova que entretanto saiu dos dados não aparece como nova
  p.fresh.push('velha:vanguard');
  ok(!pr.pub(p).fresh.includes('velha:vanguard'), 'skin removida dos dados não conta como nova');
  ok(pr.markSeen(p, 'x') === false && pr.markSeen(p, [1, null, {}]) === true, 'seen com lixo não rebenta');
  ok(pr.pub(p).fresh.includes(offer.id), 'lixo não tira a skin das novas');
  pr.markSeen(p, [offer.id]);
  ok(!pr.pub(p).fresh.includes(offer.id) && !p.fresh.includes('velha:vanguard'), 'depois de vista deixa de ser nova');
  // gravação: compra outra, grava, volta a abrir
  const other = sf.daily.find(s => s.id !== offer.id);
  if (other) {
    pr.purchase(p, other.id);
    pr.dirty = true; pr.save();
    const again = new Profiles(dir, skins).get(key);
    ok(again.fresh.join() === other.id && again.owned.includes(offer.id), 'itens novos gravados no disco: ' + again.fresh);
  }
  // perfil antigo (sem campo fresh): nada aparece como novo
  const old = pr.get('d'.repeat(32)); delete old.fresh; old.owned = [offer.id];
  ok(pr.pub(old).fresh.length === 0, 'perfil antigo sem fresh: nada novo');
  ok(pr.get('d'.repeat(32)).fresh.length === 0, 'perfil antigo ganha fresh vazio ao carregar');
  // conta de teste: as skins desbloqueadas de uma vez contam como novas
  const t = pr.get('e'.repeat(32)); pr.setName(t, 'dinis');
  ok(pr.pub(t).fresh.length === pr.allSkins().length, 'tester: todas as skins desbloqueadas são novas');
}

// ---------- 2) fim de partida real ----------
function playMatch(scoreWin, surrender) {
  const world = new World(map);
  let res = null;
  const m = new Match({ id: 't', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen, onEnd: (_m, r) => { res = r; } });
  for (const t of [0, 1]) for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b', bot: true, team: t });
  for (const p of m.players.values()) { p.locked = true; p.agent = agents[p.pid % agents.length].key; }
  const me = m.team(1)[0];
  Object.assign(me, { k: 21, d: 14, a: 6, score: 4800, hs: 9, bodyHits: 30, legs: 2, dmg: 3400 });
  m.score = scoreWin; m.round = scoreWin[0] + scoreWin[1];
  m.winner = scoreWin[1] > scoreWin[0] ? 1 : 0;
  if (surrender !== undefined) m.surrendered = surrender;
  m.finish();
  return { m, res, me };
}
{
  const dir = tmp();
  const pr = new Profiles(dir, skins);
  const key = 'f'.repeat(32);
  const p = pr.get(key);
  const { m, res, me } = playMatch([9, 13]);
  ok(res && res.t === 'over', 'partida acabou');
  const rw = pr.matchResult(p, res, me.pid, me.team, { map: m.world.map.meta.name, mode: m.mode, rounds: m.round });
  ok(rw && rw.xp > 0 && rw.prism > 0, 'recompensa: ' + JSON.stringify(rw));
  const h = p.history.at(-1);
  ok(h.won === true, 'vitória gravada');
  ok(h.score && h.score[0] === 13 && h.score[1] === 9, 'resultado do ponto de vista do jogador (13-9): ' + JSON.stringify(h.score));
  ok(h.map === map.meta.name && h.mode === 'unrated', 'mapa e modo: ' + h.map + ' ' + h.mode);
  ok(h.agent === me.agent && h.k === 21 && h.d === 14 && h.a === 6, 'agente e K/D/A: ' + JSON.stringify(h));
  ok(h.acs === Math.round(4800 / 22) && h.rounds === 22 && Math.abs(h.at - Date.now()) < 5000, 'ACS, rondas e data');
  ok(p.stats.matches === 1 && p.stats.wins === 1 && p.stats.kills === 21, 'estatísticas somadas');
  // derrota por desistência do lado do jogador
  const L = playMatch([13, 4], 1);
  pr.matchResult(p, L.res, L.me.pid, L.me.team, { map: 'Lumen', mode: 'unrated', rounds: L.m.round });
  const h2 = p.history.at(-1);
  ok(h2.won === false && h2.score[0] === 4 && h2.score[1] === 13 && h2.ff === 'us', 'derrota por desistência: ' + JSON.stringify(h2));
  ok(pr.matchResult(p, res, 9999, 0, {}) === null && p.history.length === 2, 'jogador que não está na partida: nada gravado');
  // carreira: a mais recente primeiro
  const c = pr.career(p);
  ok(c.t === 'career' && c.matches.length === 2 && c.matches[0] === h2 && c.matches[1] === h, 'career: mais recente primeiro');
  ok(c.stats.matches === 2, 'career traz as estatísticas');
  // limite de 50 partidas
  for (let i = 0; i < 60; i++) pr.reward(p, { k: i, d: 1, a: 0, hs: 0, bodyHits: 0, legs: 0, dmg: 0, acs: 100, agent: 'kairo' }, i % 2 === 0, 13, { map: 'Lumen', mode: 'practice', score: [13, i % 13] });
  ok(p.history.length === 50 && pr.career(p).matches[0].k === 59, 'histórico guardado até 50 partidas');
  ok(pr.pub(p).history.length === 10, 'perfil público continua com as últimas 10');
  pr.dirty = true; pr.save();
  const back = new Profiles(dir, skins).get(key);
  ok(back.history.length === 50 && back.history.at(-1).k === 59 && back.history.at(-1).map === 'Lumen', 'histórico gravado no disco');
}

// ---------- 3) servidor real ----------
{
  // portas livres escolhidas pelo sistema (não choca com um servidor local nem com outros testes)
  const PORT = await new Promise(r => { const s = net.createServer().listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });
  const UDPP = await new Promise(r => { const s = dgram.createSocket('udp4'); s.bind(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });
  const state = tmp();
  const key = crypto.randomBytes(16).toString('hex');
  const id = crypto.createHash('sha256').update('vantage:' + key).digest('hex').slice(0, 24);
  // perfil já com uma partida e uma skin nova, como estaria no disco
  const sk = skins.collections.find(c => c.weapons.length);
  const skinId = sk.key + ':' + sk.weapons[0];
  fs.writeFileSync(path.join(state, 'profiles.json'), JSON.stringify([{ id, name: 'CareerT', tag: '1234', created: Date.now(), xp: 0, level: 3, prism: 100,
    owned: [skinId], fresh: [skinId], equipped: {}, stats: { matches: 1, wins: 1, kills: 20, deaths: 10, assists: 3, hs: 5, hits: 40, dmg: 3000, rounds: 22 },
    history: [{ at: Date.now() - 3600e3, won: true, k: 20, d: 10, a: 3, acs: 250, agent: 'kairo', rounds: 22, map: 'Lumen', mode: 'unrated', score: [13, 9] }] }]));
  const srv = spawn('node', [path.join(here, '../server.mjs')], { env: { ...process.env, PORT, VANTAGE_UDP: UDPP, VANTAGE_STATE: state }, stdio: ['ignore', 'pipe', 'inherit'] });
  const exited = new Promise(r => srv.on('exit', r));
  const up = new Promise(r => srv.stdout.on('data', d => { if (process.env.V) process.stdout.write('[srv] ' + d); if (/porta/.test(String(d))) r(); }));
  await Promise.race([up, new Promise(r => setTimeout(r, 3000))]);
  const ws = new WebSocket(`ws://127.0.0.1:${PORT}/ws`);
  const inbox = [];
  const waiters = [];
  ws.onmessage = e => { if (typeof e.data !== 'string') return; const m = JSON.parse(e.data); inbox.push(m); for (const w of [...waiters]) w(); };
  const next = (t, ms = 3000) => new Promise((res, rej) => {
    const look = () => { const i = inbox.findIndex(m => m.t === t); if (i >= 0) { const m = inbox.splice(i, 1)[0]; done(); res(m); return true; } return false; };
    const done = () => { clearTimeout(tm); const k = waiters.indexOf(look); if (k >= 0) waiters.splice(k, 1); };
    const tm = setTimeout(() => { done(); rej(new Error('sem resposta ' + t)); }, ms);
    if (!look()) waiters.push(look);
  });
  try {
    await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
    ws.send(JSON.stringify({ t: 'hello', pv: PV, key }));
    const w = await next('welcome');
    ok(w.profile.fresh.join() === skinId, 'welcome traz a skin nova: ' + w.profile.fresh);
    ws.send(JSON.stringify({ t: 'career' }));
    const c = await next('career');
    ok(c.matches.length === 1 && c.matches[0].map === 'Lumen' && c.matches[0].score.join('-') === '13-9' && c.stats.matches === 1, 'career pela rede: ' + JSON.stringify(c.matches[0]));
    ws.send(JSON.stringify({ t: 'seen', ids: [skinId] }));
    const s = await next('seen');
    ok(s.ok && s.profile.fresh.length === 0 && s.profile.owned.includes(skinId), 'seen pela rede tira o ponto e mantém a skin');
  } catch (e) { ok(false, 'servidor: ' + e.message); }
  ws.close();
  srv.kill('SIGTERM');
  await exited;
  const disk = JSON.parse(fs.readFileSync(path.join(state, 'profiles.json'), 'utf8')).find(p => p.id === id);
  ok(disk && disk.fresh.length === 0 && disk.history.length === 1, 'estado gravado ao desligar o servidor');
}

console.log(fails ? `\n${fails} FALHA(S)` : '\nTUDO OK');
process.exit(fails ? 1 : 0);
