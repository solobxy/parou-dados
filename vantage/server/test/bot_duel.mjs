// Duelo bot contra um alvo com comportamento de jogador: mede se os bots parecem humanos (e não aimbots).
// O alvo aparece de repente à frente do bot (10–50° fora da mira), parado ou a fazer ADAD, e não dispara.
// Mede: tempo até ao 1.º tiro, tempo até matar, % de balas que acertam e % de cabeça nos acertos.
// Uso: node test/bot_duel.mjs [ensaios] [modo: unrated|practice]   (sai com erro se os valores fugirem dos alvos)
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';
import { BTN } from '../sim.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), map = J(cfg.map), agents = J('agents.json').list;
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const N = +(process.argv[2] || 120), MODE = process.argv[3] || 'unrated';
const T = cfg.tick, DEG = Math.PI / 180;
const VANDAL = wj.list.find(w => w.ref === 'Vandal').id;
const conn = () => ({ json: () => {}, realtime: () => {} });

function findOpen(world) {
  const [x0, z0, x1, z1] = map.meta.bounds, out = [];
  for (let gx = x0 + 4; gx < x1 - 4; gx += 2) for (let gz = z0 + 4; gz < z1 - 4; gz += 2) {
    for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      if (world.blocked(gx, 0.01, gz, 0.4, 1.8)) continue;
      let ok = true;
      for (let s = 0; s <= 24 && ok; s += 1) for (const o of [-4, -2, 0, 2, 4]) {
        const x = gx + dx * s - dz * o, z = gz + dz * s + dx * o;
        if (world.blocked(x, 0.01, z, 0.35, 1.8)) ok = false;
        else if (Math.abs(1.0 - world.ray(x, 1.0, z, 0, -1, 0, 3)) > 0.05) ok = false;
      }
      if (ok) out.push({ x: gx, z: gz, dx, dz });
    }
  }
  if (!out.length) throw new Error('sem sítio aberto');
  return out;
}
const world0 = new World(map), spots = findOpen(world0);
const pct = (a, q) => { const s = [...a].sort((x, y) => x - y); return s.length ? s[Math.min(s.length - 1, Math.floor(q * s.length))] : NaN; };

function trial(dist, strafe) {
  const world = new World(map);
  const m = new Match({ id: 'duel', world, nav: new Nav(world), cfg, weapons, agents, mode: MODE, penTable: wj.pen });
  const bp = m.addPlayer({ name: 'Bot', bot: true, team: 0 });
  const tp = m.addPlayer({ name: 'Alvo', conn: conn(), team: 1 });
  for (const p of [bp, tp]) { p.locked = true; p.agent = agents[0].key; }
  m.startRound(); m.phase = PH.LIVE; m.phaseEnd = m.tick + T * 100; m.liveSince = m.tick;
  if (m.spike) m.spike.state = 'carried';
  const sp = spots[Math.floor(Math.random() * spots.length)];
  const fwd = Math.atan2(-sp.dx, -sp.dz);
  // bot parado a segurar o ângulo, a olhar 10–50° ao lado de onde o alvo vai aparecer
  const off = (10 + Math.random() * 40) * DEG * (Math.random() < 0.5 ? -1 : 1);
  Object.assign(bp.st, { x: sp.x, y: 0, z: sp.z, vx: 0, vz: 0 });
  const bot = bp.bot; bot.yaw = fwd + off; bot.pitch = 0;
  bot.plan = () => ({ to: [bp.st.x, bp.st.z], why: 'hold' });
  bot.useAbilities = () => false;
  bp.st.inv = [VANDAL, 1, 0]; bp.st.ammo = [25, 12, 0]; bp.st.res = [75, 36, 0]; bp.st.slot = 0;
  bp.hp = 100; bp.armor = 50; tp.hp = 100; tp.armor = 50;
  // alvo aparece a «dist» metros, com um pouco de lado
  const lat = (Math.random() - 0.5) * 4;
  Object.assign(tp.st, { x: sp.x + sp.dx * dist - sp.dz * lat, y: 0, z: sp.z + sp.dz * dist + sp.dx * lat, vx: 0, vz: 0 });
  tp.st.inv = [VANDAL, 1, 0]; tp.st.ammo = [25, 12, 0]; tp.st.slot = 0;
  const tyaw = fwd + Math.PI;
  let shots = 0, hits = 0, head = 0, firstShot = -1, kill = -1, dir = 1, flip = 0;
  const t0 = m.tick;
  const rs = m.resolveShot.bind(m);
  m.resolveShot = (p, ev, inp) => { if (p === bp) { shots++; if (firstShot < 0) firstShot = m.tick - t0; } return rs(p, ev, inp); };
  const dmg = m.damage.bind(m);
  m.damage = (att, vic, d, zone, w) => { if (att === bp && vic === tp) { hits++; if (zone === 'head') head++; } return dmg(att, vic, d, zone, w); };
  for (let k = 0; k < T * 3 && kill < 0; k++) {
    let mx = 0;
    if (strafe) { // ADAD de quem joga: 0,25–0,6 s para cada lado, às vezes para
      if (k >= flip) { dir = Math.random() < 0.15 ? 0 : (dir === 0 ? (Math.random() < 0.5 ? 1 : -1) : -dir); flip = k + Math.round((0.25 + Math.random() * 0.35) * T); }
      mx = dir;
    }
    m.onInputs(tp, [{ tick: m.tick + 1, mx, mz: 0, yaw: tyaw, pitch: 0, btn: 0, slot: 0, lag: 0 }], m.tick);
    m.update();
    if (!tp.alive && kill < 0) kill = m.tick - t0;
  }
  return { shots, hits, head, firstShot: firstShot < 0 ? null : firstShot / T, kill: kill < 0 ? null : kill / T };
}

