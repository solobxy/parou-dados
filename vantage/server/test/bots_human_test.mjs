// Os bots jogam como pessoas (nem batoteiros nem tontos): mede o que se vê de fora.
// 1) tempo de reação: distribuição de pessoa (≈180–320 ms), mais lento quando não esperava o inimigo
// 2) 1.ª bala mais certeira do que as balas do fim de um spray (o recuo aprende-se só no início)
// 3) não sabem onde está quem nunca viram nem ouviram (parado e calado atrás de uma parede, ou pelas costas);
//    ouvem quem corre perto e veem quem aparece à frente
// 4) partidas só de bots nos mapas todos: % de cabeça entre 13 e 27 (Valorant: média ~15–25%), nenhum abate de bala
//    a um inimigo que o bot não viu há menos de 0,5 s, a mira nunca salta (sem rodar como um robô), usam utilitários
//    e plantam
// Uso: node test/bots_human_test.mjs [ensaios=80]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';
import { BTN } from '../sim.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), agents = J('agents.json').list;
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const T = cfg.tick, DEG = Math.PI / 180;
const N = +(process.argv[2] || 80);
const VANDAL = wj.list.find(w => w.ref === 'Vandal').id;
const conn = () => ({ json: () => {}, realtime: () => {} });
let fails = 0;
const ok = (c, msg) => { console.log((c ? 'ok   ' : 'FALHA') + ' ' + msg); if (!c) fails++; };
const pct = (a, q) => { const s = [...a].sort((x, y) => x - y); return s.length ? s[Math.min(s.length - 1, Math.floor(q * s.length))] : NaN; };
const ms = v => (v * 1000).toFixed(0) + ' ms';

// sítios abertos (24 m livres à frente, chão plano) para os duelos
function openSpots(world, map) {
  const [x0, z0, x1, z1] = map.meta.bounds, out = [];
  for (let gx = x0 + 4; gx < x1 - 4; gx += 2) for (let gz = z0 + 4; gz < z1 - 4; gz += 2) for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
    if (world.blocked(gx, 0.01, gz, 0.4, 1.8)) continue;
    let good = true;
    for (let s = 0; s <= 24 && good; s += 1) for (const o of [-4, -2, 0, 2, 4]) {
      const x = gx + dx * s - dz * o, z = gz + dz * s + dx * o;
      if (world.blocked(x, 0.01, z, 0.35, 1.8) || Math.abs(1.0 - world.ray(x, 1.0, z, 0, -1, 0, 3)) > 0.05) { good = false; break; }
    }
    if (good) out.push({ x: gx, z: gz, dx, dz });
  }
  return out;
}
// mapa dos testes: o da config ou, se não tiver um sítio aberto (mapas à escala do Valorant, 13/12), o 1.º da rotação
// que tenha; os duelos e o resto dos testes deste ficheiro usam esse mapa
let map0 = null, world0 = null, spots = [], mapName = '';
for (const mf of [cfg.map, ...(cfg.maps || []).filter(f => f !== cfg.map)]) {
  const map = J(mf), world = new World(map), s = openSpots(world, map);
  if (s.length) { map0 = map; world0 = world; spots = s; mapName = map.meta.name || mf; break; }
}
ok(spots.length > 0, `sítios abertos para os duelos (${spots.length} no ${mapName})`);

