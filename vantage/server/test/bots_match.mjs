// Partida completa só com bots (sem rede): rondas, mortes, plantar, desarmar, economia, fim.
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
for (let i = 0; i < 8; i++) m.addPlayer({ name: 'Bot' + i, bot: true, team: i % 2 });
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
// mapas de três sites: plantas nos três ao longo da partida (os bots escolhem entre todos os sites do mapa)
const allSites = Object.keys(map.meta.sites).every(k => msgs.plants[k] > 0);
if (!allSites) console.log('FALHA: sem plantas em todos os sites (' + Object.keys(map.meta.sites).join(', ') + ')');
process.exit(result && msgs.kill > 20 && Object.keys(uses).length >= 6 && allSites ? 0 : 1);
