// Os 7 agentes do elenco de 20 (Zeca, Tala, Demir, Zorya, Thuy, Halmi, Tapio): regras das mecânicas novas, no
// servidor real (sem rede). Uma secção por habilidade.
// Uso: node test/agents20_test.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';
import { SLOT_BTN, VK, FX, PULSE } from '../abilities.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), map = J(cfg.map), agents = J('agents.json').list;
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const T = cfg.tick, EYE = cfg.move.eyeStand;
const conn = () => ({ json: () => {}, realtime: () => {} });
const yawOf = (dx, dz) => Math.atan2(-dx, -dz);
let bad = 0;
const ok = (c, msg) => { console.log(`${c ? 'OK   ' : 'FALHA'} ${msg}`); if (!c) bad++; };

// sítio aberto: 20 m livres em linha, chão plano, 3 m de folga para os lados (e 6 m para trás)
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
function setup(agentKey, nFoes = 1, foeAgent = 'kovac') {
  const world = new World(map);
  const m = new Match({ id: 'a20', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
  const me = m.addPlayer({ name: 'Caster', conn: conn(), team: 0 });
  const ally = m.addPlayer({ name: 'Ally', conn: conn(), team: 0 });
  const foes = [];
  for (let i = 0; i < nFoes; i++) foes.push(m.addPlayer({ name: 'Foe' + i, conn: conn(), team: 1 }));
  for (const p of [me, ally, ...foes]) { p.locked = true; p.agent = p === me ? agentKey : foes.includes(p) ? foeAgent : 'kovac'; }
  m.startRound(); m.phase = PH.LIVE;
  m.fxLog = []; const flush = m.abil.flushFx.bind(m.abil); m.abil.flushFx = () => { m.fxLog.push(...m.abil.fx.map(f => [m.tick, ...f])); flush(); }; m.phaseEnd = m.tick + T * 600; m.liveSince = m.tick;
  if (m.spike) m.spike.state = 'carried';
  const spot = findOpen(world);
  const y0 = yawOf(spot.dx, spot.dz);
  // f = metros à frente, side = metros para o lado
  const at = (f, side = 0) => [spot.x + spot.dx * f - spot.dz * side, spot.z + spot.dz * f + spot.dx * side];
  const put = (p, f, side = 0, yaw = y0) => { const [x, z] = at(f, side); Object.assign(p.st, { x, y: 0, z, vx: 0, vy: 0, vz: 0, ground: true }); p.yaw = yaw; p.lastYaw = yaw; };
  put(me, 0); put(ally, 0, 1.6);
  foes.forEach((f, i) => put(f, 9 + i * 2, 0, y0 + Math.PI));
  for (const p of [me, ally, ...foes]) { p.hp = 100; p.armor = 0; }
  return { m, me, ally, foes, foe: foes[0], spot, y0, put, at };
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
const pulses = (m, code) => m.fxLog.filter(f => f[1] === FX.PULSE && f[6] === code).length;
const ent = (m, kind) => m.abil.ents.find(e => e.kind === kind);
const dist = (p, x, z) => Math.hypot(p.st.x - x, p.st.z - z);

// ================================================================ ZECA
// Carta: ressalta na parede e o clarão sai depois do ressalto
{
  const { m, me, foes, spot, y0, put } = setup('zeca');
  arm(m, me, 'c');
  wall(m, spot, 5);
  put(foes[0], -5, 0, y0);                    // atrás de mim, a olhar para a parede
  let blind = false, back = false;
  cast(m, me, 'c', y0, 0, T * 2, () => {
    const pr = ent(m, 'proj'); if (pr && (pr.vx * spot.dx + pr.vz * spot.dz) < 0) back = true;
    if (foes[0].blindUntil > m.tick) blind = true;
  });
  ok(pulses(m, PULSE.BOUNCE) === 1 && back, 'carta: ressalta uma vez na parede e volta para trás');
  ok(blind, 'carta: o clarão cega quem está a olhar');
}
// Sósia: anda em frente; rebenta quando um inimigo a vê de perto (atordoa e revela); aliados não a fazem rebentar
{
  const { m, me, ally, foe, y0, put } = setup('zeca');
  const a = arm(m, me, 'q');
  put(ally, 3, 0.3, y0 + Math.PI);            // um aliado no caminho, a olhar para ela
  put(foe, 12, 0, y0 + Math.PI);              // inimigo à frente, a olhar para mim
  let d = null, conc = false, rev = false, burstAt = -1;
  cast(m, me, 'q', y0, 0, T * 4, () => {
    d = d || ent(m, 'decoy');
    if (foe.st.concT > 0) conc = true; if (foe.revealUntil > m.tick) rev = true;
    if (burstAt < 0 && pulses(m, PULSE.DECOY)) burstAt = m.tick;
  });
  ok(d && d.vk === VK.DECOY, 'sósia: aparece e anda (VK.DECOY)');
  ok(conc && rev && burstAt > 0, 'sósia: rebenta perto do inimigo que a vê, atordoa e revela');
  ok(ally.st.concT === 0, 'sósia: aliados não a fazem rebentar nem ficam atordoados');
  ok(!ent(m, 'decoy'), 'sósia: desaparece depois de rebentar');
}
// Número de desaparecer: fenda que anda; a segunda vez que se carrega, salta para ela (sem gastar outra carga)
{
  const { m, me, spot, y0, at } = setup('zeca');
  const a = arm(m, me, 'e');
  cast(m, me, 'e', y0, 0, T);
  const an = ent(m, 'anchor');
  ok(an && an.vk === VK.ANCHOR && Math.hypot(an.x - spot.x, an.z - spot.z) > 6, `fenda: rasteja em frente (${an ? Math.hypot(an.x - spot.x, an.z - spot.z).toFixed(1) : '-'} m em 1 s)`);
  ok(m.abil.charges(me).e === a.charges - 1, 'fenda: gasta a carga ao lançar');
  const target = [an.x, an.z];
  run(m, 2, [[me, k => ({ yaw: y0, btn: k === 0 ? SLOT_BTN.e : 0 })]]);
  ok(dist(me, target[0], target[1]) < 0.8 && !ent(m, 'anchor'), `fenda: salta para lá (a ${dist(me, target[0], target[1]).toFixed(2)} m)`);
  ok(pulses(m, 0) === 0 && m.fxLog.some(f => f[1] === FX.TELEPORT_IN), 'fenda: efeito de chegada');
}
{
  const { m, me, spot, y0 } = setup('zeca');
  arm(m, me, 'e');
  wall(m, spot, 5);
  cast(m, me, 'e', y0, 0, T * 2);
  const an = ent(m, 'anchor');
  ok(an && Math.hypot(an.x - spot.x, an.z - spot.z) < 5, 'fenda: pára numa parede');
}
// Pano: fantasma não leva dano, anda mais depressa; um tiro acaba com isso
{
  const { m, me, foe, y0 } = setup('zeca');
  arm(m, me, 'x');
  let fast = false;
  cast(m, me, 'x', y0, 0, T, () => { if (me.st.slowMul > 1.05) fast = true; });
  ok(me.ghostUntil > m.tick && ent(m, 'ghost'), 'pano: fica fantasma (VK.GHOST)');
  m.damage(foe, me, 60, 'body', {});
  ok(me.hp === 100 && fast, 'pano: não leva dano e anda mais depressa');
  ok(m.abil.onShoot(me) === true && !(me.ghostUntil > m.tick), 'pano: disparar acaba com o fantasma');
  m.damage(foe, me, 30, 'body', {});
  ok(me.hp === 70, 'pano: depois do tiro já leva dano');
}

// ================================================================ TALA
// Rede da lanterna: puxa para o centro e prende (sem saltar)
{
  const { m, me, foe, y0, put } = setup('tala');
  arm(m, me, 'c');
  let net = null, d0 = 0, held = false, jump = false;
  cast(m, me, 'c', y0, 0.1, T * 4, () => {
    const pr = ent(m, 'seize');
    if (pr && !net) { net = pr; Object.assign(foe.st, { x: net.x + spot2(net).x, z: net.z + spot2(net).z }); d0 = dist(foe, net.x, net.z); }
    if (net && m.tick > net.t0 && foe.st.slowMul < 0.1) held = true;
    if (net && foe.st.jumpT > 0) jump = true;
  });
  function spot2() { return { x: 3.5, z: 0 }; }
  const d1 = net ? dist(foe, net.x, net.z) : 99;
  ok(net && net.vk === VK.NET, 'rede: cai e abre (VK.NET)');
  ok(d1 < d0 - 1.5 && held && jump, `rede: puxa (${d0.toFixed(1)} -> ${d1.toFixed(1)} m), prende e não deixa saltar`);
}
// Pirilampos: seguem para onde ela olha e rebentam num clarão
{
  const { m, me, spot, y0 } = setup('tala');
  arm(m, me, 'q');
  let g = null, side = 0;
  run(m, T * 2, [[me, k => ({ yaw: k < 6 ? y0 : y0 + Math.PI / 2, pitch: 0, btn: k === 0 ? SLOT_BTN.q : 0 })]], () => {
    g = g || ent(m, 'guided');
    if (g && m.abil.ents.includes(g)) side = Math.abs((g.x - spot.x) * -spot.dz + (g.z - spot.z) * spot.dx);
  });
  ok(g && g.vk === VK.FIREFLY && side > 2, `pirilampos: viram com a mira (${side.toFixed(1)} m para o lado)`);
  ok(m.fxLog.some(f => f[1] === FX.FLASHPOP), 'pirilampos: rebentam num clarão');
}
// Olho: revela quem está à vista dele, não atrás de paredes
{
  const { m, me, foes, spot, y0, put } = setup('tala', 2);
  arm(m, me, 'e');
  put(foes[0], 14, 2); put(foes[1], -5);
  const k = wall(m, spot, -2);                // o segundo está atrás de uma parede, nas minhas costas
  let r0 = false, r1 = false, eye = null;
  cast(m, me, 'e', y0, 0.2, T * 5, () => { eye = eye || m.abil.ents.find(e => e.vk === VK.EYE && e.kind === 'recon'); if (foes[0].revealUntil > m.tick) r0 = true; if (foes[1].revealUntil > m.tick) r1 = true; });
  ok(eye, 'olho: cai e fica a ver (VK.EYE)');
  ok(r0 && !r1, 'olho: revela quem vê, não atrás de paredes');
}
// Caçadores: 3 pirilampos, um para cada um dos 3 inimigos mais perto (até atrás de paredes): vista curta e revelados
{
  const { m, me, ally, foes, spot, y0, put } = setup('tala', 4);
  const a = arm(m, me, 'x');
  put(foes[0], 8, 2); put(foes[1], 12, -2); put(foes[2], 16, 0); put(foes[3], 19, 2.5);
  wall(m, spot, 6);
  let near = new Set();
  cast(m, me, 'x', y0, 0, T * a.p.life, () => { foes.forEach((f, i) => { if (f.nearUntil > m.tick) near.add(i); }); });
  ok(near.has(0) && near.has(1) && near.has(2), `caçadores: apanham os 3 mais perto, mesmo atrás de uma parede (${[...near]})`);
  ok(!near.has(3) && !(ally.nearUntil > 0), 'caçadores: só 3, e nunca aliados');
  ok(foes[0].revealUntil > 0, 'caçadores: revelam');
}

// ================================================================ DEMIR
// Lata de estilhaços: fica onde cai e rebenta 3 vezes
{
  const { m, me, foe, y0 } = setup('demir');
  const a = arm(m, me, 'c');
  let set = false;
  cast(m, me, 'c', y0, 0.25, T * 5, () => {
    const s = ent(m, 'aftershock');
    if (s && !set) { Object.assign(foe.st, { x: s.x + 0.5, z: s.z }); set = true; }
  });
  const booms = m.fxLog.filter(f => f[1] === FX.BOOM).length;
  ok(booms === a.p.bursts && foe.hp < 100, `lata: ${booms} rebentamentos (${a.p.bursts}), dano ${100 - foe.hp}`);
}
// Jammer: depois de um momento, quem está perto fica sem habilidades (as de movimento também) e é revelado
{
  const { m, me, foe, y0, put } = setup('demir', 1, 'kairo');
  const a = arm(m, me, 'e');
  arm(m, foe, 'e'); arm(m, foe, 'c');         // Kairo: investida (simulação) e fumo
  let spike = null;
  cast(m, me, 'e', y0, pitchTo(6), T * 2, () => {
    const s = ent(m, 'jammer');
    if (s && !spike) { spike = s; Object.assign(foe.st, { x: s.x + 2, z: s.z }); }
  });
  const ch = m.abil.charges(foe);
  ok(foe.supUntil > m.tick && ch.e === 0 && foe.revealUntil > 0, `jammer: sem habilidades (investida ${ch.e}) e revelado`);
  const smokes = m.abil.ents.filter(e => e.kind === 'proj' || e.kind === 'smoke').length;
  run(m, 2, [[foe, k => ({ yaw: foe.yaw, btn: k === 0 ? SLOT_BTN.c : 0 })]]);
  ok(m.abil.ents.filter(e => e.kind === 'proj' || e.kind === 'smoke').length === smokes && foe.ab.c.n > 0, 'jammer: carregar no botão não faz nada');
  run(m, T * (a.p.sup + 0.5), []);
  ok(!(foe.supUntil > m.tick) && m.abil.charges(foe).e === 1, 'jammer: no fim, as cargas voltam');
}
// Blackout: pulsos à volta dele; perto fica sem habilidades, longe não; ele fica mais rápido
{
  const { m, me, foes, y0, put } = setup('demir', 2);
  const a = arm(m, me, 'x');
  put(foes[0], 8); put(foes[1], a.p.r + 6);
  let fast = false, s0 = false, s1 = false;
  cast(m, me, 'x', y0, 0, T * 3, () => { if (me.st.slowMul > 1.05) fast = true; if (foes[0].supUntil > m.tick) s0 = true; if (foes[1].supUntil > m.tick) s1 = true; });
  ok(s0 && !s1 && fast, `blackout: jamming perto ${s0}, longe ${s1}, mais rápido ${fast}`);
  ok(pulses(m, PULSE.OVERLOAD) >= 2, `blackout: pulsa (${pulses(m, PULSE.OVERLOAD)} em 3 s)`);
}

// ================================================================ ZORYA
// Poço: puxa; quando rebenta, deixa vulnerável (leva mais dano)
{
  const { m, me, foe, y0 } = setup('zorya');
  const a = arm(m, me, 'c');
  let w = null, d0 = 0;
  cast(m, me, 'c', y0, 0.1, T * 4, () => {
    const e = ent(m, 'well');
    if (e && !w) { w = e; Object.assign(foe.st, { x: w.x + 3.5, z: w.z }); d0 = dist(foe, w.x, w.z); }
  });
  ok(w && w.vk === VK.WELL, 'poço: abre onde cai (VK.WELL)');
  ok(dist(foe, w.x, w.z) < d0 - 1.5, `poço: puxa (${d0.toFixed(1)} -> ${dist(foe, w.x, w.z).toFixed(1)} m)`);
  ok(foe.vulnUntil > m.tick && pulses(m, PULSE.WELL_POP) === 1, 'poço: rebenta e deixa vulnerável');
  m.damage(me, foe, 20, 'body', {});
  ok(foe.hp === 100 - Math.round(20 * a.p.mul), `poço: vulnerável leva ${100 - foe.hp} em vez de 20`);
}
// Nova: onde se aponta, depois de carregar, atordoa quem está dentro (inimigos)
{
  const { m, me, ally, foes, y0, put } = setup('zorya', 2);
  const a = arm(m, me, 'q');
  put(foes[0], 9); put(foes[1], 9, a.p.r + 3); put(ally, 9, 1);
  let early = false, c0 = false, c1 = false;
  cast(m, me, 'q', y0, pitchTo(9), T * 2, (k) => {
    if (k < T * a.p.delay - 2 && foes[0].st.concT > 0) early = true;
    if (foes[0].st.concT > 0) c0 = true; if (foes[1].st.concT > 0) c1 = true;
  });
  ok(c0 && !early, 'nova: atordoa depois de carregar');
  ok(!c1 && ally.st.concT === 0, 'nova: só dentro do raio e só inimigos');
}
// Grande divisão: muro ao longo da mira que pára balas e tapa a vista (só entre os dois lados)
{
  const { m, me, foes, spot, y0, put } = setup('zorya', 2);
  arm(m, me, 'x');
  put(foes[0], 9); put(foes[1], -6, 2);       // um do outro lado do muro, outro do meu lado
  cast(m, me, 'x', y0 + Math.PI / 2, 0, T);   // muro a passar por onde estou, de lado: corta a linha até ao primeiro
  put(me, -3);                                // e eu recuo 3 m (fico do lado de cá)
  const dv = ent(m, 'divide');
  ok(dv && dv.vk === VK.DIVIDE, 'divisão: muro (VK.DIVIDE)');
  const e0 = [foes[0].st.x, EYE, foes[0].st.z], d = [me.st.x - e0[0], 1.2 - EYE, me.st.z - e0[2]], L = Math.hypot(...d);
  const r = m.hitscan(foes[0], e0, d.map(v => v / L), 50, [100, 100, 100], {});
  ok(me.hp === 100 && Math.hypot(r.end[0] - e0[0], r.end[2] - e0[2]) < L - 2, 'divisão: pára as balas');
  ok(m.abil.visionBlocked(e0[0], EYE, e0[2], me.st.x, 1.5, me.st.z), 'divisão: tapa a vista');
  ok(!m.abil.visionBlocked(foes[1].st.x, EYE, foes[1].st.z, me.st.x, 1.5, me.st.z), 'divisão: do mesmo lado vê-se');
}

// ================================================================ THUY
// Maré: parede de água que tapa a vista e abranda quem a atravessa
{
  const { m, me, foe, spot, y0, at } = setup('thuy');
  const a = arm(m, me, 'c');
  cast(m, me, 'c', y0, 0, T * 2);
  const tw = ent(m, 'tidewall');
  const [mx, mz] = at(5);
  Object.assign(foe.st, { x: mx, z: mz });
  run(m, 3, []);
  const [lx, lz] = at(5, -4), [rx, rz] = at(5, 4);
  ok(tw && tw.vk === VK.TIDEWALL && m.abil.visionBlocked(lx, 1.5, lz, rx, 1.5, rz), 'maré: parede que tapa a vista (VK.TIDEWALL)');
  ok(foe.st.slowT > 0 && foe.st.slowMul <= a.p.mul + 1e-6, 'maré: abranda quem está dentro');
}
// Bolha: tapa a vista e pára balas até ser partida
{
  const { m, me, foe, spot, y0 } = setup('thuy');
  const a = arm(m, me, 'q');
  let cv = null;
  cast(m, me, 'q', y0, 0.15, T * 3, () => { cv = cv || ent(m, 'cove'); });
  ok(cv && cv.vk === VK.COVE, 'bolha: cai e abre (VK.COVE)');
  // inimigo do outro lado da bolha a disparar para mim
  const fx = cv.x + spot.dx * (cv.r + 4), fz = cv.z + spot.dz * (cv.r + 4);
  Object.assign(foe.st, { x: fx, z: fz });
  const mx = cv.x - spot.dx * (cv.r + 2), mz = cv.z - spot.dz * (cv.r + 2);
  Object.assign(me.st, { x: mx, z: mz });
  const e0 = [fx, EYE, fz], d = [mx - fx, 1.2 - EYE, mz - fz], L = Math.hypot(...d), u = d.map(v => v / L);
  const t = m.abil.shotBlock(...e0, u, L, 0, 0);
  ok(t < L - 1 && m.abil.visionBlocked(...e0, mx, 1.2, mz), `bolha: pára a bala a ${t.toFixed(1)} m (de ${L.toFixed(1)}) e tapa a vista`);
  let n = 0; while (m.abil.ents.includes(cv) && n < 200) { m.abil.shotBlock(...e0, u, L, 40, foe.pid); run(m, 1, []); n++; }
  ok(!m.abil.ents.includes(cv) && pulses(m, PULSE.COVE_POP) === 1 && n >= Math.floor(a.p.hp / 40), `bolha: parte-se depois de ${n} tiros`);
}
// Tsunami: onda que atravessa paredes; atordoa e abranda inimigos (uma vez), aliados não
{
  const { m, me, ally, foe, spot, y0, put } = setup('thuy');
  const a = arm(m, me, 'x');
  put(foe, 16, 4); put(ally, 6, -3);
  wall(m, spot, 8);
  let conc = false, slow = false;
  cast(m, me, 'x', y0, 0, T * 4, () => { if (foe.st.concT > 0) conc = true; if (foe.st.slowT > 0 && foe.st.slowMul < 1) slow = true; });
  ok(conc && slow, 'tsunami: atravessa a parede, atordoa e abranda');
  ok(ally.st.concT === 0, 'tsunami: aliados não');
}

// ================================================================ HALMI
// Mina de rebites: escondida, dispara com um inimigo perto (não com aliados) e larga uma zona que magoa
{
  const { m, me, ally, foe, y0, at, put } = setup('halmi');
  arm(m, me, 'c');
  cast(m, me, 'c', y0, pitchTo(5), T * 2);
  const mn = ent(m, 'mine');
  ok(mn && mn.vk === VK.MINE, 'mina: no chão (VK.MINE)');
  Object.assign(ally.st, { x: mn.x + 0.5, z: mn.z }); run(m, T * 0.5, []);
  ok(m.abil.ents.includes(mn), 'mina: aliados não a fazem disparar');
  Object.assign(ally.st, { x: mn.x + 8, z: mn.z });
  Object.assign(foe.st, { x: mn.x + 1, z: mn.z }); run(m, T * 2, []);
  const sp = m.abil.ents.find(e => e.vk === VK.SPARKS);
  ok(!m.abil.ents.includes(mn) && foe.hp < 100 && pulses(m, PULSE.MINE) === 1, `mina: dispara com o inimigo (dano ${100 - foe.hp}${sp ? ', faíscas' : ''})`);
}
// Robozinho: vê o inimigo, vai atrás dele e deixa-o vulnerável
{
  const { m, me, foe, y0, put } = setup('halmi');
  const a = arm(m, me, 'q');
  put(foe, 9, 1.5);
  let chased = false;
  cast(m, me, 'q', y0, pitchTo(3), T * 5, () => { const b = ent(m, 'alarm'); if (b && b.tgt === foe.pid) chased = true; });
  ok(chased && foe.vulnUntil > m.tick && pulses(m, PULSE.ALARM) === 1, 'robô: persegue e deixa vulnerável');
}
// Torre: dispara a quem está no cone à frente; não a quem está atrás; parte-se a tiro
{
  const { m, me, foes, y0, put } = setup('halmi', 2);
  const a = arm(m, me, 'e');
  put(foes[0], 12, 1); put(foes[1], -4, 0);
  cast(m, me, 'e', y0, pitchTo(3), T * 3);
  const tu = ent(m, 'turret');
  ok(tu && tu.vk === VK.TURRET && tu.ks.length === 1, 'torre: montada com caixa sólida (VK.TURRET)');
  ok(foes[0].hp < 100 && foes[1].hp === 100, `torre: acerta à frente (dano ${100 - foes[0].hp}), não atrás`);
  ok(m.fxLog.some(f => f[1] === FX.TRACER), 'torre: traçante para o cliente');
  m.abil.dynHit(m.world.ns + tu.ks[0], a.p.hp + 1, foes[0].pid); run(m, 2, []);
  ok(!m.abil.ents.includes(tu), 'torre: parte-se a tiro');
}
// Lockdown: depois de P.delay s, os inimigos no raio ficam detidos (lentos, sem habilidades, tiros sem efeito)
{
  const { m, me, foes, y0, put } = setup('halmi', 2);
  const a = arm(m, me, 'x');
  put(foes[0], 14); put(foes[1], -(a.p.r + 6));
  let early = false;
  cast(m, me, 'x', y0, pitchTo(4), T * (a.p.delay + 0.5), (k) => { if (k < T * a.p.delay - 3 && foes[0].detainUntil > m.tick) early = true; });
  ok(!early && foes[0].detainUntil > m.tick && foes[0].supUntil > m.tick && foes[0].st.slowMul <= a.p.mul + 1e-6, 'lockdown: detém depois da espera');
  ok(!(foes[1].detainUntil > 0), 'lockdown: fora do raio nada');
  ok(m.abil.onShoot(foes[0]) === false, 'lockdown: detido, os tiros não fazem efeito');
}
{
  const { m, me, foe, y0, put } = setup('halmi');
  const a = arm(m, me, 'x');
  put(foe, 12);
  cast(m, me, 'x', y0, pitchTo(4), T);
  const ld = ent(m, 'lockdown');
  m.abil.dynHit(m.world.ns + ld.ks[0], a.p.hp + 1, foe.pid);
  run(m, T * a.p.delay, []);
  ok(!(foe.detainUntil > 0), 'lockdown: partida antes do fim da espera, não detém ninguém');
}

// ================================================================ TAPIO
// Rede de neve: abranda muito e não deixa saltar
{
  const { m, me, foe, y0 } = setup('tapio');
  const a = arm(m, me, 'c');
  let caught = false, set = false;
  cast(m, me, 'c', y0, 0.1, T * 2, () => {
    const pr = ent(m, 'proj'); if (pr && !set) { /* segue o objeto até cair */ Object.assign(foe.st, { x: pr.x, z: pr.z }); }
    if (ent(m, 'snare')) set = true;
    if (foe.st.slowMul <= a.p.mul + 1e-6 && foe.st.jumpT > T) caught = true;
  });
  ok(set && caught, 'rede de neve: abranda e não deixa saltar');
}
// Ouvido de gelo: quem anda devagar passa; quem corre (ou dispara) perto é atordoado
{
  const { m, me, foe, y0, put } = setup('tapio');
  arm(m, me, 'q');
  cast(m, me, 'q', y0, pitchTo(5), T * 2);
  const sn = ent(m, 'sensor');
  ok(sn && sn.vk === VK.SENSOR, 'ouvido: no chão (VK.SENSOR)');
  Object.assign(foe.st, { x: sn.x + 3, z: sn.z }); foe.yaw = y0 + Math.PI;
  run(m, T * 1.5, [[foe, () => ({ yaw: y0 + Math.PI, mz: 1, btn: 16 })]]);
  ok(foe.st.concT === 0 && m.abil.ents.includes(sn), 'ouvido: a andar devagar não dispara');
  m.abil.onShoot(foe); run(m, 2, []);
  ok(foe.st.concT > 0 && !m.abil.ents.includes(sn), 'ouvido: um tiro perto dispara-o e atordoa');
}
// Vedação de gelo: cruz de 2 caixas sólidas; parte-se a tiro
{
  const { m, me, foe, y0 } = setup('tapio');
  const a = arm(m, me, 'e');
  const free0 = m.abil.dynFree.length;
  cast(m, me, 'e', y0, pitchTo(5), T);
  const ms = ent(m, 'mesh');
  ok(ms && ms.vk === VK.MESH && ms.ks.length === 2 && m.abil.dynFree.length === free0 - 2, 'vedação: cruz com 2 caixas (VK.MESH)');
  const blocked = m.world.ray(ms.x - 3, 1.2, ms.z - 0.01 - 2, 0, 0, 1, 4) !== Infinity || m.world.ray(ms.x + 2, 1.2, ms.z + 2, -1, 0, 0, 4) !== Infinity;
  ok(blocked, 'vedação: tapa a passagem');
  m.abil.dynHit(m.world.ns + ms.ks[0], a.p.hp + 1, foe.pid); run(m, 2, []);
  ok(!m.abil.ents.includes(ms) && m.abil.dynFree.length === free0, 'vedação: parte-se a tiro e liberta as caixas');
}
// Congelar: o primeiro inimigo na linha fica num casulo; morre se ninguém o partir; a equipa dele pode parti-lo
{
  const { m, me, foes, y0, put } = setup('tapio', 2);
  const a = arm(m, me, 'x');
  put(foes[0], 10); put(foes[1], 14, 0.4);
  let cc = null;
  cast(m, me, 'x', y0, 0, T * 1.5, () => { cc = cc || ent(m, 'cocoon'); });
  ok(cc && cc.vk === VK.COCOON && cc.tgt === foes[0].pid && !m.abil.ents.some(e => e.kind === 'cocoon' && e.tgt === foes[1].pid), 'congelar: apanha só o primeiro (VK.COCOON)');
  ok(foes[0].supUntil > m.tick && m.abil.onShoot(foes[0]) === false, 'congelar: preso, sem habilidades nem tiros');
  m.abil.dynHit(m.world.ns + cc.ks[0], 9999, me.pid);
  ok(m.abil.ents.includes(cc), 'congelar: a equipa do Tapio não parte o casulo');
  run(m, T * (a.p.dur + 0.5), []);
  ok(!foes[0].alive, 'congelar: ninguém o partiu a tempo, morre');
}
{
  const { m, me, foes, y0, put } = setup('tapio', 2);
  const a = arm(m, me, 'x');
  put(foes[0], 10); put(foes[1], 14, 3);
  let cc = null;
  cast(m, me, 'x', y0, 0, T * 1.5, () => { cc = cc || ent(m, 'cocoon'); });
  m.abil.dynHit(m.world.ns + cc.ks[0], a.p.hp + 1, foes[1].pid);
  run(m, T * (a.p.dur + 0.5), []);
  ok(foes[0].alive && !(foes[0].detainUntil > m.tick) && pulses(m, PULSE.THAW) === 1, 'congelar: o colega parte o casulo e ele fica livre');
}

// ================================================================ dados
{
  const keys = agents.map(a => a.key), roles = {};
  for (const a of agents) roles[a.role] = (roles[a.role] || 0) + 1;
  ok(keys.length === 20 && new Set(keys).size === 20, `elenco: ${keys.length} agentes, chaves únicas`);
  ok(Object.values(roles).every(n => n === 5), `funções equilibradas: ${JSON.stringify(roles)}`);
  for (const k of ['zeca', 'tala', 'demir', 'zorya', 'thuy', 'halmi', 'tapio']) {
    const a = agents.find(x => x.key === k);
    ok(a && ['c', 'q', 'e', 'x'].every(s => a.abilities[s] && a.abilities[s].slot === s) && a.abilities.x.pts > 0 && a.abilities.e.cost === 0 && a.abilities.e.recharge > 0
      && a.abilities.c.cost > 0 && a.abilities.q.cost > 0, `${k}: c e q compradas, e (assinatura que recarrega) e x (ultimate com pontos)`);
  }
}
console.log(bad ? `AGENTES 14-20: ${bad} FALHAS` : 'AGENTES 14-20 OK');
process.exit(bad ? 1 : 0);
