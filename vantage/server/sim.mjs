// VANTAGE - simulação partilhada de um jogador (movimento + arma), passo fixo de 1/128 s.
// Corre igual no servidor (autoridade) e no cliente (previsão): game/src/core/sim.gd é a cópia exata.
// Regras: só números de 64 bits, mesma ordem de operações, estado arredondado a float32 no fim de cada passo.

const f32 = Math.fround;
export const BTN = { FIRE: 1, ALT: 2, JUMP: 4, CROUCH: 8, WALK: 16, RELOAD: 32, USE: 64, AB1: 128, AB2: 256, ULT: 512, INSPECT: 1024, DROP: 2048, AB3: 4096 };
// habilidades de movimento previstas no cliente: 1 = investida, 2 = impulso para cima, 3 = carga de salto
export const MV = { DASH: 1, UPDRAFT: 2, BOOST: 3 };
const DASH_SPEED = 26, DASH_S = 0.26, UPDRAFT_V = 9.2, BOOST_H = 10.5, BOOST_V = 7.8, CONC_MUL = 0.72, CONC_SPREAD = 3.5;
const DEG = Math.PI / 180;

export function newState() {
  return {
    x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, ground: false, crouch: false, duck: 0, prevBtn: 0,
    jumpT: 0, landT: 0, tagT: 0, tagMul: 1, canUse: false, lock: false,
    slot: 1, inv: [-1, 1, 0], ammo: [0, 12, 0], res: [0, 36, 0],
    equipT: 0, reloadT: 0, fireT: 0, spray: 0, zoom: 0, burst: 0, spin: 0, shots: 0,
    mvBtn: [0, 0], mvKind: [0, 0], mvN: [0, 0], dashT: 0, dashX: 0, dashZ: 0, slowT: 0, slowMul: 1, concT: 0,
  };
}

export function copyState(a, b = newState()) {
  for (const k in a) b[k] = Array.isArray(a[k]) ? a[k].slice() : a[k];
  return b;
}

export function eyeH(st, C) { return C.eyeStand + (C.eyeCrouch - C.eyeStand) * st.duck; }
export function bodyH(st, C) { return st.crouch ? C.crouchH : C.standH; }

// gerador determinístico (xorshift32) para a dispersão: igual no cliente e no servidor
export function rng(seed, pid, shot) {
  let x = ((seed ^ (pid * 73856093) ^ (shot * 19349663)) >>> 0) || 0x9E3779B9;
  const next = () => { x ^= x << 13; x >>>= 0; x ^= x >>> 17; x ^= x << 5; x >>>= 0; return x / 4294967296; };
  next(); next(); next();
  return next;
}

// dispersão atual (graus) da arma, a partir do estado
export function spreadDeg(st, w, C) {
  const sp0 = w.spread;
  // modo de pontaria / alternativo: o bloco ads/alt pode substituir walk/run/air/crouchMul/acumulação (curve, sprayPerShot,
  // sprayMax, accurateShots); o que não tiver herda do disparo principal (spread table da wiki: valores por modo)
  const z = st.zoom > 0 ? (w.ads || w.alt || null) : null;
  const sp = z ? {
    base: z.spread, walk: z.walk ?? sp0.walk, run: z.run ?? sp0.run, air: z.air ?? sp0.air, crouchMul: z.crouchMul ?? sp0.crouchMul,
    sprayPerShot: z.sprayPerShot ?? sp0.sprayPerShot, sprayMax: z.sprayMax ?? sp0.sprayMax, accurateShots: z.accurateShots ?? sp0.accurateShots,
    curve: z.curve ?? (z.sprayPerShot !== undefined || z.sprayMax !== undefined ? undefined : sp0.curve),
  } : sp0;
  const base = sp.base;
  const maxS = w.speed * (st.zoom > 0 && w.ads ? w.ads.speedMul : 1);
  const speed = Math.sqrt(st.vx * st.vx + st.vz * st.vz);
  const dz = C.deadzone * maxS, walkS = maxS * C.walkMul;
  let s;
  if (!st.ground) s = sp.air;
  else if (speed <= dz) s = base * (st.crouch ? sp.crouchMul : 1);
  else if (speed <= walkS) s = base + (sp.walk - base) * Math.min(1, (speed - dz) / Math.max(1e-6, walkS - dz));
  else s = sp.walk + (sp.run - sp.walk) * Math.min(1, (speed - walkS) / Math.max(1e-6, maxS - walkS));
  // aterragem: +7° durante 0,225 s (Valorant v1.09), somado
  if (st.landT > 0 && st.ground) s += C.landSpread;
  if (st.concT > 0) s += CONC_SPREAD;
  const n = Math.floor(st.spray);
  if (sp.curve) s += sp.curve[Math.min(n, sp.curve.length - 1)];
  else if (n >= sp.accurateShots) {
    // sprayPerShot negativo (Ares): a dispersão aperta até sprayMax (negativo)
    const add = sp.sprayPerShot * (n - sp.accurateShots + 1);
    s += add < 0 ? Math.max(sp.sprayMax, add) : Math.min(sp.sprayMax, add);
  }
  return s;
}

