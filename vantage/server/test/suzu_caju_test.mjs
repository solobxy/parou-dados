// Suzu e Caju (agentes 12 e 13): regras das mecânicas novas, no servidor real (sem rede).
//  - Cascalho (Suzu, C): revela quem corre ou salta por cima; quem anda passa em silêncio; aliados nunca.
//  - Omamori (Suzu, Q): os aliados perto refazem o escudo até P.cap; inimigos e quem está longe não.
//  - Sino (Suzu, E): toca quando vê um inimigo (atordoa e revela), descansa P.rearm, não vê através de paredes, parte-se a tiro.
//  - Cento e Oito (Suzu, X): P.tolls badaladas através das paredes, só dentro do raio, só inimigos.
//  - Areia (Caju, C): cega no cone à frente, não atrás, não através de paredes, não os aliados; não atordoa.
//  - Meia-Lua (Caju, Q): dano, empurrão e atordoamento à volta, só inimigos ao alcance.
//  - Rasteira (Caju, E): a investida varre o primeiro inimigo em que toca (uma vez só).
//  - Roda (Caju, X): revela quem está dentro; um abate do Caju lá dentro cura-o e devolve a meia-lua e a rasteira.
// Uso: node test/suzu_caju_test.mjs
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
      for (let s = -6; s <= 20 && good; s += 1) for (const o of [-3, 0, 3]) {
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
  const m = new Match({ id: 'sc', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
  const me = m.addPlayer({ name: 'Caster', conn: conn(), team: 0 });
  const ally = m.addPlayer({ name: 'Ally', conn: conn(), team: 0 });
  const foes = [];
  for (let i = 0; i < nFoes; i++) foes.push(m.addPlayer({ name: 'Foe' + i, conn: conn(), team: 1 }));
  for (const p of [me, ally, ...foes]) { p.locked = true; p.agent = p === me ? agentKey : 'kovac'; }
  m.startRound(); m.phase = PH.LIVE;
  // efeitos de cada passo (o update despeja-os): ficam em m.fxLog
  m.fxLog = []; const flush = m.abil.flushFx.bind(m.abil); m.abil.flushFx = () => { m.fxLog.push(...m.abil.fx.map(f => [m.tick, ...f])); flush(); }; m.phaseEnd = m.tick + T * 600; m.liveSince = m.tick;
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
// parede dinâmica (da reserva) atravessada no caminho, à distância f de mim
function wall(m, spot, f) {
  const k = m.abil.dynFree.pop();
  const wx = spot.x + spot.dx * f, wz = spot.z + spot.dz * f, hx = spot.dx ? 0.2 : 4, hz = spot.dz ? 0.2 : 4;
  m.world.dynSet(k, wx - hx, 0, wz - hz, wx + hx, 4, wz + hz);
  return k;
}

// ---------------------------------------------------------------- Cascalho
{
  const { m, me, ally, foe, y0, put } = setup('suzu');
  arm(m, me, 'c');
  put(foe, 14, 0, y0 + Math.PI);
  cast(m, me, 'c', y0, pitchTo(6), T);
  const g = m.abil.ents.find(e => e.kind === 'gravel');
  ok(g && g.vk === VK.GRAVEL, 'cascalho: cama no chão (VK.GRAVEL)');
  // a andar (botão de andar) por cima: silêncio
  let rev = false, near = 1e9;
  run(m, T * 4, [[foe, () => ({ yaw: y0 + Math.PI, mz: 1, btn: 16 })]], () => { if (foe.revealUntil > m.tick) rev = true; near = Math.min(near, Math.hypot(foe.st.x - g.x, foe.st.z - g.z)); });
  ok(near < 0.5 && !rev, `cascalho: a andar passa sem ser revelado (passou a ${near.toFixed(2)} m do centro)`);
  // a correr: revelado
  put(foe, 10, 0, y0 + Math.PI); rev = false;
  run(m, T * 3, [[foe, () => ({ yaw: y0 + Math.PI, mz: 1 })]], () => { if (foe.revealUntil > m.tick) rev = true; });
  ok(rev, 'cascalho: a correr é revelado');
  // aliado a correr por cima: nada (o aliado nunca fica marcado)
  ally.revealUntil = 0; Object.assign(ally.st, { x: g.x, z: g.z });
  run(m, T, [[ally, () => ({ yaw: y0, mz: 1 })]]);
  ok(!(ally.revealUntil > m.tick), 'cascalho: aliados não são revelados');
}
// ---------------------------------------------------------------- Omamori
{
  const { m, me, ally, foe, put } = setup('suzu');
  const a = arm(m, me, 'q');
  put(foe, 2, -1.5);                         // inimigo mesmo ao lado
  const far = m.addPlayer({ name: 'Far', conn: conn(), team: 0 }); far.agent = 'kovac'; m.abil.setupPlayer(far, false);
  put(far, -12); far.armor = 0; far.hp = 100;
  ally.armor = 0; me.armor = 10; foe.armor = 0;
  let peak = 0;
  cast(m, me, 'q', me.yaw, 0, T * (a.p.dur + 3), () => { peak = Math.max(peak, ally.armor); });
  ok(peak >= a.p.cap - 0.01 && peak <= a.p.cap + 0.01, `omamori: escudo do aliado sobe até ${a.p.cap} e pára (${peak.toFixed(1)})`);
  ok(me.armor >= a.p.cap - 0.01, `omamori: também a Suzu (${me.armor.toFixed(1)})`);
  ok(foe.armor === 0 && far.armor === 0, 'omamori: nem inimigos nem quem está longe');
  ok(!m.abil.ents.some(e => e.kind === 'ward'), 'omamori: acaba ao fim do tempo');
}
// ---------------------------------------------------------------- Sino
{
  const { m, me, foe, y0 } = setup('suzu');
  const a = arm(m, me, 'e');
  const free0 = m.abil.dynFree.length;
  let rings = [], bell = null, conc = false;
  const fxRing = () => m.fxLog.filter(f => f[0] === m.tick && f[1] === 14 && f[6] === 0).length;
  cast(m, me, 'e', y0, pitchTo(5), T * 14, () => {
    bell = bell || m.abil.ents.find(e => e.kind === 'bell');
    if (fxRing()) rings.push(m.tick);
    if (foe.st.concT > 0) conc = true;
  });
  ok(bell && bell.vk === VK.BELL && bell.ks.length === 1 && m.abil.dynFree.length === free0 - 1, 'sino: no chão com caixa sólida (VK.BELL)');
  ok(rings.length >= 2 && conc && foe.revealUntil > 0, `sino: toca (${rings.length} vezes em 14 s), atordoa e revela`);
  ok(rings.length < 2 || rings[1] - rings[0] >= T * a.p.rearm - 1, `sino: descansa ${a.p.rearm} s entre toques (${rings.length > 1 ? ((rings[1] - rings[0]) / T).toFixed(1) : '-'} s)`);
  const k = bell.ks[0];
  m.abil.dynHit(m.world.ns + k, a.p.hp + 1, foe.pid);
  run(m, 2, []);
  ok(!m.abil.ents.includes(bell) && m.abil.dynFree.length === free0 && !m.world.dynOn[k], 'sino: parte-se a tiro e liberta a caixa');
}
{
  const { m, me, foe, spot, y0 } = setup('suzu');
  arm(m, me, 'e');
  wall(m, spot, 7);
  let rev = false, conc = false;
  cast(m, me, 'e', y0, pitchTo(4), T * 5, () => { if (foe.revealUntil > m.tick) rev = true; if (foe.st.concT > 0) conc = true; });
  ok(!rev && !conc, 'sino: não vê através de paredes');
}
// ---------------------------------------------------------------- Cento e Oito
{
  const { m, me, ally, foes, spot, y0, put } = setup('suzu', 2);
  const a = arm(m, me, 'x');
  wall(m, spot, 5);                          // o primeiro está atrás de uma parede: as badaladas passam
  put(foes[1], -(a.p.r + 4));                // o segundo está fora do raio
  let tolls = 0, rev0 = false, conc0 = false, rev1 = false, conc1 = false;
  cast(m, me, 'x', y0, 0, T * (a.p.delay + a.p.gap * a.p.tolls + 1), () => {
    tolls = m.fxLog.filter(f => f[1] === 14 && f[6] === 1).length;
    if (foes[0].revealUntil > m.tick) rev0 = true; if (foes[0].st.concT > 0) conc0 = true;
    if (foes[1].revealUntil > m.tick) rev1 = true; if (foes[1].st.concT > 0) conc1 = true;
  });
  ok(tolls === a.p.tolls, `cento e oito: ${tolls} badaladas (${a.p.tolls})`);
  ok(rev0 && conc0, 'cento e oito: atravessa paredes (revela e atordoa)');
  ok(!rev1 && !conc1, 'cento e oito: fora do raio nada');
  ok(ally.st.concT === 0 && !(ally.revealUntil > m.tick), 'cento e oito: não mexe nos aliados');
  ok(me.ult === 0 && !me.ab.x.ready, 'cento e oito: gasta a ultimate');
}
// ---------------------------------------------------------------- Areia
{
  const { m, me, ally, foes, y0, put } = setup('caju', 2);
  arm(m, me, 'c');
  put(foes[0], 5); put(foes[1], -4);          // à frente e atrás
  put(ally, 3, 0.5);
  cast(m, me, 'c', y0, 0, T);
  ok(foes[0].blindUntil > m.tick - T && !(foes[1].blindUntil > 0), 'areia: cega à frente, não atrás');
  ok(!(ally.blindUntil > 0) && foes[0].st.concT === 0, 'areia: não cega aliados nem atordoa');
}
{
  const { m, me, foe, spot, y0, put } = setup('caju');
  arm(m, me, 'c');
  put(foe, 6); wall(m, spot, 3);
  cast(m, me, 'c', y0, 0, T);
  ok(!(foe.blindUntil > 0), 'areia: não passa paredes');
}
// ---------------------------------------------------------------- Meia-Lua
{
  const { m, me, ally, foes, spot, y0, put } = setup('caju', 2);
  const a = arm(m, me, 'q');
  put(foes[0], 2.2); put(foes[1], a.p.r + 2); put(ally, 0, 1.2);
  const d0 = Math.hypot(foes[0].st.x - spot.x, foes[0].st.z - spot.z);
  let conc = false;
  cast(m, me, 'q', y0, 0, T, () => { if (foes[0].st.concT > 0) conc = true; });
  const d1 = Math.hypot(foes[0].st.x - spot.x, foes[0].st.z - spot.z);
  ok(foes[0].hp === 100 - a.p.dmg && conc && d1 > d0 + 1, `meia-lua: dano ${100 - foes[0].hp}, atordoa ${conc}, empurra ${d0.toFixed(1)} -> ${d1.toFixed(1)} m`);
  ok(foes[1].hp === 100 && ally.hp === 100, 'meia-lua: nem quem está longe nem aliados');
  ok(me.ab.q.n === a.charges - 1, 'meia-lua: gasta uma carga');
}
// ---------------------------------------------------------------- Rasteira
{
  const { m, me, foes, y0, put } = setup('caju', 2);
  const a = arm(m, me, 'e');
  put(foes[0], 4); put(foes[1], 5.2);         // dois em fila: só o primeiro é varrido
  let up = 0, conc = false;
  run(m, T, [[me, k => ({ yaw: y0, mz: 1, btn: k === 0 ? SLOT_BTN.e : 0 })]], () => { up = Math.max(up, foes[0].st.y); if (foes[0].st.concT > 0) conc = true; });
  ok(foes[0].hp === 100 - a.p.dmg && conc && up > 0.4, `rasteira: varre o primeiro (dano ${100 - foes[0].hp}, no ar ${up.toFixed(2)} m, atordoa ${conc})`);
  ok(foes[1].hp === 100, 'rasteira: só um inimigo por investida');
  ok(!m.abil.ents.some(e => e.kind === 'ram'), 'rasteira: acaba');
}
{
  // sem cargas, a investida não sai e não há varrimento
  const { m, me, foe, y0, put } = setup('caju');
  put(foe, 3); me.ab.e.n = 0; m.abil.syncMove(me);
  run(m, T, [[me, k => ({ yaw: y0, mz: 1, btn: k === 0 ? SLOT_BTN.e : 0 })]]);
  ok(foe.hp === 100, 'rasteira: sem carga não faz nada');
}
// ---------------------------------------------------------------- Roda
{
  const { m, me, foes, y0, put } = setup('caju', 2);
  const a = arm(m, me, 'x');
  put(foes[0], 6); put(foes[1], a.p.r + 6);
  me.hp = 40; me.ab.q.n = 0; me.ab.e.n = 0; m.abil.syncMove(me);
  let rev0 = false, rev1 = false;
  cast(m, me, 'x', y0, 0, T * 2, () => { if (foes[0].revealUntil > m.tick) rev0 = true; if (foes[1].revealUntil > m.tick) rev1 = true; });
  const z = m.abil.ents.find(e => e.kind === 'roda');
  ok(z && z.vk === VK.RODA, 'roda: círculo no chão (VK.RODA)');
  ok(rev0 && !rev1, 'roda: revela quem está dentro, não quem está fora');
  foes[0].hp = 1; m.damage(me, foes[0], 50, 'body', {});
  const ch = m.abil.charges(me);
  ok(!foes[0].alive && me.hp === 40 + a.p.heal && ch.q === 2 && ch.e === 1, `roda: abate cura (${me.hp}) e devolve cargas (q ${ch.q}, e ${ch.e})`);
  // abate fora da roda (o Caju saiu): nada
  me.hp = 40; Object.assign(me.st, { x: z.x + (a.p.r + 3) * 1, z: z.z });
  me.ab.q.n = 0; m.abil.syncMove(me);
  foes[1].hp = 1; m.damage(me, foes[1], 50, 'body', {});
  ok(!foes[1].alive && me.hp === 40 && m.abil.charges(me).q === 0, 'roda: abate fora do círculo não conta');
}
// ---------------------------------------------------------------- dados
{
  const keys = agents.map(a => a.key);
  ok(keys.includes('suzu') && keys.includes('caju') && new Set(keys).size === keys.length, `elenco: ${keys.length} agentes, chaves únicas`);
  for (const k of ['suzu', 'caju']) {
    const a = agents.find(x => x.key === k);
    ok(['c', 'q', 'e', 'x'].every(s => a.abilities[s] && a.abilities[s].slot === s) && a.abilities.x.pts > 0 && a.abilities.e.cost === 0,
      `${k}: c, q, e (assinatura grátis) e x (ultimate com pontos)`);
  }
  const roles = {}; for (const a of agents) roles[a.role] = (roles[a.role] || 0) + 1;
  ok(roles.sentinel >= 3 && roles.duelist >= 4, `funções: ${JSON.stringify(roles)}`);
}
console.log(bad ? `SUZU/CAJU: ${bad} FALHAS` : 'SUZU/CAJU OK');
process.exit(bad ? 1 : 0);
