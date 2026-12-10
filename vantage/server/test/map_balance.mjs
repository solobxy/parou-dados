// Equilíbrio dos mapas medido com partidas só de bots (5v5, sem rede), com sementes fixas para comparar antes/depois
// nas mesmas condições: % de vitórias do ataque (total e por site atacado), plantas e desarmes por site, onde acontece
// a primeira morte de cada ronda (callout mais perto) e duração das rondas.
// Uso: node test/map_balance.mjs [mapas=lumen,kiln,lota,bruma] [partidas=8] [semente=1] [--json=ficheiro]
// (um mapa pode ser um caminho absoluto para um .json, para comparar variantes sem mexer em game/data)
// Os bots são só uma aproximação de jogadores (não usam habilidades como pessoas, não fazem fintas nem rotações por
// informação); os números servem para comparar versões do mesmo mapa e apanhar desequilíbrios grandes.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const args = process.argv.slice(2).filter(a => !a.startsWith('--'));
const opt = Object.fromEntries(process.argv.slice(2).filter(a => a.startsWith('--')).map(a => a.slice(2).split('=')));
const MAPS = (args[0] || 'lumen,kiln,lota,bruma').split(',');
const GAMES = +(args[1] || 8), SEED0 = +(args[2] || 1);
const cfg = J('config.json');
const wj = J('weapons.json'); const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const agents = J('agents.json').list;

// gerador com semente (mulberry32) no lugar do Math.random: a mesma semente dá a mesma partida no mesmo mapa
function seeded(s) { return () => { s |= 0; s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

function game(map, world, seed) {
  Math.random = seeded(seed * 7919 + 13);
  const nav = new Nav(world);
  let res = null;
  const m = new Match({ id: 'bal' + seed, world, nav, cfg, weapons, agents, mode: 'unrated', penTable: wj.pen, onEnd: (_m, r) => { res = r; } });
  for (const t of [0, 1]) for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: `B${t}${k}`, bot: true, team: t });
  const callouts = map.meta.callouts || [];
  const near = (x, z) => { let b = null, bd = 1e9; for (const c of callouts) { const d = Math.hypot(c[1] - x, c[2] - z); if (d < bd) { bd = d; b = c[0]; } } return b; };
  const rounds = []; let cur = null;
  const kill0 = m.kill.bind(m);
  m.kill = (att, vic, w, hs) => {
    if (cur && !cur.fk && (m.phase === PH.LIVE || m.phase === PH.PLANTED) && vic && vic.alive && att && att !== vic) {
      cur.fk = { where: near(vic.st.x, vic.st.z), byAtk: att.team === m.atk, t: (m.tick - m.liveSince) / m.T, x: +vic.st.x.toFixed(1), z: +vic.st.z.toFixed(1) };
    }
    // depois de plantar: onde morrem os defensores que tentam retomar e onde morrem os atacantes que seguram
    if (cur && m.phase === PH.PLANTED && vic && vic.alive && att && att !== vic) (cur.pp || (cur.pp = [])).push({ where: near(vic.st.x, vic.st.z), def: vic.team !== m.atk, v: [+vic.st.x.toFixed(1), +vic.st.z.toFixed(1)], k: [+att.st.x.toFixed(1), +att.st.z.toFixed(1)] });
    return kill0(att, vic, w, hs);
  };
  const end0 = m.endRound.bind(m);
  m.endRound = (winner, reason) => {
    if (m.phase !== PH.END && m.phase !== PH.OVER && m.mode !== 'tdm') {
      const s = m.spike || {};
      const planted = ['planted', 'exploded', 'defused'].includes(s.state);
      rounds.push({ round: m.round, target: m.botSite, atkWin: winner === m.atk, reason, plant: planted ? s.site : null, spike: planted ? [+s.x.toFixed(1), +s.z.toFixed(1)] : null,
        plantT: planted ? (s.planted - m.liveSince) / m.T : null, len: (m.tick - m.liveSince) / m.T, fk: cur && cur.fk,
        atPlant: cur && cur.atPlant, pp: (cur && cur.pp) || [], atkAlive: m.team(m.atk).filter(p => p.alive).length, defAlive: m.team(1 - m.atk).filter(p => p.alive).length });
    }
    return end0(winner, reason);
  };
  let lastPhase = -1;
  const onPhase = ph => { if (ph === PH.PLANTED && cur) cur.atPlant = [m.team(m.atk).filter(p => p.alive).length, m.team(1 - m.atk).filter(p => p.alive).length]; };
  const maxT = cfg.tick * 60 * 45;
  while (!res && m.tick < maxT) {
    m.update();
    if (m.phase !== lastPhase) { if (m.phase === PH.LIVE) cur = {}; onPhase(m.phase); lastPhase = m.phase; }
  }
  return { rounds, done: !!res };
}

function wilson(k, n) {   // intervalo de confiança de 95% de uma proporção
  if (!n) return [0, 0];
  const z = 1.96, p = k / n, d = 1 + z * z / n, c = p + z * z / (2 * n), e = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n));
  return [(c - e) / d, (c + e) / d];
}
const pct = (k, n) => n ? (100 * k / n).toFixed(0) + '%' : '-';
const ci = (k, n) => { const [a, b] = wilson(k, n); return `${(100 * a).toFixed(0)}–${(100 * b).toFixed(0)}`; };

