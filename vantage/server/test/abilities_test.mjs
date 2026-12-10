// Teste de todas as habilidades de todos os agentes, no servidor real (sem rede): lança cada uma numa situação
// feita à medida e verifica que faz o que a descrição diz (dano, cegar, revelar, abrandar, fumo a tapar a vista,
// teleporte, cura, reviver, parede, movimento...). Uso: node test/abilities_test.mjs [agente]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';
import { SLOTS, SLOT_BTN } from '../abilities.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), map = J(cfg.map), agents = J('agents.json').list;
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const only = process.argv[2];
const T = cfg.tick, EYE = cfg.move.eyeStand;
const conn = () => ({ json: () => {}, realtime: () => {} });

// sítio aberto: linha de 20 m livre (à altura do peito e dos pés) com chão plano
function findOpen(world) {
  const [x0, z0, x1, z1] = map.meta.bounds;
  for (let gx = x0 + 4; gx < x1 - 4; gx += 1.5) for (let gz = z0 + 4; gz < z1 - 4; gz += 1.5) {
    for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      if (world.blocked(gx, 0.01, gz, 0.4, 1.8)) continue;
      if (world.ray(gx, 1.2, gz, dx, 0, dz, 20) !== Infinity || world.ray(gx, 0.3, gz, dx, 0, dz, 20) !== Infinity) continue;
      // margem lateral de 3 m e chão em y=0 ao longo da linha
      let ok = true;
      for (let s = 0; s <= 20 && ok; s += 1) for (const o of [-3, 0, 3]) {
        const x = gx + dx * s - dz * o, z = gz + dz * s + dx * o;
        if (world.blocked(x, 0.01, z, 0.35, 1.8)) ok = false;
        const f = world.ray(x, 1.0, z, 0, -1, 0, 3); if (Math.abs(1.0 - f) > 0.05) ok = false;
      }
      if (ok) return { x: gx, z: gz, dx, dz };
    }
  }
  throw new Error('sem sítio aberto');
}
// parede fina: à frente a 2–3 m, com espaço livre do outro lado
function findWall(world) {
  const [x0, z0, x1, z1] = map.meta.bounds;
  for (let gx = x0 + 3; gx < x1 - 3; gx += 0.75) for (let gz = z0 + 3; gz < z1 - 3; gz += 0.75) {
    if (world.blocked(gx, 0.01, gz, 0.4, 1.8)) continue;
    for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const t = world.ray(gx, 1.2, gz, dx, 0, dz, 6);
      if (t < 2.0 || t > 3.2) continue;
      // espessura: primeiro ponto livre depois da parede
      let th = 0; while (th < 1.2 && world.blocked(gx + dx * (t + th + 0.4), 0.01, gz + dz * (t + th + 0.4), 0.35, 1.8)) th += 0.1;
      if (th >= 1.2) continue;
      const bx = gx + dx * (t + th + 2.2), bz = gz + dz * (t + th + 2.2);
      if (world.blocked(bx, 0.01, bz, 0.4, 1.8)) continue;
      const f = world.ray(bx, 1.0, bz, 0, -1, 0, 3); if (Math.abs(1.0 - f) > 0.05) continue;
      const f2 = world.ray(gx, 1.0, gz, 0, -1, 0, 3); if (Math.abs(1.0 - f2) > 0.05) continue;
      return { x: gx, z: gz, dx, dz, wall: t, behind: [bx, bz] };
    }
  }
  throw new Error('sem parede');
}
const yawOf = (dx, dz) => Math.atan2(-dx, -dz);