// recuo (graus) do tiro número n da rajada: sobe até ao máximo; depois das balas protegidas (sideStart) vai para o lado.
// Com yawSwitchS (Vandal, Phantom, Spectre) a deriva lateral troca de sentido ao acaso (yawFlip por bala, no máximo uma
// vez por yawSwitchS), com sorteio determinístico (seed, pid, início da rajada) para cliente e servidor darem igual;
// sem yawSwitchS fica a oscilação fixa. Com st/ctx aplica os multiplicadores do Valorant: a correr ou no ar (runMul),
// agachado parado (crouchPitch/crouchYaw) e em ADS (cfg.move.adsRecoilMul, «slight recoil reduction»).
export function recoilDeg(w, n, st = null, ctx = null) {
  const r = w.recoil;
  let up = Math.min(r.climbMax, r.climb * n);
  let side = 0;
  if (n >= r.sideStart) {
    if (r.yawSwitchS && st && ctx) {
      const rnd = rng(ctx.seed ^ 0x2545F491, ctx.pid, st.shots - n);
      const step = r.sideAmp * r.sideFreq, win = r.yawSwitchS * w.rps;
      let dir = rnd() < 0.5 ? -1 : 1, since = 0;
      for (let j = r.sideStart; j <= n; j++) {
        if (j > r.sideStart && since >= win && rnd() < r.yawFlip) { dir = -dir; since = 0; }
        since += 1;
        side = Math.max(-r.sideAmp, Math.min(r.sideAmp, side + dir * step));
      }
    } else side = r.sideAmp * Math.sin((n - r.sideStart + 1) * r.sideFreq);
  }
  if (st && ctx) {
    const C = ctx.cfg.move;
    const maxS = w.speed * (st.zoom > 0 && w.ads ? w.ads.speedMul : 1);
    const v2 = st.vx * st.vx + st.vz * st.vz, walkS = maxS * C.walkMul, dz = maxS * C.deadzone;
    if (r.runMul && (!st.ground || v2 > walkS * walkS)) { up *= r.runMul; side *= r.runYawMul || 1; }
    else if (st.crouch && st.ground && v2 <= dz * dz) { up *= r.crouchPitch || 1; side *= r.crouchYaw || 1; }
    if (st.zoom > 0 && w.ads) { up *= C.adsRecoilMul; side *= C.adsRecoilMul; }
  }
  return [up, side];
}

function overlapsAt(world, x, y, z, R, h, i) {
  const b = world.b, o = i * 6, E = 1e-4;
  return x + R > b[o] + E && x - R < b[o + 3] - E && z + R > b[o + 2] + E && z - R < b[o + 5] - E && y + h > b[o + 1] + E && y < b[o + 4] - E;
}

