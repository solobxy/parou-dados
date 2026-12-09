// Variantes de cor das skins (chromas, como no Valorant) e Radianite.
// 1) dados: só skins Premium+ têm variantes, cada uma com id/nome/cor/custo válidos
// 2) perfil: desbloquear com Radianite (validado no servidor), equipar com variante, limpeza de variantes que saíram
//    dos dados, Radianite ganha no fim da partida, conta de teste com tudo
// 3) partida real: a skin com a variante escolhida chega aos outros jogadores ("coleção:arma:variante")
// 4) servidor real: mensagens 'chroma' e 'equip' com variante por WebSocket
// Uso: node test/chroma_test.mjs
import { spawn } from 'node:child_process';
import crypto from 'node:crypto';
import dgram from 'node:dgram';
import net from 'node:net';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Profiles, loadout, RAD_WIN, RAD_LOSS } from '../profiles.mjs';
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
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'chroma-'));
const HEX = /^#[0-9a-f]{6}$/i;

// ---------- 1) dados ----------
const withV = skins.collections.filter(c => Array.isArray(c.variants) && c.variants.length);
ok(withV.length >= 5, 'skins com variantes: ' + withV.map(c => c.key));
ok(withV.every(c => ['premium', 'exclusive', 'ultra'].includes(c.tier)), 'variantes só em skins Premium+');
ok(withV.every(c => c.variants.length >= 2 && c.variants.length <= 3), '2 a 3 variantes por skin');
ok(withV.every(c => new Set(c.variants.map(v => v.id)).size === c.variants.length), 'ids das variantes únicos em cada skin');
ok(withV.every(c => c.variants.every(v => /^[a-z]+$/.test(v.id) && typeof v.name === 'string' && v.name && v.cost > 0 && HEX.test(v.swatch)
  && (v.tint === undefined || HEX.test(v.tint)) && (v.wash === undefined || HEX.test(v.wash)) && (v.tint || v.wash)
  && ['glow', 'glow2', 'tracer', 'from'].every(k => v[k] === undefined || HEX.test(v[k])))), 'cada variante com id, nome, custo, cor do botão e troca de cor válidos');