// um bot parado a segurar um ângulo e um alvo (humano que não dispara) a «dist» metros
function duel(dist, opts = {}) {
  const world = new World(map0);
  const m = new Match({ id: 'h', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
  m.botStats = { react: [] };
  const bp = m.addPlayer({ name: 'Bot', bot: true, team: 0 });
  const tp = m.addPlayer({ name: 'Alvo', conn: conn(), team: 1 });
  for (const p of [bp, tp]) { p.locked = true; p.agent = agents[0].key; }
  m.startRound(); m.phase = PH.LIVE; m.phaseEnd = m.tick + T * 100; m.liveSince = m.tick;
  if (m.spike) m.spike.state = 'carried';
  const sp = spots[Math.floor(Math.random() * spots.length)];
  const fwd = Math.atan2(-sp.dx, -sp.dz);
  const off = opts.off != null ? opts.off : (10 + Math.random() * 40) * DEG * (Math.random() < 0.5 ? -1 : 1);
  Object.assign(bp.st, { x: sp.x, y: 0, z: sp.z, vx: 0, vz: 0 });
  const bot = bp.bot; bot.yaw = fwd + off; bot.pitch = 0;
  bot.plan = () => ({ to: [bp.st.x, bp.st.z], why: 'hold' });
  bot.useAbilities = () => false;
  bp.st.inv = [VANDAL, 1, 0]; bp.st.ammo = [25, 12, 0]; bp.st.res = [75, 36, 0]; bp.st.slot = 0;
  bp.hp = 100; bp.armor = 50; tp.hp = 1e6; tp.armor = 0;
  const lat = (Math.random() - 0.5) * 2;
  Object.assign(tp.st, { x: sp.x + sp.dx * dist - sp.dz * lat, y: 0, z: sp.z + sp.dz * dist + sp.dx * lat, vx: 0, vz: 0 });
  tp.st.inv = [VANDAL, 1, 0]; tp.st.ammo = [25, 12, 0]; tp.st.slot = 0;
  // «esperado»: ouviu o alvo ali mesmo antes de ele aparecer (passos, call da equipa)
  if (opts.expected) bot.hear(tp, 100);
  const shots = []; let cur = null;
  const rs = m.resolveShot.bind(m);
  m.resolveShot = (p, ev, inp) => { if (p === bp) { cur = { n: ev.n, hit: false }; shots.push(cur); } const r = rs(p, ev, inp); cur = null; return r; };
  const dmg = m.damage.bind(m);
  m.damage = (att, vic, d, zone, w) => { if (att === bp && cur) { cur.hit = true; cur.zone = zone; } return dmg(att, vic, d, zone, w); };
  for (let k = 0; k < T * (opts.secs || 1.5); k++) {
    m.onInputs(tp, [{ tick: m.tick + 1, mx: 0, mz: 0, yaw: fwd + Math.PI, pitch: 0, btn: 0, slot: 0, lag: 0 }], m.tick);
    m.update();
  }
  return { react: m.botStats.react, shots };
}

// ---------- 1) reação ----------
{
  const un = [], ex = [];
  for (let i = 0; i < N; i++) { const r = duel(15).react[0]; if (r) un.push(r.r); }
  for (let i = 0; i < N; i++) { const r = duel(15, { expected: true, off: (Math.random() - 0.5) * 8 * DEG }).react[0]; if (r && r.expected) ex.push(r.r); }
  const all = un.concat(ex);
  console.log(`reação: sem esperar mediana ${ms(pct(un, 0.5))} (10–90%: ${ms(pct(un, 0.1))}–${ms(pct(un, 0.9))}); à espera mediana ${ms(pct(ex, 0.5))} (10–90%: ${ms(pct(ex, 0.1))}–${ms(pct(ex, 0.9))})`);
  ok(un.length >= N * 0.9 && ex.length >= N * 0.9, `o bot vê o alvo em quase todos os ensaios (${un.length}/${N} e ${ex.length}/${N})`);
  ok(pct(ex, 0.5) >= 0.17 && pct(ex, 0.5) <= 0.3, `reação a quem esperava: mediana ${ms(pct(ex, 0.5))} (alvo 170–300 ms)`);
  ok(pct(un, 0.5) >= 0.24 && pct(un, 0.5) <= 0.42, `reação a quem não esperava: mediana ${ms(pct(un, 0.5))} (alvo 240–420 ms)`);
  ok(pct(un, 0.5) - pct(ex, 0.5) >= 0.05, `não esperar custa tempo (+${ms(pct(un, 0.5) - pct(ex, 0.5))})`);
  ok(pct(all, 0.02) >= 0.15, `ninguém reage abaixo de 150 ms (2%: ${ms(pct(all, 0.02))})`);
  ok(pct(all, 0.98) <= 0.7, `nem fica parado à espera (98%: ${ms(pct(all, 0.98))})`);
}

// ---------- 2) 1.ª bala contra o fim do spray (perto, a 8 m, spray longo) ----------
{
  const first = [0, 0], late = [0, 0], zones = { head: 0, hits: 0 };
  for (let i = 0; i < 3 * N; i++) for (const s of duel(8, { secs: 2.2 }).shots) {
    const b = s.n === 0 ? first : s.n >= 7 ? late : null;
    if (b) { b[0]++; if (s.hit) b[1]++; }
    if (s.hit) { zones.hits++; if (s.zone === 'head') zones.head++; }
  }
  const a0 = first[1] / Math.max(1, first[0]), a7 = late[1] / Math.max(1, late[0]);
  console.log(`balas certas: 1.ª ${(a0 * 100).toFixed(0)}% (${first[0]} tiros), da 8.ª em diante ${(a7 * 100).toFixed(0)}% (${late[0]} tiros); cabeça ${(100 * zones.head / Math.max(1, zones.hits)).toFixed(0)}% dos acertos`);
  ok(first[0] >= N * 0.8 && late[0] >= N, 'há 1.as balas e sprays longos para comparar');
  ok(a0 >= 0.45 && a0 <= 0.95, `1.ª bala certeira mas não perfeita (${(a0 * 100).toFixed(0)}%)`);
  ok(a0 - a7 >= 0.1, `o fim do spray falha mais (${(a0 * 100).toFixed(0)}% contra ${(a7 * 100).toFixed(0)}%)`);
}

// ---------- 3) o que não se viu nem ouviu não se sabe ----------
{
  // par de sítios a 8–14 m com uma parede pelo meio (sem linha de vista a nenhuma altura)
  const w = world0, nav = new Nav(w), [x0, z0, x1, z1] = map0.meta.bounds;
  let pair = null;
  for (let k = 0; k < 20000 && !pair; k++) {
    const ax = x0 + Math.random() * (x1 - x0), az = z0 + Math.random() * (z1 - z0), a = Math.random() * 2 * Math.PI, d = 8 + Math.random() * 6;
    const bx = ax + Math.cos(a) * d, bz = az + Math.sin(a) * d;
    if (!nav.walk(nav.gx(ax), nav.gz(az)) || !nav.walk(nav.gx(bx), nav.gz(bz))) continue;
    if (Math.abs(nav.h(nav.gx(ax), nav.gz(az))) > 0.05 || Math.abs(nav.h(nav.gx(bx), nav.gz(bz))) > 0.05) continue;
    if (w.blocked(ax, 0.01, az, 0.4, 1.8) || w.blocked(bx, 0.01, bz, 0.4, 1.8)) continue;
    // sem linha de vista a nenhuma altura, nem com o alvo um pouco ao lado (ele vai mexer-se)
    const px = -(bz - az) / d, pz = (bx - ax) / d;
    if ([-1, -0.5, 0, 0.5, 1].some(o => [0.6, 1.1, 1.62].some(h1 => [0.6, 1.1, 1.62].some(h2 => w.clear(ax, h1, az, bx + px * o, h2, bz + pz * o))))) continue;
    pair = { ax, az, bx, bz };
  }
  ok(!!pair, 'par de sítios separados por uma parede');
  const world = new World(map0);
  const m = new Match({ id: 'k', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
  const bp = m.addPlayer({ name: 'Bot', bot: true, team: 0 }), hp = m.addPlayer({ name: 'H', conn: conn(), team: 1 });
  for (const p of [bp, hp]) { p.locked = true; p.agent = agents[0].key; }
  m.startRound(); m.phase = PH.LIVE; m.phaseEnd = m.tick + T * 100; m.liveSince = m.tick;
  m.spike.state = 'carried'; m.spike.carrier = 0;
  const bot = bp.bot;
  bot.plan = () => ({ to: [bp.st.x, bp.st.z], why: 'hold', look: [pair.bx, pair.bz] });
  bot.useAbilities = () => false;
  Object.assign(bp.st, { x: pair.ax, y: 0, z: pair.az, vx: 0, vz: 0 });
  Object.assign(hp.st, { x: pair.bx, y: 0, z: pair.bz, vx: 0, vz: 0 });
  const toBot = Math.atan2(-(pair.ax - pair.bx), -(pair.az - pair.bz));
  const run = (secs, f) => { for (let k = 0; k < T * secs; k++) { m.onInputs(hp, [{ tick: m.tick + 1, ...f(k), pitch: 0, slot: 0, lag: 0 }], m.tick); m.update(); } };
  // parado e calado (andar devagar de um lado para o outro, sem passos que se ouçam)
  run(4, k => ({ mx: Math.floor(k / 32) % 2 ? 1 : -1, mz: 0, yaw: toBot, btn: BTN.WALK }));
  ok(!bot.mem.has(hp.pid) && !bot.target, `quem anda devagar atrás da parede fica desconhecido (memória: ${bot.mem.has(hp.pid) ? bot.mem.get(hp.pid).src : 'nada'})`);
  const look0 = Math.abs(((bot.yaw - Math.atan2(-(pair.bx - pair.ax), -(pair.bz - pair.az))) + 3 * Math.PI) % (2 * Math.PI) - Math.PI);
  // a correr perto: ouve os passos
  run(3, k => ({ mx: Math.floor(k / 24) % 2 ? 1 : -1, mz: 0, yaw: toBot, btn: 0 }));
  const e = bot.mem.get(hp.pid);
  ok(!!e && e.src === 'hear', `quem corre a ${Math.hypot(pair.ax - pair.bx, pair.az - pair.bz).toFixed(0)} m ouve-se (memória: ${e ? e.src : 'nada'}, erro ${e ? Math.hypot(e.x - hp.st.x, e.z - hp.st.z).toFixed(1) : '-'} m)`);
  ok(!bot.target, 'ouvir não é ver: sem alvo através da parede');
  // pelas costas, a 5 m, em campo aberto e calado: não se dá por ele
  // sítio com chão 5 m atrás (para pôr o alvo pelas costas)
  const sp = spots.find(q => !world0.blocked(q.x - q.dx * 5, 0.01, q.z - q.dz * 5, 0.4, 1.8) && Math.abs(1.0 - world0.ray(q.x - q.dx * 5, 1.0, q.z - q.dz * 5, 0, -1, 0, 3)) < 0.05) || spots[0];
  Object.assign(bp.st, { x: sp.x, y: 0, z: sp.z, vx: 0, vz: 0 }); bot.mem.clear(); bot.target = null; bot.heard = null;
  bot.yaw = Math.atan2(-sp.dx, -sp.dz); bot.plan = () => ({ to: [bp.st.x, bp.st.z], why: 'hold' }); bot.task = null;
  Object.assign(hp.st, { x: sp.x - sp.dx * 5, y: 0, z: sp.z - sp.dz * 5, vx: 0, vz: 0 });
  run(2, () => ({ mx: 0, mz: 0, yaw: 0, btn: BTN.CROUCH }));
  ok(!bot.mem.has(hp.pid) && !bot.target, 'pelas costas e calado: não sabe que ele está lá');
  // à frente: vê-o
  Object.assign(hp.st, { x: sp.x + sp.dx * 12, y: 0, z: sp.z + sp.dz * 12, vx: 0, vz: 0 });
  run(1, () => ({ mx: 0, mz: 0, yaw: 0, btn: 0 }));
  ok(bot.mem.has(hp.pid) && bot.mem.get(hp.pid).src === 'see', 'à frente, em campo aberto: vê-o');
  void look0;
}

// ---------- 4) partidas só de bots nos mapas todos ----------
{
  let hs = 0, hits = 0, kills = 0, blind = 0, jumps = 0, casts = 0, rounds = 0, plants = 0, ex = null;
  for (const mf of cfg.maps) {
    const map = J(mf), world = new World(map);
    let res = null;
    const m = new Match({ id: 'm', world, nav: new Nav(world), cfg, weapons, agents, mode: 'swift', penTable: wj.pen, onEnd: (_, r) => { res = r; } });
    for (let i = 0; i < 10; i++) m.addPlayer({ name: 'B' + i, bot: true, team: i % 2 });
    const k0 = m.kill.bind(m);
    m.kill = (att, vic, w, h) => {
      if (att && att !== vic && att.bot && !att.conn && w && !w.ability && m.hostile(att, vic) && vic.hp <= 0) {
        kills++;
        const e = att.bot.mem.get(vic.pid), tg = att.bot.target;
        // bala perdida num inimigo escondido ao lado do alvo que estava a ver não conta (acontece a toda a gente)
        const shooting = tg && tg.pid !== vic.pid && m.tick - tg.lastSeen <= 0.5 * T;
        if ((!e || m.tick - e.seenT > 0.5 * T) && !shooting) { blind++; ex = ex || `${mf}: ${att.name} matou ${vic.name} com ${w.key} sem o ver (${e ? ((m.tick - e.seenT) / T).toFixed(2) + ' s, ' + e.src : 'sem memória'})`; }
      }
      return k0(att, vic, w, h);
    };
    const c0 = m.abil.cast.bind(m.abil);
    m.abil.cast = (p, a, inp, s) => { const r = c0(p, a, inp, s); if (r !== false) casts++; return r; };
    const er = m.endRound.bind(m);
    m.endRound = (wn, why) => { if (m.phase !== 'end' && m.phase !== 'over') rounds++; return er(wn, why); };
    const lastYaw = new Map();
    while (!res && m.tick < T * 60 * 25) {
      m.update();
      if (m.phase !== 'live' && m.phase !== 'planted') { lastYaw.clear(); continue; }
      for (const p of m.players.values()) {
        if (!p.alive) { lastYaw.delete(p.pid); continue; }
        const y = p.yaw, l = lastYaw.get(p.pid);
        if (l != null && Math.abs(((y - l) + 3 * Math.PI) % (2 * Math.PI) - Math.PI) > 6 * DEG) jumps++;
        lastYaw.set(p.pid, y);
      }
    }
    for (const p of m.players.values()) { hs += p.hs; hits += p.hs + p.bodyHits + p.legs; plants += p.plants; }
    ok(!!res, `${mf}: partida acaba (${res ? res.score.join('-') : 'não'})`);
  }
  const h = hs / Math.max(1, hits);
  console.log(`partidas: ${rounds} rondas, ${kills} abates de bala, cabeça ${(100 * h).toFixed(1)}% dos acertos, ${(casts / Math.max(1, rounds)).toFixed(1)} habilidades por ronda, ${plants} plantas`);
  ok(h >= 0.13 && h <= 0.27, `% de cabeça de pessoa (${(100 * h).toFixed(1)}%, alvo 13–27%)`);
  ok(blind === 0, `nenhum abate a quem o bot não viu (${blind} de ${kills})${ex ? ': ' + ex : ''}`);
  ok(jumps === 0, `a mira nunca salta mais de 6° num tick (${jumps})`);
  ok(casts / Math.max(1, rounds) >= 2, 'usam utilitários em todas as rondas');
  ok(plants >= rounds * 0.25, `plantam (${plants} em ${rounds} rondas)`);
}
console.log(fails ? `BOTS HUMANOS: ${fails} FALHAS` : 'BOTS HUMANOS OK');
process.exit(fails ? 1 : 0);