// move num eixo horizontal (0 = x, 2 = z) com subida de degraus
function moveH(st, axis, d, world, C, h) {
  if (d === 0) return;
  const R = C.radius;
  let nx = st.x, nz = st.z;
  if (axis === 0) nx += d; else nz += d;
  const l = world.near(Math.min(st.x, nx) - R, Math.min(st.z, nz) - R, Math.max(st.x, nx) + R, Math.max(st.z, nz) + R).slice();
  let blocked = false, top = -1e9;
  for (const i of l) if (overlapsAt(world, nx, st.y, nz, R, h, i)) { blocked = true; const t = world.b[i * 6 + 4]; if (t > top) top = t; }
  if (!blocked) { st.x = nx; st.z = nz; return; }
  // degrau: só no chão, se a altura a subir cabe no passo e há espaço por cima
  if (st.ground && top - st.y <= C.step && top > st.y) {
    let free = true;
    for (const i of l) if (overlapsAt(world, nx, top, nz, R, h, i)) { free = false; break; }
    if (free) { st.x = nx; st.z = nz; st.y = top; return; }
  }
  // encosta à parede (só às caixas que estão à frente, não às que já tocava)
  const b = world.b;
  if (axis === 0) {
    let lim = nx;
    for (const i of l) {
      if (!overlapsAt(world, nx, st.y, nz, R, h, i)) continue;
      const o = i * 6;
      if (d > 0 && b[o] >= st.x + R - 1e-3) lim = Math.min(lim, b[o] - R);
      else if (d < 0 && b[o + 3] <= st.x - R + 1e-3) lim = Math.max(lim, b[o + 3] + R);
    }
    st.x = d > 0 ? Math.max(st.x, Math.min(lim, nx)) : Math.min(st.x, Math.max(lim, nx));
    if (st.x !== nx) st.vx = 0;
  } else {
    let lim = nz;
    for (const i of l) {
      if (!overlapsAt(world, nx, st.y, nz, R, h, i)) continue;
      const o = i * 6;
      if (d > 0 && b[o + 2] >= st.z + R - 1e-3) lim = Math.min(lim, b[o + 2] - R);
      else if (d < 0 && b[o + 5] <= st.z - R + 1e-3) lim = Math.max(lim, b[o + 5] + R);
    }
    st.z = d > 0 ? Math.max(st.z, Math.min(lim, nz)) : Math.min(st.z, Math.max(lim, nz));
    if (st.z !== nz) st.vz = 0;
  }
}

function moveV(st, d, world, C, h) {
  const R = C.radius;
  const ny = st.y + d;
  const l = world.near(st.x - R, st.z - R, st.x + R, st.z + R);
  const b = world.b;
  if (d < 0) {
    let floor = -1e9;
    for (const i of l) if (overlapsAt(world, st.x, ny, st.z, R, h, i) && b[i * 6 + 4] <= st.y + 1e-3) floor = Math.max(floor, b[i * 6 + 4]);
    if (floor > -1e9) { st.y = floor; st.vy = 0; st.ground = true; return; }
    st.y = ny; st.ground = false;
  } else if (d > 0) {
    let ceil = 1e9;
    for (const i of l) if (overlapsAt(world, st.x, ny, st.z, R, h, i) && b[i * 6 + 1] >= st.y + h - 1e-3) ceil = Math.min(ceil, b[i * 6 + 1]);
    if (ceil < 1e9) { st.y = ceil - h; st.vy = 0; } else st.y = ny;
    st.ground = false;
  }
}

// chão logo abaixo (até 'down' metros)? devolve a altura ou null
function floorBelow(st, world, C, h, down) {
  const R = C.radius, b = world.b;
  const l = world.near(st.x - R, st.z - R, st.x + R, st.z + R);
  let best = null;
  for (const i of l) {
    const o = i * 6, t = b[o + 4];
    if (t > st.y + 1e-3 || t < st.y - down) continue;
    if (st.x + R > b[o] + 1e-4 && st.x - R < b[o + 3] - 1e-4 && st.z + R > b[o + 2] + 1e-4 && st.z - R < b[o + 5] - 1e-4) if (best === null || t > best) best = t;
  }
  return best;
}

