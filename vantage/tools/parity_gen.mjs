// Gera uma sequência de entradas e os estados esperados (servidor) para comparar com o cliente Godot.
import fs from 'node:fs';
import { World } from '../server/world.mjs';
import { newState, step, BTN, MV } from '../server/sim.mjs';
const d = p => JSON.parse(fs.readFileSync(new URL('../game/data/' + p, import.meta.url)));
const cfg = d('config.json'); const W = []; for (const w of d('weapons.json').list) W[w.id] = w;
const world = new World(d('map_verge.json'));
const K = k => W.find(w => w && w.key === k).id;
const out = [];
const hx = v => { const b = Buffer.alloc(8); b.writeDoubleLE(v); return b.toString('hex'); };
for (const [sx, sz, inv] of [[0, 8, [K('vanguard'), K('pulse'), 0]], [-35.5, 16, [K('bruiser'), K('verdict'), 0]], [-24.5, -25.5, [K('longbow'), K('needle'), 0]], [30, 20, [K('wasp'), K('pulse'), 0]], [0, 4, [K('titan'), K('buzz'), 0]], [5, 6, [K('mastiff'), K('jackal'), 0]]]) {
  const st = newState(); st.x = sx; st.z = sz; st.ground = true; st.inv = inv.slice(); st.slot = 0;
  st.ammo = [W[inv[0]].mag, W[inv[1]].mag, 0]; st.res = [W[inv[0]].reserve, W[inv[1]].reserve, 0];
  st.mvBtn = [BTN.AB2, BTN.AB3]; st.mvKind = [MV.UPDRAFT, MV.DASH]; st.mvN = [40, 40];
  const ctx = { world, cfg, weapons: W, seed: 987654321, pid: 3, events: [] };
  const seq = []; let s = Math.floor(sx * 1000) & 0xffff || 77;
  for (let k = 0; k < 3000; k++) {
    s = (s * 1103515245 + 12345) & 0x7fffffff;
    const q = { qmx: ((s >> 3) % 3 - 1) * 127, qmz: ((s >> 7) % 3 - 1) * 127, qyaw: (s >> 2) & 0xffff, qpitch: ((s >> 5) % 20000) - 10000,
      btn: ((s >> 11) & (BTN.JUMP | BTN.CROUCH | BTN.FIRE | BTN.WALK | BTN.RELOAD | BTN.ALT)) | ((k % 97 === 5) ? BTN.AB3 : 0) | ((k % 151 === 9) ? BTN.AB2 : 0), slot: (k % 400 === 399) ? (1 + ((s >> 4) % 3)) : 0 };
    if (k % 300 === 50) { st.slowT = 200; st.slowMul = 0.6; } if (k % 300 === 200) { st.slowT = 90; st.slowMul = Math.fround(1.1); } if (k % 500 === 80) st.concT = 300;
    q.slowT = st.slowT; q.slowMul = st.slowMul; q.concT = st.concT;
    if ((k >> 7) % 2 === 0) { q.qyaw = (k * 40) & 0xffff; }
    const inp = { mx: q.qmx / 127, mz: q.qmz / 127, yaw: q.qyaw / 65536 * 2 * Math.PI, pitch: q.qpitch / 32767 * (Math.PI / 2), btn: q.btn, slot: q.slot };
    ctx.events = [];
    step(st, inp, ctx);
    const ev = ctx.events.map(e => e.dirs.map(v => v.map(hx)));
    seq.push({ q, s: [st.x, st.y, st.z, st.vx, st.vy, st.vz, st.slot, st.ammo[0], st.ammo[1], st.res[0], st.fireT, st.spray, st.shots, st.duck, st.ground ? 1 : 0, st.crouch ? 1 : 0, st.zoom, st.burst, st.spin, st.dashT, st.mvN[0], st.mvN[1], st.dashX, st.dashZ].map(hx), ev });
  }
  out.push({ start: [sx, sz, inv], seq });
}
fs.writeFileSync('/tmp/parity.json', JSON.stringify(out));
console.log('ok', out.length, 'sequências');
