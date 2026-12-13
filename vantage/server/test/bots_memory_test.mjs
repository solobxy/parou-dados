// Memória da última posição conhecida dos bots: ouvem tiros, levam dano ou perdem o inimigo de vista e ficam alerta
// (4–8 s) para um sítio aproximado, sem nunca saberem onde o inimigo está agora.
// 1) tiro ouvido (parede pelo meio): alerta com erro, avança (atacante agressivo) ou segura o ângulo (defensor calmo)
// 2) o inimigo muda de sítio em silêncio: o bot continua no sítio antigo (não segue a posição viva)
// 3) sem novos sons, desiste ao fim de 8 s (+ margem) e volta ao plano
// 4) dano de um inimigo que não vê também abre alerta; tiro fora do alcance (mais de 40 m) não
// 5) perder de vista um inimigo com quem lutava deixa um alerta onde ele desapareceu
// Uso: node test/bots_memory_test.mjs [ensaios=12]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), agents = J('agents.json').list;
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const T = cfg.tick, DEG = Math.PI / 180;
const N = +(process.argv[2] || 12);
const VANDAL = wj.list.find(w => w.ref === 'Vandal').id;
const conn = () => ({ json: () => {}, realtime: () => {} });
let fails = 0;
const ok = (c, msg) => { console.log((c ? 'ok   ' : 'FALHA') + ' ' + msg); if (!c) fails++; };
const wrap = a => { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; };
const map0 = J(cfg.map), world0 = new World(map0), nav0 = new Nav(world0);
const [x0, z0, x1, z1] = map0.meta.bounds;
const flat = (x, z) => nav0.walk(nav0.gx(x), nav0.gz(z)) && Math.abs(nav0.h(nav0.gx(x), nav0.gz(z))) < 0.05 && !world0.blocked(x, 0.01, z, 0.4, 1.8);
const hidden = (ax, az, bx, bz) => [0.6, 1.1, 1.62].every(h1 => [0.6, 1.1, 1.62].every(h2 => !world0.clear(ax, h1, az, bx, h2, bz)));

// par de sítios a 10–20 m com uma parede pelo meio
function pair(dmin = 10, dmax = 20) {
  for (let k = 0; k < 40000; k++) {
    const ax = x0 + Math.random() * (x1 - x0), az = z0 + Math.random() * (z1 - z0), a = Math.random() * 2 * Math.PI, d = dmin + Math.random() * (dmax - dmin);
    const bx = ax + Math.cos(a) * d, bz = az + Math.sin(a) * d;
    if (!flat(ax, az) || !flat(bx, bz) || !hidden(ax, az, bx, bz)) continue;
    // o caminho a pé existe (para o bot poder avançar)
    if (!nav0.path(ax, az, bx, bz, 0)) continue;
    return { ax, az, bx, bz };
  }
  return null;
}
// ponto longe de (x, z) e escondido dele (para o inimigo «desaparecer»)
function farHidden(x, z, dmin) {
  let best = null;
  for (let k = 0; k < 6000; k++) {
    const bx = x0 + Math.random() * (x1 - x0), bz = z0 + Math.random() * (z1 - z0), d = Math.hypot(bx - x, bz - z);
    if (d < dmin || !flat(bx, bz) || !hidden(x, z, bx, bz)) continue;
    if (!best || d > best.d) best = { x: bx, z: bz, d };
  }
  return best;
}

