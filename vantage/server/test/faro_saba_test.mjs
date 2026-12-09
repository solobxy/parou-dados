// Faro e Saba (agentes 10 e 11): regras das mecânicas novas, no servidor real (sem rede).
//  - Farol (Faro, E): o feixe roda e revela quem cruza, uma vez por volta; não vê através de paredes; parte-se a tiro
//    (a caixa dinâmica sai do mundo e volta à reserva) e com explosões.
//  - Vendaval (Faro, X): empurra para longe, abranda e revela só inimigos dentro do cone; não atordoa.
//  - Colmeia (Saba, C): solta no máximo P.swarms enxames, espera P.rearm entre eles, só persegue inimigos; o enxame
//    pica uma vez (dano, abranda, revela).
//  - Corte da Rainha (Saba, X): cura os aliados lá dentro, nunca os inimigos; abranda e revela os inimigos.
//  - Frasco de enxame (Saba, Q): poça do tipo «picadas» (VK.STINGS), não fogo.
// Uso: node test/faro_saba_test.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';
import { SLOT_BTN, VK } from '../abilities.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), map = J(cfg.map), agents = J('agents.json').list;
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const T = cfg.tick, EYE = cfg.move.eyeStand;
const conn = () => ({ json: () => {}, realtime: () => {} });
const yawOf = (dx, dz) => Math.atan2(-dx, -dz);
let bad = 0;
const ok = (c, msg) => { console.log(`${c ? 'OK   ' : 'FALHA'} ${msg}`); if (!c) bad++; };

