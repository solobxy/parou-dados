// Desistir (regras do Valorant em Unrated): só a partir da 4.ª ronda de cada metade, uma votação por equipa
// por metade, 80% dos jogadores presentes (bots não votam), quem não vota conta como «não», 15 s.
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
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

// humans = quantos jogadores com ligação na equipa 0 (o resto são bots)
function mk(humans, round) {
  const world = new World(map);
  const m = new Match({ id: 't', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
  for (const t of [0, 1]) for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b', bot: true, team: t });
  for (const p of m.players.values()) { p.locked = true; p.agent = agents[0].key; }
  const got = [];
  m.team(0).slice(0, humans).forEach(p => { p.conn = { json: (x) => got.push([p.pid, x]), realtime() {} }; });
  m.round = round - 1;
  m.startRound();
  m.phase = PH.LIVE;
  m.got = got;
  return m;
}
const h = (m, i) => m.team(0)[i];

{ // ronda 3: ainda não
  const m = mk(1, 3);
  const r = m.surrender(h(m, 0), true);
  ok(!r.ok && /round 4/.test(r.why), 'ronda 3 recusa: ' + r.why);
}
{ // ronda 14 = 2.ª ronda da 2.ª metade: ainda não
  const m = mk(1, 14);
  ok(!m.surrender(h(m, 0), true).ok, 'ronda 14 (2.ª da metade) recusa');
}
{ // jogador sozinho com bots: o voto dele chega (1 de 1) e a partida acaba com a outra equipa a 13
  const m = mk(1, 5);
  const r = m.surrender(h(m, 0), true);
  ok(r.ok && m.winner === 1 && m.score[1] === cfg.rounds.toWin && m.surrendered === 0, `sozinho passa: vencedor ${m.winner}, ${m.score.join('-')}`);
  ok(m.phase === PH.END, 'fica em fim de ronda e acaba logo a seguir');
  for (let i = 0; i < 4 * m.T + 5 && !m.over; i++) m.update();
  ok(m.over === true, 'partida termina (over)');
}
{ // 4 humanos: precisa de 4 (80% de 4 = 3,2 → 4); 3 sim e 1 não falha logo
  const m = mk(4, 6);
  m.surrender(h(m, 0), true); m.surrender(h(m, 1), true); m.surrender(h(m, 2), true);
  ok(m.winner === undefined && m.vote, '3 de 4 ainda não chega');
  m.surrender(h(m, 3), false);
  ok(!m.vote && m.winner === undefined, '1 não com 4 humanos chumba logo');
  const again = m.surrender(h(m, 0), true);
  ok(!again.ok && /already/.test(again.why), 'só uma votação por metade: ' + again.why);
}
{ // 2 humanos: o segundo não vota e o tempo acaba → chumba
  const m = mk(2, 8);
  m.surrender(h(m, 0), true);
  m.tick = m.vote.end;
  m.ffCheck(true);
  ok(!m.vote && m.winner === undefined, 'quem não vota conta como não (tempo esgotado)');
  const last = m.got.filter(([, x]) => x.t === 'vote').pop()[1];
  ok(last.done === true && last.passed === false, 'mensagem final: chumbou');
}
{ // a outra equipa não pode votar na nossa votação
  const m = mk(1, 5);
  const e = m.team(1)[0]; e.conn = { json() {}, realtime() {} };
  m.team(0)[1].conn = { json() {}, realtime() {} };
  m.surrender(m.team(0)[0], true);
  const r = m.surrender(e, true);
  ok(!r.ok && m.winner === undefined, 'inimigo não entra na votação: ' + r.why);
}
console.log(fails ? `DESISTIR FALHOU (${fails})` : 'DESISTIR OK');
process.exit(fails ? 1 : 0);
