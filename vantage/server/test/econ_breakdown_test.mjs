// Explicação do dinheiro na fase de compra (abates, vitória/derrota, sequência de derrotas, guardar, plantar) e
// títulos de fim de ronda (THRIFTY, FLAWLESS, ACE) que o servidor manda ao HUD.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json');
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const map = J(cfg.map), agents = J('agents.json').list;
const E = cfg.economy;
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

// uma partida com um humano falso (recebe as mensagens) na equipa 0 e bots no resto
function mk() {
  const world = new World(map);
  const m = new Match({ id: 't', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
  const msgs = [];
  const conn = { json: o => msgs.push(o), realtime() {} };
  const me = m.addPlayer({ name: 'tst', conn, team: 0 });
  for (let k = 1; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b', bot: true, team: 0 });
  for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b', bot: true, team: 1 });
  for (const p of m.players.values()) { p.locked = true; p.agent = agents[0].key; }
  m.atk = 0;
  m.startRound();
  m.phase = PH.LIVE;
  m.roundVal = [m.loadoutValue(0), m.loadoutValue(1)];
  return { m, me, msgs };
}
const last = (msgs, t, f = () => true) => { for (let i = msgs.length - 1; i >= 0; i--) if (msgs[i].t === t && f(msgs[i])) return msgs[i]; return null; };
const foes = (m, p) => m.team(1 - p.team);
const live = m => { m.phase = PH.LIVE; };

// 1) ronda perdida com 2 abates e plantar; a seguinte também perdida (sequência): a explicação chega na mensagem econ
{
  const { m, me, msgs } = mk();
  for (const p of m.players.values()) p.credits = 0;
  const f = foes(m, me);
  m.kill(me, f[0], weapons.find(w => w && w.key === 'vanguard'), false);
  m.kill(me, f[1], weapons.find(w => w && w.key === 'vanguard'), true);
  m.spike.state = 'defused';
  m.endRound(1, 'defuse');
  m.startRound();
  const e = last(msgs, 'econ', x => x.reset);
  ok(e && e.earned, 'a mensagem econ do início da ronda traz a explicação');
  const er = e.earned || {};
  ok(er.kills === 2 && er.kill === 2 * E.kill, `abates: ${er.kills}x = ${er.kill} (esperado 2x = ${2 * E.kill})`);
  ok(er.loss === E.loss[0] && er.streak === 0, `derrota ${er.loss}, sequência ${er.streak}`);
  ok(er.plant === E.plant, 'plantar ' + er.plant);
  ok(er.win === 0 && er.save === 0, 'sem vitória nem guardar');
  ok(er.got === 2 * E.kill + E.loss[0] + E.plant && me.credits === er.got, `total ${er.got} = créditos ${me.credits}`);
  // 2.ª derrota seguida: a sequência aparece à parte (2400 = 1900 de derrota + 500 de sequência)
  live(m); for (const p of m.players.values()) p.credits = 0;
  m.endRound(1, 'elimination');
  m.startRound();
  const e2 = last(msgs, 'econ', x => x.reset).earned;
  ok(e2.loss === E.loss[0] && e2.streak === E.loss[1] - E.loss[0], `2.ª derrota: derrota ${e2.loss} + sequência ${e2.streak}`);
  ok(e2.kills === 0 && e2.plant === 0, 'sem abates nem plantar na 2.ª');
}
// 2) vitória e teto: o «got» mostra o que entrou de facto
{
  const { m, me, msgs } = mk();
  for (const p of m.players.values()) p.credits = 8500;
  m.kill(me, foes(m, me)[0], weapons.find(w => w && w.key === 'vanguard'), false);
  m.endRound(0, 'elimination');
  m.startRound();
  const er = last(msgs, 'econ', x => x.reset).earned;
  ok(er.win === E.win && er.kill === E.kill, `vitória ${er.win}, abate ${er.kill}`);
  ok(er.got === E.max - 8500, `com o teto entrou ${er.got} (esperado ${E.max - 8500})`);
}
// 3) guardar: atacante vivo quando o tempo acaba sem plantar leva só E.save
{
  const { m, me, msgs } = mk();
  for (const p of m.players.values()) p.credits = 0;
  m.spike.state = 'carried';
  m.endRound(1, 'time');
  m.startRound();
  const er = last(msgs, 'econ', x => x.reset).earned;
  ok(er.save === E.save && er.loss === 0 && er.got === E.save, `guardar ${er.save}, total ${er.got}`);
}
// 4) ronda 1 e troca de lados: sem explicação (o dinheiro é reposto)
{
  const { m, msgs } = mk();
  ok(last(msgs, 'econ', x => x.reset).earned === null, 'ronda 1 sem explicação');
  m.round = cfg.rounds.half; live(m); m.endRound(0, 'elimination'); m.startRound();
  ok(last(msgs, 'econ', x => x.reset).earned === null, 'troca de lados sem explicação');
}
// 5) FLAWLESS e ACE: um jogador mata a equipa inimiga toda e ninguém da equipa dele morre
{
  const { m, me, msgs } = mk();
  const w = weapons.find(x => x && x.key === 'vanguard');
  for (const f of foes(m, me)) m.kill(me, f, w, false);
  const r = last(msgs, 'round');
  ok(r && r.winner === 0 && r.reason === 'elimination', 'ronda acaba por eliminação');
  ok(r.titles && r.titles.flawless === true, 'FLAWLESS');
  ok(r.titles.ace === me.pid, 'ACE de quem matou todos');
  ok(Array.isArray(r.titles.deaths) && r.titles.deaths[0] === 0 && r.titles.deaths[1] === foes(m, me).length, 'mortes por equipa ' + JSON.stringify(r.titles.deaths));
}
// 6) sem FLAWLESS nem ACE: um colega morre e os abates são repartidos
{
  const { m, me, msgs } = mk();
  const w = weapons.find(x => x && x.key === 'vanguard');
  const f = foes(m, me), mates = m.team(0).filter(p => p !== me);
  m.kill(f[0], mates[0], w, false);
  for (let i = 0; i < f.length; i++) m.kill(i % 2 ? mates[1] : me, f[i], w, false);
  const r = last(msgs, 'round');
  ok(r && r.winner === 0, 'equipa 0 ganha');
  ok(r.titles.flawless === false && r.titles.ace === 0, 'sem FLAWLESS nem ACE');
}
// 7) THRIFTY: ganhar com equipamento muito mais barato; sem THRIFTY com equipamentos parecidos
{
  const { m, msgs } = mk();
  const rifle = weapons.find(x => x && x.key === 'vanguard');
  for (const p of m.team(1)) { p.st.inv[0] = rifle.id; p.armor = cfg.player.heavyArmor; p.armorKind = 'heavy'; }
  m.roundVal = [m.loadoutValue(0), m.loadoutValue(1)];
  m.endRound(0, 'time');
  const r = last(msgs, 'round');
  ok(r.titles.thrifty === true, `THRIFTY com ${r.titles.val[0]} contra ${r.titles.val[1]}`);
  live(m); m.startRound(); live(m);
  for (const p of m.players.values()) { p.st.inv[0] = rifle.id; p.armor = cfg.player.heavyArmor; p.armorKind = 'heavy'; }
  m.roundVal = [m.loadoutValue(0), m.loadoutValue(1)];
  m.endRound(0, 'time');
  ok(last(msgs, 'round').titles.thrifty === false, 'sem THRIFTY com equipamentos iguais');
}
// 8) o valor do equipamento é medido quando a ronda começa (fim da fase de compra)
{
  const { m } = mk();
  m.phase = PH.BUY; m.phaseEnd = m.tick;
  const rifle = weapons.find(x => x && x.key === 'vanguard');
  for (const p of m.team(1)) p.st.inv[0] = rifle.id;
  m.update();
  ok(m.phase === PH.LIVE && m.roundVal[1] >= rifle.cost * m.team(1).length, 'valor medido ao começar a ronda: ' + JSON.stringify(m.roundVal));
}

console.log(fails ? `FALHOU (${fails})` : 'ECON BREAKDOWN OK');
process.exit(fails ? 1 : 0);
