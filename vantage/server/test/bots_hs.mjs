// Mede a pontaria dos bots em partidas só de bots, com sementes fixas (comparável antes/depois): % de abates de bala
// por cabeça, % de acertos na cabeça, dano e abates por bot e ronda, vitórias do ataque por mapa.
// Uso: node test/bots_hs.mjs [mapas=lumen,kiln,lota,bruma,adega,salina] [partidas=6] [semente=1]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match } from '../match.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const MAPS = (process.argv[2] || 'lumen,kiln,lota,bruma,adega,salina').split(',');
const GAMES = +(process.argv[3] || 6), SEED0 = +(process.argv[4] || 1);
const cfg = J('config.json');
const wj = J('weapons.json'); const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const agents = J('agents.json').list;

function seeded(s) { return () => { s |= 0; s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

const tot = { kills: 0, hsKills: 0, hs: 0, body: 0, legs: 0, dmg: 0, rounds: 0, botRounds: 0, atkWins: 0 };
const pct = (a, b) => (b ? (100 * a / b).toFixed(1) : '-') + '%';
for (const name of MAPS) {
  const map = J('map_' + name + '.json'), world = new World(map);
  const s = { kills: 0, hsKills: 0, hs: 0, body: 0, legs: 0, dmg: 0, rounds: 0, atkWins: 0 };
  for (let g = 0; g < GAMES; g++) {
    Math.random = seeded((SEED0 + g) * 7919 + 13);
    let res = null;
    const m = new Match({ id: 'hs' + g, world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen, onEnd: (_m, r) => { res = r; } });
    for (const t of [0, 1]) for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'B' + t + k, bot: true, team: t });
    const kill0 = m.kill.bind(m);
    m.kill = (att, vic, w, hs) => {
      if (att && att !== vic && w && !w.ability && w.cls !== 'melee' && m.hostile(att, vic) && vic.hp <= 0) { s.kills++; if (hs) s.hsKills++; }
      return kill0(att, vic, w, hs);
    };
    const end0 = m.endRound.bind(m);
    m.endRound = (winner, why) => { if (m.phase !== 'end' && m.phase !== 'over') { s.rounds++; if (winner === m.atk) s.atkWins++; } return end0(winner, why); };
    while (!res && m.tick < cfg.tick * 60 * 45) m.update();
    for (const p of m.players.values()) { s.hs += p.hs; s.body += p.bodyHits; s.legs += p.legs; s.dmg += p.dmg; }
  }
  console.log(name.padEnd(7), 'rondas', String(s.rounds).padStart(4), 'ataque', pct(s.atkWins, s.rounds).padStart(6), '| abates', String(s.kills).padStart(4), 'HS/abates', pct(s.hsKills, s.kills).padStart(6), '| acertos HS', pct(s.hs, s.hs + s.body + s.legs).padStart(6), '| dano/ronda', (s.dmg / Math.max(1, s.rounds)).toFixed(0), 'abates/ronda', (s.kills / Math.max(1, s.rounds)).toFixed(2));
  for (const k of Object.keys(s)) tot[k] += s[k];
}
console.log('TOTAL  rondas', tot.rounds, 'ataque', pct(tot.atkWins, tot.rounds), '| abates', tot.kills, 'HS/abates', pct(tot.hsKills, tot.kills), '| acertos', tot.hs + tot.body + tot.legs, 'HS/acertos', pct(tot.hs, tot.hs + tot.body + tot.legs), '| dano/ronda', (tot.dmg / Math.max(1, tot.rounds)).toFixed(0), 'abates/ronda', (tot.kills / Math.max(1, tot.rounds)).toFixed(2), 'acertos/ronda', ((tot.hs + tot.body + tot.legs) / Math.max(1, tot.rounds)).toFixed(1));
