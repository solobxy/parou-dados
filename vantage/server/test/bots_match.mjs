// Partida completa só com bots (sem rede): rondas, mortes, plantar, desarmar, economia, fim.
// Mostra também como jogam: rondas ganhas por lado, duração das rondas, espalhamento de K/D, % de cabeça, utilitários
// por ronda e custo por tick. Uso: [MAP=map_kiln.json] [BOTS=10] node test/bots_match.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match } from '../match.mjs';
const here = path.dirname(fileURLToPath(import.meta.url));
const data = p => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', p), 'utf8'));
const cfg = data('config.json'), map = data(process.env.MAP || cfg.map);   // MAP=map_kiln.json para outro mapa
const weapons = []; for (const w of data('weapons.json').list) weapons[w.id] = w;
const agents = data('agents.json').list;
const world = new World(map); const t0 = Date.now(); const nav = new Nav(world);
console.log('nav', Date.now() - t0, 'ms');
let result = null;
const msgs = { kill: 0, spike: [], round: [], plants: {} };
const fake = { json: o => { if (o.t === 'kill') msgs.kill++; if (o.t === 'spike') msgs.spike.push(o.state); if (o.t === 'spike' && o.state === 'planted') msgs.plants[o.site] = (msgs.plants[o.site] || 0) + 1; if (o.t === 'round') msgs.round.push(o.reason + ':' + o.winner); }, realtime: () => {} };
const m = new Match({ id: 'test', world, nav, cfg, weapons, agents, mode: 'unrated', onEnd: (_, r) => { result = r; } });
const NB = +(process.env.BOTS || 10);
for (let i = 0; i < NB; i++) m.addPlayer({ name: 'Bot' + i, bot: true, team: i % 2 });
// rondas: quem atacava, quem ganhou, quanto durou a fase de jogo
const rounds = []; let liveAt = 0;
const er = m.endRound.bind(m);
m.endRound = (winner, reason) => { if (m.phase !== 'end' && m.phase !== 'over') rounds.push({ atk: m.atk, winner, reason, len: (m.tick - (m.liveSince ?? m.tick)) / 128 }); return er(winner, reason); };
const uses = {}; let abilKills = 0;
const cast0 = m.abil.cast.bind(m.abil);
m.abil.cast = (p, a, inp, slot) => { const r = cast0(p, a, inp, slot); if (r !== false) uses[a.key] = (uses[a.key] || 0) + 1; return r; };
const bc = m.broadcast.bind(m);
m.broadcast = o => { fake.json(o); if (o.t === 'kill' && o.wid === 255) abilKills++; if (o.t === 'round' && o.reason === 'time' && process.env.DBG) { for (const p of m.team(m.atk)) if (p.alive) console.log('   atk vivo', p.name, p.st.x.toFixed(1), p.st.z.toFixed(1), p.bot.task && p.bot.task.why, 'path', p.bot.path ? p.bot.pi + '/' + p.bot.path.length : 'null', 'spike', m.spike.state, m.spike.carrier); } bc(o); };
let ticks = 0; const start = Date.now();
let maxTickMs = 0;
while (!result && ticks < 128 * 60 * 40) {
  const a = performance.now(); m.update(); const b = performance.now(); maxTickMs = Math.max(maxTickMs, b - a); ticks++;
}
const el = (Date.now() - start) / 1000;
console.log(`simulados ${(ticks / 128 / 60).toFixed(1)} min de jogo em ${el.toFixed(1)} s (${(ticks / el).toFixed(0)} ticks/s, pior tick ${maxTickMs.toFixed(2)} ms)`);
console.log('rondas:', msgs.round.join(' '));
console.log('spike:', msgs.spike.join(' '));
console.log('plantas por site:', Object.entries(msgs.plants).map(([k, v]) => k + ' ' + v).join(', '));
console.log('mortes:', msgs.kill, 'por habilidades:', abilKills);
console.log('habilidades usadas:', Object.entries(uses).map(([k, v]) => k + ' ' + v).join(', '));
if (result) { console.log('fim:', result.score.join('-'), 'vencedor', result.winner); for (const p of result.players) console.log(`  ${p.name} t${p.team} ${p.agent} K${p.k} D${p.d} A${p.a} ACS ${p.acs} HS ${p.hs}/${p.hs + p.bodyHits + p.legs}`); }
const atkW = rounds.filter(r => r.winner === r.atk).length;
const avgLen = rounds.reduce((a, r) => a + r.len, 0) / Math.max(1, rounds.length);
const why = {}; for (const r of rounds) why[r.reason] = (why[r.reason] || 0) + 1;
console.log(`RESUMO ${path.basename(process.env.MAP || cfg.map)}: rondas ${rounds.length}, atacantes ganham ${(100 * atkW / Math.max(1, rounds.length)).toFixed(0)}%, duração média ${avgLen.toFixed(1)} s, motivos ${JSON.stringify(why)}`);
if (result) {
  const kd = result.players.map(p => p.k / Math.max(1, p.d)).sort((a, b) => a - b);
  const hs = result.players.reduce((a, p) => a + p.hs, 0), hits = result.players.reduce((a, p) => a + p.hs + p.bodyHits + p.legs, 0);
  console.log(`RESUMO K/D de ${kd[0].toFixed(2)} a ${kd[kd.length - 1].toFixed(2)} (mediana ${kd[kd.length >> 1].toFixed(2)}), cabeça ${(100 * hs / Math.max(1, hits)).toFixed(1)}% das balas certas, utilitários ${(Object.values(uses).reduce((a, b) => a + b, 0) / Math.max(1, rounds.length)).toFixed(1)} por ronda, plantas ${msgs.spike.filter(s => s === 'planted').length}, desarmes ${msgs.spike.filter(s => s === 'defused').length}`);
}
// mapas de três sites: plantas nos três ao longo da partida (os bots escolhem entre todos os sites do mapa)
const allSites = Object.keys(map.meta.sites).every(k => msgs.plants[k] > 0);
if (!allSites) console.log('FALHA: sem plantas em todos os sites (' + Object.keys(map.meta.sites).join(', ') + ')');
process.exit(result && msgs.kill > 20 && Object.keys(uses).length >= 6 && allSites ? 0 : 1);
