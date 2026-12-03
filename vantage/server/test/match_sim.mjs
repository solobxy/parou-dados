// Simulação de partidas completas só com bots (sem rede), o mais depressa possível, com verificações a cada tick:
// erros, fases, economia, vida/escudo, posições fora do mapa ou dentro de paredes, bots presos, spike, e no fim
// estatísticas (rondas, motivos, armas, headshots, duração, custo por tick).
// Uso: node test/match_sim.mjs [partidas=3] [seed]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const DATA = path.join(here, '../../game/data');
const J = f => JSON.parse(fs.readFileSync(path.join(DATA, f), 'utf8'));
const cfg = J('config.json');
const wj = J('weapons.json');
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const map = J(cfg.map);
const agents = J('agents.json').list;
const N = +(process.argv[2] || 3);

let fails = 0;
const problems = new Map();
const bad = (k, msg) => { const n = (problems.get(k) || { n: 0, ex: msg }); n.n++; problems.set(k, n); };

function whichBox(w, x, y, z, r, h) {
  for (let i = 0; i < w.n; i++) { const o = i * 6, b = w.b;
    if (x + r > b[o] && x - r < b[o + 3] && z + r > b[o + 2] && z - r < b[o + 5] && y + h > b[o + 1] && y < b[o + 4])
      return (i >= w.ns ? 'dinâmica ' + (i - w.ns) : 'estática ' + i) + ' [' + Array.from(b.slice(o, o + 6)).map(v => v.toFixed(2)).join(',') + ']';
  }
  return '?';
}
function oneMatch(i) {
  const world = new World(map);
  let res = null;
  const m = new Match({ id: 's' + i, world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen, onEnd: (_m, r) => { res = r; } });
  for (const t of [0, 1]) for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: `B${t}${k}`, bot: true, team: t });
  const stats = { rounds: [], reasons: {}, weapons: {}, hs: 0, kills: 0, plants: 0, defuses: 0, stuck: 0, tickMs: 0, worst: 0, ticks: 0, abil: 0 };
  const last = new Map();       // pid -> {x,z,t} para detetar bots presos
  const orig = m.kill.bind(m);
  m.kill = (att, vic, w, hs) => {
    if (m.phase === PH.LIVE || m.phase === PH.PLANTED || m.phase === PH.END) {
      stats.kills++; if (hs) stats.hs++;
      const k = w ? (w.ability ? 'habilidade' : w.key) : 'mundo';
      stats.weapons[k] = (stats.weapons[k] || 0) + 1;
    }
    return orig(att, vic, w, hs);
  };
  const origEnd = m.endRound.bind(m);
  m.endRound = (winner, reason) => {
    if (m.phase !== PH.END && m.phase !== PH.OVER) { stats.reasons[reason] = (stats.reasons[reason] || 0) + 1; stats.rounds.push([m.round, winner, reason, m.tick]); }
    return origEnd(winner, reason);
  };
  const maxTicks = cfg.tick * 60 * 40;      // 40 minutos de jogo no máximo
  let prevPhase = m.phase, phaseTicks = 0;
  while (!res && m.tick < maxTicks) {
    const a = performance.now();
    try { m.update(); } catch (e) { bad('excecao', e.stack.split('\n').slice(0, 4).join(' | ')); fails++; break; }
    const dt = performance.now() - a; stats.tickMs += dt; stats.worst = Math.max(stats.worst, dt); stats.ticks++;
    if (m.phase !== prevPhase) { prevPhase = m.phase; phaseTicks = 0; } else phaseTicks++;
    const live = m.phase === PH.LIVE || m.phase === PH.PLANTED;
    for (const p of m.players.values()) {
      if (!(p.credits >= 0 && p.credits <= cfg.economy.max)) bad('creditos', `pid ${p.pid} credits=${p.credits}`);
      if (p.alive && (p.hp <= 0 || p.hp > 100)) bad('vida', `pid ${p.pid} hp=${p.hp} vivo`);
      if (p.armor < 0 || p.armor > cfg.player.heavyArmor) bad('escudo', `pid ${p.pid} armor=${p.armor}`);
      const st = p.st;
      if (![st.x, st.y, st.z, st.vx, st.vz].every(Number.isFinite)) bad('nan', `pid ${p.pid} pos NaN`);
      if (p.alive && st.y < -2) bad('caiu', `pid ${p.pid} y=${st.y.toFixed(2)} em ${st.x.toFixed(1)},${st.z.toFixed(1)}`);
      if (p.alive && world.blocked(st.x, st.y + 0.05, st.z, cfg.move.radius * 0.8, (st.crouch ? cfg.move.crouchH : cfg.move.standH) - 0.1)) bad('parede', `pid ${p.pid} dentro de ${whichBox(world, st.x, st.y + 0.05, st.z, cfg.move.radius * 0.8, (st.crouch ? cfg.move.crouchH : cfg.move.standH) - 0.1)} em ${st.x.toFixed(2)},${st.y.toFixed(2)},${st.z.toFixed(2)} fase ${m.phase}`);
      for (let s = 0; s < 3; s++) if (st.ammo[s] < 0 || st.res[s] < 0) bad('municao', `pid ${p.pid} slot ${s} ammo=${st.ammo[s]} res=${st.res[s]}`);
      if (live && p.alive) {
        const l = last.get(p.pid);
        // só conta como preso quem tem um caminho por fazer há mais de 8 s sem sair do sítio
        if (!l || Math.hypot(st.x - l.x, st.z - l.z) > 1.0 || l.path !== p.bot.path) last.set(p.pid, { x: st.x, z: st.z, t: m.tick, path: p.bot.path });
        else if (m.tick - l.t > cfg.tick * 8 && p.bot && p.bot.path && p.bot.pi < p.bot.path.length && !p.bot.target && !p.st.lock) { stats.stuck++; bad("preso", `pid ${p.pid} (${p.team === m.atk ? "atk" : "def"}) parado 8 s com caminho por fazer em ${st.x.toFixed(1)},${st.z.toFixed(1)} task ${p.bot.task && p.bot.task.why} wp ${p.bot.pi}/${p.bot.path.length} ${p.bot.path[p.bot.pi]} v ${Math.hypot(st.vx, st.vz).toFixed(2)} fase ${m.phase}`); if (process.env.SHOWSTUCK) console.log("STUCK", m.tick, p.pid, st.x.toFixed(2), st.z.toFixed(2), p.bot.task && p.bot.task.why, p.bot.pi, p.bot.path.length, String(p.bot.path[p.bot.pi]), Math.hypot(st.vx, st.vz).toFixed(2)); last.set(p.pid, { x: st.x, z: st.z, t: m.tick, path: p.bot.path }); }
      } else last.delete(p.pid);
    }
    if (m.phase === PH.BUY && phaseTicks > cfg.tick * (Math.max(cfg.rounds.buyS, cfg.rounds.buyFirstS || 0) + 2)) bad('fase', 'compras não acabam');
    if (m.spike && !['carried', 'dropped', 'planted', 'defused', 'exploded'].includes(m.spike.state)) bad('spike', 'estado ' + m.spike.state);
    if (m.spike && m.spike.state === 'carried' && live) {
      const c = m.players.get(m.spike.carrier);
      if (!c || !c.alive || c.team !== m.atk) bad('spike', `levada por ${m.spike.carrier} que ${!c ? 'não existe' : !c.alive ? 'está morto' : 'é defensor'}`);
    }
  }
  if (!res) { bad('sem_fim', `partida ${i} não acabou em ${m.tick} ticks (ronda ${m.round}, fase ${m.phase})`); fails++; return null; }
  for (const p of m.players.values()) { stats.plants += p.plants; stats.defuses += p.defuses; }
  stats.score = res.score; stats.winner = res.winner; stats.mins = m.tick / cfg.tick / 60; stats.round = m.round;
  const w = res.score[res.winner], l = res.score[1 - res.winner];
  if (w !== cfg.rounds.toWin) bad('resultado', `vencedor com ${w} rondas (esperado ${cfg.rounds.toWin})`);
  if (w + l !== m.round) bad('resultado', `rondas ${m.round} != ${w}+${l}`);
  return stats;
}

