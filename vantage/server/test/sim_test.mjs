// Testes da simulação: tempos de aceleração/paragem, paredes, degraus, saltos, agachar, armas.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { newState, step, BTN, spreadDeg } from '../sim.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const data = p => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', p), 'utf8'));
const cfg = data('config.json'), map = data('map_verge.json');
const weapons = []; for (const w of data('weapons.json').list) weapons[w.id] = w;
const K = k => weapons.find(w => w && w.key === k).id;
const world = new World(map);
const T = cfg.tick;
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

function spawn(x, z, inv = [K('vanguard'), 1, 0]) {
  const st = newState(); st.x = x; st.z = z; st.y = 0; st.ground = true;
  st.inv = inv.slice(); st.slot = 0; st.ammo = [25, 12, 0]; st.res = [50, 36, 0];
  return st;
}
const ctx = { world, cfg, weapons, seed: 1234, pid: 1, events: [] };
const inp = (o = {}) => ({ mx: 0, mz: 0, yaw: 0, pitch: 0, btn: 0, slot: 0, ...o });
const run = (st, n, i) => { for (let k = 0; k < n; k++) step(st, i, ctx); };
const spd = st => Math.hypot(st.vx, st.vz);

// 1) aceleração em mid (aberto)
{
  const st = spawn(0, 8); let t = 0;
  const VS = weapons[K('vanguard')].speed;
  while (spd(st) < VS * 0.98 && t < T) { step(st, inp({ mx: 1 }), ctx); t++; }
  ok(t / T < 0.16, `acelerar até 98% da velocidade: ${(t / T * 1000).toFixed(0)} ms`);
  const vt = JSON.parse(JSON.stringify(st)); run(vt, T / 2, inp({ mx: 1 })); const vmax = spd(vt);
  // largar: até à zona morta (27.5%)
  const dz = 0.275 * VS; let a = 0; const s2 = JSON.parse(JSON.stringify(st));
  while (spd(st) > dz) { step(st, inp(), ctx); a++; }
  ok(a / T > 0.08 && a / T < 0.13, `parar (largar) até precisão: ${(a / T * 1000).toFixed(0)} ms (ref. Valorant 110 ms)`);
  let b = 0; while (spd(s2) > dz) { step(s2, inp({ mx: -1 }), ctx); b++; }
  ok(b < a, `counter-strafe é mais rápido: ${(b / T * 1000).toFixed(0)} ms`);
  ok(Math.abs(vmax - VS) < 0.05, `velocidade máxima com rifle ${vmax.toFixed(3)} m/s`);
}
// 2) parede: correr contra a parede oeste de mid (x = -9)
{
  const st = spawn(-7, -6); run(st, T, inp({ mx: -1 }));
  ok(Math.abs(st.x - (-9 + 0.33)) < 1e-3, `encosta à parede x=${st.x.toFixed(4)}`);
}
// 3) degraus: escada de heaven em A (sobe para oeste a partir de x=-25.6 até -31, z -27..-24)
{
  const st = spawn(-24.5, -25.5); st.slot = 1;
  const yaw = Math.PI / 2; // olhar para oeste (-X)
  run(st, Math.round(T * 2.0), inp({ mz: 1, yaw }));
  ok(st.y > 2.5, `subiu a escada até y=${st.y.toFixed(2)} (x=${st.x.toFixed(2)})`);
  run(st, Math.round(T * 2.5), inp({ mz: 1, yaw: -Math.PI / 2 }));
  ok(st.y < 0.01 && st.ground, `desceu a escada até y=${st.y.toFixed(2)} (x=${st.x.toFixed(2)})`);
}
// 4) salto: altura e caixa de 1 m
{
  const st = spawn(0, 10); let maxY = 0;
  step(st, inp({ btn: BTN.JUMP }), ctx);
  for (let k = 0; k < T; k++) { step(st, inp(), ctx); maxY = Math.max(maxY, st.y); }
  ok(maxY > 0.9 && maxY < 1.05, `altura do salto ${maxY.toFixed(3)} m`);
  // crouch-jump permite subir 1.2 m? (muro baixo de mid bottom: 1.2 m)
  const s2 = spawn(-1.0, 11); let top = 0, jk = -1;
  for (let k = 0; k < T * 2; k++) {
    if (jk < 0 && s2.x <= -4.4) jk = k;
    const b = (jk === k ? BTN.JUMP : 0) | (jk >= 0 && k > jk + 6 && k < jk + 70 ? BTN.CROUCH : 0);
    step(s2, inp({ mx: -1, btn: b }), ctx); top = Math.max(top, s2.y);
  }
  ok(Math.abs(s2.y - 1.2) < 0.01 && s2.ground && s2.x < -6, `crouch-jump para o muro de 1.2 m: y=${s2.y.toFixed(2)} x=${s2.x.toFixed(2)} (pico ${top.toFixed(2)})`);
  const s3 = spawn(-1.0, 11); let j3 = -1;
  for (let k = 0; k < T * 2; k++) { if (j3 < 0 && s3.x <= -4.4) j3 = k; step(s3, inp({ mx: -1, btn: (j3 === k ? BTN.JUMP : 0) }), ctx); }
  ok(s3.y < 0.01 && s3.x > -6, `sem agachar não sobe o muro: y=${s3.y.toFixed(2)} x=${s3.x.toFixed(2)}`);
}
// 5) dispersão: parado vs. a correr; primeiro tiro preciso
{
  const st = spawn(0, 8);
  const sStill = spreadDeg(st, weapons[K('vanguard')], cfg.move);
  run(st, T / 2, inp({ mx: 1 }));
  const sRun = spreadDeg(st, weapons[K('vanguard')], cfg.move);
  ok(sStill === 0.25 && sRun > 4, `dispersão parado ${sStill}° / a correr ${sRun.toFixed(2)}°`);
}
// 6) cadência da Vanguard: 9.75 tiros/s
{
  const st = spawn(0, 8); ctx.events = [];
  run(st, T, inp({ btn: BTN.FIRE }));
  const shots = ctx.events.filter(e => e.type === 'shot').length;
  ok(shots === 10, `tiros num segundo com a Vanguard: ${shots}`);
  ok(st.ammo[0] === 15, `munição ${st.ammo[0]}/25`);
  ctx.events = [];
  run(st, Math.round(T * 0.6), inp());
  ok(st.spray === 0, `recuo recupera em 0.6 s (spray=${st.spray})`);
}
// 6b) farol de estímulo: +15% de cadência (2 s a disparar, com balas que cheguem)
{
  const count = mul => {
    const st = spawn(0, 8); st.ammo = [500, 12, 0]; ctx.events = [];
    for (let k = 0; k < T * 2; k++) { st.slowT = 10; st.slowMul = mul; step(st, inp({ btn: BTN.FIRE }), ctx); }
    return ctx.events.filter(e => e.type === 'shot').length;
  };
  const a = count(1), b = count(Math.fround(1.1));
  ok(b >= Math.floor(a * 1.13) && b <= Math.ceil(a * 1.17), `farol: ${a} tiros sem, ${b} com (+${((b / a - 1) * 100).toFixed(0)}%)`);
  ctx.events = [];
}
// 7) recarregar e trocar
{
  const st = spawn(0, 8); st.ammo[0] = 3;
  step(st, inp({ btn: BTN.RELOAD }), ctx);
  ok(st.reloadT > 0, 'começou a recarregar');
  run(st, Math.round(T * 2.6), inp());
  ok(st.ammo[0] === 25 && st.res[0] === 28, `recarregou ${st.ammo[0]} / reserva ${st.res[0]}`);
  step(st, inp({ slot: 2 }), ctx);
  ok(st.slot === 1 && st.equipT > 0, 'trocou para a pistola');
}
// 8) determinismo: duas corridas iguais dão o mesmo
{
  const a = spawn(-35.5, 16), b = spawn(-35.5, 16);
  const seq = []; let s = 7;
  for (let k = 0; k < 2000; k++) { s = (s * 1103515245 + 12345) & 0x7fffffff; seq.push(inp({ mx: ((s >> 3) % 3) - 1, mz: ((s >> 7) % 3) - 1, yaw: (s % 6283) / 1000, btn: (s >> 11) & (BTN.JUMP | BTN.CROUCH | BTN.FIRE) })); }
  let inside = 0;
  for (const i of seq) { step(a, i, ctx); step(b, i, ctx); if (world.blocked(a.x, a.y, a.z, 0.33 - 0.01, a.crouch ? 1.3 : 1.8)) inside++; }
  ok(a.x === b.x && a.z === b.z && a.y === b.y, `determinista: (${a.x.toFixed(3)}, ${a.y.toFixed(3)}, ${a.z.toFixed(3)})`);
  ok(inside === 0, `nunca fica dentro de paredes (${inside} ticks dentro)`);
}
console.log(fails ? `${fails} falhas` : 'tudo OK');
process.exit(fails ? 1 : 0);
