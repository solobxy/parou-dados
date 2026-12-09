// Mestria por agente: XP só com esse agente (partida, rondas, abates, vitória; nada na Prática), níveis 1–10, trilho de
// prémios (cartões e títulos), equipar validado no servidor, identidade no roster da partida e fase VS (carregamento)
// entre a escolha de agente e a 1.ª ronda.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Profiles, MASTERY, MASTERY_MAX, masteryLevel, masteryGain, masteryRewards, cosmeticExists, matchIdentity } from '../profiles.mjs';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'mastery'));
const skins = J('skins.json'), agents = J('agents.json').list;
const P = new Profiles(dir, skins);

// ---- dados
ok(MASTERY_MAX === 10, 'níveis 1 a 10');
ok(MASTERY.need.every((n, i) => i === 0 || n > MASTERY.need[i - 1]), 'XP necessário sempre a subir');
ok(agents.every(a => MASTERY.agents[a.key]), 'todos os agentes têm trilho (' + agents.length + ')');
ok(Object.values(MASTERY.agents).every(a => a.cards.length === 4 && a.titles.length === 5), '4 cartões e 5 títulos por agente');
const tr = masteryRewards('kovac');
ok(tr.length === 9 && tr.every(r => r.lv >= 2 && r.lv <= 10) && new Set(tr.map(r => r.lv)).size === 9, 'um prémio por nível, do 2 ao 10');
ok(tr.filter(r => r.kind === 'card').length === 4 && tr.find(r => r.lv === 10).kind === 'card', '4 cartões, o do nível 10 é cartão');
const titleSet = new Set(Object.values(MASTERY.agents).flatMap(a => a.titles));
ok(titleSet.size === Object.values(MASTERY.agents).length * 5, 'títulos todos diferentes entre agentes');
ok(cosmeticExists('card', 'kovac_1') && cosmeticExists('title', 'kovac_t5') && !cosmeticExists('card', 'kovac_t1') && !cosmeticExists('card', 'kovac_5') && !cosmeticExists('title', 'nobody_t1'), 'ids válidos e inválidos');
for (const c of Object.keys(MASTERY.default_cards)) ok(fs.existsSync(path.join(here, '../../game/assets/ui/cards', c + '.jpg')) && fs.existsSync(path.join(here, '../../game/assets/ui/cards', c + '_w.jpg')), 'arte do cartão ' + c + ' (alto e largo)');
let art = 0;
for (const a of agents) for (let n = 1; n <= 4; n++) if (fs.existsSync(path.join(here, '../../game/assets/ui/cards', a.key + '_' + n + '.jpg'))) art++;
ok(art === agents.length * 4, 'arte de todos os cartões dos agentes (' + art + ')');

// ---- níveis
ok(masteryLevel(0) === 1 && masteryLevel(MASTERY.need[1] - 1) === 1 && masteryLevel(MASTERY.need[1]) === 2, 'nível 2 ao chegar ao 1.º limite');
ok(masteryLevel(MASTERY.need[9]) === 10 && masteryLevel(1e9) === 10, 'máximo 10');
const row = { k: 20, d: 10, a: 4, hs: 5, bodyHits: 20, legs: 1, dmg: 2500, acs: 230, agent: 'kairo', fb: 1, plants: 0, defuses: 0 };
const X = MASTERY.xp;
ok(masteryGain(row, true, 20) === X.match + 20 * X.round + 20 * X.kill + X.win, 'XP de uma vitória: ' + masteryGain(row, true, 20));
ok(masteryGain(row, false, 20) === masteryGain(row, true, 20) - X.win, 'derrota: sem o bónus de vitória');

// ---- partidas
const p = P.get('a'.repeat(32));
ok(p.card === 'turf' && p.title === '', 'perfil novo: cartão padrão e sem título');
const pub0 = P.pub(p);
ok(pub0.mastery.kairo.lv === 1 && pub0.mastery.kairo.xp === 0 && Object.keys(pub0.mastery).length === agents.length, 'perfil público com a mestria de cada agente');
const r1 = P.reward(p, row, true, 20, { mode: 'unrated' });
ok(r1.mastery && r1.mastery.agent === 'kairo' && r1.mastery.gain === masteryGain(row, true, 20), 'partida conta na mestria do agente usado');
ok(r1.mastery.xp0 === 0 && r1.mastery.lv0 === 1 && r1.mastery.lv === masteryLevel(r1.mastery.xp), 'antes e depois');
ok(r1.mastery.lv === 2 && r1.mastery.rewards.length === 1 && r1.mastery.rewards[0].id === 'kairo_t1', 'subiu ao 2: título novo ' + JSON.stringify(r1.mastery.rewards));
ok((p.mastery.igna | 0) === 0, 'os outros agentes não mudam');
const rp = P.reward(p, { ...row, agent: 'igna' }, true, 20, { mode: 'practice' });
ok(rp.mastery === null && (p.mastery.igna | 0) === 0, 'Prática não conta');
const rb = P.reward(p, { ...row, agent: 'nobody' }, true, 20, { mode: 'unrated' });
ok(rb.mastery === null, 'agente desconhecido não conta');
// várias partidas: prémios saem por ordem, cada um uma vez
let got = [...r1.mastery.rewards];
for (let i = 0; i < 60; i++) { const r = P.reward(p, row, i % 2 === 0, 20, { mode: 'unrated' }); got.push(...r.mastery.rewards); }
ok(P.pub(p).mastery.kairo.lv === 10, 'ao fim de 61 partidas: nível 10');
ok(got.length === 9 && new Set(got.map(r => r.id)).size === 9, 'cada prémio uma só vez (' + got.length + ')');
ok(got.every((r, i) => i === 0 || r.lv > got[i - 1].lv), 'prémios pela ordem do trilho');

