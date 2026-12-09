// Testes do relatório de combate (mensagem 'report' a quem morre): assassino com agente, arma e skin, dano dado e
// levado a cada inimigo nesta ronda e os acertos por zona (cabeça, corpo, pernas), e o que se repõe na ronda nova.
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
const byKey = k => wj.list.find(w => w.key === k);
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// partida com bots; o jogador 1 tem uma ligação falsa que guarda as mensagens que recebe
function mk() {
  const world = new World(map);
  const m = new Match({ id: 't', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
  for (const t of [0, 1]) for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b' + t + k, bot: true, team: t });
  let i = 0;
  for (const p of m.players.values()) { p.locked = true; p.agent = agents[i++ % agents.length].key; }
  m.startRound();
  m.phase = PH.LIVE;
  const me = m.team(0)[0];
  me.got = [];
  me.conn = { json: o => me.got.push(o) };
  me.bot = null;
  return m;
}
const reportOf = p => p.got.filter(o => o.t === 'report').pop();
const vandal = byKey('vanguard') || wj.list.find(w => w.cls === 'rifle');

// 1) morte por arma com skin: agente, skin, dano dado/levado e acertos por zona do assassino
{
  const m = mk();
  const me = m.team(0)[0], [k, o] = m.team(1);
  me.armor = 0; k.armor = 0; o.armor = 0;
  k.skins = { [vandal.key]: 'sunforge:' + vandal.key, phase: 'ember:phase' };
  m.damage(me, k, 40, 'head', vandal);
  m.damage(me, k, 20, 'body', vandal);
  m.damage(me, k, 20, 'body', vandal);
  m.damage(me, k, 10, 'legs', vandal);
  m.damage(me, o, 30, 'legs', vandal);
  m.damage(o, me, 25, 'body', vandal);
  m.damage(k, me, 40, 'body', vandal);
  m.damage(k, me, 160, 'head', vandal);
  const r = reportOf(me);
  ok(!!r, 'quem morre recebe o relatório');
  ok(r.killer === k.pid && r.killerName === k.name && r.agent === k.agent, `assassino: pid ${r.killer}, agente ${r.agent}`);
  ok(r.wid === vandal.id && r.skin === 'sunforge:' + vandal.key, `arma ${r.wid} com skin "${r.skin}"`);
  ok(r.hs === true, 'headshot marcado');
  const kr = r.rows[0];
  ok(kr.pid === k.pid, 'a linha do assassino vem primeiro');
  ok(kr.dealt === 90 && eq(kr.hitsDealt, [1, 2, 1]), `dano dado ao assassino ${kr.dealt}, acertos cabeça/corpo/pernas ${kr.hitsDealt}`);
  ok(kr.taken === 75 && eq(kr.hitsTaken, [1, 1, 0]), `dano levado do assassino ${kr.taken} (só o que restava), acertos ${kr.hitsTaken}`);
  ok(kr.alive && kr.hp === 10, `assassino ficou com ${kr.hp} HP`);
  const orow = r.rows.find(x => x.pid === o.pid);
  ok(orow && orow.dealt === 30 && orow.taken === 25 && eq(orow.hitsDealt, [0, 0, 1]), 'o outro inimigo com quem houve troca de tiros também aparece');
  ok(r.rows.length === 2, `só inimigos com troca de tiros (${r.rows.length})`);
}
// 2) skin de outra arma não conta; habilidade não tem skin; ids estranhos ficam de fora
{
  const m = mk();
  const me = m.team(0)[0], k = m.team(1)[0];
  me.armor = 0;
  k.skins = { phase: 'ember:phase' };
  m.damage(k, me, 200, 'body', vandal);
  ok(reportOf(me).skin === '', 'sem skin nesta arma: skin vazia');
  const m2 = mk();
  const me2 = m2.team(0)[0], k2 = m2.team(1)[0];
  me2.armor = 0;
  k2.skins = { [vandal.key]: 'sunforge:' + vandal.key };
  m2.damage(k2, me2, 200, 'body', { tag: 0.5, id: 255, ability: true });
  const r2 = reportOf(me2);
  ok(r2.wid === 255 && r2.skin === '', 'morte por habilidade: wid 255 e sem skin');
  ok(eq(r2.rows[0].hitsTaken, [0, 0, 0]) && r2.rows[0].taken === 100, 'habilidade conta dano mas não acertos por zona');
  const m3 = mk();
  const me3 = m3.team(0)[0], k3 = m3.team(1)[0];
  me3.armor = 0;
  k3.skins = { [vandal.key]: 'sunforge:phase' };
  m3.damage(k3, me3, 200, 'body', vandal);
  ok(reportOf(me3).skin === '', 'skin de outra arma guardada na chave errada: ignorada');
}
// 2b) morte sem arma (spike, queda): sem assassino, sem agente, sem skin, e não rebenta
{
  const m = mk();
  const me = m.team(0)[0], k = m.team(1)[0];
  k.skins = { [vandal.key]: 'sunforge:' + vandal.key };
  m.damage(me, k, 30, 'body', vandal);
  m.kill(null, me, null, false);
  const r = reportOf(me);
  ok(r && r.killer === 0 && r.agent === null && r.wid === -1 && r.skin === '', 'morte pela spike: sem assassino nem skin');
  ok(r.rows.length === 1 && r.rows[0].dealt === 30, 'continua a mostrar o dano dado aos inimigos');
  const m2 = mk();
  const me2 = m2.team(0)[0], k2 = m2.team(1)[0];
  k2.skins = { [vandal.key]: 'sunforge:' + vandal.key };
  m2.kill(k2, me2, null, false);
  ok(reportOf(me2).skin === '' && reportOf(me2).killer === k2.pid, 'assassino sem arma conhecida: skin vazia');
}
// 3) ronda nova repõe o dano e os acertos (o relatório é só desta ronda)
{
  const m = mk();
  const me = m.team(0)[0], k = m.team(1)[0];
  me.armor = 0; k.armor = 0;
  m.damage(me, k, 30, 'head', vandal);
  m.startRound(); m.phase = PH.LIVE;
  me.armor = 0;
  m.damage(k, me, 200, 'body', vandal);
  const kr = reportOf(me).rows[0];
  ok(kr.dealt === 0 && eq(kr.hitsDealt, [0, 0, 0]), 'dano e acertos da ronda anterior não passam para a seguinte');
}

console.log(fails ? `\n${fails} FALHA(S)` : '\nTODOS OK');
process.exit(fails ? 1 : 0);