let bad = 0;
const lines = [];
for (const [dist, strafe] of [[10, false], [20, false], [12, true], [22, true]]) {
  const R = []; for (let i = 0; i < N; i++) R.push(trial(dist, strafe));
  const fs1 = R.map(r => r.firstShot).filter(v => v !== null), ks = R.map(r => r.kill).filter(v => v !== null);
  const shots = R.reduce((a, r) => a + r.shots, 0), hits = R.reduce((a, r) => a + r.hits, 0), head = R.reduce((a, r) => a + r.head, 0);
  const o = { dist, strafe, firstShot: pct(fs1, 0.5), firstShot10: pct(fs1, 0.1), ttk: pct(ks, 0.5), killed: ks.length / N, acc: hits / Math.max(1, shots), hs: head / Math.max(1, hits) };
  lines.push(o);
  console.log(`${String(dist).padStart(2)} m ${strafe ? 'ADAD  ' : 'parado'}  1.º tiro ${o.firstShot.toFixed(2)} s (10%: ${o.firstShot10.toFixed(2)})  mata ${o.ttk.toFixed(2)} s em ${(o.killed * 100).toFixed(0)}%  balas certas ${(o.acc * 100).toFixed(0)}%  cabeça ${(o.hs * 100).toFixed(0)}%`);
}
// alvos (jogador de telemóvel médio; no treino, mais fáceis). os bots miram ao tronco e a cabeça é a exceção (abates de cabeça ~20–30%, medidos em bots_human_test e bots_hs)
const L = MODE === 'practice'
  ? { fs: [0.55, 1.1], fs10: 0.4, hs: [0.0, 0.10], accS: [0.12, 0.75], ttkS: [1.0, 2.6] }
  : { fs: [0.42, 0.85], fs10: 0.3, hs: [0.0, 0.10], accS: [0.18, 0.75], ttkS: [0.8, 2.3] };
for (const o of lines) {
  const chk = (c, msg) => { if (!c) { bad++; console.log('  FORA DO ALVO: ' + msg); } };
  chk(o.firstShot >= L.fs[0] && o.firstShot <= L.fs[1], `${o.dist} m: 1.º tiro ${o.firstShot.toFixed(2)} s (alvo ${L.fs.join('–')})`);
  chk(o.firstShot10 >= L.fs10, `${o.dist} m: 10% mais rápidos ${o.firstShot10.toFixed(2)} s (mínimo ${L.fs10})`);
  chk(o.hs >= L.hs[0] && o.hs <= L.hs[1], `${o.dist} m: cabeça ${(o.hs * 100).toFixed(0)}% (alvo ${L.hs.map(v => v * 100).join('–')}%)`);
  if (o.strafe) {
    chk(o.acc >= L.accS[0] && o.acc <= L.accS[1], `${o.dist} m ADAD: balas certas ${(o.acc * 100).toFixed(0)}%`);
    chk(o.ttk >= L.ttkS[0] && o.ttk <= L.ttkS[1], `${o.dist} m ADAD: mata em ${o.ttk.toFixed(2)} s (alvo ${L.ttkS.join('–')})`);
  }
}
console.log(bad ? `BOTS: ${bad} valores fora do alvo` : 'BOTS HUMANOS OK');
process.exit(bad ? 1 : 0);