function setup(agentKey, opts = {}) {
  const world = new World(map);
  const m = new Match({ id: 'ab', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
  const me = m.addPlayer({ name: 'Caster', conn: conn(), team: 0 });
  const ally = m.addPlayer({ name: 'Ally', conn: conn(), team: 0 });
  const foe = m.addPlayer({ name: 'Foe', conn: conn(), team: 1 });
  for (const p of [me, ally, foe]) { p.locked = true; p.agent = p === me ? agentKey : agents[0].key; }
  m.startRound(); m.phase = PH.LIVE; m.phaseEnd = m.tick + T * 600; m.liveSince = m.tick;
  if (m.spike) m.spike.state = 'carried';
  const spot = opts.wall ? findWall(world) : findOpen(world);
  const put = (p, x, z, yaw) => { Object.assign(p.st, { x, y: 0, z, vx: 0, vy: 0, vz: 0, ground: true }); p.yaw = yaw; p.lastYaw = yaw; };
  const y0 = yawOf(spot.dx, spot.dz);
  put(me, spot.x, spot.z, y0);
  put(ally, spot.x - spot.dz * 1.6, spot.z + spot.dx * 1.6, y0);
  if (opts.wall) put(foe, spot.behind[0], spot.behind[1], y0 + Math.PI);
  else put(foe, spot.x + spot.dx * (opts.foeAt || 9), spot.z + spot.dz * (opts.foeAt || 9), y0 + Math.PI);
  for (const p of [me, ally, foe]) { p.hp = 100; p.armor = 0; }
  return { m, me, ally, foe, spot, y0 };
}
// prepara cargas e devolve uma função que gera as entradas de cada tick
function arm(m, p, slot) {
  const ag = m.abil.agentOf(p), a = ag.abilities[slot];
  if (slot === 'x') { p.ult = a.pts; p.ab.x.ready = true; p.ab.x.n = 1; }
  else p.ab[slot].n = a.charges;
  m.abil.syncMove(p);
  return a;
}
// corre n ticks: entradas por jogador (função do tick) e uma verificação a cada tick
function run(m, n, inputs, each) {
  for (let k = 0; k < n; k++) {
    for (const [p, f] of inputs) { const i = f(k); if (i) m.onInputs(p, [{ tick: m.tick + 1, mx: 0, mz: 0, yaw: p.yaw, pitch: 0, btn: 0, slot: 0, lag: 0, ...i }], m.tick); }
    m.update();
    if (each) each(k);
  }
}
const pitchTo = (dist, h = EYE) => -Math.atan2(h, dist);

const results = [];
function check(agent, slot, a, ok, info) { results.push({ agent, slot, name: a.name, kind: a.kind, ok, info }); }

for (const ag of agents) {
  if (only && ag.key !== only) continue;
  for (const s of SLOTS) {
    const a = ag.abilities[s], k = a.kind;
    const wall = ['aftershock', 'flashwall', 'beams', 'cam'].includes(k);
    const { m, me, ally, foe, spot, y0 } = setup(ag.key, { wall, foeAt: ['knives'].includes(k) ? 7 : k === 'spin' ? 2.4 : a.p.ram ? 5 : a.p.blind ? 6 : 9 });
    arm(m, me, s);
    const btn = SLOT_BTN[s];
    let aim = { yaw: y0, pitch: 0 };
    // pontaria por tipo
    if (['smoke', 'trap', 'barrier', 'strike', 'lighthouse', 'hive', 'gravel', 'bell'].includes(k)) aim.pitch = pitchTo(k === 'strike' ? 9 : 5);
    if (k === 'nectar') ally.hp = 50;
    if (k === 'teleport') aim.pitch = pitchTo(a.p.range > 30 ? 14 : 7);
    if (['molly', 'slow', 'blast', 'recon', 'rocket'].includes(k)) aim.pitch = (k === 'rocket' || (k === 'blast' && a.p.impact) || k === 'recon') ? pitchTo(9, EYE - 1.0) : 0.25;
    if (k === 'heal') { ally.hp = 40; const dx = ally.st.x - me.st.x, dz = ally.st.z - me.st.z; aim.yaw = yawOf(dx, dz); aim.pitch = pitchTo(Math.hypot(dx, dz), 0.4); }
    if (k === 'revive') { m.kill(foe, ally, null, false); const dx = ally.deathPos[0] - me.st.x, dz = ally.deathPos[2] - me.st.z; aim.yaw = yawOf(dx, dz); aim.pitch = pitchTo(Math.hypot(dx, dz)); }
    if (k === 'knives') aim.pitch = Math.atan2(foe.st.y + 1.55 - EYE, 7);
    if (k === 'cam') { // a câmara olha para trás (para o lado de quem a pôs): inimigo perto de mim, num sítio livre
      aim.pitch = 0;
      for (const [b, l] of [[1.5, -1.6], [0, -1.6], [2, 0], [0, -3], [3, -1.6]]) {
        const x = me.st.x - spot.dx * b - spot.dz * l, z = me.st.z - spot.dz * b + spot.dx * l;
        if (!m.world.blocked(x, 0.01, z, 0.4, 1.8)) { Object.assign(foe.st, { x, z }); break; }
      }
    }
    me.yaw = aim.yaw;
    const st0 = { x: me.st.x, y: me.st.y, z: me.st.z };
    let allyArmor = 0;
    let maxY = 0, foeMinHp = foe.hp, blinded = false, revealed = false, slowed = false, conc = false, smokeBlock = false, kinds = new Set(), allyHp = ally.hp, dynOn = 0, foeDied = false;
    const press = (kk) => (kk === 0 || (['knives', 'beams'].includes(k) && kk % 64 === 32) ? btn : 0);
    const movement = ['dash', 'updraft', 'boost'].includes(k);
    const chase = ['molly', 'slow', 'blast', 'rocket'].includes(k);
    let chaseSet = false;
    run(m, T * 8, [[me, kk => ({ yaw: aim.yaw, pitch: aim.pitch, btn: press(kk) | (movement && kk < T * 0.6 ? 0 : 0), mz: movement && kk < T * 0.6 ? 1 : 0 })],
                   [foe, kk => ({ yaw: foe.yaw, pitch: 0, btn: 0, mz: k === 'gravel' && kk > T ? 1 : 0 })],
                   [ally, () => ({ yaw: ally.yaw, pitch: 0 })]], (kk) => {
      for (const e of m.abil.ents) kinds.add(e.kind);
      // inimigo vai para onde a coisa cai (fogo, abrandar, explosões)
      if (chase && !chaseSet) {
        const hit = m.abil.ents.find(e => e.kind === (k === 'slow' ? 'slow' : 'molly'));
        if (hit) { Object.assign(foe.st, { x: hit.x, z: hit.z }); chaseSet = true; }
        const pr = m.abil.ents.find(e => e.kind === 'proj');
        if ((k === 'blast' || k === 'rocket') && pr) { foe.st.x = pr.x; foe.st.z = pr.z; }
      }
      // quem vigia o sítio olha para o orbe (é assim que o clarão cega)
      if (k === 'flash') { const o = m.abil.ents.find(e => e.kind === 'proj'); if (o) foe.yaw = yawOf(o.x - foe.st.x, o.z - foe.st.z); }
      if (k === 'trap' && kk === T * 2) { const tr = m.abil.ents.find(e => e.kind === 'trap'); if (tr) Object.assign(foe.st, { x: tr.x + 0.2, z: tr.z }); }
      if (k === 'rewind' && kk === T * 2) m.kill(foe, me, weapons[14], false);
      if (k === 'pit' || k === 'stim' || k === 'firewall' || k === 'gaswall') { if (kk === 5 && k === 'pit') Object.assign(foe.st, { x: me.st.x + spot.dx * 3, z: me.st.z + spot.dz * 3 }); }
      if (k === 'nectar' && kk === 5) Object.assign(foe.st, { x: me.st.x + spot.dx * 4, z: me.st.z + spot.dz * 4 });
      if ((k === 'firewall' || k === 'gaswall') && kk === T * 2) Object.assign(foe.st, { x: me.st.x + spot.dx * 6, z: me.st.z + spot.dz * 6 });
      maxY = Math.max(maxY, me.st.y);
      foeMinHp = Math.min(foeMinHp, foe.alive ? foe.hp : 0); if (!foe.alive) foeDied = true;
      if (foe.blindUntil > m.tick) blinded = true;
      if (foe.revealUntil > m.tick) revealed = true;
      if (foe.st.slowT > 0 && foe.st.slowMul < 1) slowed = true;
      if (foe.st.concT > 0) conc = true;
      allyHp = Math.max(allyHp, ally.alive ? ally.hp : 0);
      allyArmor = Math.max(allyArmor, ally.armor);
      dynOn = Math.max(dynOn, m.world.dynOn.slice(0, 6).reduce((a2, b2) => a2 + b2, 0));
      // fumo/gás: a vista entre mim e um ponto do outro lado fica tapada
      for (const e of m.abil.ents) if ((e.kind === 'smoke' || e.kind === 'gaswall' || e.kind === 'firewall' || e.kind === 'pit') && m.tick >= (e.t0 || 0)) {
        const ex = me.st.x, ey = me.st.y + EYE, ez = me.st.z;
        const cx = e.kind === 'smoke' || e.kind === 'pit' ? e.x : (e.x + e.a) / 2, cz = e.kind === 'smoke' || e.kind === 'pit' ? e.z : (e.z + e.b) / 2;
        const vx = cx - ex, vz = cz - ez, L = Math.hypot(vx, vz) || 1;
        const tx = cx + vx / L * 4, tz = cz + vz / L * 4;
        if (e.kind === 'gaswall' || e.kind === 'firewall') { // atravessar a linha de lado
          const ux = (e.a - e.x), uz = (e.b - e.z), UL = Math.hypot(ux, uz);
          const mx = e.x + ux / UL * Math.min(5, e.grown || 0), mz = e.z + uz / UL * Math.min(5, e.grown || 0);
          if (m.abil.visionBlocked(mx - uz / UL * 4, 1.5, mz + ux / UL * 4, mx + uz / UL * 4, 1.5, mz - ux / UL * 4)) smokeBlock = true;
        } else if (m.abil.visionBlocked(ex, ey, ez, tx, 1.4, tz)) smokeBlock = true;
      }
    });
    const moved = Math.hypot(me.st.x - st0.x, me.st.z - st0.z);
    const dmg = 100 - foeMinHp;
    let ok = false, info = '';
    switch (k) {
      case 'smoke': ok = kinds.has('smoke') && smokeBlock; info = `fumo ${kinds.has('smoke')} tapa ${smokeBlock}`; break;
      case 'molly': ok = kinds.has('molly') && dmg > 0; info = `poça ${kinds.has('molly')} dano ${dmg}`; break;
      case 'slow': ok = kinds.has('slow') && slowed; info = `abranda ${slowed}`; break;
      case 'stim': ok = kinds.has('stim'); info = `farol ${kinds.has('stim')}`; break;
      case 'strike': ok = dmg > 0; info = `dano ${dmg}`; break;
      case 'gaswall': ok = kinds.has('gaswall') && smokeBlock; info = `gás ${kinds.has('gaswall')} tapa ${smokeBlock}`; break;
      case 'firewall': ok = kinds.has('firewall') && smokeBlock && dmg > 0; info = `fogo tapa ${smokeBlock} dano ${dmg}`; break;
      case 'pit': ok = kinds.has('pit') && dmg > 0; info = `nuvem ${kinds.has('pit')} dano ${dmg}`; break;
      case 'teleport': ok = moved > 3; info = `moveu ${moved.toFixed(1)} m`; break;
      case 'flashline': case 'flash': case 'flashwall': ok = blinded; info = `cegou ${blinded}`; break;
      case 'aftershock': case 'beams': case 'blast': case 'rocket': case 'roller': ok = dmg > 0; info = `dano ${dmg}`; break;
      case 'concline': case 'conccone':
        // vendaval do Faro (sem atordoar): empurra, abranda e revela
        if (a.p.blind) { ok = blinded && !conc; info = `cegou ${blinded}`; }
        else if (a.p.push) { const away = Math.hypot(foe.st.x - spot.x, foe.st.z - spot.z); ok = slowed && revealed && away > 10; info = `abranda ${slowed} revela ${revealed} afastou ${away.toFixed(1)} m`; }
        else { ok = conc; info = `atordoou ${conc}`; }
        break;
      case 'lighthouse': ok = kinds.has('lighthouse') && revealed && dynOn >= 1; info = `revelou ${revealed} poste ${dynOn}`; break;
      case 'hive': ok = kinds.has('bees') && dmg > 0 && slowed && revealed; info = `enxame ${kinds.has('bees')} dano ${dmg} abranda ${slowed} revela ${revealed}`; break;
      case 'nectar': ok = kinds.has('nectar') && slowed && revealed && allyHp > 50; info = `abranda ${slowed} revela ${revealed} cura ${allyHp.toFixed(0)}`; break;
      case 'gravel': ok = kinds.has('gravel') && revealed; info = `cascalho ${kinds.has('gravel')} revelou ${revealed}`; break;
      case 'ward': ok = kinds.has('ward') && allyArmor > 20; info = `escudo do aliado ${allyArmor.toFixed(0)}`; break;
      case 'bell': ok = kinds.has('bell') && revealed && conc && dynOn >= 1; info = `revelou ${revealed} atordoou ${conc} caixa ${dynOn}`; break;
      case 'toll': ok = revealed && conc; info = `revelou ${revealed} atordoou ${conc}`; break;
      case 'spin': ok = dmg > 0 && conc; info = `dano ${dmg} atordoou ${conc}`; break;
      case 'roda': ok = kinds.has('roda') && revealed; info = `revelou ${revealed}`; break;
      case 'heal': ok = allyHp > 40; info = `cura ${allyHp}`; break;
      case 'revive': ok = ally.alive; info = `reviveu ${ally.alive}`; break;
      case 'trap': ok = revealed && slowed; info = `revelou ${revealed} prendeu ${slowed}`; break;
      case 'cam': case 'drone': case 'recon': case 'reveal': ok = revealed; info = `revelou ${revealed}`; break;
      case 'barrier': ok = dynOn >= 2 && kinds.has('barrier'); info = `parede ${dynOn} caixas`; break;
      case 'updraft': ok = maxY > 2; info = `subiu ${maxY.toFixed(1)} m`; break;
      case 'dash': case 'boost':
        if (a.p.ram) { ok = moved > 2 && dmg > 0 && conc; info = `andou ${moved.toFixed(1)} m dano ${dmg} atordoou ${conc}`; break; }
        ok = moved > 4; info = `andou ${moved.toFixed(1)} m`; break;
      case 'rewind': ok = me.alive; info = `voltou ${me.alive}`; break;
      case 'knives': ok = foeDied || dmg > 0; info = `dano ${dmg}`; break;
      // mecânicas dos 7 agentes do elenco de 20: cada uma tem o seu teste em test/agents20_test.mjs
      case 'decoy': case 'anchor': case 'ghost': case 'seize': case 'guided': case 'eye': case 'seekers': case 'jammer': case 'overload':
      case 'well': case 'nova': case 'divide': case 'tidewall': case 'cove': case 'wave': case 'mine': case 'alarm': case 'turret':
      case 'lockdown': case 'gravnet': case 'sensor': case 'mesh': case 'cocoon':
        ok = fs.existsSync(path.join(here, 'agents20_test.mjs')); info = 'teste próprio (agents20_test.mjs)'; break;
      default: info = 'sem teste';
    }
    check(ag.key, s, a, ok, info);
  }
}
let bad = 0;
for (const r of results) { if (!r.ok) bad++; console.log(`${r.ok ? 'OK   ' : 'FALHA'} ${r.agent.padEnd(8)} ${r.slot} ${r.name.padEnd(16)} (${r.kind}) ${r.info}`); }
console.log(bad ? `HABILIDADES: ${bad} FALHAS` : 'HABILIDADES OK');
process.exit(bad ? 1 : 0);