// ---------- 2) perfil ----------
const col = withV[0], w = col.weapons[0], skin = col.key + ':' + w, v1 = col.variants[0], v2 = col.variants[1];
{
  const dir = tmp();
  const pr = new Profiles(dir, skins);
  const p = pr.get('a'.repeat(32));
  ok(typeof p.rad === 'number' && p.rad > 0 && p.rad < v1.cost, 'perfil novo com um pouco de Radianite (' + p.rad + '), menos do que uma variante');
  const pub0 = pr.pub(p);
  ok(pub0.rad === p.rad && Array.isArray(pub0.chromas) && pub0.chromas.length === 0 && typeof pub0.variant === 'object', 'perfil público com rad, chromas e variant');
  // sem a skin não se desbloqueia nem equipa
  p.rad = 1000;
  ok(pr.unlockVariant(p, skin, v1.id).ok === false && p.rad === 1000, 'sem a skin: não desbloqueia nem gasta');
  p.owned.push(skin);
  ok(pr.unlockVariant(p, skin, 'nada').ok === false, 'variante que não existe');
  ok(pr.unlockVariant(p, 'velha:vanguard', v1.id).ok === false, 'skin que não existe');
  ok(pr.unlockVariant(p, skin, undefined).ok === false && pr.unlockVariant(p, 42, {}).ok === false, 'lixo não rebenta');
  p.rad = v1.cost - 1;
  const poor = pr.unlockVariant(p, skin, v1.id);
  ok(poor.ok === false && /Radianite/.test(poor.why) && p.rad === v1.cost - 1, 'sem Radianite suficiente: ' + poor.why);
  ok(pr.equip(p, w, skin + ':' + v1.id) === false, 'não equipa variante que não tem');
  p.rad = v1.cost + 3;
  const r = pr.unlockVariant(p, skin, v1.id);
  ok(r.ok && r.rad === 3 && p.rad === 3 && p.chromas.includes(skin + ':' + v1.id), 'desbloqueia e gasta o custo: ' + JSON.stringify(r));
  ok(pr.unlockVariant(p, skin, v1.id).ok === false && p.rad === 3, 'segunda vez: já desbloqueada, sem gastar');
  ok(pr.pub(p).chromas.includes(skin + ':' + v1.id), 'variante no perfil público');
  // equipar com variante
  ok(pr.equip(p, w, skin + ':' + v1.id) === true && p.equipped[w] === skin && p.variant[skin] === v1.id, 'equipa a skin com a variante');
  ok(loadout(p)[w] === skin + ':' + v1.id, 'partida recebe a skin com a variante: ' + loadout(p)[w]);
  ok(pr.equip(p, w, skin + ':' + v2.id) === false && p.variant[skin] === v1.id, 'outra variante por desbloquear: fica a que estava');
  const other = weapons.find(x => x && x.key !== w && x.key);
  ok(pr.equip(p, other.key, skin + ':' + v1.id) === false, 'variante noutra arma não equipa');
  ok(pr.equip(p, w, skin) === true && p.variant[skin] === undefined && loadout(p)[w] === skin, 'voltar à variante de origem');
  pr.equip(p, w, skin + ':' + v1.id);
  ok(pr.equip(p, w, '') === true && loadout(p)[w] === undefined, 'tirar a skin');
  pr.equip(p, w, skin + ':' + v1.id);
  // gravação
  pr.dirty = true; pr.save();
  const back = new Profiles(dir, skins).get('a'.repeat(32));
  ok(back.chromas.includes(skin + ':' + v1.id) && back.variant[skin] === v1.id && back.rad === 3, 'variantes e Radianite gravadas no disco');
  // variante que saiu dos dados: a skin fica na variante de origem
  const less = JSON.parse(JSON.stringify(skins));
  less.collections.find(c => c.key === col.key).variants = less.collections.find(c => c.key === col.key).variants.filter(v => v.id !== v1.id);
  const p2 = new Profiles(dir, less).get('a'.repeat(32));
  ok(p2.variant[skin] === undefined && p2.equipped[w] === skin && loadout(p2)[w] === skin, 'variante removida dos dados: volta à origem sem perder a skin');
  ok(!new Profiles(dir, less).pub(p2).chromas.includes(skin + ':' + v1.id), 'variante removida não aparece no perfil público');
  // perfil antigo sem os campos novos
  const old = pr.get('b'.repeat(32)); delete old.rad; delete old.chromas; delete old.variant;
  const o2 = pr.get('b'.repeat(32));
  ok(typeof o2.rad === 'number' && Array.isArray(o2.chromas) && typeof o2.variant === 'object', 'perfil antigo ganha rad, chromas e variant');
  // fim de partida dá Radianite
  const before = p.rad;
  const rw = pr.reward(p, { k: 10, d: 5, a: 2, hs: 3, bodyHits: 10, legs: 1, dmg: 1500, acs: 220, agent: 'kairo' }, true, 20, { mode: 'unrated' });
  ok(rw.rad === RAD_WIN && p.rad === before + RAD_WIN, 'vitória: +' + rw.rad + ' Radianite');
  const rl = pr.reward(p, { k: 2, d: 5, a: 0, hs: 0, bodyHits: 3, legs: 0, dmg: 300, acs: 90, agent: 'kairo' }, false, 20, { mode: 'unrated' });
  ok(rl.rad === RAD_LOSS && p.rad === before + RAD_WIN + RAD_LOSS && RAD_LOSS > 0 && RAD_WIN > RAD_LOSS, 'derrota: +' + rl.rad + ' Radianite');
  // conta de teste: todas as variantes
  const t = pr.get('c'.repeat(32)); pr.setName(t, 'dinis');
  ok(pr.pub(t).chromas.length === pr.allVariants().length && pr.allVariants().length >= withV.length * 2 && t.rad >= 5000, 'tester com todas as variantes: ' + pr.pub(t).chromas.length);
}

// ---------- 3) partida real ----------
{
  const pr = new Profiles(tmp(), skins);
  const p = pr.get('d'.repeat(32));
  p.owned.push(skin); p.rad = 100;
  pr.unlockVariant(p, skin, v2.id); pr.equip(p, w, skin + ':' + v2.id);
  const world = new World(map);
  const m = new Match({ id: 't', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen, onEnd: () => {} });
  const me = m.addPlayer({ name: 'ChromaT', profile: p, team: 0 });
  m.addPlayer({ name: 'b', bot: true, team: 1 });
  const row = m.roster().find(r => r.pid === me.pid);
  ok(row && row.skins[w] === skin + ':' + v2.id, 'roster da partida com a variante: ' + JSON.stringify(row && row.skins));
  ok(p.equipped[w] === skin, 'o perfil continua com a skin base no equipped');
}