const all = [];
for (let i = 0; i < N; i++) {
  const s = oneMatch(i);
  if (!s) continue;
  all.push(s);
  console.log(`partida ${i}: ${s.score.join('-')} em ${s.mins.toFixed(1)} min de jogo, ${s.round} rondas, motivos ${JSON.stringify(s.reasons)}, kills ${s.kills} (HS ${(100 * s.hs / Math.max(1, s.kills)).toFixed(0)}%), plantas ${s.plants}, defuses ${s.defuses}, presos ${s.stuck}, tick médio ${(s.tickMs / s.ticks).toFixed(3)} ms (pior ${s.worst.toFixed(1)} ms)`);
}
const wsum = {};
for (const s of all) for (const [k, v] of Object.entries(s.weapons)) wsum[k] = (wsum[k] || 0) + v;
console.log('kills por arma:', JSON.stringify(Object.entries(wsum).sort((a, b) => b[1] - a[1])));
const rlen = all.flatMap(s => { const out = []; let prev = 0; for (const r of s.rounds) { out.push(r[3]); } return out; });
for (const [k, v] of problems) console.log(`PROBLEMA ${k} ×${v.n}: ${v.ex}`);
console.log(problems.size || fails ? `SIM COM PROBLEMAS (${problems.size})` : 'SIM OK');