const out = {};
for (const name of MAPS) {
  const file = name.endsWith('.json') ? name : `map_${name}.json`;
  const map = file.startsWith('/') ? JSON.parse(fs.readFileSync(file, 'utf8')) : J(file); const world = new World(map);
  const t0 = Date.now(); const all = []; let unfinished = 0;
  for (let g = 0; g < GAMES; g++) { const r = game(map, world, SEED0 + g); all.push(...r.rounds); if (!r.done) unfinished++; }
  const sites = Object.keys(map.meta.sites);
  const N = all.length, W = all.filter(r => r.atkWin).length;
  const s = { map: name, games: GAMES, seed: SEED0, rounds: N, atkWins: W, unfinished, sites: {}, reasons: {}, fkAtk: 0, fk: {}, len: 0, secs: (Date.now() - t0) / 1000 };
  for (const r of all) s.reasons[r.reason] = (s.reasons[r.reason] || 0) + 1;
  for (const k of sites) {
    const rs = all.filter(r => r.target === k);
    const pl = all.filter(r => r.plant === k);
    s.sites[k] = { rounds: rs.length, atkWins: rs.filter(r => r.atkWin).length, plants: pl.length, planted: rs.filter(r => r.plant).length,
      postPlantWins: pl.filter(r => r.atkWin).length, defuses: pl.filter(r => r.reason === 'defuse').length,
      plantT: pl.length ? +(pl.reduce((a, r) => a + r.plantT, 0) / pl.length).toFixed(1) : null,
      // vivos de cada lado no momento de plantar (atacantes / defensores)
      atPlant: pl.length ? pl.reduce((a, r) => [a[0] + r.atPlant[0], a[1] + r.atPlant[1]], [0, 0]).map(v => +(v / pl.length).toFixed(2)) : null,
      ppDef: {}, ppAtk: {} };
    for (const r of pl) for (const k2 of r.pp) { const o = k2.def ? s.sites[k].ppDef : s.sites[k].ppAtk; o[k2.where] = (o[k2.where] || 0) + 1; }
  }
  for (const r of all) if (r.fk) { if (r.fk.byAtk) s.fkAtk++; const c = s.fk[r.fk.where] || (s.fk[r.fk.where] = { n: 0, atk: 0, t: 0 }); c.n++; if (r.fk.byAtk) c.atk++; c.t += r.fk.t; }
  const fkN = all.filter(r => r.fk).length;
  // a primeira morte decide muito a ronda: quem a faz e quanto ganha depois
  s.fkN = fkN; s.fkWin = all.filter(r => r.fk && r.fk.byAtk === r.atkWin).length;
  s.len = +(all.reduce((a, r) => a + r.len, 0) / Math.max(1, N)).toFixed(1);
  // posições das mortes depois de plantar (para mapas de calor: tools/balance_heat.py)
  s.deaths = Object.fromEntries(sites.map(k => [k, all.filter(r => r.plant === k).flatMap(r => r.pp.map(d => [d.def ? 1 : 0, ...d.v, ...d.k]))]));
  s.spikes = Object.fromEntries(sites.map(k => [k, all.filter(r => r.plant === k && r.spike).map(r => r.spike)]));
  out[name] = s;
  console.log(`\n== ${name.toUpperCase()}: ${GAMES} partidas (sementes ${SEED0}..${SEED0 + GAMES - 1}), ${N} rondas, ${s.secs.toFixed(0)} s${unfinished ? `, ${unfinished} por acabar` : ''}`);
  console.log(`ataque ganha ${pct(W, N)} (IC95 ${ci(W, N)}), ronda média ${s.len} s, motivos ${JSON.stringify(s.reasons)}`);
  for (const k of sites) {
    const t = s.sites[k];
    console.log(`  site ${k}: atacado ${t.rounds}×, ataque ganha ${pct(t.atkWins, t.rounds)} (IC95 ${ci(t.atkWins, t.rounds)}), planta ${pct(t.planted, t.rounds)} (aos ${t.plantT} s), depois de plantar ganha ${pct(t.postPlantWins, t.plants)}, desarmes ${t.defuses}, vivos ao plantar ${t.atPlant ? t.atPlant.join('v') : '-'}`);
    const top2 = o => Object.entries(o).sort((a, b) => b[1] - a[1]).slice(0, 4).map(([a, b]) => a + ' ' + b).join(', ');
    console.log(`    retoma: defensores morrem em ${top2(t.ppDef)}; atacantes morrem em ${top2(t.ppAtk)}`);
  }
  console.log(`  1.ª morte: ataque ${pct(s.fkAtk, fkN)}; quem a faz ganha ${pct(s.fkWin, fkN)}`);
  const top = Object.entries(s.fk).sort((a, b) => b[1].n - a[1].n).slice(0, 8);
  console.log('  onde: ' + top.map(([k, v]) => `${k} ${v.n} (atk ${pct(v.atk, v.n)}, ${(v.t / v.n).toFixed(0)} s)`).join('; '));
}
if (opt.json) fs.writeFileSync(opt.json, JSON.stringify(out, null, 1));
