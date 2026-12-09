// Desafios diários: 4 por dia e por jogador (dia + id, sem sorte nenhuma), progresso a cada partida, XP uma só vez,
// não contam na Prática, recomeçam no dia seguinte; o ecrã final recebe o XP por partes e o nível de partida.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { Profiles, dailyPick, DAILY_POOL, DAILY_N } from '../profiles.mjs';
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'daily'));
const skins = JSON.parse(fs.readFileSync(new URL('../../game/data/skins.json', import.meta.url), 'utf8'));
const P = new Profiles(dir, skins);
const DAY = 20431;                      // um dia qualquer (UTC)
const T0 = DAY * 86400000 + 3600000;    // 01:00 desse dia

// escolha: determinística, 4 diferentes, a 1.ª é jogar/ganhar, textos sem «{n}» e no singular quando é 1
const a = dailyPick('abc', DAY), b = dailyPick('abc', DAY);
ok(JSON.stringify(a) === JSON.stringify(b), 'mesmo jogador no mesmo dia: mesmos desafios');
ok(a.length === DAILY_N && new Set(a.map(c => c.id)).size === DAILY_N, DAILY_N + ' desafios diferentes: ' + a.map(c => c.text).join(' | '));
ok(['play', 'win'].includes(a[0].id), 'o 1.º é jogar ou ganhar partidas');
let sets = new Set(), allFine = true;
for (let i = 0; i < 40; i++) {
  const l = dailyPick('player' + i, DAY);
  sets.add(l.map(c => c.id + c.goal).join());
  for (const c of l) if (c.text.includes('{n}') || / 1 times/.test(c.text) || !(c.goal > 0) || !(c.xp > 0)) allFine = false;
}
ok(sets.size >= 10, 'jogadores diferentes têm desafios diferentes (' + sets.size + ' combinações em 40)');
ok(allFine, 'textos completos, objetivos e XP positivos');
let days = new Set();
for (let d = 0; d < 7; d++) days.add(dailyPick('abc', DAY + d).map(c => c.id + c.goal).join());
ok(days.size >= 4, 'mudam de dia para dia (' + days.size + ' em 7 dias)');
ok(DAILY_POOL.every(c => c.goals.length === c.xp.length), 'cada objetivo tem o seu XP');

// progresso na partida
const p = P.get('d'.repeat(32));
const pid = p.id;
const list0 = P.dailies(p, T0);
ok(list0.list.length === DAILY_N && list0.list.every(c => c.prog === 0 && !c.done), 'dia novo: tudo a zero');
ok(list0.endsIn === 23 * 3600, 'muda à meia-noite UTC (faltam ' + list0.endsIn + ' s)');
ok(JSON.stringify(P.pub(p).daily.list.map(c => c.id)) === JSON.stringify(dailyPick(pid, dayOf(Date.now())).map(c => c.id)), 'o perfil público leva os desafios de hoje');
// uma partida enorme completa tudo de uma vez
const big = { k: 30, d: 5, a: 12, hs: 25, bodyHits: 40, legs: 2, dmg: 6000, acs: 400, agent: 'kairo', fb: 4, plants: 3, defuses: 2 };
const lvl0 = p.level, xp0 = p.xp;
const r1 = P.reward(p, big, true, 13, { mode: 'unrated', now: T0 });
const multi = c => (c.id === 'play' || c.id === 'win') && c.goal > 1;   // pedem várias partidas
const nonPlay = r1.daily.filter(c => !multi(c));
ok(nonPlay.every(c => c.done && c.now), 'partida enorme completa os desafios que não pedem várias partidas');
const playC = r1.daily.find(c => c.id === 'play');
ok(!playC || (playC.prog === 1 && !playC.done), 'jogar N partidas: conta 1 por partida');
const want = r1.daily.filter(c => c.now).reduce((s, c) => s + c.xp, 0);
ok(r1.dailyXp === want && want > 0, 'XP dos desafios completos: ' + r1.dailyXp);
ok(r1.parts.some(q => q[0] === 'Daily challenges' && q[1] === want) && r1.parts.reduce((s, q) => s + q[1], 0) === r1.xp, 'XP por partes soma o total (' + JSON.stringify(r1.parts) + ')');
ok(r1.level0 === lvl0 && r1.xp0 === xp0 && r1.level === p.level && r1.xpNow === p.xp, 'nível e XP de antes e de depois');
let tot = xp0 + r1.xp, L = lvl0; while (tot >= P.need(L)) { tot -= P.need(L); L++; }
ok(L === p.level && tot === p.xp, 'o XP dos desafios entra no nível (nível ' + p.level + ')');
// segunda partida: nada repete o XP; jogar N partidas avança
const r2 = P.reward(p, big, false, 13, { mode: 'unrated', now: T0 + 60000 });
ok(r2.daily.filter(c => !multi(c)).every(c => c.done && !c.now), 'desafio completo não volta a dar XP');
const play2 = r2.daily.find(c => c.id === 'play');
ok(!play2 || play2.prog === 2, 'jogar N partidas: 2 depois de 2 partidas');
// ganhar: uma derrota não conta
const q = P.get('e'.repeat(32));
const winC = () => P.dailies(q, T0).list.find(c => c.id === 'win');
let dd = DAY; while (!dailyPick(q.id, dd).some(c => c.id === 'win')) dd++;
const Tw = dd * 86400000 + 1000;
P.reward(q, { k: 0, d: 0, a: 0, hs: 0, bodyHits: 0, legs: 0, dmg: 0, acs: 0, agent: 'kairo' }, false, 13, { mode: 'unrated', now: Tw });
ok(P.dailies(q, Tw).list.find(c => c.id === 'win').prog === 0, 'derrota não conta para «ganhar»');
P.reward(q, { k: 0, d: 0, a: 0, hs: 0, bodyHits: 0, legs: 0, dmg: 0, acs: 0, agent: 'kairo' }, true, 13, { mode: 'unrated', now: Tw });
ok(P.dailies(q, Tw).list.find(c => c.id === 'win').prog === 1, 'vitória conta para «ganhar»');
// prática não conta
const before = JSON.stringify(P.dailies(p, T0));
const rp = P.reward(p, big, true, 13, { mode: 'practice', now: T0 });
ok(rp.daily === null && rp.dailyOff === true && rp.dailyXp === 0 && JSON.stringify(P.dailies(p, T0)) === before, 'Prática não conta nos desafios');
// dia seguinte: tudo a zero
const next = P.dailies(p, T0 + 86400000);
ok(next.list.every(c => c.prog === 0 && !c.done), 'dia seguinte: desafios novos a zero');
// competitivo: RR com o ponto de partida para a barra
const rc = P.reward(p, big, true, 13, { mode: 'comp', now: T0 + 86400000 });
ok(rc.rr && rc.rr.from && typeof rc.rr.from.rr === 'number' && rc.rr.from.name, 'competitivo: RR de antes para a barra (' + JSON.stringify(rc.rr) + ')');
// perfil gravado com o estado do dia
P.dirty = true; P.save();
const P2 = new Profiles(dir, skins);
const p2 = P2.get('d'.repeat(32));
ok(p2.daily && p2.daily.day === DAY + 1, 'estado do dia guardado no ficheiro');
console.log(fails ? 'DAILY FALHA' : 'DAILY OK');
process.exit(fails ? 1 : 0);
function dayOf(t) { return Math.floor(t / 86400000); }
