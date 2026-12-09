// Níveis das skins (como no Valorant) pagos com Radianite.
// 1) dados: skins.json "levels" com 4 níveis por ordem, custos > 0 a partir do 2, nomes e efeitos de cada um
// 2) perfil: só skins Premium+ têm níveis; comprar por ordem com Radianite (validado no servidor), escolher o nível
//    a mostrar ao equipar, perfis antigos no nível 1, gravação, conta de teste com tudo, lixo não rebenta
// 3) partida real: o roster leva o nível escolhido de cada arma ("lv"), para os outros verem os mesmos efeitos
// 4) servidor real: mensagens 'level' e 'equip' com nível por WebSocket
// Uso: node test/levels_test.mjs
import { spawn } from 'node:child_process';
import crypto from 'node:crypto';
import dgram from 'node:dgram';
import net from 'node:net';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Profiles, loadout, loadoutLevels } from '../profiles.mjs';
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
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'levels-'));

// ---------- 1) dados ----------
const L = skins.levels;
ok(Array.isArray(L) && L.length === 4, '4 níveis em skins.json: ' + (L || []).map(l => l.name));
ok(L.every((l, i) => l.lv === i + 1), 'níveis numerados 1..4 por ordem');
ok(L[0].cost === 0 && L.slice(1).every(l => Number.isInteger(l.cost) && l.cost > 0), 'nível 1 de graça, os seguintes custam Radianite: ' + L.map(l => l.cost));
ok(L.slice(1).every((l, i) => l.cost >= L[i].cost), 'custos a subir: ' + L.map(l => l.cost).join('/'));
ok(L.every(l => typeof l.name === 'string' && l.name && typeof l.desc === 'string' && Array.isArray(l.fx)), 'cada nível com nome, descrição e efeitos');
ok(L[1].name === 'VFX' && L[2].name === 'Animation' && L[3].name === 'Kill effect', 'nomes: VFX / Animation / Kill effect');
const fxAt = k => (L.find(l => l.fx.includes(k)) || {}).lv;
ok(fxAt('glow') === 2 && fxAt('tracer') === 2 && fxAt('flash') === 2, 'nível 2: brilho, traçante e clarão');
ok(fxAt('flourish') === 3, 'nível 3: floreado (animação)');
ok(fxAt('kill') === 4 && fxAt('banner') === 4, 'nível 4: efeito de abate e emblema');
const allFx = L.flatMap(l => l.fx);
ok(new Set(allFx).size === allFx.length, 'cada efeito num só nível');
ok(typeof skins._doc_levels === 'string' && /Radianite/.test(skins._doc_levels), 'documentação dos níveis em _doc_levels');

// skins de teste: uma Premium+ (com níveis) e uma Select/Deluxe (sem)
const prem = skins.collections.find(c => ['premium', 'exclusive', 'ultra'].includes(c.tier) && c.weapons.some(w => w !== 'edge'));
const cheap = skins.collections.find(c => ['select', 'deluxe'].includes(c.tier));
const w = prem.weapons.find(x => x !== 'edge'), skin = prem.key + ':' + w;
const cw = cheap.weapons[0], cskin = cheap.key + ':' + cw;
const [c2, c3, c4] = [L[1].cost, L[2].cost, L[3].cost];