// sítio aberto: 20 m livres em linha, chão plano, 3 m de folga para os lados
function findOpen(world) {
  const [x0, z0, x1, z1] = map.meta.bounds;
  for (let gx = x0 + 4; gx < x1 - 4; gx += 1.5) for (let gz = z0 + 4; gz < z1 - 4; gz += 1.5) {
    for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      if (world.blocked(gx, 0.01, gz, 0.4, 1.8)) continue;
      if (world.ray(gx, 1.2, gz, dx, 0, dz, 20) !== Infinity || world.ray(gx, 0.3, gz, dx, 0, dz, 20) !== Infinity) continue;
      let good = true;
      for (let s = 0; s <= 20 && good; s += 1) for (const o of [-3, 0, 3]) {
        const x = gx + dx * s - dz * o, z = gz + dz * s + dx * o;
        if (world.blocked(x, 0.01, z, 0.35, 1.8)) good = false;
        const f = world.ray(x, 1.0, z, 0, -1, 0, 3); if (Math.abs(1.0 - f) > 0.05) good = false;
      }
      if (good) return { x: gx, z: gz, dx, dz };
    }
  }
  throw new Error('sem sítio aberto');
}
function setup(agentKey, nFoes = 1) {
  const world = new World(map);
  const m = new Match({ id: 'fs', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
  const me = m.addPlayer({ name: 'Caster', conn: conn(), team: 0 });
  const ally = m.addPlayer({ name: 'Ally', conn: conn(), team: 0 });
  const foes = [];
  for (let i = 0; i < nFoes; i++) foes.push(m.addPlayer({ name: 'Foe' + i, conn: conn(), team: 1 }));
  for (const p of [me, ally, ...foes]) { p.locked = true; p.agent = p === me ? agentKey : 'kovac'; }
  m.startRound(); m.phase = PH.LIVE; m.phaseEnd = m.tick + T * 600; m.liveSince = m.tick;
  if (m.spike) m.spike.state = 'carried';
  const spot = findOpen(world);
  const y0 = yawOf(spot.dx, spot.dz);
  const put = (p, f, side = 0, yaw = y0) => { Object.assign(p.st, { x: spot.x + spot.dx * f - spot.dz * side, y: 0, z: spot.z + spot.dz * f + spot.dx * side, vx: 0, vy: 0, vz: 0, ground: true }); p.yaw = yaw; p.lastYaw = yaw; };
  put(me, 0); put(ally, 0, 1.6);
  foes.forEach((f, i) => put(f, 9 + i * 2, 0, y0 + Math.PI));
  for (const p of [me, ally, ...foes]) { p.hp = 100; p.armor = 0; }
  return { m, me, ally, foes, foe: foes[0], spot, y0, put };
}
function arm(m, p, slot) {
  const a = m.abil.agentOf(p).abilities[slot];
  if (slot === 'x') { p.ult = a.pts; p.ab.x.ready = true; p.ab.x.n = 1; } else p.ab[slot].n = a.charges;
  m.abil.syncMove(p);
  return a;
}
function run(m, n, inputs, each) {
  for (let k = 0; k < n; k++) {
    for (const [p, f] of inputs) { const i = f(k); if (i) m.onInputs(p, [{ tick: m.tick + 1, mx: 0, mz: 0, yaw: p.yaw, pitch: 0, btn: 0, slot: 0, lag: 0, ...i }], m.tick); }
    m.update();
    if (each) each(k);
  }
}
const pitchTo = (dist, h = EYE) => -Math.atan2(h, dist);
const cast = (m, me, slot, yaw, pitch, n, each, extra = []) =>
  run(m, n, [[me, k => ({ yaw, pitch, btn: k === 0 ? SLOT_BTN[slot] : 0 })], ...extra], each);

// ---------------------------------------------------------------- Farol
{
  const { m, me, foe, y0 } = setup('faro');
  const a = arm(m, me, 'e');
  const free0 = m.abil.dynFree.length;
  let revealTicks = [], lamp = null, was = false;
  cast(m, me, 'e', y0, pitchTo(5), T * 8, () => {
    lamp = lamp || m.abil.ents.find(e => e.kind === 'lighthouse');
    const on = foe.revealUntil > m.tick;
    if (on && !was) revealTicks.push(m.tick);
    was = on;
  });
  ok(lamp && lamp.vk === VK.LAMP, 'farol: aparece no chão (VK.LAMP)');
  ok(m.abil.dynFree.length === free0 - 1 && lamp.ks.length === 1, `farol: poste sólido (caixas livres ${free0} -> ${m.abil.dynFree.length})`);
  ok(revealTicks.length >= 2, `farol: revela a cada volta (${revealTicks.length} vezes em 8 s)`);
  // uma vez por volta: o inimigo parado não fica revelado o tempo todo
  let on = 0; run(m, T * a.p.period, [], () => { if (foe.revealUntil > m.tick) on++; });
  ok(on < T * a.p.period * 0.85, `farol: não revela sem parar (${(on / T).toFixed(1)} s de ${a.p.period} s)`);
  // a tiro: o dano na caixa parte-o e devolve a caixa
  const k = lamp.ks[0];
  m.abil.dynHit(m.world.ns + k, a.p.hp + 1, foe.pid);
  run(m, 2, []);
  ok(!m.abil.ents.includes(lamp) && m.abil.dynFree.length === free0 && !m.world.dynOn[k], 'farol: parte-se a tiro e liberta a caixa');
}
// farol: inimigo atrás de uma parede não é revelado
{
  const { m, me, foe, spot, y0 } = setup('faro');
  arm(m, me, 'e');
  // parede dinâmica (reserva livre) entre o farol e o inimigo
  const k = m.abil.dynFree.pop();
  const wx = spot.x + spot.dx * 7, wz = spot.z + spot.dz * 7;
  const hx = spot.dx ? 0.2 : 3, hz = spot.dz ? 0.2 : 3;
  m.world.dynSet(k, wx - hx, 0, wz - hz, wx + hx, 4, wz + hz);
  let rev = false;
  cast(m, me, 'e', y0, pitchTo(4), T * 7, () => { if (foe.revealUntil > m.tick) rev = true; });
  ok(!rev, 'farol: não vê através de paredes');
}
// ---------------------------------------------------------------- Vendaval
{
  const { m, me, ally, foes, spot, y0, put } = setup('faro', 2);
  const a = arm(m, me, 'x');
  put(foes[1], -6, 0);                       // atrás do Faro: fora do cone
  const d0 = Math.hypot(foes[0].st.x - spot.x, foes[0].st.z - spot.z);
  let slowed = false, rev1 = false, conc = false, revBehind = false;
  cast(m, me, 'x', y0, 0, T * 3, () => {
    if (foes[0].st.slowT > 0 && foes[0].st.slowMul < 1) slowed = true;
    if (foes[0].revealUntil > m.tick) rev1 = true;
    if (foes[0].st.concT > 0) conc = true;
    if (foes[1].revealUntil > m.tick) revBehind = true;
  });
  const d1 = Math.hypot(foes[0].st.x - spot.x, foes[0].st.z - spot.z);
  ok(d1 > d0 + 2, `vendaval: empurra para longe (${d0.toFixed(1)} -> ${d1.toFixed(1)} m)`);
  ok(slowed && rev1 && !conc, `vendaval: abranda ${slowed}, revela ${rev1}, não atordoa ${!conc}`);
  ok(!revBehind, 'vendaval: quem está atrás não é apanhado');
  ok(Math.hypot(ally.st.vx, ally.st.vz) < 0.01 && !(ally.revealUntil > m.tick), 'vendaval: não mexe nos aliados');
  ok(me.ult === 0 && !me.ab.x.ready, 'vendaval: gasta a ultimate');
}
// ---------------------------------------------------------------- Colmeia
{
  const { m, me, foe, spot, y0, put } = setup('saba');
  const a = arm(m, me, 'c');
  let swarms = 0, seen = new Set(), stings = 0;
  const hpLog = [];
  cast(m, me, 'c', y0, pitchTo(5), T * 30, (k) => {
    for (const e of m.abil.ents) if (e.kind === 'bees' && !seen.has(e.id)) { seen.add(e.id); swarms++; }
    // o inimigo volta sempre para ao pé da colmeia e é curado (para contar os enxames todos)
    if (k % (T * 2) === 0 && foe.alive) { put(foe, 8); if (foe.hp < 100) { stings++; hpLog.push(foe.hp); foe.hp = 100; } }
  });
  ok(swarms === a.p.swarms, `colmeia: ${swarms} enxames (máximo ${a.p.swarms})`);
  ok(stings === a.p.swarms && hpLog.every(h => h === 100 - a.p.dmg), `colmeia: cada enxame pica uma vez (${hpLog.join(', ')})`);
  ok(!m.abil.ents.some(e => e.kind === 'hive'), 'colmeia: gasta, desaparece');
}
{
  const { m, me, ally, foe, spot, y0, put } = setup('saba');
  arm(m, me, 'c');
  put(foe, 18);                               // longe: a colmeia não dispara
  put(ally, 5, 1.0);                          // aliado mesmo ao lado: não é alvo
  let bees = false;
  cast(m, me, 'c', y0, pitchTo(5), T * 5, () => { if (m.abil.ents.some(e => e.kind === 'bees')) bees = true; });
  ok(!bees && ally.hp === 100, 'colmeia: ignora aliados e inimigos longe');
  // ao entrar no raio dispara, mas só depois de armar (P.rearm entre enxames)
  put(foe, 7);
  let first = -1, second = -1;
  run(m, T * 20, [], () => {
    const b = m.abil.ents.find(e => e.kind === 'bees');
    if (b && first < 0) first = m.tick;
    if (b && first >= 0 && m.tick - first > T && second < 0 && b.id !== m.abil.ents.find(e => e.kind === 'bees').id) second = m.tick;
    if (!foe.alive) return;
    if (foe.hp < 100 && first >= 0) { foe.hp = 100; put(foe, 7); }
  });
  const hive = m.abil.ents.find(e => e.kind === 'hive');
  ok(first > 0, 'colmeia: dispara quando o inimigo entra no raio');
  ok(!hive || hive.left === 0 || hive.next - first >= T * 11, 'colmeia: espera antes do enxame seguinte');
}
// ---------------------------------------------------------------- Corte da Rainha
{
  const { m, me, ally, foe, spot, y0, put } = setup('saba');
  arm(m, me, 'x');
  ally.hp = 30; me.hp = 60; foe.hp = 40;
  put(foe, 4);
  let slowed = false, rev = false, foeMax = foe.hp;
  cast(m, me, 'x', y0, 0, T * 6, () => {
    if (foe.st.slowT > 0 && foe.st.slowMul < 1) slowed = true;
    if (foe.revealUntil > m.tick) rev = true;
    foeMax = Math.max(foeMax, foe.hp);
  });
  const z = m.abil.ents.find(e => e.kind === 'nectar');
  ok(z && z.vk === VK.NECTAR, 'corte: zona no chão (VK.NECTAR)');
  ok(ally.hp > 60 && me.hp > 90, `corte: cura aliados (aliado 30 -> ${ally.hp.toFixed(0)}, Saba 60 -> ${me.hp.toFixed(0)})`);
  ok(foeMax === 40, 'corte: não cura inimigos');
  ok(slowed && rev, `corte: abranda ${slowed} e revela ${rev} os inimigos`);
  // fora da zona: nada
  put(foe, 15); foe.st.slowT = 0; foe.st.slowMul = 1; foe.revealUntil = 0;
  let outSlow = false;
  run(m, T, [], () => { if (foe.st.slowT > 0) outSlow = true; });
  ok(!outSlow, 'corte: fora do raio não abranda');
}
// ---------------------------------------------------------------- Frasco de enxame
{
  const { m, me, foe, y0 } = setup('saba');
  arm(m, me, 'q');
  let pool = null;
  cast(m, me, 'q', y0, 0.25, T * 4, () => { pool = pool || m.abil.ents.find(e => e.kind === 'molly'); });
  ok(pool && pool.vk === VK.STINGS, `frasco: poça de picadas (vk ${pool && pool.vk})`);
}
// ---------------------------------------------------------------- dados
{
  const keys = agents.map(a => a.key);
  ok(keys.includes('faro') && keys.includes('saba') && new Set(keys).size === keys.length, `elenco: ${keys.length} agentes, chaves únicas`);
  for (const k of ['faro', 'saba']) {
    const a = agents.find(x => x.key === k);
    ok(['c', 'q', 'e', 'x'].every(s => a.abilities[s] && a.abilities[s].slot === s) && a.abilities.x.pts > 0 && a.abilities.e.cost === 0,
      `${k}: c, q, e (assinatura grátis) e x (ultimate com pontos)`);
  }
}
console.log(bad ? `FARO/SABA: ${bad} FALHAS` : 'FARO/SABA OK');
process.exit(bad ? 1 : 0);