// ---------- 4) servidor real ----------
{
  const PORT = await new Promise(r => { const s = net.createServer().listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });
  const UDPP = await new Promise(r => { const s = dgram.createSocket('udp4'); s.bind(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });
  const state = tmp();
  const key = crypto.randomBytes(16).toString('hex');
  const id = crypto.createHash('sha256').update('vantage:' + key).digest('hex').slice(0, 24);
  fs.writeFileSync(path.join(state, 'profiles.json'), JSON.stringify([{ id, name: 'ChromaNet', tag: '1234', created: Date.now(), xp: 0, level: 3, prism: 100,
    rad: v1.cost + 5, owned: [skin], fresh: [], equipped: {}, stats: { matches: 0, wins: 0, kills: 0, deaths: 0, assists: 0, hs: 0, hits: 0, dmg: 0, rounds: 0 }, history: [] }]));
  const srv = spawn('node', [path.join(here, '../server.mjs')], { env: { ...process.env, PORT, VANTAGE_UDP: UDPP, VANTAGE_STATE: state }, stdio: ['ignore', 'pipe', 'inherit'] });
  const exited = new Promise(r => srv.on('exit', r));
  const up = new Promise(r => srv.stdout.on('data', d => { if (/porta/.test(String(d))) r(); }));
  await Promise.race([up, new Promise(r => setTimeout(r, 3000))]);
  const ws = new WebSocket(`ws://127.0.0.1:${PORT}/ws`);
  const inbox = [], waiters = [];
  ws.onmessage = e => { if (typeof e.data !== 'string') return; inbox.push(JSON.parse(e.data)); for (const f of [...waiters]) f(); };
  const next = (t, ms = 3000) => new Promise((res, rej) => {
    const look = () => { const i = inbox.findIndex(m => m.t === t); if (i >= 0) { const m = inbox.splice(i, 1)[0]; done(); res(m); return true; } return false; };
    const done = () => { clearTimeout(tm); const k = waiters.indexOf(look); if (k >= 0) waiters.splice(k, 1); };
    const tm = setTimeout(() => { done(); rej(new Error('sem resposta ' + t)); }, ms);
    if (!look()) waiters.push(look);
  });
  try {
    await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
    ws.send(JSON.stringify({ t: 'hello', pv: PV, key }));
    const wl = await next('welcome');
    ok(wl.profile.rad === v1.cost + 5 && wl.profile.chromas.length === 0, 'welcome com Radianite e sem variantes');
    ws.send(JSON.stringify({ t: 'equip', weapon: w, skin: skin + ':' + v1.id }));
    const e0 = await next('equip');
    ok(e0.ok === false, 'equipar variante por desbloquear falha pela rede');
    ws.send(JSON.stringify({ t: 'chroma', skin, v: v1.id }));
    const c1 = await next('chroma');
    ok(c1.ok && c1.profile.rad === 5 && c1.profile.chromas.includes(skin + ':' + v1.id), 'chroma pela rede: ' + JSON.stringify({ ok: c1.ok, rad: c1.profile.rad }));
    ws.send(JSON.stringify({ t: 'chroma', skin, v: v2.id }));
    const c2 = await next('chroma');
    ok(c2.ok === false && c2.profile.rad === 5, 'segunda variante sem Radianite: ' + c2.why);
    ws.send(JSON.stringify({ t: 'equip', weapon: w, skin: skin + ':' + v1.id }));
    const e1 = await next('equip');
    ok(e1.ok && e1.profile.equipped[w] === skin && e1.profile.variant[skin] === v1.id, 'equip com variante pela rede');
  } catch (e) { ok(false, 'servidor: ' + e.message); }
  ws.close();
  srv.kill('SIGTERM');
  await exited;
  const disk = JSON.parse(fs.readFileSync(path.join(state, 'profiles.json'), 'utf8')).find(p => p.id === id);
  ok(disk && disk.rad === 5 && disk.variant[skin] === v1.id, 'estado gravado ao desligar o servidor');
}

console.log(fails ? `\n${fails} FALHA(S)` : '\nTUDO OK');
process.exit(fails ? 1 : 0);