// ---------- 2) perfil ----------
{
  const dir = tmp();
  const pr = new Profiles(dir, skins);
  ok(pr.levelMax() === 4 && pr.levelCost(2) === c2 && pr.levelCost(5) === null, 'levelMax e levelCost a partir dos dados');
  ok(pr.hasLevels(skin) && !pr.hasLevels(cskin) && !pr.hasLevels('velha:vanguard'), 'só as skins Premium+ têm níveis');
  const p = pr.get('a'.repeat(32));
  ok(typeof p.levels === 'object' && typeof p.lvsel === 'object', 'perfil novo com levels e lvsel');
  p.rad = 1000;
  // sem a skin
  ok(pr.unlockLevel(p, skin, 2).ok === false && p.rad === 1000, 'sem a skin: não compra nem gasta');
  ok(pr.levelOf(p, skin) === 0, 'nível 0 sem a skin');
  p.owned.push(skin, cskin);
  ok(pr.levelOf(p, skin) === 1 && pr.levelShown(p, skin) === 1, 'skin comprada começa no nível 1');
  ok(pr.unlockLevel(p, cskin, 2).ok === false && p.rad === 1000, 'Select/Deluxe: sem níveis para comprar');
  ok(pr.unlockLevel(p, 'velha:vanguard', 2).ok === false, 'skin que não existe');
  ok(pr.unlockLevel(p, skin, 'x').ok === false && pr.unlockLevel(p, skin, 2.5).ok === false && pr.unlockLevel(p, skin, 9).ok === false
    && pr.unlockLevel(p, 42, {}).ok === false && pr.unlockLevel(p, skin, 1).ok === false && p.rad === 1000, 'lixo e níveis fora do intervalo não rebentam nem gastam');
  // por ordem
  const skip = pr.unlockLevel(p, skin, 3);
  ok(skip.ok === false && /level 2 first/i.test(skip.why) && p.rad === 1000, 'saltar níveis não dá: ' + skip.why);
  // Radianite
  p.rad = c2 - 1;
  const poor = pr.unlockLevel(p, skin, 2);
  ok(poor.ok === false && /Radianite/.test(poor.why) && p.rad === c2 - 1 && pr.levelOf(p, skin) === 1, 'sem Radianite suficiente: ' + poor.why);
  p.rad = c2 + c3 + c4 + 7;
  const r2 = pr.unlockLevel(p, skin, 2);
  ok(r2.ok && r2.lv === 2 && p.rad === c3 + c4 + 7 && pr.levelOf(p, skin) === 2, 'compra o nível 2: ' + JSON.stringify(r2));
  ok(pr.unlockLevel(p, skin, 2).ok === false && p.rad === c3 + c4 + 7, 'segunda vez: já comprado, sem gastar');
  const r3 = pr.unlockLevel(p, skin);   // sem nível: o seguinte
  ok(r3.ok && r3.lv === 3 && p.rad === c4 + 7, 'sem dizer o nível compra o seguinte (3)');
  ok(pr.equip(p, w, skin, 4) === false, 'não mostra um nível que não comprou');
  const r4 = pr.unlockLevel(p, skin, 4);
  ok(r4.ok && p.rad === 7 && pr.levelOf(p, skin) === 4 && pr.levelShown(p, skin) === 4, 'compra o nível 4 e passa a mostrá-lo');
  ok(pr.unlockLevel(p, skin).ok === false && p.rad === 7, 'acima do 4 não há');
  const pub = pr.pub(p);
  ok(pub.levels[skin] === 4 && pub.lvshow[skin] === 4 && pub.levels[cskin] === undefined, 'perfil público com levels/lvshow só das skins com níveis');
  // escolher o nível a mostrar
  ok(pr.equip(p, w, skin, 2) === true && p.equipped[w] === skin && pr.levelShown(p, skin) === 2 && pr.pub(p).lvshow[skin] === 2, 'equipa a mostrar o nível 2');
  ok(loadoutLevels(p)[w] === 2 && loadout(p)[w] === skin, 'partida recebe o nível 2 e a skin sem mudar o id');
  ok(pr.equip(p, w, skin, 0) === false && pr.equip(p, w, skin, 'x') === false && pr.levelShown(p, skin) === 2, 'nível inválido ao equipar: fica o que estava');
  ok(pr.equip(p, w, skin) === true && pr.levelShown(p, skin) === 2, 'equipar sem nível não mexe no escolhido');
  ok(pr.equip(p, w, skin, 4) === true && p.lvsel[skin] === undefined && loadoutLevels(p)[w] === 4, 'voltar ao nível mais alto');
  ok(pr.equip(p, cw, cskin, 1) === true && loadoutLevels(p)[cw] === 1, 'Select/Deluxe equipa no nível 1');
  ok(pr.equip(p, cw, cskin, 2) === false, 'Select/Deluxe não mostra o nível 2');
  // variante com nível: os dois ao mesmo tempo
  const v = (prem.variants || [])[0];
  if (v) {
    p.rad = v.cost; pr.unlockVariant(p, skin, v.id);
    ok(pr.equip(p, w, skin + ':' + v.id, 3) === true && loadout(p)[w] === skin + ':' + v.id && loadoutLevels(p)[w] === 3, 'variante e nível 3 ao mesmo tempo');
  }
  // gravação
  pr.dirty = true; pr.save();
  const back = new Profiles(dir, skins).get('a'.repeat(32));
  ok(back.levels[skin] === 4 && back.lvsel[skin] === 3 && back.rad === p.rad, 'níveis e nível escolhido gravados no disco');
  // perfil antigo (sem os campos) com skins: fica tudo no nível 1
  const old = pr.get('b'.repeat(32)); old.owned.push(skin); old.equipped[w] = skin; delete old.levels; delete old.lvsel;
  const o2 = pr.get('b'.repeat(32));
  ok(typeof o2.levels === 'object' && typeof o2.lvsel === 'object' && pr.levelOf(o2, skin) === 1 && pr.pub(o2).levels[skin] === 1, 'perfil antigo: skins no nível 1');
  ok(loadoutLevels({ equipped: { [w]: skin } })[w] === 1, 'loadoutLevels sem campos: nível 1');
  // nível escolhido estragado no disco: limpa-se
  o2.lvsel[skin] = 7; o2.levels[skin] = 2; pr.cleanEquipped(o2);
  ok(o2.lvsel[skin] === undefined && pr.levelShown(o2, skin) === 2, 'nível escolhido inválido é limpo');
  // conta de teste: tudo no nível 4
  const t = pr.get('c'.repeat(32)); pr.setName(t, 'dinis');
  const tp = pr.pub(t);
  const lvSkins = pr.allSkins().map(s => s.id).filter(id => pr.hasLevels(id));
  ok(lvSkins.length > 0 && lvSkins.every(id => tp.levels[id] === 4 && tp.lvshow[id] === 4), 'tester com todas as skins no nível 4: ' + lvSkins.length);
}