// ---- equipar (validado)
const q = P.get('b'.repeat(32));
ok(!P.setIdentity(q, { card: 'kairo_1' }).ok, 'cartão de mestria trancado');
ok(P.setIdentity(q, { card: 'nope' }).why === 'Unknown card', 'cartão que não existe');
ok(!P.setIdentity(q, { title: 'kairo_t1' }).ok, 'título trancado');
ok(P.setIdentity(q, { card: 'turf_night', title: 'recruit' }).ok && q.card === 'turf_night' && q.title === 'recruit', 'padrões equipam-se logo');
ok(!P.setIdentity(q, { card: 'turf', title: 'kairo_t1' }).ok && q.card === 'turf_night', 'tudo ou nada: o cartão não muda se o título falhar');
ok(!P.setIdentity(q, {}).ok && !P.setIdentity(q, null).ok, 'pedido vazio');
q.mastery.kairo = MASTERY.need[2];   // nível 3: título 1 e cartão 1
ok(P.setIdentity(q, { card: 'kairo_1', title: 'kairo_t1' }).ok, 'nível 3: cartão 1 e título 1');
ok(!P.setIdentity(q, { title: 'kairo_t2' }).ok, 'título 2 ainda não (nível 4)');
ok(P.setIdentity(q, { title: '' }).ok && q.title === '', 'tirar o título');
ok(P.pub(q).card === 'kairo_1', 'o perfil público leva o cartão');
// perfil adulterado no disco: volta ao padrão
q.card = 'saba_4'; q.title = 'saba_t5';
P.masteryFields(q);
ok(q.card === 'turf' && q.title === '', 'cartão/título sem nível voltam ao padrão');
q.mastery = { kairo: 5000, hacked: 99999, igna: -5 };
P.masteryFields(q);
ok(Object.keys(q.mastery).join() === 'kairo', 'mestria limpa (agentes inválidos e XP negativo)');

// ---- identidade na partida
q.mastery.kairo = MASTERY.need[9]; q.card = 'kairo_4'; q.title = 'kairo_t5'; q.level = 37;
const id = matchIdentity(q);
ok(id.card === 'kairo_4' && id.title === 'kairo_t5' && id.lvl === 37 && id.mast.kairo === 10 && id.mast.igna === 1 && id.rank === 6, 'identidade: ' + JSON.stringify({ ...id, mast: undefined }));
ok(matchIdentity({ card: 'saba_4', title: 'saba_t1', level: 3, mastery: {} }).card === 'turf', 'identidade revalida o cartão');

const cfg = J('config.json'), wj = J('weapons.json');
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const world = new World(J(cfg.map));
const m = new Match({ id: 'v', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
const sent = [];
const hum = m.addPlayer({ name: q.name, conn: { json: o => sent.push(o), realtime() {} }, profile: q, team: 0 });
for (const t of [0, 1]) while (m.team(t).length < cfg.match.teamSize) m.addPlayer({ name: 'Bot' + m.nextPid + ' (bot)', bot: true, team: t });
m.pickAgent(hum, 'kairo', true);
const me = m.roster().find(r => r.pid === hum.pid);
ok(me.card === 'kairo_4' && me.title === 'kairo_t5' && me.lvl === 37 && me.rank === 6 && me.ml === 10, 'roster: cartão, título, nível, rank e mestria do agente');
const bot = m.roster().find(r => r.bot);
ok(bot.rank === -1 && bot.lvl >= 8 && bot.lvl <= 140 && bot.title === '' && ['turf', 'turf_night'].includes(bot.card), 'bots: nível fixo, sem rank nem título');
const bot2 = m.roster().find(r => r.pid === bot.pid);
ok(bot2.lvl === bot.lvl, 'o nível do bot não muda');
// fase VS: depois da escolha, antes da 1.ª ronda
ok(cfg.rounds.loadS > 0, 'loadS = ' + cfg.rounds.loadS + ' s');
m.phaseEnd = m.tick + 1;
for (let i = 0; i < 3; i++) m.update();
ok(m.phase === PH.LOAD, 'fim da escolha: fase load (ecrã VS)');
ok(sent.some(o => o.t === 'phase' && o.phase === 'load'), 'os clientes recebem a fase load');
ok(m.players.size === 10 && [...m.players.values()].every(p => p.agent && p.locked), 'todos com agente trancado no VS');
ok(m.surrender(hum, true) === 'Not now' || m.surrender(hum, true)?.ok === false, 'não se desiste no VS');
const ticks = Math.round(cfg.rounds.loadS * cfg.tick);
for (let i = 0; i < ticks - 3; i++) m.update();
ok(m.phase === PH.LOAD, 'continua no VS até ao fim do tempo');
for (let i = 0; i < 6; i++) m.update();
ok(m.phase === PH.BUY && m.round === 1, 'depois do VS: compras da ronda 1');
// sem loadS (configuração antiga): vai direto às compras
const m2 = new Match({ id: 'w', world, nav: new Nav(world), cfg: { ...cfg, rounds: { ...cfg.rounds, loadS: 0 } }, weapons, agents, mode: 'unrated', penTable: wj.pen });
for (const t of [0, 1]) while (m2.team(t).length < cfg.match.teamSize) m2.addPlayer({ name: 'x (bot)', bot: true, team: t });
m2.phaseEnd = m2.tick + 1;
for (let i = 0; i < 3; i++) m2.update();
ok(m2.phase === PH.BUY, 'loadS 0: sem VS');

console.log(fails ? `FALHOU ${fails}` : 'TUDO OK');
process.exit(fails ? 1 : 0);