// um passo de simulação. inp = { mx, mz, yaw, pitch, btn, slot } já desquantizado.
// ctx = { world, cfg, weapons, seed, pid, confine, events }
export function step(st, inp, ctx) {
  const C = ctx.cfg.move, T = ctx.cfg.tick, dt = 1 / T, world = ctx.world;
  const btn = inp.btn, pressed = btn & ~st.prevBtn;
  const w = ctx.weapons[st.inv[st.slot]] || ctx.weapons[0];
  const wasGround = st.ground;

  // --- agachar (no ar encolhe as pernas: a cabeça fica no sítio) ---
  const diff = C.standH - C.crouchH;
  if ((btn & BTN.CROUCH) && !st.crouch) {
    st.crouch = true;
    if (!st.ground) st.y += diff;
  } else if (!(btn & BTN.CROUCH) && st.crouch) {
    if (st.ground) { if (!world.blocked(st.x, st.y, st.z, C.radius, C.standH)) st.crouch = false; }
    else if (!world.blocked(st.x, st.y - diff, st.z, C.radius, C.standH)) { st.y -= diff; st.crouch = false; }
    else if (!world.blocked(st.x, st.y, st.z, C.radius, C.standH)) st.crouch = false;
  }
  const dTarget = st.crouch ? 1 : 0, dRate = dt / 0.12;
  if (st.duck < dTarget) st.duck = Math.min(dTarget, st.duck + dRate); else if (st.duck > dTarget) st.duck = Math.max(dTarget, st.duck - dRate);
  const h = bodyH(st, C);

  // --- velocidade desejada ---
  st.lock = st.canUse && (btn & BTN.USE) !== 0;
  let mx = inp.mx, mz = inp.mz;
  const ml = Math.sqrt(mx * mx + mz * mz);
  let dx = 0, dz = 0;
  if (ml > 1e-3 && !st.lock) {
    mx /= ml; mz /= ml;
    const s = Math.sin(inp.yaw), c = Math.cos(inp.yaw);
    // frente = (-sin, -cos), direita = (cos, -sin)
    dx = mx * c - mz * s;
    dz = -mx * s - mz * c;
  }
  let maxS = w.speed * (st.zoom > 0 && w.ads ? w.ads.speedMul : 1);
  let mul = st.crouch ? C.crouchMul : (btn & BTN.WALK) ? C.walkMul : 1;
  if (st.tagT > 0) mul *= st.tagMul;
  if (st.slowT > 0) mul *= st.slowMul;
  if (st.concT > 0) mul *= CONC_MUL;
  const wishS = (dx !== 0 || dz !== 0) ? maxS * mul : 0;

  let jumped = false;
  // --- habilidades de movimento (investida, impulso, carga) ---
  for (let k = 0; k < 2; k++) {
    if (!(pressed & st.mvBtn[k]) || st.mvN[k] <= 0 || st.lock || st.dashT > 0) continue;
    const kind = st.mvKind[k];
    const fx = -Math.sin(inp.yaw), fz = -Math.cos(inp.yaw);
    if (kind === MV.DASH) {
      st.dashT = Math.round(DASH_S * T);
      if (dx !== 0 || dz !== 0) { st.dashX = dx; st.dashZ = dz; } else { st.dashX = fx; st.dashZ = fz; }
    } else if (kind === MV.UPDRAFT) {
      st.vy = UPDRAFT_V; st.ground = false; jumped = true;
    } else if (kind === MV.BOOST) {
      st.vx += fx * BOOST_H; st.vz += fz * BOOST_H; st.vy = BOOST_V; st.ground = false; jumped = true;
    } else continue;
    st.mvN[k]--;
  }
  if (st.ground) {
    if ((btn & BTN.JUMP) && st.jumpT === 0 && !st.lock && !st.crouch) {
      st.vy = C.jumpV; st.ground = false; jumped = true; st.jumpT = C.jumpCooldownTicks;
    }
    // atrito (estilo Quake: abaixo de stopSpeed trava linearmente)
    const sp = Math.sqrt(st.vx * st.vx + st.vz * st.vz);
    if (sp > 0) {
      const control = Math.max(sp, C.stopSpeed);
      const ns = Math.max(0, sp - control * C.friction * dt);
      st.vx *= ns / sp; st.vz *= ns / sp;
    }
    if (wishS > 0) {
      const cur = st.vx * dx + st.vz * dz, add = wishS - cur;
      if (add > 0) { const a = Math.min(C.accel * dt * wishS, add); st.vx += a * dx; st.vz += a * dz; }
    }
  } else if (wishS > 0) {
    const ws = Math.min(wishS, C.airWishCap);
    const cur = st.vx * dx + st.vz * dz, add = ws - cur;
    if (add > 0) { const a = Math.min(C.airAccel * dt * wishS, add); st.vx += a * dx; st.vz += a * dz; }
  }
  if (!st.ground) st.vy -= C.gravity * dt;
  else st.vy = Math.min(st.vy, 0) - C.gravity * dt;
  if (st.dashT > 0) {
    st.vx = st.dashX * DASH_SPEED; st.vz = st.dashZ * DASH_SPEED; if (st.vy < 0) st.vy = 0;
    st.dashT--;
    if (st.dashT === 0) { st.vx = st.dashX * maxS; st.vz = st.dashZ * maxS; }
  }

  // --- mover ---
  moveH(st, 0, st.vx * dt, world, C, h);
  moveH(st, 2, st.vz * dt, world, C, h);
  moveV(st, st.vy * dt, world, C, h);
  if (!st.ground && wasGround && !jumped && st.vy <= 0) {
    const fl = floorBelow(st, world, C, h, C.step);
    if (fl !== null) { st.y = fl; st.vy = 0; st.ground = true; }
  }
  if (ctx.confine) {
    const [x0, z0, x1, z1] = ctx.confine, R = C.radius;
    if (st.x < x0 + R) { st.x = x0 + R; st.vx = 0; } else if (st.x > x1 - R) { st.x = x1 - R; st.vx = 0; }
    if (st.z < z0 + R) { st.z = z0 + R; st.vz = 0; } else if (st.z > z1 - R) { st.z = z1 - R; st.vz = 0; }
  }
  if (st.ground && !wasGround) { st.landT = C.landPenaltyTicks; st.jumpT = C.jumpCooldownTicks; }
  else if (st.landT > 0) st.landT--;
  if (st.ground && st.jumpT > 0 && !jumped) st.jumpT--;
  if (st.tagT > 0) { st.tagT--; if (st.tagT === 0) st.tagMul = 1; }
  if (st.slowT > 0) { st.slowT--; if (st.slowT === 0) st.slowMul = 1; }
  if (st.concT > 0) st.concT--;

  stepWeapon(st, inp, ctx, pressed);

  st.prevBtn = btn;
  st.x = f32(st.x); st.y = f32(st.y); st.z = f32(st.z);
  st.vx = f32(st.vx); st.vy = f32(st.vy); st.vz = f32(st.vz);
  st.duck = f32(st.duck); st.fireT = f32(st.fireT); st.spray = f32(st.spray); st.spin = f32(st.spin);
  st.dashX = f32(st.dashX); st.dashZ = f32(st.dashZ);
}