function scene({ atk, aggro, at, to }) {
  const m = new Match({ id: 'mem', world: world0, nav: nav0, cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
  const bp = m.addPlayer({ name: 'Bot', bot: true, team: atk ? m.atk : 1 - m.atk });
  const tp = m.addPlayer({ name: 'Alvo', conn: conn(), team: atk ? 1 - m.atk : m.atk });
  for (const p of [bp, tp]) { p.locked = true; p.agent = agents[0].key; }
  m.startRound(); m.phase = PH.LIVE; m.phaseEnd = m.tick + T * 200; m.liveSince = m.tick;
  if (m.spike) m.spike.state = 'carried';
  Object.assign(bp.st, { x: at.x, y: 0, z: at.z, vx: 0, vz: 0 });
  Object.assign(tp.st, { x: to.x, y: 0, z: to.z, vx: 0, vz: 0 });
  const bot = bp.bot; bot.P.aggro = aggro; bot.P.sniper = false; bot.useAbilities = () => false;
  bot.yaw = Math.atan2(-(at.x - to.x), -(at.z - to.z));   // de costas para o som
  const plan0 = bot.plan.bind(bot);
  bot.plan = () => ({ to: [at.x, at.z, 0], why: 'hold', look: [at.x - 10, at.z], threats: [] });
  bp.st.inv = [VANDAL, 1, 0]; bp.st.ammo = [25, 12, 0]; bp.st.res = [75, 36, 0]; bp.st.slot = 0;
  tp.st.inv = [VANDAL, 1, 0]; tp.st.ammo = [25, 12, 0]; tp.st.slot = 0;
  bp.hp = 100; bp.armor = 0; tp.hp = 1e6; tp.armor = 0;
  const run = secs => { for (let k = 0; k < T * secs; k++) { m.onInputs(tp, [{ tick: m.tick + 1, mx: 0, mz: 0, yaw: 0, pitch: 0, btn: 0, slot: 0, lag: 0 }], m.tick); m.update(); } };
  return { m, bp, tp, bot, run };
}

// ---------- 1 + 2 + 3) tiro ouvido: avança / segura; não segue a posição viva; desiste ----------
{
  let n = 0, pushed = 0, held = 0, errs = [], stayed = 0, gaveUp = 0, trk = 0, tried = 0, aimed = 0;
  for (let i = 0; i < N * 2 && n < N; i++) {
    const pr = pair(); if (!pr) break;
    const far = farHidden(pr.bx, pr.bz, 30); if (!far) continue;
    const push = n % 2 === 0;                                  // metade: atacante agressivo; metade: defensor calmo
    const sc = scene({ atk: push, aggro: push ? 1 : 0, at: { x: pr.ax, z: pr.az }, to: { x: pr.bx, z: pr.bz } });
    sc.run(0.5);
    if (push) { sc.bot.alert = null; }
    sc.m.botsHear(sc.tp, 45);                                  // o inimigo dispara em (bx, bz)
    sc.run(0.3);
    const A = sc.bot.alert;
    if (!A) continue;
    if (push && sc.bot.alert.pref !== 'push') continue;       // papel de lurk: não conta para este ensaio
    n++;
    const e = Math.hypot(A.x - pr.bx, A.z - pr.bz); errs.push(e);
    const spot = { x: A.x, z: A.z };
    // o inimigo vai-se embora em silêncio
    Object.assign(sc.tp.st, { x: far.x, z: far.z, vx: 0, vz: 0 });
    sc.run(2.2);
    const B = sc.bot.alert;
    if (B) {
      tried++;
      if (Math.hypot(B.x - spot.x, B.z - spot.z) < 1e-6 && Math.hypot(B.x - far.x, B.z - far.z) > 20) stayed++;
      const tk = sc.bot.task;
      if (push) {
        if (tk && tk.why === 'alert') { pushed++; if (Math.hypot(tk.to[0] - spot.x, tk.to[1] - spot.z) < 4 && Math.hypot(tk.to[0] - far.x, tk.to[1] - far.z) > 20) trk++; }
      } else {
        held++;
        const yawTo = Math.atan2(-(spot.x - sc.bp.st.x), -(spot.z - sc.bp.st.z));
        if (!tk || tk.why !== 'alert') { if (Math.abs(wrap(yawTo - sc.bot.yaw)) < 70 * DEG) aimed++; }
      }
    }
    sc.run(8.5);                                               // 3) passou o prazo máximo
    if (!sc.bot.alert && !(sc.bot.task && sc.bot.task.why === 'alert')) gaveUp++;
  }
  const mean = errs.reduce((a, b) => a + b, 0) / Math.max(1, errs.length);
  console.log('tiros ouvidos: ' + n + ' ensaios; erro médio da posição ' + mean.toFixed(1) + ' m; avançaram ' + pushed + ', seguraram ' + held);
  ok(n >= Math.min(8, N), 'há ensaios suficientes (' + n + ')');
  ok(errs.length > 0 && errs.every(e => e < 12), 'a posição lembrada é aproximada (todas a menos de 12 m do tiro)');
  ok(errs.some(e => e > 0.2), 'e não é exata (há erro)');
  ok(pushed >= Math.floor(n / 2) * 0.7, 'o atacante agressivo avança para o sítio do tiro (' + pushed + '/' + Math.ceil(n / 2) + ')');
  ok(trk === pushed, 'o destino do avanço é o sítio lembrado (±4 m), nunca onde o inimigo está agora (' + trk + '/' + pushed + ')');
  ok(stayed === tried, 'o alerta não segue o inimigo depois de ele mudar de sítio (' + stayed + '/' + tried + ')');
  ok(held >= Math.floor(n / 2) * 0.7, 'o defensor calmo segura o ângulo em vez de sair do sítio (' + held + ')');
  ok(aimed >= held * 0.7, 'e fica de mira virada para o sítio do tiro (' + aimed + '/' + held + ')');
  ok(gaveUp === n, 'sem novos sons desiste ao fim de 8 s e volta ao plano (' + gaveUp + '/' + n + ')');
}

// ---------- 4) dano de um inimigo que não vê; tiro fora do alcance ----------
{
  let ok1 = 0, n = 0, far0 = 0, nf = 0, noAlertMax = 0;
  for (let i = 0; i < N; i++) {
    const pr = pair(8, 18); if (!pr) break;
    const sc = scene({ atk: false, aggro: 0, at: { x: pr.ax, z: pr.az }, to: { x: pr.bx, z: pr.bz } });
    sc.run(0.5);
    sc.m.damage(sc.tp, sc.bp, 20, 'body', weapons[VANDAL]);
    sc.run(0.2);
    n++; if (sc.bot.alert && sc.bot.alert.kind === 'hurt' && Math.hypot(sc.bot.alert.x - pr.bx, sc.bot.alert.z - pr.bz) < 14) ok1++;
  }
  for (let i = 0; i < N; i++) {
    const pr = pair(8, 18); if (!pr) break;
    const f = farHidden(pr.ax, pr.az, 50); if (!f) continue;
    const sc = scene({ atk: false, aggro: 0, at: { x: pr.ax, z: pr.az }, to: { x: f.x, z: f.z } });
    sc.run(0.5);
    sc.bot.hear(sc.tp, 200);                                   // mesmo que o som chegasse, mais de 40 m não faz o bot reagir
    sc.run(0.2);
    nf++; if (!sc.bot.alert) far0++;
  }
  ok(n > 0 && ok1 === n, 'levar dano de um inimigo que não vê abre alerta perto de onde ele estava (' + ok1 + '/' + n + ')');
  ok(nf > 0 && far0 === nf, 'tiro a mais de 40 m não abre alerta (' + far0 + '/' + nf + ')');
}

// ---------- 5) perder de vista o inimigo com quem lutava ----------
{
  // sítio aberto: o bot e o alvo a 14 m, depois o alvo «desaparece» (esquina)
  let n = 0, good = 0, notLive = 0;
  const opens = [];
  for (let k = 0; k < 20000 && opens.length < N * 3; k++) {
    const gx = x0 + 4 + Math.random() * (x1 - x0 - 8), gz = z0 + 4 + Math.random() * (z1 - z0 - 8), a = Math.random() * 2 * Math.PI;
    if (!flat(gx, gz)) continue;
    const bx = gx - Math.sin(a) * 14, bz = gz - Math.cos(a) * 14;
    if (!flat(bx, bz) || !world0.clear(gx, 1.62, gz, bx, 1.4, bz)) continue;
    opens.push({ ax: gx, az: gz, bx, bz, yaw: a });
  }
  for (const pr of opens) {
    if (n >= N) break;
    const far = farHidden(pr.ax, pr.az, 30); if (!far) continue;
    const sc = scene({ atk: false, aggro: 0, at: { x: pr.ax, z: pr.az }, to: { x: pr.bx, z: pr.bz } });
    sc.bot.yaw = pr.yaw; sc.run(1.5);
    if (!sc.bot.target || !sc.bot.vis.has(sc.tp.pid)) continue;   // não o viu: ensaio inválido
    n++;
    Object.assign(sc.tp.st, { x: far.x, z: far.z, vx: 0, vz: 0 });
    sc.run(1.6);
    const A = sc.bot.alert;
    if (A && A.kind === 'lost' && Math.hypot(A.x - pr.bx, A.z - pr.bz) < 3) good++;
    if (A && Math.hypot(A.x - far.x, A.z - far.z) > 20) notLive++;
  }
  ok(n >= 3, 'há ensaios de luta (' + n + ')');
  ok(n > 0 && good >= n * 0.8, 'ao perder o inimigo de vista fica alerta onde ele desapareceu (' + good + '/' + n + ')');
  ok(notLive >= good, 'e não onde ele está agora');
}

console.log(fails ? '\n' + fails + ' falhas' : '\ntudo certo');
process.exit(fails ? 1 : 0);