// ---------- 3) partida real ----------
{
  const pr = new Profiles(tmp(), skins);
  const p = pr.get('d'.repeat(32));
  p.owned.push(skin); p.rad = 1000;
  pr.unlockLevel(p, skin, 2); pr.unlockLevel(p, skin, 3);
  pr.equip(p, w, skin, 2);
  const world = new World(map);
  const m = new Match({ id: 't', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen, onEnd: () => {} });
  const me = m.addPlayer({ name: 'LevelT', profile: p, team: 0 });
  const bot = m.addPlayer({ name: 'b', bot: true, team: 1 });
  const rs = m.roster();
  const row = rs.find(r => r.pid === me.pid);
  ok(row && row.skins[w] === skin && row.lv && row.lv[w] === 2, 'roster da partida com o nível escolhido: ' + JSON.stringify(row && row.lv));
  ok(rs.find(r => r.pid === bot.pid).lv && Object.keys(rs.find(r => r.pid === bot.pid).lv).length === 0, 'bots sem níveis');
  ok(JSON.parse(JSON.stringify(m.info(me))).players.find(r => r.pid === me.pid).lv[w] === 2, 'mensagem match leva os níveis');
}

// ---------- 4) servidor real ----------
{
  const PORT = await new Promise(r => { const s = net.createServer().listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });
  const UDPP = await new Promise(r => { const s = dgram.createSocket('udp4'); s.bind(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });
  const state = tmp();
  const key = crypto.randomBytes(16).toString('hex');
  const id = crypto.createHash('sha256').update('vantage:' + key).digest('hex').slice(0, 24);
  // perfil de antes dos níveis (sem levels nem lvsel), com a skin equipada
  fs.writeFileSync(path.join(state, 'profiles.json'), JSON.stringify([{ id, name: 'LevelNet', tag: '1234', created: Date.now(), xp: 0, level: 3, prism: 100,
    rad: c2 + 3, owned: [skin], fresh: [], chromas: [], variant: {}, equipped: { [w]: skin }, stats: { matches: 0, wins: 0, kills: 0, deaths: 0, assists: 0, hs: 0, hits: 0, dmg: 0, rounds: 0 }, history: [] }]));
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
    ok(wl.profile.levels[skin] === 1 && wl.profile.lvshow[skin] === 1, 'welcome: perfil antigo com a skin no nível 1');
    ws.send(JSON.stringify({ t: 'level', skin, lv: 3 }));
    const l0 = await next('level');
    ok(l0.ok === false && l0.profile.rad === c2 + 3, 'saltar para o 3 falha pela rede: ' + l0.why);
    ws.send(JSON.stringify({ t: 'equip', weapon: w, skin, lv: 2 }));
    const e0 = await next('equip');
    ok(e0.ok === false, 'mostrar nível por comprar falha pela rede');
    ws.send(JSON.stringify({ t: 'level', skin, lv: 2 }));
    const l1 = await next('level');
    ok(l1.ok && l1.lv === 2 && l1.profile.rad === 3 && l1.profile.levels[skin] === 2 && l1.profile.lvshow[skin] === 2, 'nível 2 pela rede: ' + JSON.stringify({ ok: l1.ok, rad: l1.profile.rad }));
    ws.send(JSON.stringify({ t: 'level', skin, lv: 3 }));
    const l2 = await next('level');
    ok(l2.ok === false && /Radianite/.test(l2.why) && l2.profile.rad === 3, 'nível 3 sem Radianite: ' + l2.why);
    ws.send(JSON.stringify({ t: 'equip', weapon: w, skin, lv: 1 }));
    const e1 = await next('equip');
    ok(e1.ok && e1.profile.lvshow[skin] === 1 && e1.profile.levels[skin] === 2, 'escolher mostrar o nível 1 pela rede');
  } catch (e) { ok(false, 'servidor: ' + e.message); }
  ws.close();
  srv.kill('SIGTERM');
  await exited;
  const disk = JSON.parse(fs.readFileSync(path.join(state, 'profiles.json'), 'utf8')).find(p => p.id === id);
  ok(disk && disk.rad === 3 && disk.levels[skin] === 2 && disk.lvsel[skin] === 1, 'estado gravado ao desligar o servidor');
}

console.log(fails ? `\n${fails} FALHA(S)` : '\nTUDO OK');
process.exit(fails ? 1 : 0);