function stepWeapon(st, inp, ctx, pressed) {
  const T = ctx.cfg.tick, C = ctx.cfg.move, W = ctx.weapons;
  // trocar de arma
  if (inp.slot >= 1 && inp.slot <= 3) {
    const s = inp.slot - 1;
    if (s !== st.slot && st.inv[s] >= 0) {
      st.slot = s; st.equipT = Math.round(W[st.inv[s]].equipS * T); st.reloadT = 0; st.zoom = 0; st.spray = 0; st.fireT = 0; st.burst = 0; st.spin = 0;
    }
  }
  const w = W[st.inv[st.slot]] || W[0];
  const melee = w.cls === 'melee';
  if (st.equipT > 0) st.equipT--;
  // recarregar
  if (st.reloadT > 0) {
    st.reloadT--;
    if (st.reloadT === 0) {
      const need = w.mag - st.ammo[st.slot], take = Math.min(need, st.res[st.slot]);
      st.ammo[st.slot] += take; st.res[st.slot] -= take;
    }
  }
  const btn = inp.btn;
  if (!melee && st.reloadT === 0 && st.equipT === 0 && st.ammo[st.slot] < w.mag && st.res[st.slot] > 0 &&
      ((pressed & BTN.RELOAD) || (st.ammo[st.slot] === 0 && (btn & BTN.FIRE)))) {
    // reloadPer: recarga bala a bala (Bucky, Marshal) ou parcial (Outlaw 1 bala = 2,3 s)
    const load = Math.min(w.mag - st.ammo[st.slot], st.res[st.slot]);
    st.reloadT = Math.round((w.reloadS - (w.reloadPer || 0) * (w.mag - load)) * T); st.zoom = 0; st.burst = 0;
  }
  // apontar / mira telescópica / modo alternativo
  // alt.direct (Valorant): o botão direito dispara logo o modo alternativo (rajada da Classic, cartucho da Bucky,
  // golpe pesado da faca); zoom fica 1 só enquanto essa rajada dura
  const direct = !!(w.alt && w.alt.direct);
  if ((pressed & BTN.ALT) && (w.ads || w.alt) && st.equipT === 0 && st.reloadT === 0) {
    if (direct) {
      if (st.burst === 0 && st.fireT <= 1 && (melee || st.ammo[st.slot] > 0) && !st.lock) { st.zoom = 1; st.burst = w.alt.burst || 1; }
    } else {
      const levels = w.ads && w.ads.zoom2 ? 2 : 1;
      st.zoom = st.zoom >= levels ? 0 : st.zoom + 1; st.burst = 0;
    }
  }
  const alt = st.zoom > 0 && w.alt ? w.alt : null;
  const bz = direct ? w.alt : (w.ads || null);
  const burstN = st.zoom > 0 && bz && bz.burst ? bz.burst : 0;
  let rps = alt ? alt.rps : w.rps;
  if (w.rpsMax) rps = (st.zoom > 0 && w.ads && w.ads.maxRate) ? w.rpsMax : w.rps + (w.rpsMax - w.rps) * st.spin;
  if (st.zoom > 0 && w.ads) rps *= w.ads.rpsMul;
  // farol de estímulo (slowMul > 1): dispara mais depressa. Arredondado a centésimas para dar igual nas duas
  // simulações (o cliente recebe o slowMul em f32)
  if (st.slowT > 0 && st.slowMul > 1.001 && !melee) rps *= 1 + Math.round((st.slowMul - 1) * 150) / 100;

  st.fireT -= 1;
  let trigger = (w.auto && !alt && !burstN) ? (btn & BTN.FIRE) !== 0 : (pressed & BTN.FIRE) !== 0;
  if (burstN && st.burst > 0) trigger = true;
  const can = st.equipT === 0 && st.reloadT === 0 && st.fireT <= 0 && (melee || st.ammo[st.slot] > 0) && !st.lock;
  if (w.spinS) {
    if ((btn & BTN.FIRE) && can) st.spin = Math.min(1, st.spin + 1 / (w.spinS * T));
    else if (!(btn & BTN.FIRE)) st.spin = Math.max(0, st.spin - 2 / (w.spinS * T));
  }
  if (trigger && can) {
    if (burstN && st.burst === 0) st.burst = burstN;
    fire(st, inp, ctx, w, melee, alt);
    if (burstN) {
      st.burst--;
      st.fireT += T / bz.burstRps;
      if (st.burst <= 0 || (!melee && st.ammo[st.slot] === 0)) { st.burst = 0; st.fireT += (bz.burstGap || 0) * T; }
    } else st.fireT += T / rps;
  } else {
    if (st.burst > 0 && !melee && st.ammo[st.slot] === 0) st.burst = 0;
    if (st.fireT < 0) st.fireT = 0;
    if (st.fireT <= 0 && st.spray > 0) {
      const r = w.recoil;
      const perS = Math.max(1, r.climbMax / Math.max(r.climb, 0.01)) / Math.max(r.recoverS, 0.05);
      st.spray = Math.max(0, st.spray - perS / T);
    }
  }
  if (direct && st.burst === 0) st.zoom = 0;
}

