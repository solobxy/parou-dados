// Prolongamento do Competitivo (como no Valorant): a 12-12 ganha-se por 2, lados trocam em cada ronda, 5000 créditos
// e a 4 pontos da ultimate em cada ronda; ao fim de cada par empatado, votação para empate (6, 3, depois 1; só humanos).
// Fora do Competitivo continua a ronda decisiva (13 ganha). Uso: node test/overtime_test.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';
import { rrDelta } from '../profiles.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), map = J(cfg.map), agents = J('agents.json').list;
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
let bad = 0;
const ok = (c, msg) => { console.log(`${c ? 'OK   ' : 'FALHA'} ${msg}`); if (!c) bad++; };
const H = cfg.rounds.half;

function setup(mode, humans = 1) {
  const world = new World(map);
  const m = new Match({ id: 'ot', world, nav: new Nav(world), cfg, weapons, agents, mode, penTable: wj.pen });
  const msgs = [];
  const ps = [];
  for (let i = 0; i < 4; i++) {
    const human = i < humans;
    const p = m.addPlayer({ name: 'P' + i, conn: human ? { json: o => msgs.push([i, o]), realtime: () => {} } : null, team: i % 2 });
    p.locked = true; p.agent = 'kovac'; ps.push(p);
  }
  m.startRound();
  return { m, ps, msgs };
}
// joga a ronda até ao fim com `w` a ganhar
function play(m, w) { m.phase = PH.LIVE; m.endRound(w, 'time'); }
function toTie(m) { m.round = 2 * H; m.score = [12, 11]; m.phase = PH.LIVE; m.endRound(1, 'time'); }

{
  const { m, ps } = setup('comp');
  toTie(m);
  ok(m.score[0] === 12 && m.score[1] === 12 && m.winner === undefined, 'Competitivo 12-12: ainda não acabou');
  const atk0 = m.atk;
  ps[0].credits = 9000; ps[0].ult = 0;
  m.startRound();
  ok(m.isOT() && m.atk !== atk0, 'prolongamento: os lados trocam na 1.ª ronda');
  ok(ps.every(p => p.credits === 5000), 'todos com 5000 créditos');
  ok(ps[0].ult === Math.max(0, agents.find(a => a.key === 'kovac').abilities.x.pts - 4), 'a 4 pontos da ultimate');
  play(m, 0);
  ok(m.winner === undefined && m.score[0] === 13, '13-12: ainda não (é preciso ganhar por 2)');
  const atk1 = m.atk; m.startRound();
  ok(m.atk !== atk1, 'os lados voltam a trocar na ronda seguinte');
  play(m, 0);
  ok(m.winner === 0, '14-12: ganhou por 2');
}
{
  const { m, ps, msgs } = setup('comp', 1);
  toTie(m); m.startRound(); play(m, 0); m.startRound(); msgs.length = 0; play(m, 1);
  ok(m.score[0] === 13 && m.score[1] === 13 && m.winner === undefined, '13-13: continua');
  const v = msgs.find(([, o]) => o.t === 'vote' && o.kind === 'draw');
  ok(!!m.dvote && v && v[1].need === 1, 'votação de empate aberta (1 humano → 1 voto chega)');
  const bot = ps[1];
  ok(!m.voteDraw(bot, true).ok, 'bots não votam');
  m.voteDraw(ps[0], true);
  ok(m.winner === -1 && m.drawn && m.phase === PH.END, 'o humano aceita: empate');
}
{
  const { m, ps } = setup('comp', 1);
  toTie(m); m.startRound(); play(m, 0); m.startRound(); play(m, 1);
  m.voteDraw(ps[0], false);
  ok(!m.dvote && m.winner === undefined, 'recusa: a partida continua');
  m.startRound(); play(m, 1); m.startRound(); play(m, 1);
  ok(m.winner === 1 && m.score[1] === 15, 'depois ganha quem fizer 2 seguidas (13-15)');
}
{
  const { m } = setup('comp', 0);
  toTie(m);
  for (let i = 0; i < 12 && m.winner === undefined; i++) { m.startRound(); play(m, i % 2); }
  ok(m.winner === -1, 'só bots: empate ao 6.º par empatado (não fica para sempre)');
}
{
  const { m } = setup('unrated');
  toTie(m);
  m.startRound();
  ok(!m.isOT(), 'Sem classificação: sem prolongamento');
  play(m, 0);
  ok(m.winner === 0 && m.score[0] === 13, 'ronda decisiva: 13-12 acaba');
}
ok(rrDelta(false, 300, true) === 4 && rrDelta(false, 100, true) === -4, 'RR do empate: só o desempenho');
console.log(bad ? `OVERTIME FALHOU ${bad}` : 'OVERTIME OK');
process.exit(bad ? 1 : 0);