function fire(st, inp, ctx, w, melee, alt) {
  const C = ctx.cfg.move;
  if (!melee) st.ammo[st.slot]--;
  st.shots++;
  const n = Math.floor(st.spray);
  const [up, side] = melee ? [0, 0] : recoilDeg(w, n, st, ctx);
  const s = melee ? 0 : spreadDeg(st, w, C);
  // em movimento (ou no ar) a dispersão é quase uniforme no cone (Valorant v6.11); parado mantém o centro mais denso
  const mvS = w.speed * (st.zoom > 0 && w.ads ? w.ads.speedMul : 1) * C.deadzone;
  const moving = !st.ground || st.vx * st.vx + st.vz * st.vz > mvS * mvS;
  const rnd = rng(ctx.seed, ctx.pid, st.shots);
  const dirs = [];
  const P = melee ? 1 : alt ? alt.pellets : (w.pellets || 1);
  for (let k = 0; k < P; k++) {
    const u = rnd();
    const r = s * (moving ? Math.sqrt(u) : u), th = 2 * Math.PI * rnd();
    const yaw = inp.yaw + (side + r * Math.cos(th)) * DEG;
    const pitch = Math.max(-1.55, Math.min(1.55, inp.pitch + (up + r * Math.sin(th)) * DEG));
    const cp = Math.cos(pitch);
    dirs.push([-Math.sin(yaw) * cp, Math.sin(pitch), -Math.cos(yaw) * cp]);
  }
  // rajada do modo alternativo (Classic): a acumulação conta rajadas, não balas
  st.spray += alt && (alt.burst || 1) > 1 ? 1 / alt.burst : 1;
  if (ctx.events) {
    const ev = { type: 'shot', wid: w.id, ox: st.x, oy: st.y + eyeH(st, C), oz: st.z, dirs, n, melee, up, side };
    if (alt && alt.splitAt) {
      // Bucky (botão direito): um cartucho segue a linha da mira e só abre em chumbos a splitAt metros
      const cy = inp.yaw + side * DEG, cp = Math.max(-1.55, Math.min(1.55, inp.pitch + up * DEG));
      ev.split = alt.splitAt; ev.cdir = [-Math.sin(cy) * Math.cos(cp), Math.sin(cp), -Math.cos(cy) * Math.cos(cp)];
    }
    if (alt && alt.dmgMul) ev.mul = alt.dmgMul;
    ctx.events.push(ev);
  }
}
