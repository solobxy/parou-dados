// TURF - habilidades dos agentes no servidor (autoridade). As de movimento (investida, impulso, carga) correm
// na simulação partilhada (sim.mjs) para serem previstas no cliente; tudo o resto vive aqui como entidades:
// projéteis, fumos, zonas de fogo/veneno, paredes, sensores, ultimates. O cliente só desenha o que recebe.
import { BTN, MV, eyeH } from './sim.mjs';
import { ABIL_DYN } from './world.mjs';

export const SLOTS = ['c', 'q', 'e', 'x'];
export const SLOT_BTN = { c: BTN.AB1, q: BTN.AB2, e: BTN.AB3, x: BTN.ULT };
const SLOT_CODE = { c: 1, q: 2, e: 3, x: 4 };
const MOVE_KINDS = { dash: MV.DASH, updraft: MV.UPDRAFT, boost: MV.BOOST };
// tipo visual de cada entidade (o cliente desenha por este número)
export const VK = {
  SMOKE: 1, FIRE: 2, ACID: 3, GASWALL: 4, FIREWALL: 5, PIT: 6, PROJ: 7, SLOW: 8, STIM: 9, STRIKE: 10, ARROW: 11,
  DRONE: 12, CAM: 13, TRAP: 14, BARRIER: 15, ROLLER: 16, ROCKET: 17, FLASHORB: 18, BLINDWAVE: 19, RIFT: 20, QUAKE: 21,
  SHOCKCHARGE: 22, PORTAL: 23, MARKER: 24, BEAM: 25,
  // Faro e Saba
  HIVE: 26, BEES: 27, STINGS: 28, LAMP: 29, NECTAR: 30,
  // Suzu e Caju
  GRAVEL: 31, WARD: 32, BELL: 33, TOLL: 34, RODA: 35,
  // 7 agentes do elenco de 20 (Zeca, Tala, Demir, Zorya, Thuy, Halmi, Tapio)
  DECOY: 36, ANCHOR: 37, GHOST: 38, NET: 39, FIREFLY: 40, EYE: 41, SEEKER: 42, SPIKE: 43, OVERLOAD: 44, WELL: 45,
  NOVA: 46, DIVIDE: 47, TIDEWALL: 48, COVE: 49, WAVE: 50, MINE: 51, SPARKS: 52, ALARM: 53, TURRET: 54, LOCKDOWN: 55,
  SNARE: 56, SENSOR: 57, MESH: 58, FROSTLINE: 59, COCOON: 60,
};
// eventos de efeito (som/partículas de um instante)
export const FX = { BOOM: 1, FLASHPOP: 2, TELEPORT_OUT: 3, TELEPORT_IN: 4, BEAM: 5, KNIFE: 6, HEAL: 7, REVIVE: 8, REVEAL: 9, QUAKE: 10, CAST: 11, BARRIER_BREAK: 12, STING: 13, RING: 14, KICK: 15, PULSE: 16, TRACER: 17 };
// PULSE (arg = o que aconteceu): o cliente desenha e toca o som de cada um
export const PULSE = { JAM: 1, OVERLOAD: 2, NOVA: 3, WELL_POP: 4, LOCKDOWN: 5, SENSOR: 6, DECOY: 7, MINE: 8, SEEKER: 9, FREEZE: 10,
  THAW: 11, NET: 12, SNARE: 13, ALARM: 14, GHOST_ON: 15, GHOST_OFF: 16, COVE_POP: 17, BOUNCE: 18 };
// RING: 0 = sino da Suzu a tocar, 1 = badalada da ultimate, 2 = cascalho pisado a correr; KICK: 0 = meia-lua, 1 = rasteira a apanhar
// utilidade que se parte a tiro (caixa dinâmica no mundo): parede do Bram, farol do Faro, sino da Suzu
const BREAKABLE = { barrier: 1, lighthouse: 1, bell: 1, turret: 1, lockdown: 1, mesh: 1, cocoon: 1 };
// paredes em linha (de x,z até a,b, crescem com grow): fumo tóxico, fogo e a parede de água da Thuy
const LINE_WALLS = { gaswall: 1, firewall: 1, tidewall: 1 };
const G = 14;            // gravidade dos objetos atirados (arco mais apertado do que a dos jogadores)

export class Abilities {
  constructor(m) {
    this.m = m; this.ents = []; this.nextId = 1; this.fx = [];
    this.dynFree = Array.from({ length: ABIL_DYN }, (_, i) => i);
  }
  get T() { return this.m.T; }
  sec(s) { return Math.round(s * this.T); }
  agentOf(p) { return this.m.agents.find(a => a.key === p.agent); }

  // ---------------- cargas ----------------
  // início de ronda: assinatura cheia, compradas mantêm-se se sobreviveu, ultimate pelos pontos
  setupPlayer(p, keep) {
    const ag = this.agentOf(p); if (!ag) return;
    const prev = p.ab || {};
    p.ab = {};
    // estados das habilidades novas (jamming, vulnerável, fantasma, detido, preso, vista curta)
    p.supUntil = 0; p.supMv = null; p.vulnUntil = 0; p.vulnMul = 1; p.ghostUntil = 0; p.detainUntil = 0; p.holdUntil = 0; p.nearUntil = 0; p.shotAt = -1e9;
    for (const s of SLOTS) {
      const a = ag.abilities[s];
      let n = 0;
      if (s === 'e') n = a.charges;
      else if (s === 'x') n = (p.ult || 0) >= a.pts ? (a.kind === 'knives' || a.kind === 'beams' ? 0 : 1) : 0;
      else n = keep ? Math.min(a.charges, (prev[s] && prev[s].n) || 0) : 0;
      p.ab[s] = { n, active: 0, rt: 0, kk: 0 };
    }
    if ((p.ult || 0) >= ag.abilities.x.pts) p.ab.x.ready = true;
    this.syncMove(p);
  }
  // as de movimento ficam na simulação (st.mvBtn/mvKind/mvN): 2 lugares no máximo
  syncMove(p) {
    const ag = this.agentOf(p), st = p.st; if (!ag) return;
    st.mvBtn = [0, 0]; st.mvKind = [0, 0]; st.mvN = [0, 0]; p.mvIdx = {};
    let k = 0;
    for (const s of SLOTS) {
      const a = ag.abilities[s], mk = MOVE_KINDS[a.kind];
      if (!mk || k > 1) continue;
      st.mvBtn[k] = SLOT_BTN[s]; st.mvKind[k] = mk; st.mvN[k] = p.ab[s].n; p.mvIdx[s] = k; k++;
    }
  }
  charges(p) {
    const o = {};
    for (const s of SLOTS) o[s] = p.ab && p.ab[s] ? (p.mvIdx && p.mvIdx[s] !== undefined ? p.st.mvN[p.mvIdx[s]] : p.ab[s].n) : 0;
    return o;
  }
  // compra (fase de compras): c e q, até ao máximo
  buy(p, slot) {
    const ag = this.agentOf(p); if (!ag || (slot !== 'c' && slot !== 'q')) return { ok: false, why: 'Unknown item' };
    const a = ag.abilities[slot], cur = this.charges(p)[slot];
    if (cur >= a.charges) return { ok: false, why: 'Max charges' };
    if (p.credits < a.cost) return { ok: false, why: 'Not enough credits' };
    p.credits -= a.cost;
    this.setN(p, slot, cur + 1);
    return { ok: true, cost: a.cost };
  }
  setN(p, slot, n) {
    p.ab[slot].n = n;
    if (p.mvIdx && p.mvIdx[slot] !== undefined) p.st.mvN[p.mvIdx[slot]] = n;
  }
  addUlt(p, n) {
    const ag = this.agentOf(p); if (!ag || !p.ab || this.m.esc || this.m.dm) return;   // na escalada e no Deathmatch não há habilidades
    const pts = ag.abilities.x.pts;
    if (p.ab.x.ready || p.ab.x.active) return;
    p.ult = Math.min(pts, (p.ult || 0) + n);
    if (p.ult >= pts) { p.ab.x.ready = true; p.ab.x.n = 1; this.m.send(p, { t: 'ult', ready: true }); }
    this.m.send(p, { t: 'abil', charges: this.charges(p), ult: p.ult, ultReady: !!p.ab.x.ready });
  }

  // ---------------- usar ----------------
  // chamado em cada passo do jogador com os botões acabados de carregar (antes do passo da simulação)
  input(p, pressed, inp) {
    if (!p.ab || !p.alive || this.m.dm) return;   // Deathmatch: sem habilidades
    if (p.supUntil > this.m.tick) return;           // jamming (Demir, lockdown, gelo): sem habilidades
    const live = this.m.phase === 'live' || this.m.phase === 'planted';
    for (const s of SLOTS) {
      if (!(pressed & SLOT_BTN[s])) continue;
      const ag = this.agentOf(p), a = ag.abilities[s];
      if (MOVE_KINDS[a.kind]) { this.afterMove(p, s); continue; }
      if (!live) continue;
      const slot = p.ab[s];
      // âncora (Zeca): a segunda vez que se carrega com a fenda no chão é o salto até ela (não gasta carga)
      if (a.kind === 'anchor' && this.useAnchor(p)) continue;
      // ultimates com várias cargas (lâminas, feixes): a 1.ª carga ativa, as seguintes disparam
      if (s === 'x' && (a.kind === 'knives' || a.kind === 'beams')) {
        if (slot.active > 0) { this.cast(p, a, inp, s, true); continue; }
        if (!slot.ready) continue;
        slot.ready = false; slot.active = a.charges; slot.n = a.charges; p.ult = 0;
        this.m.send(p, { t: 'abil', charges: this.charges(p), ult: 0, ultReady: false, active: { x: slot.active } });
        this.cast(p, a, inp, s);
        continue;
      }
      if (slot.n <= 0) continue;
      if (this.cast(p, a, inp, s) === false) continue;
      slot.n--;
      if (s === 'x') { slot.ready = false; p.ult = 0; }
      this.m.send(p, { t: 'abil', charges: this.charges(p), ult: p.ult || 0, ultReady: !!p.ab.x.ready });
    }
  }
  // a simulação já gastou a carga: só falta avisar quem está perto (som) e o cliente
  afterMove(p, s) {
    const k = p.mvIdx[s];
    if (k === undefined) return;
    const was = p.ab[s].n;
    p.ab[s].n = p.st.mvN[k];
    this.fx.push([FX.CAST, p.pid, p.st.x, p.st.y + 1, p.st.z, SLOT_CODE[s]]);
    // rasteira (Caju): a investida gastou mesmo uma carga -> durante a investida o primeiro inimigo em que toca é varrido
    const P = this.agentOf(p).abilities[s].p;
    if (P && P.ram && p.ab[s].n < was) this.spawn({ kind: 'ram', team: p.team, owner: p.pid, x: p.st.x, y: p.st.y, z: p.st.z, r: P.r, end: this.m.tick + this.sec(0.42), P });
  }

  eye(p) { return [p.st.x, p.st.y + eyeH(p.st, this.m.cfg.move), p.st.z]; }
  aimDir(inp) { const cp = Math.cos(inp.pitch); return [-Math.sin(inp.yaw) * cp, Math.sin(inp.pitch), -Math.cos(inp.yaw) * cp]; }
  // ponto onde a mira bate (ou o fim do alcance)
  aimPoint(p, inp, range) {
    const e = this.eye(p), d = this.aimDir(inp);
    const t = this.m.world.ray(e[0], e[1], e[2], d[0], d[1], d[2], range);
    const u = t === Infinity ? range : Math.max(0, t - 0.25);
    return { x: e[0] + d[0] * u, y: e[1] + d[1] * u, z: e[2] + d[2] * u, hit: t !== Infinity, axis: this.m.world.hitAxis, t };
  }
  floorAt(x, y, z, down = 40) {
    const t = this.m.world.ray(x, y + 0.3, z, 0, -1, 0, down);
    return t === Infinity ? y : y + 0.3 - t;
  }
  spawn(o) {
    const e = Object.assign({ id: this.nextId++, vx: 0, vy: 0, vz: 0, a: 0, b: 0, r: 1, t0: this.m.tick, end: this.m.tick + this.sec(30), state: 0 }, o);
    this.nextId = (this.nextId & 0xffff) || 1;
    this.ents.push(e);
    return e;
  }
  // objeto atirado: sai dos olhos na direção da mira
  throwObj(p, inp, speed, o) {
    const e = this.eye(p), d = this.aimDir(inp);
    return this.spawn(Object.assign({ kind: 'proj', vk: VK.PROJ, team: p.team, owner: p.pid, x: e[0] + d[0] * 0.5, y: e[1] + d[1] * 0.5 - 0.1, z: e[2] + d[2] * 0.5,
      vx: d[0] * speed, vy: d[1] * speed + 2.2, vz: d[2] * speed, grav: G,
      // rebentar no tempo certo: antes o «fuse» era ignorado e o clarão em curva e a granada de fragmentação só
      // rebentavam ao fim da vida do objeto (8 s)
      end: o.on === 'fuse' && o.fuse ? o.fuse : this.m.tick + this.sec(o.life || 8) }, o));
  }

  // follow = lâmina/feixe seguinte de uma ultimate já ativa (o som do lançamento já tocou)
  cast(p, a, inp, slot, follow = false) {
    const P = a.p, m = this.m, team = p.team, owner = p.pid;
    const color = this.agentOf(p).color;
    const yaw = inp.yaw, fx = -Math.sin(yaw), fz = -Math.cos(yaw);
    // arg = que habilidade (1 c, 2 q, 3 e, 4 x): o cliente toca o som próprio de cada agente
    if (!follow) this.fx.push([FX.CAST, owner, p.st.x, p.st.y + 1, p.st.z, SLOT_CODE[slot] || 0]);
    switch (a.kind) {
      case 'smoke': {
        if (P.place === 'aim') {
          const q = this.aimPoint(p, inp, P.range), fy = this.floorAt(q.x, q.y, q.z);
          this.spawn({ kind: 'smoke', vk: VK.SMOKE, team, owner, x: q.x, y: fy + P.r * 0.55, z: q.z, r: P.r, t0: m.tick + this.sec(0.6), end: m.tick + this.sec(0.6 + P.dur), color, decay: P.decay || 0 });
        } else this.throwObj(p, inp, P.speed, { on: 'land', then: 'smoke', P, color });
        return;
      }
      case 'molly': this.throwObj(p, inp, P.speed, { on: 'land', fuse: m.tick + this.sec(P.fuse), then: 'molly', P, color }); return;
      case 'slow': this.throwObj(p, inp, P.speed, { on: 'land', then: 'slow', P, color }); return;
      case 'flash': {
        const e = this.throwObj(p, inp, P.speed, { vk: VK.FLASHORB, on: 'fuse', fuse: m.tick + this.sec(P.fuse), then: 'flash', P, color, grav: 0 });
        e.vy = 0;
        if (P.curve) e.curve = (inp.btn & BTN.ALT) ? -1 : 1;   // curva para a direita (ou esquerda com o botão de apontar)
        return;
      }
      case 'blast': {
        if (P.impact) this.throwObj(p, inp, P.speed, { vk: VK.ARROW, on: 'impact', then: 'blast', P, color, grav: 4 });
        else this.throwObj(p, inp, P.speed, { on: 'fuse', fuse: m.tick + this.sec(P.fuse), then: 'blast', P, color });
        return;
      }
      case 'recon': this.throwObj(p, inp, P.speed, { vk: VK.ARROW, on: 'impact', then: 'recon', P, color, grav: 4 }); return;
      case 'rocket': this.throwObj(p, inp, P.speed, { vk: VK.ROCKET, on: 'impact', then: 'blast', P, color, grav: 0 }).vy -= 2.2; return;
      case 'stim': {
        const fy = this.floorAt(p.st.x, p.st.y + 1, p.st.z);
        this.spawn({ kind: 'stim', vk: VK.STIM, team, owner, x: p.st.x, y: fy, z: p.st.z, r: P.r, end: m.tick + this.sec(P.dur), P, color });
        return;
      }
      case 'strike': {
        const q = this.aimPoint(p, inp, P.range), fy = this.floorAt(q.x, q.y, q.z);
        this.spawn({ kind: 'strike', vk: VK.STRIKE, team, owner, x: q.x, y: fy, z: q.z, r: P.r, t0: m.tick + this.sec(P.delay), end: m.tick + this.sec(P.delay + P.dur), P, color });
        return;
      }
      case 'gaswall': case 'firewall': {
        const x0 = p.st.x + fx * 1.2, z0 = p.st.z + fz * 1.2;
        this.spawn({ kind: a.kind, vk: a.kind === 'gaswall' ? VK.GASWALL : VK.FIREWALL, team, owner, x: x0, y: p.st.y, z: z0, a: x0 + fx * P.len, b: z0 + fz * P.len,
          r: 1.2, end: m.tick + this.sec(P.dur), P, color, grow: P.len / Math.max(1, this.sec(a.kind === 'gaswall' ? 1.0 : 1.4)) });
        return;
      }
      case 'pit':
        this.spawn({ kind: 'pit', vk: VK.PIT, team, owner, x: p.st.x, y: p.st.y + P.r * 0.4, z: p.st.z, r: P.r, t0: m.tick + this.sec(1.2), end: m.tick + this.sec(1.2 + P.dur), P, color, decay: P.decay });
        return;
      case 'teleport': {
        const q = this.aimPoint(p, inp, P.range);
        let fy = this.floorAt(q.x, q.y + 0.5, q.z, 60);
        const C = m.cfg.move;
        // recua até haver espaço para o corpo
        let x = q.x, z = q.z, ok = false;
        const e = this.eye(p);
        for (let k = 0; k < 12; k++) {
          if (!m.world.blocked(x, fy + 0.02, z, C.radius, C.standH)) { ok = true; break; }
          x += (e[0] - x) * 0.15; z += (e[2] - z) * 0.15; fy = this.floorAt(x, q.y + 0.5, z, 60);
        }
        if (!ok) return false;
        this.spawn({ kind: 'teleport', vk: VK.PORTAL, team, owner, x, y: fy, z, r: 1, end: m.tick + this.sec(P.delay), P, color });
        this.fx.push([FX.TELEPORT_OUT, owner, p.st.x, p.st.y, p.st.z, 0]);
        return;
      }
      case 'flashline':
        this.spawn({ kind: 'flashline', vk: VK.BLINDWAVE, team, owner, x: p.st.x + fx, y: p.st.y + 1.2, z: p.st.z + fz, vx: fx * P.speed, vz: fz * P.speed, r: 2.2,
          end: m.tick + this.sec(P.len / P.speed), P, color, hit: new Set() });
        return;
      case 'flashwall': {
        const q = this.throughWall(p, inp, P.depth, 1.0);
        this.spawn({ kind: 'popflash', vk: VK.FLASHORB, team, owner, x: q.x, y: q.y, z: q.z, r: 0.3, end: m.tick + this.sec(0.55), P, color });
        return;
      }
      case 'aftershock': {
        const q = this.throughWall(p, inp, P.depth);
        this.spawn({ kind: 'aftershock', vk: VK.SHOCKCHARGE, team, owner, x: q.x, y: q.y, z: q.z, r: P.r, t0: m.tick + this.sec(P.delay), end: m.tick + this.sec(P.delay + 0.6 * P.bursts), P, color, burst: 0 });
        return;
      }
      case 'concline':
        this.spawn({ kind: 'concline', vk: VK.RIFT, team, owner, x: p.st.x + fx, y: p.st.y, z: p.st.z + fz, a: p.st.x + fx * P.len, b: p.st.z + fz * P.len, r: P.width / 2,
          end: m.tick + this.sec(P.delay), P, color });
        return;
      case 'conccone':
        this.spawn({ kind: 'conccone', vk: VK.QUAKE, team, owner, x: p.st.x, y: p.st.y, z: p.st.z, a: yaw, r: P.len, end: m.tick + this.sec(P.delay), P, color });
        return;
      case 'heal': {
        const tgt = this.allyInSight(p, inp, P.range) || p;
        if (tgt.hp >= 100) { if (tgt === p) return false; }
        tgt.healLeft = P.amount; tgt.healRate = P.amount / P.dur / this.T;
        this.fx.push([FX.HEAL, tgt.pid, tgt.st.x, tgt.st.y + 1, tgt.st.z, 0]);
        return;
      }
      case 'revive': {
        const q = this.aimPoint(p, inp, P.range + 2);
        let best = null, bd = 1e9;
        for (const o of m.players.values()) {
          if (o.team !== team || o.alive || !o.deathPos) continue;
          const d = Math.hypot(o.deathPos[0] - q.x, o.deathPos[2] - q.z), dme = Math.hypot(o.deathPos[0] - p.st.x, o.deathPos[2] - p.st.z);
          if (dme < P.range && d < bd) { bd = d; best = o; }
        }
        if (!best) return false;
        m.revive(best);
        this.fx.push([FX.REVIVE, best.pid, best.st.x, best.st.y, best.st.z, 0]);
        return;
      }
      case 'trap': {
        const q = this.aimPoint(p, inp, P.range), fy = this.floorAt(q.x, q.y, q.z);
        this.spawn({ kind: 'trap', vk: VK.TRAP, team, owner, x: q.x, y: fy + 0.05, z: q.z, r: P.r, t0: m.tick + this.sec(1.0), end: m.tick + this.sec(600), P, color });
        return;
      }
      case 'cam': {
        const q = this.aimPoint(p, inp, P.range);
        if (!q.hit) return false;
        this.spawn({ kind: 'cam', vk: VK.CAM, team, owner, x: q.x, y: q.y, z: q.z, a: yaw + Math.PI, r: P.view, end: m.tick + this.sec(600), P, color, next: m.tick + this.sec(1) });
        return;
      }
      case 'drone': {
        const e = this.eye(p);
        this.spawn({ kind: 'drone', vk: VK.DRONE, team, owner, x: e[0] + fx, y: e[1] - 0.2, z: e[2] + fz, vx: fx * P.speed, vz: fz * P.speed, a: yaw, r: 12, end: m.tick + this.sec(P.dur), P, color, next: m.tick });
        return;
      }
      case 'reveal': {
        for (const o of m.players.values()) if (o.team !== team && o.alive) this.reveal(o, P.dur);
        this.fx.push([FX.REVEAL, owner, p.st.x, p.st.y, p.st.z, 0]);
        return;
      }
      case 'barrier': {
        if (this.dynFree.length < 2) return false;
        const q = this.aimPoint(p, inp, P.range), fy = this.floorAt(q.x, q.y + 1, q.z);
        // perpendicular à vista; 2 caixas para seguir chão com pequenas diferenças
        // a colisão é feita de caixas alinhadas com os eixos: uma parede na diagonal virava caixas enormes e
        // invisíveis (a 45°, 3,9 × 3,9 m cada) que prendiam quem nem lhe tocava. A parede fica alinhada com o eixo
        // mais perto da perpendicular à vista, e a caixa bate certo com o que se vê.
        const half = P.len / 2, th = 0.35;
        let px = -fz, pz = fx;
        if (Math.abs(px) >= Math.abs(pz)) { px = Math.sign(px) || 1; pz = 0; } else { pz = Math.sign(pz) || 1; px = 0; }
        const ks = [this.dynFree.shift(), this.dynFree.shift()];
        const parts = [];
        for (let i = 0; i < 2; i++) {
          const s0 = -half + i * half, s1 = s0 + half;
          const ax = q.x + px * s0, az = q.z + pz * s0, bx = q.x + px * s1, bz = q.z + pz * s1;
          const box = [Math.min(ax, bx) - th, fy, Math.min(az, bz) - th, Math.max(ax, bx) + th, fy + P.h, Math.max(az, bz) + th];
          m.world.dynSet(ks[i], ...box); parts.push(box);
        }
        // quem ficou preso dentro é empurrado para fora (para trás, do lado de quem lançou)
        for (const o of m.players.values()) if (o.alive) for (const bx of parts) {
          const s = o.st, R = m.cfg.move.radius;
          if (s.x + R > bx[0] && s.x - R < bx[3] && s.z + R > bx[2] && s.z - R < bx[5] && s.y < bx[4] && s.y + 1.8 > bx[1]) {
            // para fora na perpendicular da parede, do lado de quem a lançou; se ainda bater em algo, o ponto livre mais perto
            if (pz === 0) s.z = fz > 0 ? bx[2] - R - 0.02 : bx[5] + R + 0.02; else s.x = fx > 0 ? bx[0] - R - 0.02 : bx[3] + R + 0.02;
            const fp = m.freeSpot(s.x, s.y, s.z); s.x = fp[0]; s.z = fp[1];
          }
        }
        this.spawn({ kind: 'barrier', vk: VK.BARRIER, team, owner, x: q.x, y: fy, z: q.z, a: q.x + px * half, b: q.z + pz * half, r: P.h, end: m.tick + this.sec(P.dur), P, color, hp: P.hp, ks, parts });
        return;
      }
      case 'roller': {
        const fy = this.floorAt(p.st.x + fx, p.st.y + 1, p.st.z + fz);
        this.spawn({ kind: 'roller', vk: VK.ROLLER, team, owner, x: p.st.x + fx * 0.8, y: fy + 0.25, z: p.st.z + fz * 0.8, vx: fx * P.speed, vz: fz * P.speed, a: yaw, r: 0.3, end: m.tick + this.sec(P.dur), P, color });
        return;
      }
      case 'rewind': {
        p.rewind = { x: p.st.x, y: p.st.y, z: p.st.z, until: m.tick + this.sec(P.dur) };
        this.spawn({ kind: 'marker', vk: VK.MARKER, team, owner, x: p.st.x, y: p.st.y, z: p.st.z, r: 1, end: p.rewind.until, P, color });
        return;
      }
      case 'knives': {
        const ab = p.ab.x;
        if (ab.active <= 0) return false;
        ab.active--; ab.n = ab.active;
        const e = this.eye(p), d = this.aimDir(inp);
        const res = m.hitscan(p, e, d, P.range, P.dmg, { kind: 'knife' });
        this.fx.push([FX.KNIFE, owner, e[0], e[1], e[2], 0, res.end]);
        if (res.killed) { ab.active = a.charges; ab.n = a.charges; }
        if (ab.active <= 0) { ab.n = 0; }
        this.m.send(p, { t: 'abil', charges: this.charges(p), ult: 0, ultReady: false, active: { x: ab.active } });
        return;
      }
      // Faro: farol no chão que roda um feixe; revela os inimigos que o feixe apanha. Parte-se a tiro.
      case 'lighthouse': {
        const q = this.aimPoint(p, inp, P.range), fy = this.floorAt(q.x, q.y + 0.5, q.z);
        const e = this.spawn({ kind: 'lighthouse', vk: VK.LAMP, team, owner, x: q.x, y: fy, z: q.z, a: wrap(yaw + Math.PI), r: P.r, t0: m.tick + this.sec(0.8),
          end: m.tick + this.sec(0.8 + P.dur), P, color, hp: P.hp, ks: [], seen: new Map() });
        // poste sólido (as balas batem-lhe e partem-no); sem lugar livre ou com alguém em cima fica sem caixa
        if (this.dynFree.length) {
          const box = [q.x - LAMP_HW, fy, q.z - LAMP_HW, q.x + LAMP_HW, fy + LAMP_H, q.z + LAMP_HW], R = m.cfg.move.radius;
          let clash = false;
          for (const o of m.players.values()) if (o.alive && o.st.x + R > box[0] && o.st.x - R < box[3] && o.st.z + R > box[2] && o.st.z - R < box[5] && o.st.y < box[4] && o.st.y + 1.8 > box[1]) clash = true;
          if (!clash) { const k = this.dynFree.shift(); m.world.dynSet(k, ...box); e.ks.push(k); }
        }
        return;
      }
      // Saba: colmeia no chão; um inimigo perto e à vista solta um enxame que o persegue (2 por colmeia)
      case 'hive': {
        const q = this.aimPoint(p, inp, P.range), fy = this.floorAt(q.x, q.y + 0.5, q.z);
        this.spawn({ kind: 'hive', vk: VK.HIVE, team, owner, x: q.x, y: fy + 0.02, z: q.z, a: yaw, r: P.r, t0: m.tick + this.sec(1.2), end: m.tick + this.sec(600), P, color, left: P.swarms, next: 0 });
        return;
      }
      // Saba (ultimate): enxame grande à volta dela; cura os aliados lá dentro, abranda e revela os inimigos
      case 'nectar': {
        const fy = this.floorAt(p.st.x, p.st.y + 1, p.st.z);
        this.spawn({ kind: 'nectar', vk: VK.NECTAR, team, owner, x: p.st.x, y: fy, z: p.st.z, r: P.r, t0: m.tick + this.sec(0.6), end: m.tick + this.sec(0.6 + P.dur), P, color });
        return;
      }
      // Suzu: cama de cascalho onde se aponta; quem corre ou salta por cima é revelado (a andar passa em silêncio)
      case 'gravel': {
        const q = this.aimPoint(p, inp, P.range), fy = this.floorAt(q.x, q.y + 0.5, q.z);
        this.spawn({ kind: 'gravel', vk: VK.GRAVEL, team, owner, x: q.x, y: fy + 0.02, z: q.z, r: P.r, t0: m.tick + this.sec(0.5), end: m.tick + this.sec(0.5 + P.dur), P, color, seen: new Map() });
        return;
      }
      // Suzu: amuleto aos pés; os aliados perto refazem o escudo (até P.cap)
      case 'ward': {
        const fy = this.floorAt(p.st.x, p.st.y + 1, p.st.z);
        this.spawn({ kind: 'ward', vk: VK.WARD, team, owner, x: p.st.x, y: fy, z: p.st.z, r: P.r, t0: m.tick + this.sec(0.4), end: m.tick + this.sec(0.4 + P.dur), P, color });
        return;
      }
      // Suzu: sino no chão; um inimigo à vista fá-lo tocar (atordoa e revela quem está à vista dele), depois descansa. Parte-se a tiro.
      case 'bell': {
        const q = this.aimPoint(p, inp, P.range), fy = this.floorAt(q.x, q.y + 0.5, q.z);
        const e = this.spawn({ kind: 'bell', vk: VK.BELL, team, owner, x: q.x, y: fy, z: q.z, a: yaw, r: P.r, t0: m.tick + this.sec(1.0), end: m.tick + this.sec(600), P, color, hp: P.hp, ks: [], next: 0 });
        if (this.dynFree.length) {
          const box = [q.x - BELL_HW, fy, q.z - BELL_HW, q.x + BELL_HW, fy + BELL_H, q.z + BELL_HW], R = m.cfg.move.radius;
          let clash = false;
          for (const o of m.players.values()) if (o.alive && o.st.x + R > box[0] && o.st.x - R < box[3] && o.st.z + R > box[2] && o.st.z - R < box[5] && o.st.y < box[4] && o.st.y + 1.8 > box[1]) clash = true;
          if (!clash) { const k = this.dynFree.shift(); m.world.dynSet(k, ...box); e.ks.push(k); }
        }
        return;
      }
      // Suzu (ultimate): o grande sino; P.tolls badaladas a partir de onde está, através das paredes: atordoam e revelam
      case 'toll': {
        const fy = this.floorAt(p.st.x, p.st.y + 1, p.st.z);
        this.spawn({ kind: 'toll', vk: VK.TOLL, team, owner, x: p.st.x, y: fy, z: p.st.z, r: P.r, t0: m.tick + this.sec(P.delay),
          end: m.tick + this.sec(P.delay + P.gap * (P.tolls - 1) + 0.8), P, color, rung: 0 });
        return;
      }
      // Caju: meia-lua à volta dele (dano, empurrão, atordoa)
      case 'spin': this.spinKick(p, P); return;
      // Caju (ultimate): roda no chão; os inimigos lá dentro ficam revelados; abates dele lá dentro curam e devolvem cargas (onKill)
      case 'roda': {
        const fy = this.floorAt(p.st.x, p.st.y + 1, p.st.z);
        this.spawn({ kind: 'roda', vk: VK.RODA, team, owner, x: p.st.x, y: fy, z: p.st.z, r: P.r, t0: m.tick + this.sec(0.3), end: m.tick + this.sec(0.3 + P.dur), P, color });
        return;
      }
      // ---- Zeca ----
      // cópia dele que anda em frente; rebenta (atordoa e revela) quando um inimigo a vê de perto
      case 'decoy': {
        const fy = this.floorAt(p.st.x, p.st.y + 1, p.st.z);
        this.spawn({ kind: 'decoy', vk: VK.DECOY, team, owner, x: p.st.x + fx * 0.6, y: fy, z: p.st.z + fz * 0.6, vx: fx * P.speed, vz: fz * P.speed, a: yaw, r: 0.4,
          end: m.tick + this.sec(P.dur), P, color });
        return;
      }
      // fenda que rasteja pelo chão; a 2.ª vez que se carrega salta-se para ela (useAnchor)
      case 'anchor': {
        const fy = this.floorAt(p.st.x, p.st.y + 1, p.st.z);
        this.spawn({ kind: 'anchor', vk: VK.ANCHOR, team, owner, x: p.st.x + fx * 0.8, y: fy, z: p.st.z + fz * 0.8, vx: fx * P.speed, vz: fz * P.speed, a: yaw, r: 0.6,
          end: m.tick + this.sec(P.life), P, color, run: 0 });
        return;
      }
      // fantasma: P.dur s sem levar dano e mais rápido; um tiro acaba com isto (onShoot)
      case 'ghost': {
        p.ghostUntil = m.tick + this.sec(P.dur);
        this.spawn({ kind: 'ghost', vk: VK.GHOST, team, owner, x: p.st.x, y: p.st.y, z: p.st.z, r: 0.7, end: p.ghostUntil, P, color });
        this.fx.push([FX.PULSE, owner, p.st.x, p.st.y + 1, p.st.z, PULSE.GHOST_ON]);
        return;
      }
      // ---- Tala ----
      case 'seize': this.throwObj(p, inp, P.speed, { on: 'land', then: 'seize', P, color }); return;
      // enxame de pirilampos que segue para onde ela olha e rebenta num clarão
      case 'guided': {
        const e = this.eye(p), d = this.aimDir(inp);
        this.spawn({ kind: 'guided', vk: VK.FIREFLY, team, owner, x: e[0] + d[0] * 0.8, y: e[1] + d[1] * 0.8 - 0.1, z: e[2] + d[2] * 0.8, r: 0.5,
          dir: d, end: m.tick + this.sec(P.dur), P, color });
        return;
      }
      case 'eye': this.throwObj(p, inp, P.speed, { vk: VK.EYE, on: 'land', then: 'eye', P, color }); return;
      // 3 pirilampos, cada um atrás de um dos inimigos mais perto (por cima das paredes, como as abelhas)
      case 'seekers': {
        const foes = [...m.players.values()].filter(o => o.alive && o.team !== team)
          .map(o => [o, Math.hypot(o.st.x - p.st.x, o.st.z - p.st.z)]).filter(([, d]) => d <= P.range).sort((a, b) => a[1] - b[1]).slice(0, P.n);
        const e = this.eye(p);
        foes.forEach(([o], i) => this.spawn({ kind: 'seeker', vk: VK.SEEKER, team, owner, x: e[0] + fx * 0.6, y: e[1] + 0.3 + i * 0.2, z: e[2] + fz * 0.6, r: 0.5,
          end: m.tick + this.sec(P.life), P, color, tgt: o.pid, stuck: 0 }));
        return;
      }
      // ---- Demir ----
      case 'jammer': this.throwObj(p, inp, P.speed, { vk: VK.SPIKE, on: 'impact', then: 'jammer', P, color, grav: 6 }); return;
      case 'overload': {
        this.spawn({ kind: 'overload', vk: VK.OVERLOAD, team, owner, x: p.st.x, y: p.st.y, z: p.st.z, r: P.r, end: m.tick + this.sec(P.dur), P, color, next: m.tick });
        return;
      }
      // ---- Zorya ----
      case 'well': this.throwObj(p, inp, P.speed, { on: 'land', then: 'well', P, color }); return;
      case 'nova': {
        const q = this.aimPoint(p, inp, P.range), fy = this.floorAt(q.x, q.y + 0.5, q.z);
        this.spawn({ kind: 'nova', vk: VK.NOVA, team, owner, x: q.x, y: fy, z: q.z, r: P.r, t0: m.tick + this.sec(P.delay), end: m.tick + this.sec(P.delay + 0.3), P, color, done: false });
        return;
      }
      // muro de estrelas ao longo da mira, a passar por ela: tapa balas e vista (shotBlock, visionBlocked)
      case 'divide': {
        const h = P.len / 2;
        this.spawn({ kind: 'divide', vk: VK.DIVIDE, team, owner, x: p.st.x - fx * h, y: p.st.y - 3, z: p.st.z - fz * h, a: p.st.x + fx * h, b: p.st.z + fz * h,
          r: Math.min(25, P.h), t0: m.tick + this.sec(0.6), end: m.tick + this.sec(0.6 + P.dur), P, color });
        return;
      }
      // ---- Thuy ----
      case 'tidewall': {
        const x0 = p.st.x + fx * 1.2, z0 = p.st.z + fz * 1.2;
        this.spawn({ kind: 'tidewall', vk: VK.TIDEWALL, team, owner, x: x0, y: p.st.y, z: z0, a: x0 + fx * P.len, b: z0 + fz * P.len,
          r: 1.2, end: m.tick + this.sec(P.dur), P, color, grow: P.len / Math.max(1, this.sec(0.9)) });
        return;
      }
      case 'cove': this.throwObj(p, inp, P.speed, { on: 'land', then: 'cove', P, color }); return;
      // onda: faixa larga que anda para a frente através das paredes; atordoa e abranda quem apanha (uma vez)
      case 'wave':
        this.spawn({ kind: 'wave', vk: VK.WAVE, team, owner, x: p.st.x + fx, y: p.st.y, z: p.st.z + fz, vx: fx * P.speed, vz: fz * P.speed, a: yaw, r: P.width / 2,
          end: m.tick + this.sec(P.len / P.speed), P, color, hit: new Set() });
        return;
      // ---- Halmi ----
      case 'mine': case 'alarm': case 'sensor': {
        const q = this.aimPoint(p, inp, P.range), fy = this.floorAt(q.x, q.y + 0.5, q.z);
        const vk = { mine: VK.MINE, alarm: VK.ALARM, sensor: VK.SENSOR }[a.kind];
        this.spawn({ kind: a.kind, vk, team, owner, x: q.x, y: fy + (a.kind === 'alarm' ? 0.2 : 0.02), z: q.z, a: yaw, r: P.r || 1, t0: m.tick + this.sec(1.2),
          end: m.tick + this.sec(600), P, color, tgt: 0, lost: 0 });
        return;
      }
      case 'turret': case 'lockdown': {
        const q = this.aimPoint(p, inp, P.range), fy = this.floorAt(q.x, q.y + 0.5, q.z);
        // uma torre de cada vez: a nova substitui a antiga
        if (a.kind === 'turret') for (const o of this.ents) if (o.kind === 'turret' && o.owner === owner) o.end = m.tick;
        const hw = a.kind === 'turret' ? TURRET_HW : LOCK_HW, hh = a.kind === 'turret' ? TURRET_H : LOCK_H;
        const e = this.spawn({ kind: a.kind, vk: a.kind === 'turret' ? VK.TURRET : VK.LOCKDOWN, team, owner, x: q.x, y: fy, z: q.z, a: yaw, r: a.kind === 'turret' ? P.view : P.r,
          t0: m.tick + this.sec(a.kind === 'turret' ? 1.0 : P.delay), end: m.tick + this.sec(a.kind === 'turret' ? 600 : P.delay + 0.3), P, color, hp: P.hp, ks: [], next: 0, done: false, face: yaw });
        this.solidBox(e, [q.x - hw, fy, q.z - hw, q.x + hw, fy + hh, q.z + hw]);
        return;
      }
      // ---- Tapio ----
      case 'gravnet': this.throwObj(p, inp, P.speed, { on: 'land', then: 'gravnet', P, color }); return;
      // cruz de gelo: 2 caixas (uma em x, outra em z) que tapam caminho e balas até se partirem
      case 'mesh': {
        if (this.dynFree.length < 2) return false;
        const q = this.aimPoint(p, inp, P.range), fy = this.floorAt(q.x, q.y + 0.5, q.z), th = 0.3;
        const e = this.spawn({ kind: 'mesh', vk: VK.MESH, team, owner, x: q.x, y: fy, z: q.z, r: P.arm, end: m.tick + this.sec(P.dur), P, color, hp: P.hp, ks: [] });
        this.solidBox(e, [q.x - P.arm, fy, q.z - th, q.x + P.arm, fy + P.h, q.z + th], true);
        this.solidBox(e, [q.x - th, fy, q.z - P.arm, q.x + th, fy + P.h, q.z + P.arm], true);
        return;
      }
      // linha de gelo: anda para a frente até bater numa parede; o primeiro inimigo que apanha fica congelado (casulo)
      case 'cocoon': {
        const fy = this.floorAt(p.st.x, p.st.y + 1, p.st.z);
        this.spawn({ kind: 'frostline', vk: VK.FROSTLINE, team, owner, x: p.st.x + fx, y: fy, z: p.st.z + fz, vx: fx * P.speed, vz: fz * P.speed, a: yaw, r: P.w / 2,
          end: m.tick + this.sec(P.len / P.speed), P, color });
        return;
      }
      case 'beams': {
        const ab = p.ab.x;
        if (ab.active <= 0 || (ab.beamAt && m.tick < ab.beamAt)) return false;
        ab.active--; ab.n = ab.active; ab.beamAt = m.tick + this.sec(P.delay + 0.3);
        const e = this.eye(p), d = this.aimDir(inp);
        this.spawn({ kind: 'beam', vk: VK.BEAM, team, owner, x: e[0], y: e[1], z: e[2], a: e[0] + d[0] * P.range, b: e[2] + d[2] * P.range, ey: e[1] + d[1] * P.range,
          r: 0.75, t0: m.tick + this.sec(P.delay), end: m.tick + this.sec(P.delay + 0.15), P, color, dir: d });
        this.m.send(p, { t: 'abil', charges: this.charges(p), ult: 0, ultReady: false, active: { x: ab.active } });
        return;
      }
    }
    return false;
  }
  // ---------------- habilidades do elenco de 20: estados e ganchos ----------------
  // caixa sólida (parte-se a tiro): com alguém em cima fica sem caixa, ou (push) empurra quem lá está para fora
  solidBox(e, box, push = false) {
    const m = this.m, R = m.cfg.move.radius;
    if (!this.dynFree.length) return false;
    const inside = o => o.alive && o.st.x + R > box[0] && o.st.x - R < box[3] && o.st.z + R > box[2] && o.st.z - R < box[5] && o.st.y < box[4] && o.st.y + 1.8 > box[1];
    if (!push && [...m.players.values()].some(inside)) return false;
    const k = this.dynFree.shift(); m.world.dynSet(k, ...box); e.ks.push(k);
    if (push) for (const o of m.players.values()) if (inside(o)) { const fp = m.freeSpot(o.st.x, o.st.y, o.st.z); o.st.x = fp[0]; o.st.z = fp[1]; }
    return true;
  }
  // aviso para quem sofre (placa no ecrã): suppressed, detained, vulnerable, frozen, nearsight (s = segundos)
  status(o, what, s) { if (o.conn) this.m.send(o, { t: 'status', what, s: Math.round(s * 10) / 10 }); }
  // jamming: sem habilidades durante s (as de movimento vivem na simulação: as cargas ficam guardadas em supMv)
  suppress(o, s) {
    const tick = this.m.tick;
    if (!(o.supUntil > tick)) this.status(o, 'suppressed', s);
    o.supUntil = Math.max(o.supUntil || 0, tick + this.sec(s));
    if (!o.supMv && o.st.mvN) { o.supMv = o.st.mvN.slice(); o.st.mvN = [0, 0]; }
    if (o.ab) this.m.send(o, { t: 'abil', charges: this.charges(o), ult: o.ult || 0, ultReady: !!(o.ab.x && o.ab.x.ready), sup: s });
  }
  vulnerable(o, s, mul) {
    if (!(o.vulnUntil > this.m.tick)) this.status(o, 'vulnerable', s);
    o.vulnUntil = Math.max(o.vulnUntil || 0, this.m.tick + this.sec(s)); o.vulnMul = mul;
  }
  // vista curta (pirilampos da Tala): o cliente escurece tudo menos o que está perto
  nearsight(o, s) {
    o.nearUntil = Math.max(o.nearUntil || 0, this.m.tick + this.sec(s));
    this.status(o, 'nearsight', s);
    if (o.bot) o.bot.blinded(s * 0.6);
  }
  // match.resolveShot: um tiro acaba com o fantasma do Zeca; quem está detido ou congelado não acerta (false = tiro sem efeito)
  onShoot(p) {
    const tick = this.m.tick;
    p.shotAt = tick;
    if (p.ghostUntil > tick) this.endGhost(p);
    return !(p.detainUntil > tick);
  }
  endGhost(p) {
    p.ghostUntil = 0;
    for (const e of this.ents) if (e.kind === 'ghost' && e.owner === p.pid) e.end = this.m.tick;
    this.fx.push([FX.PULSE, p.pid, p.st.x, p.st.y + 1, p.st.z, PULSE.GHOST_OFF]);
  }
  // match.damage: fantasma não leva dano; vulnerável leva mais
  dmgMod(att, vic, dmg) {
    const tick = this.m.tick;
    if (vic.ghostUntil > tick) return 0;
    if (vic.vulnUntil > tick) return Math.round(dmg * (vic.vulnMul || 1.5));
    return dmg;
  }
  // tiro (raio de o na direção d, normalizada, até maxT): bate na bolha da Thuy ou no muro da Zorya antes? devolve a distância
  // (ou maxT). dmg > 0 estraga a bolha (quem dispara é by).
  shotBlock(ox, oy, oz, d, maxT, dmg = 0, by = 0) {
    let best = maxT, hit = null;
    const tick = this.m.tick;
    for (const e of this.ents) {
      if (tick < e.t0 || tick >= e.end) continue;
      if (e.kind === 'cove') {
        // esfera com centro no chão (cúpula): bate na casca, de fora ou de dentro
        const cx = ox - e.x, cy = oy - e.y, cz = oz - e.z;
        const b = cx * d[0] + cy * d[1] + cz * d[2], c = cx * cx + cy * cy + cz * cz - e.r * e.r, disc = b * b - c;
        if (disc < 0) continue;
        const sq = Math.sqrt(disc), t1 = -b - sq, t2 = -b + sq, t = t1 > 0.01 ? t1 : t2;
        if (t > 0.01 && t < best && oy + d[1] * t >= e.y - 0.2) { best = t; hit = e; }
      } else if (e.kind === 'divide') {
        const ex = e.a - e.x, ez = e.b - e.z, den = d[0] * ez - d[2] * ex;
        if (Math.abs(den) < 1e-6) continue;
        const wx = e.x - ox, wz = e.z - oz;
        const t = (wx * ez - wz * ex) / den, u = (wx * d[2] - wz * d[0]) / den;
        if (t > 0.01 && t < best && u >= 0 && u <= 1 && oy + d[1] * t < e.y + e.r) { best = t; hit = e; }
      }
    }
    if (hit && hit.kind === 'cove' && dmg > 0) {
      hit.hp -= dmg;
      if (by) this.m.send(this.m.players.get(by), { t: 'abhit' });
      if (hit.hp <= 0) { hit.end = tick; this.fx.push([FX.PULSE, hit.owner, hit.x, hit.y + 1, hit.z, PULSE.COVE_POP]); }
    }
    return best;
  }
  // âncora do Zeca: se a fenda dele está no chão, salta para lá (true); senão false (a carga é para lançar uma nova)
  useAnchor(p) {
    const m = this.m, e = this.ents.find(o => o.kind === 'anchor' && o.owner === p.pid && m.tick < o.end);
    if (!e) return false;
    const C = m.cfg.move;
    let x = e.x, z = e.z, y = e.y;
    if (m.world.blocked(x, y + 0.02, z, C.radius, C.standH)) { const fp = m.freeSpot(x, y, z); x = fp[0]; z = fp[1]; }
    this.fx.push([FX.TELEPORT_OUT, p.pid, p.st.x, p.st.y, p.st.z, 0]);
    p.st.x = x; p.st.y = y + 0.02; p.st.z = z; p.st.vx = p.st.vy = p.st.vz = 0; p.teleported = m.tick;
    this.fx.push([FX.TELEPORT_IN, p.pid, x, y, z, 0]);
    e.end = m.tick;
    return true;
  }
  // inimigos (de quem lançou e) a menos de r na horizontal e dy na vertical
  foesNear(e, x, z, r, dy = 3, y = e.y) {
    const out = [];
    for (const o of this.m.players.values()) if (o.alive && o.team !== e.team && Math.hypot(o.st.x - x, o.st.z - z) <= r && Math.abs(o.st.y - y) <= dy) out.push(o);
    return out;
  }
  // puxa o jogador para (x, z) a v m/s, sem o meter em paredes
  pull(o, x, z, v, dt) {
    const dx = x - o.st.x, dz = z - o.st.z, d = Math.hypot(dx, dz);
    if (d < 0.25) return;
    const k = Math.min(d - 0.2, v * dt) / d, nx = o.st.x + dx * k, nz = o.st.z + dz * k;
    if (!this.m.world.blocked(nx, o.st.y + 0.02, nz, this.m.cfg.move.radius, 1.0)) { o.st.x = nx; o.st.z = nz; }
  }
  hold(o, s, mul) { o.st.slowT = Math.max(o.st.slowT, this.sec(s)); o.st.slowMul = Math.min(o.st.slowMul, mul); o.st.jumpT = Math.max(o.st.jumpT, this.sec(s)); }
  // anda no chão em linha reta (cópia do Zeca, fenda, linha de gelo): false se bateu numa parede
  crawl(e, dt) {
    const W = this.m.world, sp = Math.hypot(e.vx, e.vz);
    if (sp < 1e-3) return false;
    if (W.ray(e.x, e.y + 0.5, e.z, e.vx / sp, 0, e.vz / sp, sp * dt + 0.35) !== Infinity) { e.vx = e.vz = 0; return false; }
    const nx = e.x + e.vx * dt, nz = e.z + e.vz * dt, fy = this.floorAt(nx, e.y + 0.8, nz, 3);
    if (fy < e.y - 2.5) { e.vx = e.vz = 0; return false; }     // não cai de varandas
    e.x = nx; e.z = nz; e.y = fy;
    return true;
  }
  // ponto do outro lado da parede à frente (ou à frente, se não houver parede perto)
  // ahead: quanto passa da face de lá da parede (clarão logo depois da parede, para cegar quem a está a vigiar)
  throughWall(p, inp, depth, ahead = depth * 0.6) {
    const e = this.eye(p), yaw = inp.yaw, d = [-Math.sin(yaw), 0, -Math.cos(yaw)];
    const t = this.m.world.ray(e[0], e[1] - 0.3, e[2], d[0], 0, d[2], 4);
    let u = depth;
    if (t !== Infinity) {
      // espessura da parede: anda dentro dela até sair
      let s = t + 0.05;
      while (s < t + 3 && this.m.world.blocked(e[0] + d[0] * s, e[1] - 1, e[2] + d[2] * s, 0.05, 0.5)) s += 0.1;
      u = s + ahead;
    }
    const x = e[0] + d[0] * u, z = e[2] + d[2] * u;
    const y = this.floorAt(x, e[1], z) + 1.1;
    return { x, y, z };
  }
  allyInSight(p, inp, range) {
    const e = this.eye(p), d = this.aimDir(inp);
    let best = null, bd = 0.92;
    for (const o of this.m.players.values()) {
      if (o === p || !o.alive || o.team !== p.team) continue;
      const vx = o.st.x - e[0], vy = o.st.y + 1.1 - e[1], vz = o.st.z - e[2], L = Math.hypot(vx, vy, vz);
      if (L > range) continue;
      const dot = (vx * d[0] + vy * d[1] + vz * d[2]) / L;
      if (dot > bd && this.m.world.clear(e[0], e[1], e[2], o.st.x, o.st.y + 1.1, o.st.z)) { bd = dot; best = o; }
    }
    return best;
  }
  // revelar: a quem é revelado chega «revealed» (placa no ecrã), só quando passa de escondido a revelado
  reveal(o, s) { if (!(o.revealUntil > this.m.tick)) this.m.send(o, { t: 'revealed' }); o.revealUntil = Math.max(o.revealUntil || 0, this.m.tick + this.sec(s)); }

  // ---------------- efeitos ----------------
  explode(e, x, y, z, r, dmg) {
    const m = this.m, att = m.players.get(e.owner);
    this.fx.push([FX.BOOM, e.owner, x, y, z, Math.round(r * 10)]);
    for (const o of m.players.values()) {
      if (!o.alive) continue;
      const self = o.pid === e.owner;
      if (o.team === e.team && !self) continue;
      const cy = o.st.y + 1.0, d = Math.hypot(o.st.x - x, cy - y, o.st.z - z);
      if (d > r) continue;
      if (!m.world.clear(x, y + 0.2, z, o.st.x, cy, o.st.z) && !m.world.clear(x, y + 0.2, z, o.st.x, o.st.y + 1.6, o.st.z)) continue;
      const dm = Math.round(dmg * (1 - 0.7 * d / r) * (self ? 0.5 : 1));
      if (att) m.damage(att, o, dm, 'body', { tag: 0.5, id: 255, ability: true });
      // empurrão
      const k = 4 * (1 - d / r), nx = (o.st.x - x) / Math.max(0.3, d), nz = (o.st.z - z) / Math.max(0.3, d);
      o.st.vx += nx * k; o.st.vz += nz * k;
    }
    // explosões estragam paredes de habilidade (e o farol do Faro)
    for (const b of this.ents) if (BREAKABLE[b.kind] && b.end > this.m.tick && Math.hypot(b.x - x, b.z - z) < r + (b.kind === 'barrier' ? 4 : 0.5)) this.hurtBarrier(b, dmg * 0.8, e.owner);
  }
  flashAt(e, x, y, z, blind, range = 45) {
    const m = this.m;
    this.fx.push([FX.FLASHPOP, e.owner, x, y, z, 0]);
    for (const o of m.players.values()) {
      if (!o.alive) continue;
      const ey = o.st.y + eyeH(o.st, m.cfg.move), vx = x - o.st.x, vy = y - ey, vz = z - o.st.z, L = Math.hypot(vx, vy, vz);
      if (L > range || this.visionBlocked(o.st.x, ey, o.st.z, x, y, z) || !m.world.clear(o.st.x, ey, o.st.z, x, y, z)) continue;
      const yaw = o.yaw || 0, pitch = o.pitch || 0, cp = Math.cos(pitch);
      const dot = (vx * -Math.sin(yaw) * cp + vy * Math.sin(pitch) + vz * -Math.cos(yaw) * cp) / Math.max(0.01, L);
      const k = dot > 0.35 ? 1 : dot > -0.1 ? 0.45 : dot > -0.6 ? 0.15 : 0;
      if (k > 0) this.blind(o, blind * k, e.owner);
    }
  }
  blind(o, s, by) {
    o.blindUntil = Math.max(o.blindUntil || 0, this.m.tick + this.sec(s));
    this.m.pushEvent(5, w => w.u8(o.pid).u8(Math.min(255, Math.round(s * 20))).u8(by || 0));
    if (o.bot) o.bot.blinded(s);
  }
  // by = quem partiu (último argumento do efeito): o cliente mostra «BARRIER DESTROYED» a esse jogador
  hurtBarrier(b, dmg, by = 0) {
    b.hp -= dmg;
    if (b.hp <= 0 && b.end > this.m.tick) { b.end = this.m.tick; this.fx.push([FX.BARRIER_BREAK, b.owner, b.x, b.y + 1, b.z, by || 0]); }
  }
  // o tiro bateu numa caixa dinâmica? (resolveShot) -> estraga a parede
  dynHit(boxIndex, dmg, by = 0) {
    const k = boxIndex - this.m.world.ns;
    for (const b of this.ents) if (BREAKABLE[b.kind] && b.ks.includes(k)) {
      const sh = this.m.players.get(by);
      if (b.kind === 'cocoon' && sh && sh.team === b.team) return true;   // a equipa do Tapio não o parte
      this.hurtBarrier(b, dmg, by); return true;
    }
    return false;
  }
  // linha de vista tapada por fumos/paredes de fumo (para os bots e os clarões)
  visionBlocked(ax, ay, az, bx, by, bz) {
    for (const e of this.ents) {
      if (this.m.tick < e.t0) continue;
      if (e.kind === 'smoke' || e.kind === 'pit' || e.kind === 'cove') { if (segSphere(ax, ay, az, bx, by, bz, e.x, e.y, e.z, e.r * 0.95)) return true; }
      else if (e.kind === 'divide') { if (segSeg2(ax, az, bx, bz, e.x, e.z, e.a, e.b) && Math.min(ay, by) < e.y + e.r) return true; }
      else if (LINE_WALLS[e.kind]) {
        const L = e.grown !== undefined ? e.grown : Math.hypot(e.a - e.x, e.b - e.z);
        const ux = (e.a - e.x) / Math.max(0.01, Math.hypot(e.a - e.x, e.b - e.z)), uz = (e.b - e.z) / Math.max(0.01, Math.hypot(e.a - e.x, e.b - e.z));
        if (segSeg2(ax, az, bx, bz, e.x, e.z, e.x + ux * L, e.z + uz * L) && Math.min(ay, by) < e.y + 4.5) return true;
      }
    }
    return false;
  }

  // ---------------- passos das habilidades do elenco de 20 ----------------
  step20(e, dt) {
    const m = this.m, P = e.P, tick = m.tick;
    switch (e.kind) {
      case 'decoy': {
        this.crawl(e, dt);
        if (tick - e.t0 < this.sec(0.4)) break;
        // um inimigo perto que a está a ver (olha para ela, sem paredes nem fumo pelo meio): rebenta
        for (const o of m.players.values()) {
          if (!o.alive || o.team === e.team) continue;
          const ey = o.st.y + eyeH(o.st, m.cfg.move), vx = e.x - o.st.x, vy = e.y + 1.2 - ey, vz = e.z - o.st.z, L = Math.hypot(vx, vy, vz);
          if (L > P.sense) continue;
          const yaw = o.yaw || 0, pitch = o.pitch || 0, cp = Math.cos(pitch);
          const dot = (vx * -Math.sin(yaw) * cp + vy * Math.sin(pitch) + vz * -Math.cos(yaw) * cp) / Math.max(0.01, L);
          if (dot < 0.55 && L > 2.5) continue;
          if (!m.world.clear(o.st.x, ey, o.st.z, e.x, e.y + 1.2, e.z) || this.visionBlocked(o.st.x, ey, o.st.z, e.x, e.y + 1.2, e.z)) continue;
          this.fx.push([FX.PULSE, e.owner, e.x, e.y + 1.1, e.z, PULSE.DECOY]);
          for (const q of this.foesNear(e, e.x, e.z, 6.5)) {
            if (!m.world.clear(e.x, e.y + 1.2, e.z, q.st.x, q.st.y + 1.2, q.st.z)) continue;
            q.st.concT = Math.max(q.st.concT, this.sec(P.conc)); if (q.bot) q.bot.blinded(P.conc * 0.4);
            this.reveal(q, P.reveal);
          }
          e.end = tick;
          break;
        }
        break;
      }
      case 'anchor': this.crawl(e, dt); break;
      case 'frostline': {
        if (!this.crawl(e, dt)) { e.end = tick; break; }
        const fx = -Math.sin(e.a), fz = -Math.cos(e.a);
        for (const o of m.players.values()) {
          if (!o.alive || o.team === e.team) continue;
          const rx = o.st.x - e.x, rz = o.st.z - e.z, along = rx * fx + rz * fz, perp = Math.abs(rx * fz - rz * fx);
          if (Math.abs(along) > 0.9 || perp > e.r + 0.3 || Math.abs(o.st.y - e.y) > 2) continue;
          this.freeze(e, o);
          e.end = tick;
          break;
        }
        break;
      }
      case 'ghost': {
        const p = m.players.get(e.owner);
        if (!p || !p.alive || !(p.ghostUntil > tick)) { e.end = tick; if (p) p.ghostUntil = 0; break; }
        e.x = p.st.x; e.y = p.st.y; e.z = p.st.z;
        p.st.slowT = Math.max(p.st.slowT, 3); p.st.slowMul = Math.max(p.st.slowMul === 1 ? 0 : p.st.slowMul, P.spd);
        if (tick + 1 >= e.end) this.fx.push([FX.PULSE, e.owner, p.st.x, p.st.y + 1, p.st.z, PULSE.GHOST_OFF]);
        break;
      }
      case 'seize': case 'well': {
        if (tick < e.t0) break;
        if (tick === e.t0) this.fx.push([FX.PULSE, e.owner, e.x, e.y + 0.4, e.z, e.kind === 'seize' ? PULSE.NET : PULSE.WELL_POP + 100]);
        for (const o of this.foesNear(e, e.x, e.z, e.r, 2.5)) {
          this.pull(o, e.x, e.z, P.pull, dt);
          if (e.kind === 'seize') { if (!(o.holdUntil > tick)) this.status(o, 'held', P.hold); o.holdUntil = e.end; this.hold(o, 0.15, 0.06); }
          else this.hold(o, 0.15, 0.5);
        }
        break;
      }
      case 'guided': {
        const p = m.players.get(e.owner);
        if (p && p.alive) {   // vira para onde ela está a olhar, com limite de rotação
          const cp = Math.cos(p.pitch || 0), w = [-Math.sin(p.yaw || 0) * cp, Math.sin(p.pitch || 0), -Math.cos(p.yaw || 0) * cp], k = Math.min(1, P.turn * dt);
          const d = [e.dir[0] + (w[0] - e.dir[0]) * k, e.dir[1] + (w[1] - e.dir[1]) * k, e.dir[2] + (w[2] - e.dir[2]) * k], L = Math.hypot(...d) || 1;
          e.dir = d.map(v => v / L);
        }
        const st = P.speed * dt, d = e.dir;
        if (m.world.ray(e.x, e.y, e.z, d[0], d[1], d[2], st + 0.3) !== Infinity) { e.end = tick; break; }
        e.x += d[0] * st; e.y += d[1] * st; e.z += d[2] * st;
        break;
      }
      case 'seeker': {
        const o = m.players.get(e.tgt);
        if (!o || !o.alive) { e.end = tick; break; }
        const dx = o.st.x - e.x, dy = o.st.y + 1.4 - e.y, dz = o.st.z - e.z, d = Math.hypot(dx, dy, dz);
        if (d < 0.9) {
          this.nearsight(o, P.near); this.reveal(o, P.reveal);
          this.fx.push([FX.PULSE, e.owner, o.st.x, o.st.y + 1.4, o.st.z, PULSE.SEEKER]);
          e.end = tick; break;
        }
        const W = m.world, stp = P.speed * dt, ux = dx / d, uy = dy / d, uz = dz / d;
        if (W.ray(e.x, e.y, e.z, ux, uy, uz, stp + 0.15) === Infinity) { e.x += ux * stp; e.y += uy * stp; e.z += uz * stp; e.stuck = 0; break; }
        if (W.ray(e.x, e.y, e.z, 0, 1, 0, stp + 0.2) === Infinity && ++e.stuck < this.sec(1.5)) { e.y += stp; break; }
        // preso por baixo de um teto: contorna pelo lado mais livre
        const l = W.ray(e.x, e.y, e.z, -uz, 0, ux, 4), r = W.ray(e.x, e.y, e.z, uz, 0, -ux, 4), sg = l > r ? 1 : -1;
        if (Math.max(l, r) > stp) { e.x += -uz * sg * stp; e.z += ux * sg * stp; } else e.end = tick;
        break;
      }
      case 'jammer':
        if (tick === e.t0) {
          this.fx.push([FX.PULSE, e.owner, e.x, e.y, e.z, PULSE.JAM]);
          for (const o of this.foesNear(e, e.x, e.z, e.r, 4)) { this.suppress(o, P.sup); this.reveal(o, P.reveal); }
        }
        break;
      case 'overload': {
        const p = m.players.get(e.owner);
        if (!p || !p.alive) { e.end = tick; break; }
        e.x = p.st.x; e.y = p.st.y; e.z = p.st.z;
        p.st.slowT = Math.max(p.st.slowT, 3); p.st.slowMul = Math.max(p.st.slowMul === 1 ? 0 : p.st.slowMul, P.spd);
        if (tick >= e.next) {
          e.next = tick + this.sec(P.gap);
          this.fx.push([FX.PULSE, e.owner, e.x, e.y + 1, e.z, PULSE.OVERLOAD]);
          for (const o of this.foesNear(e, e.x, e.z, e.r, 5)) this.suppress(o, P.sup);
        }
        break;
      }
      case 'nova':
        if (tick >= e.t0 && !e.done) {
          e.done = true;
          this.fx.push([FX.PULSE, e.owner, e.x, e.y + 0.6, e.z, PULSE.NOVA]);
          for (const o of this.foesNear(e, e.x, e.z, e.r, 3)) { o.st.concT = Math.max(o.st.concT, this.sec(P.conc)); if (o.bot) o.bot.blinded(P.conc * 0.4); }
        }
        break;
      case 'wave': {
        e.x += e.vx * dt; e.z += e.vz * dt;
        const fx = -Math.sin(e.a), fz = -Math.cos(e.a);
        for (const o of m.players.values()) {
          if (!o.alive || o.team === e.team || e.hit.has(o.pid)) continue;
          const rx = o.st.x - e.x, rz = o.st.z - e.z;
          if (Math.abs(rx * fx + rz * fz) > 1.6 || Math.abs(rx * fz - rz * fx) > e.r || Math.abs(o.st.y - e.y) > 4) continue;
          e.hit.add(o.pid);
          o.st.concT = Math.max(o.st.concT, this.sec(P.conc)); if (o.bot) o.bot.blinded(P.conc * 0.4);
          o.st.slowT = Math.max(o.st.slowT, this.sec(P.slow)); o.st.slowMul = Math.min(o.st.slowMul, P.mul);
          o.st.vx += fx * 3; o.st.vz += fz * 3;
        }
        break;
      }
      case 'mine': {
        if (tick < e.t0) break;
        const f = this.foesNear(e, e.x, e.z, P.trig, 1.6);
        if (!f.length) break;
        this.fx.push([FX.PULSE, e.owner, e.x, e.y + 0.3, e.z, PULSE.MINE]);
        this.spawn({ kind: 'molly', vk: VK.SPARKS, team: e.team, owner: e.owner, x: e.x, y: e.y, z: e.z, r: P.r, end: tick + this.sec(P.dur), P: { dps: P.dps }, color: e.color });
        e.end = tick;
        break;
      }
      case 'alarm': {
        if (tick < e.t0) break;
        if (!e.tgt) {
          for (const o of this.foesNear(e, e.x, e.z, P.sense, 3)) {
            if (!m.world.clear(e.x, e.y + 0.3, e.z, o.st.x, o.st.y + 1.0, o.st.z) || this.visionBlocked(e.x, e.y + 0.3, e.z, o.st.x, o.st.y + 1.0, o.st.z)) continue;
            e.tgt = o.pid; this.fx.push([FX.PULSE, e.owner, e.x, e.y + 0.3, e.z, PULSE.ALARM + 100]); break;
          }
          break;
        }
        const o = m.players.get(e.tgt);
        if (!o || !o.alive || ++e.lost > this.sec(6)) { e.end = tick; break; }
        const dx = o.st.x - e.x, dz = o.st.z - e.z, d = Math.hypot(dx, dz);
        if (d < 1.1 && Math.abs(o.st.y - e.y) < 2) {
          this.fx.push([FX.PULSE, e.owner, e.x, e.y + 0.4, e.z, PULSE.ALARM]);
          for (const q of this.foesNear(e, e.x, e.z, 3, 2)) this.vulnerable(q, P.vuln, P.mul);
          e.end = tick; break;
        }
        e.a = Math.atan2(-dx, -dz);
        const stp = P.speed * dt, ux = dx / d, uz = dz / d;
        if (m.world.ray(e.x, e.y + 0.1, e.z, ux, 0, uz, stp + 0.3) === Infinity) { e.x += ux * stp; e.z += uz * stp; e.y = this.floorAt(e.x, e.y + 0.6, e.z, 3) + 0.2; }
        break;
      }
      case 'turret': {
        if (tick < e.t0 || tick < e.next) break;
        const hy = e.y + TURRET_H + 0.05, half = P.cone * Math.PI / 180;
        let best = null, bd = e.r;
        for (const o of m.players.values()) {
          if (!o.alive || o.team === e.team) continue;
          const dx = o.st.x - e.x, dz = o.st.z - e.z, d = Math.hypot(dx, dz);
          if (d > bd || Math.abs(o.st.y - e.y) > 6 || Math.abs(wrap(Math.atan2(-dx, -dz) - e.face)) > half) continue;
          const cy = o.st.y + 1.1;
          if (!m.world.clear(e.x, hy, e.z, o.st.x, cy, o.st.z) || this.visionBlocked(e.x, hy, e.z, o.st.x, cy, o.st.z)) continue;
          best = o; bd = d;
        }
        if (!best) { e.a += wrap(e.face - e.a) * 0.1; break; }
        e.next = tick + this.sec(P.rate);
        e.a = Math.atan2(-(best.st.x - e.x), -(best.st.z - e.z));
        const att = m.players.get(e.owner);
        this.fx.push([FX.TRACER, e.owner, e.x, hy, e.z, 0, [best.st.x, best.st.y + 1.1, best.st.z]]);
        if (att) m.damage(att, best, P.dmg, 'body', { tag: 0.35, id: 255, ability: true });
        break;
      }
      case 'lockdown':
        if (tick >= e.t0 && !e.done) {
          e.done = true;
          this.fx.push([FX.PULSE, e.owner, e.x, e.y + 1, e.z, PULSE.LOCKDOWN]);
          for (const o of this.foesNear(e, e.x, e.z, e.r, 8)) {
            o.detainUntil = tick + this.sec(P.dur); this.status(o, 'detained', P.dur);
            this.suppress(o, P.dur);
            o.st.slowT = Math.max(o.st.slowT, this.sec(P.dur)); o.st.slowMul = Math.min(o.st.slowMul, P.mul);
          }
        }
        break;
      case 'sensor': {
        if (tick < e.t0) break;
        // barulho: correr, saltar (no ar) ou disparar há menos de meio segundo
        const loud = this.foesNear(e, e.x, e.z, e.r, 3).find(o => (o.st.ground && Math.hypot(o.st.vx, o.st.vz) > RUN_MIN) || !o.st.ground || tick - (o.shotAt ?? -1e9) < this.sec(0.5));
        if (!loud) break;
        this.fx.push([FX.PULSE, e.owner, loud.st.x, loud.st.y + 1, loud.st.z, PULSE.SENSOR]);
        for (const o of this.foesNear(e, loud.st.x, loud.st.z, 4, 3)) { o.st.concT = Math.max(o.st.concT, this.sec(P.conc)); if (o.bot) o.bot.blinded(P.conc * 0.4); this.reveal(o, 1.5); }
        e.end = tick;
        break;
      }
      case 'cocoon': {
        const o = m.players.get(e.tgt);
        if (!o || !o.alive) { e.end = tick; break; }
        o.st.vx = o.st.vz = 0;
        break;
      }
    }
  }
  // linha de gelo apanhou o; casulo com caixa à volta dele (só a equipa dele o pode partir, em dynHit)
  freeze(e, o) {
    const m = this.m, P = e.P, tick = m.tick;
    const c = this.spawn({ kind: 'cocoon', vk: VK.COCOON, team: e.team, owner: e.owner, x: o.st.x, y: o.st.y, z: o.st.z, r: 0.6, end: tick + this.sec(P.dur), P, color: e.color, hp: P.hp, ks: [], tgt: o.pid });
    // a caixa fecha-se à volta dele (é dele que se trata: não o empurrar para fora)
    if (this.dynFree.length) { const k = this.dynFree.shift(); m.world.dynSet(k, o.st.x - COCOON_HW, o.st.y, o.st.z - COCOON_HW, o.st.x + COCOON_HW, o.st.y + COCOON_H, o.st.z + COCOON_HW); c.ks.push(k); }
    o.holdUntil = c.end; o.detainUntil = c.end; this.suppress(o, P.dur); this.hold(o, P.dur, 0.0);
    this.status(o, 'frozen', P.dur);
    this.fx.push([FX.PULSE, e.owner, o.st.x, o.st.y + 1, o.st.z, PULSE.FREEZE]);
  }
  // fim de vida das habilidades novas (antes de saírem da lista)
  end20(e) {
    const m = this.m, P = e.P, tick = m.tick;
    if (e.kind === 'guided') this.flashAt(e, e.x, e.y, e.z, P.blind);
    else if (e.kind === 'well') {
      this.fx.push([FX.PULSE, e.owner, e.x, e.y + 0.4, e.z, PULSE.WELL_POP]);
      for (const o of this.foesNear(e, e.x, e.z, e.r, 2.5)) this.vulnerable(o, P.vuln, P.mul);
    } else if (e.kind === 'cocoon') {
      const o = m.players.get(e.tgt);
      if (!o) return;
      o.holdUntil = 0; o.detainUntil = 0; o.st.slowT = 0; o.st.slowMul = 1; o.st.jumpT = 0;
      if (e.hp > 0 && o.alive) {                  // ninguém o partiu a tempo: morre
        const att = m.players.get(e.owner);
        this.fx.push([FX.PULSE, e.owner, o.st.x, o.st.y + 1, o.st.z, PULSE.THAW + 100]);
        if (att) m.damage(att, o, 999, 'body', { tag: 0, id: 255, ability: true });
      } else {                                    // partido pelos colegas: livre
        o.supUntil = 0;
        this.fx.push([FX.PULSE, e.owner, o.st.x, o.st.y + 1, o.st.z, PULSE.THAW]);
      }
    }
  }
  // ---------------- passo ----------------
  // assinatura (E) que recarrega sozinha, como no Valorant: por tempo (recharge, s) ou por abates (rechargeKills)
  // o tempo só conta na ronda a decorrer e com o jogador vivo; o cliente recebe {t:'rech'} para mostrar a contagem
  recharge(p) {
    const ag = this.agentOf(p); if (!ag || !p.ab || !p.alive) return;
    const a = ag.abilities.e, sl = p.ab.e; if (!a.recharge || !sl) return;
    const cur = this.charges(p).e;
    if (cur >= a.charges) { sl.rt = 0; return; }
    if (sl.rt === 0) this.m.send(p, { t: 'rech', s: 'e', left: a.recharge });
    if (++sl.rt >= this.sec(a.recharge)) {
      sl.rt = 0; this.setN(p, 'e', cur + 1);
      this.m.send(p, { t: 'rech', s: 'e', left: 0 });
      this.m.send(p, { t: 'abil', charges: this.charges(p), ult: p.ult || 0, ultReady: !!p.ab.x.ready });
    }
  }
  killCredit(p) {
    const ag = this.agentOf(p); if (!ag || !p.ab || !p.alive) return;
    const a = ag.abilities.e, sl = p.ab.e; if (!a.rechargeKills || !sl) return;
    const cur = this.charges(p).e;
    if (cur >= a.charges) { sl.kk = 0; return; }
    if (++sl.kk >= a.rechargeKills) {
      sl.kk = 0; this.setN(p, 'e', cur + 1);
      this.m.send(p, { t: 'abil', charges: this.charges(p), ult: p.ult || 0, ultReady: !!p.ab.x.ready });
    }
    this.m.send(p, { t: 'rech', s: 'e', kills: sl.kk ? a.rechargeKills - sl.kk : 0 });
  }
  update() {
    const m = this.m, W = m.world, dt = 1 / this.T, tick = m.tick;
    if (m.phase === 'live' || m.phase === 'planted') for (const p of m.players.values()) this.recharge(p);
    // curas a decorrer, revelados, rewind
    for (const p of m.players.values()) {
      if (p.alive && p.healLeft > 0) { const h = Math.min(p.healLeft, p.healRate); p.healLeft -= h; p.hp = Math.min(100, p.hp + h); }
      if (p.rewind && tick >= p.rewind.until) this.doRewind(p);
      // fim do jamming: as cargas das de movimento voltam
      if (p.supMv && !(p.supUntil > tick)) {
        if (p.st.mvN) p.st.mvN = p.supMv;
        p.supMv = null; p.supUntil = 0;
        if (p.ab) this.m.send(p, { t: 'abil', charges: this.charges(p), ult: p.ult || 0, ultReady: !!p.ab.x.ready });
      }
    }
    for (const e of this.ents) {
      const P = e.P || {};
      switch (e.kind) {
        case 'proj': this.stepProj(e, dt); break;
        case 'smoke': case 'pit': {
          if (tick < e.t0) break;
          if (e.decay) for (const o of m.players.values()) if (o.alive && o.team !== e.team && Math.hypot(o.st.x - e.x, o.st.y + 1 - e.y, o.st.z - e.z) < e.r) this.decay(e, o, e.decay * dt);
          break;
        }
        case 'molly': {
          for (const o of m.players.values()) {
            if (!o.alive || Math.hypot(o.st.x - e.x, o.st.z - e.z) > e.r || Math.abs(o.st.y - e.y) > 1.6) continue;
            if (P.heal && o.pid === e.owner) { o.hp = Math.min(100, o.hp + 12 * dt); continue; }
            if (o.team === e.team && o.pid !== e.owner) continue;
            this.dot(e, o, P.dps * dt);
          }
          break;
        }
        case 'slow':
          for (const o of m.players.values()) if (o.alive && Math.hypot(o.st.x - e.x, o.st.z - e.z) < e.r && Math.abs(o.st.y - e.y) < 2) { o.st.slowT = 10; o.st.slowMul = Math.min(o.st.slowMul, P.mul); }
          break;
        case 'stim':
          for (const o of m.players.values()) if (o.alive && o.team === e.team && Math.hypot(o.st.x - e.x, o.st.z - e.z) < e.r) { o.st.slowT = 10; o.st.slowMul = Math.max(o.st.slowMul === 1 ? 0 : o.st.slowMul, P.spd); }
          break;
        case 'strike':
          if (tick >= e.t0) for (const o of m.players.values()) if (o.alive && Math.hypot(o.st.x - e.x, o.st.z - e.z) < e.r && o.st.y < e.y + 8) this.dot(e, o, P.dps * dt, true);
          break;
        case 'gaswall': case 'firewall': case 'tidewall': {
          const full = Math.hypot(e.a - e.x, e.b - e.z);
          e.grown = Math.min(full, (e.grown || 0) + e.grow);
          const ux = (e.a - e.x) / full, uz = (e.b - e.z) / full;
          for (const o of m.players.values()) {
            if (!o.alive) continue;
            const rx = o.st.x - e.x, rz = o.st.z - e.z, s = rx * ux + rz * uz;
            if (s < 0 || s > e.grown || Math.abs(rx * uz - rz * ux) > 1.1 || o.st.y > e.y + 4.5) continue;
            if (e.kind === 'firewall') {
              if (o.pid === e.owner) o.hp = Math.min(100, o.hp + 10 * dt);
              else if (o.team !== e.team) this.dot(e, o, P.dps * dt);
            } else if (e.kind === 'tidewall') { if (o.team !== e.team) { o.st.slowT = Math.max(o.st.slowT, 10); o.st.slowMul = Math.min(o.st.slowMul, P.mul); } }
            else if (o.team !== e.team) this.decay(e, o, P.decay * dt * 3);
          }
          break;
        }
        case 'teleport':
          if (tick + 1 >= e.end) {
            const p = m.players.get(e.owner);
            if (p && p.alive) { this.fx.push([FX.TELEPORT_IN, e.owner, e.x, e.y, e.z, 0]); p.st.x = e.x; p.st.y = e.y + 0.02; p.st.z = e.z; p.st.vx = p.st.vy = p.st.vz = 0; p.teleported = tick; }
          }
          break;
        case 'flashline': {
          e.x += e.vx * dt; e.z += e.vz * dt;
          for (const o of m.players.values()) {
            if (!o.alive || o.pid === e.owner || e.hit.has(o.pid)) continue;
            if (Math.hypot(o.st.x - e.x, o.st.z - e.z) < e.r && Math.abs(o.st.y + 1 - e.y) < 2.5) { e.hit.add(o.pid); this.blind(o, P.blind, e.owner); }
          }
          break;
        }
        case 'popflash': if (tick + 1 >= e.end) this.flashAt(e, e.x, e.y, e.z, P.blind, 30); break;
        case 'aftershock':
          if (tick >= e.t0 && (tick - e.t0) % this.sec(0.6) === 0 && e.burst < P.bursts) { e.burst++; this.explode(e, e.x, e.y - 0.6, e.z, e.r, P.dmg); }
          break;
        case 'concline': case 'conccone':
          if (tick + 1 >= e.end) this.concuss(e);
          break;
        case 'trap':
          if (tick < e.t0) break;
          for (const o of m.players.values()) {
            if (!o.alive || o.team === e.team || Math.hypot(o.st.x - e.x, o.st.z - e.z) > e.r || Math.abs(o.st.y - e.y) > 1.5) continue;
            this.reveal(o, P.reveal); o.st.slowT = this.sec(P.tether); o.st.slowMul = 0.12;
            this.fx.push([FX.REVEAL, e.owner, e.x, e.y, e.z, o.pid]);
            e.end = tick; break;
          }
          break;
        case 'cam': case 'recon': case 'drone': this.stepSensor(e, dt); break;
        case 'roller': this.stepRoller(e, dt); break;
        case 'beam':
          if (tick + 1 === e.t0 + 1 || tick === e.t0) this.fireBeam(e);
          break;
        case 'lighthouse': this.stepLamp(e); break;
        case 'gravel': this.stepGravel(e); break;
        case 'bell': this.stepBell(e); break;
        case 'ram': this.stepRam(e); break;
        case 'ward':
          if (tick < e.t0) break;
          for (const o of m.players.values()) {
            if (!o.alive || o.team !== e.team || Math.hypot(o.st.x - e.x, o.st.z - e.z) > e.r || Math.abs(o.st.y - e.y) > 2) continue;
            if (o.armor < P.cap) o.armor = Math.min(P.cap, o.armor + P.rate * dt);
          }
          break;
        case 'toll':
          if (tick < e.t0 || e.rung >= P.tolls || tick < e.t0 + this.sec(P.gap * e.rung)) break;
          e.rung++;
          this.fx.push([FX.RING, e.owner, e.x, e.y + 1.2, e.z, 1]);
          for (const o of m.players.values()) {
            if (!o.alive || o.team === e.team || Math.hypot(o.st.x - e.x, o.st.z - e.z) > e.r || Math.abs(o.st.y - e.y) > 10) continue;
            o.st.concT = Math.max(o.st.concT, this.sec(P.conc)); if (o.bot) o.bot.blinded(P.conc * 0.4);
            this.reveal(o, P.reveal);
          }
          break;
        case 'roda':
          if (tick < e.t0) break;
          for (const o of m.players.values()) if (o.alive && o.team !== e.team && Math.hypot(o.st.x - e.x, o.st.z - e.z) <= e.r && Math.abs(o.st.y - e.y) < 4) this.reveal(o, P.reveal);
          break;
        case 'hive': this.stepHive(e); break;
        case 'bees': this.stepBees(e, dt); break;
        default: this.step20(e, dt); break;
        case 'nectar':
          if (tick < e.t0) break;
          for (const o of m.players.values()) {
            if (!o.alive || Math.hypot(o.st.x - e.x, o.st.z - e.z) > e.r || Math.abs(o.st.y - e.y) > 3) continue;
            if (o.team === e.team) o.hp = Math.min(100, o.hp + P.heal * dt);
            else { o.st.slowT = Math.max(o.st.slowT, 10); o.st.slowMul = Math.min(o.st.slowMul, P.mul); this.reveal(o, P.reveal); }
          }
          break;
      }
    }
    // fim de vida
    const keep = [];
    for (const e of this.ents) {
      if (tick < e.end) { keep.push(e); continue; }
      if (e.ks) { for (const k of e.ks) { m.world.dynOff(k); this.dynFree.push(k); } }
      if (e.kind === 'proj' && e.on === 'fuse') this.trigger(e);
      if (e.kind === 'roller') this.explode(e, e.x, e.y, e.z, e.P.r, e.P.dmg);
      this.end20(e);
    }
    this.ents = keep;
  }
  dot(e, o, amount, anyTeam) {
    const att = this.m.players.get(e.owner);
    o.dotAcc = (o.dotAcc || 0) + amount;
    if (o.dotAcc < 1) return;
    const d = Math.floor(o.dotAcc); o.dotAcc -= d;
    if (att) this.m.damage(att, o, d, 'body', { tag: 0, id: 255, ability: true, quiet: true });
  }
  // veneno que não mata: tira até 1 de vida
  decay(e, o, amount) {
    o.decAcc = (o.decAcc || 0) + amount;
    if (o.decAcc < 1) return;
    const d = Math.floor(o.decAcc); o.decAcc -= d;
    if (o.armor > 0) { const a = Math.min(o.armor, d); o.armor -= a; return; }
    o.hp = Math.max(1, o.hp - d);
  }
  concuss(e) {
    const m = this.m, P = e.P;
    // cone: o 7.º campo é um ponto 1 m à frente (o cliente desenha a rajada do Faro para esse lado)
    this.fx.push([FX.QUAKE, e.owner, e.x, e.y, e.z, e.kind === 'conccone' ? 1 : 0, e.kind === 'conccone' ? [e.x - Math.sin(e.a), e.y, e.z - Math.cos(e.a)] : undefined]);
    for (const o of m.players.values()) {
      if (!o.alive || o.team === e.team) continue;
      const rx = o.st.x - e.x, rz = o.st.z - e.z;
      let inside = false;
      if (e.kind === 'concline') {
        const L = Math.hypot(e.a - e.x, e.b - e.z), ux = (e.a - e.x) / L, uz = (e.b - e.z) / L, s = rx * ux + rz * uz;
        inside = s >= 0 && s <= L && Math.abs(rx * uz - rz * ux) <= e.r;
      } else {
        const d = Math.hypot(rx, rz), fx = -Math.sin(e.a), fz = -Math.cos(e.a);
        inside = d < e.r && d > 0.1 && (rx * fx + rz * fz) / d > Math.cos(P.ang * Math.PI / 360);
      }
      if (!inside || Math.abs(o.st.y - e.y) > 4) continue;
      if (P.conc) { o.st.concT = this.sec(P.conc); if (o.bot) o.bot.blinded(P.conc * 0.4); }
      // areia (Caju): cega quem está no cone e à vista (não através de paredes)
      if (P.blind && m.world.clear(e.x, e.y + 1.4, e.z, o.st.x, o.st.y + 1.4, o.st.z)) this.blind(o, P.blind, e.owner);
      if (P.knock && o.st.ground) { o.st.vy = P.knock; o.st.ground = false; }
      // vendaval (Faro): empurra para longe de quem lançou (um pouco no ar, para o chão não travar logo), abranda e revela
      if (P.push) {
        const d = Math.max(0.3, Math.hypot(rx, rz));
        o.st.vx += rx / d * P.push; o.st.vz += rz / d * P.push;
        if (o.st.ground) { o.st.vy = Math.max(o.st.vy, 2.6); o.st.ground = false; }
      }
      if (P.slow) { o.st.slowT = this.sec(P.slow); o.st.slowMul = Math.min(o.st.slowMul, P.mul); }
      if (P.reveal) this.reveal(o, P.reveal);
    }
  }
  stepProj(e, dt) {
    const W = this.m.world;
    if (e.curve) {   // órbita curva: roda a velocidade horizontal até 90° no primeiro meio segundo
      const ang = e.curve * 3.0 * dt, c = Math.cos(ang), s = Math.sin(ang);
      if (this.m.tick - e.t0 < this.sec(0.5)) { const vx = e.vx * c - e.vz * s, vz = e.vx * s + e.vz * c; e.vx = vx; e.vz = vz; }
    }
    e.vy -= (e.grav === undefined ? G : e.grav) * dt;
    const sp = Math.hypot(e.vx, e.vy, e.vz);
    if (sp < 1e-4) return;
    const d = sp * dt, ux = e.vx / sp, uy = e.vy / sp, uz = e.vz / sp;
    const t = W.ray(e.x, e.y, e.z, ux, uy, uz, d + 0.05);
    if (t === Infinity) { e.x += e.vx * dt; e.y += e.vy * dt; e.z += e.vz * dt; return; }
    // bateu
    const hx = e.x + ux * Math.max(0, t - 0.05), hy = e.y + uy * Math.max(0, t - 0.05), hz = e.z + uz * Math.max(0, t - 0.05);
    const ax = W.hitAxis, bi = W.hitBox;
    if (bi >= W.ns && !this.m.doors.hit(bi, 40)) this.dynHit(bi, 40, e.owner);
    e.x = hx; e.y = hy; e.z = hz;
    if (e.on === 'impact') { this.trigger(e); e.end = this.m.tick; return; }
    // carta do Zeca: ressalta uma vez na primeira parede e rebenta P.bounce s depois
    if (e.P && e.P.bounce && ax !== 1 && !e.bounced) {
      e.bounced = true; e.end = Math.min(e.end, this.m.tick + this.sec(e.P.bounce));
      this.fx.push([FX.PULSE, e.owner, hx, hy, hz, PULSE.BOUNCE]);
      if (ax === 0) e.vx = -e.vx * 0.85; else e.vz = -e.vz * 0.85;
      return;
    }
    if (ax === 1 && e.vy < 0) {          // chão
      if (e.on === 'land') { this.trigger(e); e.end = this.m.tick; return; }
      e.vy = -e.vy * 0.35; e.vx *= 0.6; e.vz *= 0.6;
      if (Math.abs(e.vy) < 1.2) { e.vy = 0; e.grav = 0; e.vx *= 0.9; e.vz *= 0.9; }
    } else if (ax === 1) e.vy = -e.vy * 0.4;
    else if (ax === 0) { e.vx = -e.vx * 0.45; }
    else { e.vz = -e.vz * 0.45; }
  }
  // o projétil chegou ao destino: cria o efeito
  trigger(e) {
    const P = e.P, m = this.m;
    let { x, y, z } = e;
    switch (e.then) {
      case 'smoke': this.spawn({ kind: 'smoke', vk: VK.SMOKE, team: e.team, owner: e.owner, x, y: this.floorAt(x, y + 0.5, z) + P.r * 0.5, z, r: P.r, t0: m.tick + this.sec(0.3), end: m.tick + this.sec(0.3 + P.dur), color: e.color, decay: P.decay || 0 }); break;
      case 'molly': {
        const fy = this.floorAt(x, y + 0.3, z);
        this.spawn({ kind: 'molly', vk: P.poison ? VK.ACID : P.swarm ? VK.STINGS : VK.FIRE, team: e.team, owner: e.owner, x, y: fy, z, r: P.r, end: m.tick + this.sec(P.dur), P, color: e.color });
        break;
      }
      case 'slow': this.spawn({ kind: 'slow', vk: VK.SLOW, team: e.team, owner: e.owner, x, y: this.floorAt(x, y + 0.3, z), z, r: P.r, end: m.tick + this.sec(P.dur), P, color: e.color }); break;
      case 'flash': this.flashAt(e, x, y, z, P.blind); break;
      case 'blast': {
        // lata de estilhaços (Demir): fica onde cai e rebenta P.bursts vezes (como a carga do Tecton)
        if (P.bursts) { this.spawn({ kind: 'aftershock', vk: VK.SHOCKCHARGE, team: e.team, owner: e.owner, x, y: y + 0.6, z, r: P.r, t0: m.tick + 1, end: m.tick + 1 + this.sec(0.6 * P.bursts), P, color: e.color, burst: 0 }); break; }
        this.explode(e, x, y, z, P.r, P.dmg);
        for (let k = 0; k < (P.subs || 0); k++) {
          const a = k / P.subs * Math.PI * 2 + 0.4;
          this.spawn({ kind: 'proj', vk: VK.PROJ, team: e.team, owner: e.owner, x, y: y + 0.3, z, vx: Math.cos(a) * 4.5, vy: 4, vz: Math.sin(a) * 4.5, grav: G,
            on: 'fuse', end: m.tick + this.sec(0.9 + k * 0.08), then: 'blast', P: { r: P.subR, dmg: P.subDmg }, color: e.color });
        }
        break;
      }
      case 'seize': case 'well': {
        const fy = this.floorAt(x, y + 0.5, z);
        const d0 = e.then === 'seize' ? P.fuse : P.delay, d1 = e.then === 'seize' ? P.hold : P.dur;
        this.spawn({ kind: e.then, vk: e.then === 'seize' ? VK.NET : VK.WELL, team: e.team, owner: e.owner, x, y: fy, z, r: P.r, t0: m.tick + this.sec(d0), end: m.tick + this.sec(d0 + d1), P, color: e.color });
        break;
      }
      case 'eye':
        this.spawn({ kind: 'recon', vk: VK.EYE, team: e.team, owner: e.owner, x, y: this.floorAt(x, y + 0.5, z) + 1.0, z, r: P.r, end: m.tick + this.sec(0.6 + P.interval * P.pulses), P, color: e.color, next: m.tick + this.sec(0.6), pulses: 0 });
        break;
      case 'jammer':
        this.spawn({ kind: 'jammer', vk: VK.SPIKE, team: e.team, owner: e.owner, x, y, z, r: P.r, t0: m.tick + this.sec(P.delay), end: m.tick + this.sec(P.delay + 0.8), P, color: e.color });
        break;
      case 'cove': {
        const fy = this.floorAt(x, y + 0.5, z);
        this.spawn({ kind: 'cove', vk: VK.COVE, team: e.team, owner: e.owner, x, y: fy, z, r: P.r, t0: m.tick + this.sec(0.35), end: m.tick + this.sec(0.35 + P.dur), P, color: e.color, hp: P.hp });
        break;
      }
      case 'gravnet': {
        const fy = this.floorAt(x, y + 0.5, z);
        this.fx.push([FX.PULSE, e.owner, x, fy + 0.3, z, PULSE.SNARE]);
        this.spawn({ kind: 'snare', vk: VK.SNARE, team: e.team, owner: e.owner, x, y: fy, z, r: P.r, end: m.tick + this.sec(P.dur), P, color: e.color });
        for (const o of this.foesNear(e, x, z, P.r, 2.5, fy)) { this.hold(o, P.dur, P.mul); this.status(o, 'snared', P.dur); }
        break;
      }
      case 'recon':
        this.spawn({ kind: 'recon', vk: VK.ARROW, team: e.team, owner: e.owner, x, y, z, r: P.r, end: m.tick + this.sec(0.6 + P.interval * P.pulses), P, color: e.color, next: m.tick + this.sec(0.6), pulses: 0 });
        break;
    }
  }
  // câmara, seta de reconhecimento e drone: revelam quem está à vista
  stepSensor(e, dt) {
    const m = this.m, P = e.P;
    if (e.kind === 'drone') {
      const W = m.world, sp = Math.hypot(e.vx, e.vz);
      const t = W.ray(e.x, e.y, e.z, e.vx / sp, 0, e.vz / sp, sp * dt + 0.4);
      if (t === Infinity) { e.x += e.vx * dt; e.z += e.vz * dt; } else { // vira para o lado mais livre
        const l = W.ray(e.x, e.y, e.z, -e.vz / sp, 0, e.vx / sp, 20), r = W.ray(e.x, e.y, e.z, e.vz / sp, 0, -e.vx / sp, 20);
        const s = l > r ? 1 : -1; const vx = -e.vz * s, vz = e.vx * s; e.vx = vx; e.vz = vz; e.a = Math.atan2(-e.vx, -e.vz);
      }
    }
    if (m.tick < (e.next || 0)) return;
    if (e.kind === 'recon') { if (e.pulses >= P.pulses) return; e.pulses++; e.next = m.tick + this.sec(P.interval); }
    else e.next = m.tick + this.sec(e.kind === 'cam' ? P.interval : 0.5);
    let found = 0;
    for (const o of m.players.values()) {
      if (!o.alive || o.team === e.team) continue;
      const cy = o.st.y + 1.2, d = Math.hypot(o.st.x - e.x, cy - e.y, o.st.z - e.z);
      if (d > e.r) continue;
      if (e.kind !== 'recon') {   // câmara e drone só veem para a frente
        const fx = -Math.sin(e.a), fz = -Math.cos(e.a), dd = Math.hypot(o.st.x - e.x, o.st.z - e.z);
        if (dd > 0.5 && ((o.st.x - e.x) * fx + (o.st.z - e.z) * fz) / dd < 0.4) continue;
      }
      if (!m.world.clear(e.x, e.y, e.z, o.st.x, cy, o.st.z) || this.visionBlocked(e.x, e.y, e.z, o.st.x, cy, o.st.z)) continue;
      this.reveal(o, P.reveal); found++;
    }
    if (e.kind === 'recon' || found) this.fx.push([FX.REVEAL, e.owner, e.x, e.y, e.z, found]);
  }
  stepRoller(e, dt) {
    const m = this.m, W = m.world, P = e.P, sp = Math.hypot(e.vx, e.vz);
    // persegue o inimigo mais perto à vista
    for (const o of m.players.values()) {
      if (!o.alive || o.team === e.team) continue;
      const d = Math.hypot(o.st.x - e.x, o.st.z - e.z);
      if (d < 1.2) { e.end = m.tick; return; }
      if (d < P.sense * 2.5 && W.clear(e.x, e.y + 0.2, e.z, o.st.x, o.st.y + 0.5, o.st.z)) {
        const tx = (o.st.x - e.x) / d, tz = (o.st.z - e.z) / d;
        e.vx += (tx * P.speed - e.vx) * 0.08; e.vz += (tz * P.speed - e.vz) * 0.08;
      }
    }
    const t = W.ray(e.x, e.y, e.z, e.vx / sp, 0, e.vz / sp, sp * dt + 0.3);
    if (t !== Infinity) { if (W.hitAxis === 0) e.vx = -e.vx; else e.vz = -e.vz; }
    else { e.x += e.vx * dt; e.z += e.vz * dt; e.y = this.floorAt(e.x, e.y + 0.4, e.z, 3) + 0.25; }
    e.a = Math.atan2(-e.vx, -e.vz);
  }
  // farol: o feixe roda (uma volta em P.period s); quem ele cruza, à vista e sem fumo pelo meio, fica revelado (uma vez por volta)
  stepLamp(e) {
    const m = this.m, P = e.P, tick = m.tick;
    if (tick < e.t0) return;
    e.a = wrap(e.a + 2 * Math.PI / (P.period * this.T));
    const hy = e.y + LAMP_H, half = P.width * Math.PI / 180;
    for (const o of m.players.values()) {
      if (!o.alive || o.team === e.team) continue;
      const dx = o.st.x - e.x, dz = o.st.z - e.z, d = Math.hypot(dx, dz);
      if (d > e.r || Math.abs(o.st.y - e.y) > 6) continue;
      if (d > 0.5 && Math.abs(wrap(Math.atan2(-dx, -dz) - e.a)) > half) continue;
      if (tick - (e.seen.get(o.pid) ?? -1e9) < this.sec(P.period * 0.6)) continue;
      const cy = o.st.y + 1.2;
      if (!m.world.clear(e.x, hy, e.z, o.st.x, cy, o.st.z) || this.visionBlocked(e.x, hy, e.z, o.st.x, cy, o.st.z)) continue;
      e.seen.set(o.pid, tick);
      this.reveal(o, P.reveal);
      this.fx.push([FX.REVEAL, e.owner, o.st.x, o.st.y, o.st.z, o.pid]);
    }
  }
  // colmeia: armada, solta um enxame contra o inimigo mais perto à vista; depois espera P.rearm s; gasta-se ao fim de P.swarms
  stepHive(e) {
    const m = this.m, P = e.P, tick = m.tick;
    if (tick < e.t0 || tick < e.next || e.left <= 0) return;
    let best = null, bd = e.r;
    for (const o of m.players.values()) {
      if (!o.alive || o.team === e.team) continue;
      const d = Math.hypot(o.st.x - e.x, o.st.y + 1 - e.y, o.st.z - e.z);
      if (d >= bd) continue;
      if (!m.world.clear(e.x, e.y + 0.5, e.z, o.st.x, o.st.y + 1.1, o.st.z) || this.visionBlocked(e.x, e.y + 0.5, e.z, o.st.x, o.st.y + 1.1, o.st.z)) continue;
      bd = d; best = o;
    }
    if (!best) return;
    e.left--; e.next = tick + this.sec(P.rearm);
    this.spawn({ kind: 'bees', vk: VK.BEES, team: e.team, owner: e.owner, x: e.x, y: e.y + 0.5, z: e.z, r: 0.8, end: tick + this.sec(P.life), P, color: e.color, tgt: best.pid, stuck: 0 });
    this.fx.push([FX.STING, e.owner, e.x, e.y + 0.4, e.z, 0]);
    if (e.left <= 0) e.end = tick + this.sec(1.0);     // gasta: desfaz-se logo a seguir
  }
  // enxame: voa para o peito do alvo; se uma parede o tapa, sobe por cima dela; ao chegar pica (dano, abranda, revela)
  stepBees(e, dt) {
    const m = this.m, W = m.world, P = e.P, o = m.players.get(e.tgt);
    if (!o || !o.alive) { e.end = m.tick; return; }
    const dx = o.st.x - e.x, dy = o.st.y + 1.1 - e.y, dz = o.st.z - e.z, d = Math.hypot(dx, dy, dz);
    if (d < 0.9) {
      const att = m.players.get(e.owner);
      if (att) m.damage(att, o, P.dmg, 'body', { tag: 0.5, id: 255, ability: true });
      if (o.alive) { o.st.slowT = this.sec(P.slow); o.st.slowMul = Math.min(o.st.slowMul, P.mul); }
      this.reveal(o, P.reveal);
      this.fx.push([FX.STING, e.owner, o.st.x, o.st.y + 1.1, o.st.z, 1]);
      e.end = m.tick;
      return;
    }
    const step = P.speed * dt, ux = dx / d, uy = dy / d, uz = dz / d;
    if (W.ray(e.x, e.y, e.z, ux, uy, uz, step + 0.15) === Infinity) { e.x += ux * step; e.y += uy * step; e.z += uz * step; e.stuck = 0; return; }
    if (W.ray(e.x, e.y, e.z, 0, 1, 0, step + 0.2) === Infinity && ++e.stuck < this.sec(0.8)) { e.y += step; return; }
    e.end = m.tick;                                     // encurralado: dispersa
  }
  // cascalho: quem corre (mais depressa do que a andar) ou está no ar por cima dele é revelado, no máximo uma vez por segundo
  stepGravel(e) {
    const m = this.m, P = e.P, tick = m.tick;
    if (tick < e.t0) return;
    for (const o of m.players.values()) {
      if (!o.alive || o.team === e.team || Math.hypot(o.st.x - e.x, o.st.z - e.z) > e.r || o.st.y < e.y - 0.5 || o.st.y > e.y + 1.6) continue;
      if (o.st.ground && Math.hypot(o.st.vx, o.st.vz) <= RUN_MIN) continue;
      if (tick - (e.seen.get(o.pid) ?? -1e9) < this.sec(1.0)) continue;
      e.seen.set(o.pid, tick);
      this.reveal(o, P.reveal);
      this.fx.push([FX.RING, e.owner, o.st.x, o.st.y, o.st.z, 2]);
    }
  }
  // sino: armado e a descansar (P.rearm); toca quando vê um inimigo; atordoa e revela todos os inimigos que vê
  stepBell(e) {
    const m = this.m, P = e.P, tick = m.tick;
    if (tick < e.t0 || tick < e.next) return;
    const hy = e.y + BELL_H, seen = [];
    for (const o of m.players.values()) {
      if (!o.alive || o.team === e.team) continue;
      const cy = o.st.y + 1.2;
      if (Math.hypot(o.st.x - e.x, cy - hy, o.st.z - e.z) > e.r) continue;
      if (!m.world.clear(e.x, hy, e.z, o.st.x, cy, o.st.z) || this.visionBlocked(e.x, hy, e.z, o.st.x, cy, o.st.z)) continue;
      seen.push(o);
    }
    if (!seen.length) return;
    e.next = tick + this.sec(P.rearm);
    this.fx.push([FX.RING, e.owner, e.x, hy, e.z, 0]);
    for (const o of seen) {
      o.st.concT = Math.max(o.st.concT, this.sec(P.conc)); if (o.bot) o.bot.blinded(P.conc * 0.4);
      this.reveal(o, P.reveal);
    }
  }
  // rasteira: segue o Caju durante a investida; o primeiro inimigo a menos de P.r é varrido (dano, ao ar, atordoado)
  stepRam(e) {
    const m = this.m, P = e.P, p = m.players.get(e.owner);
    if (!p || !p.alive) { e.end = m.tick; return; }
    e.x = p.st.x; e.y = p.st.y; e.z = p.st.z;
    for (const o of m.players.values()) {
      if (!o.alive || o.team === e.team) continue;
      const dx = o.st.x - p.st.x, dz = o.st.z - p.st.z, d = Math.hypot(dx, dz);
      if (d > P.r || Math.abs(o.st.y - p.st.y) > 1.4) continue;
      m.damage(p, o, P.dmg, 'body', { tag: 0.5, id: 255, ability: true });
      this.fx.push([FX.KICK, e.owner, o.st.x, o.st.y + 0.4, o.st.z, 1]);
      if (o.alive) {
        o.st.concT = Math.max(o.st.concT, this.sec(P.conc)); if (o.bot) o.bot.blinded(P.conc * 0.4);
        const n = Math.max(0.3, d);
        o.st.vx += dx / n * 2.5 + p.st.vx * 0.25; o.st.vz += dz / n * 2.5 + p.st.vz * 0.25; o.st.vy = P.up; o.st.ground = false;
      }
      e.end = m.tick;
      return;
    }
  }
  // meia-lua: tudo instantâneo à volta do Caju (só quem está à vista, sem paredes pelo meio)
  spinKick(p, P) {
    const m = this.m;
    this.fx.push([FX.KICK, p.pid, p.st.x, p.st.y + 1, p.st.z, 0]);
    for (const o of m.players.values()) {
      if (!o.alive || o.team === p.team) continue;
      const dx = o.st.x - p.st.x, dz = o.st.z - p.st.z, d = Math.hypot(dx, dz);
      if (d > P.r || Math.abs(o.st.y - p.st.y) > 1.6) continue;
      if (!m.world.clear(p.st.x, p.st.y + 1.0, p.st.z, o.st.x, o.st.y + 1.0, o.st.z)) continue;
      m.damage(p, o, P.dmg, 'body', { tag: 0.5, id: 255, ability: true });
      if (!o.alive) continue;
      o.st.concT = Math.max(o.st.concT, this.sec(P.conc)); if (o.bot) o.bot.blinded(P.conc * 0.4);
      const n = Math.max(0.3, d);
      o.st.vx += dx / n * P.push; o.st.vz += dz / n * P.push;
      if (o.st.ground) { o.st.vy = Math.max(o.st.vy, 2.4); o.st.ground = false; }
    }
  }
  // abate (match.kill): o Caju dentro da roda dele cura-se e recupera a meia-lua e a rasteira
  onKill(att, vic) {
    if (!att || !att.alive || !att.ab) return;
    const tick = this.m.tick;
    const e = this.ents.find(r => r.kind === 'roda' && r.owner === att.pid && tick >= r.t0 && tick < r.end && Math.hypot(att.st.x - r.x, att.st.z - r.z) <= r.r + 0.5);
    if (!e) return;
    att.hp = Math.min(100, att.hp + e.P.heal);
    const ag = this.agentOf(att);
    for (const s of ['c', 'q', 'e']) { const a = ag.abilities[s]; if (a.kind === 'spin' || (a.p && a.p.ram)) this.setN(att, s, a.charges); }
    this.fx.push([FX.HEAL, att.pid, att.st.x, att.st.y + 1, att.st.z, 0]);
    this.m.send(att, { t: 'abil', charges: this.charges(att), ult: att.ult || 0, ultReady: !!att.ab.x.ready });
  }
  fireBeam(e) {
    const m = this.m, att = m.players.get(e.owner); if (!att) return;
    const d = e.dir, P = e.P;
    this.fx.push([FX.BEAM, e.owner, e.x, e.y, e.z, 0, [e.a, e.ey, e.b]]);
    for (const o of m.players.values()) {
      if (!o.alive || o.team === e.team) continue;
      for (const hy of [0.6, 1.2, 1.6]) {
        const vx = o.st.x - e.x, vy = o.st.y + hy - e.y, vz = o.st.z - e.z, s = vx * d[0] + vy * d[1] + vz * d[2];
        if (s < 0 || s > P.range) continue;
        const px = vx - d[0] * s, py = vy - d[1] * s, pz = vz - d[2] * s;
        if (Math.hypot(px, py, pz) < e.r) { m.damage(att, o, P.dmg, 'body', { tag: 0.5, id: 255, ability: true }); this.reveal(o, 1.5); break; }
      }
    }
  }
  doRewind(p) {
    const r = p.rewind; p.rewind = null;
    const m = this.m;
    this.fx.push([FX.TELEPORT_IN, p.pid, r.x, r.y, r.z, 1]);
    if (!p.alive) { m.revive(p, [r.x, r.y, r.z]); return; }
    p.st.x = r.x; p.st.y = r.y; p.st.z = r.z; p.st.vx = p.st.vy = p.st.vz = 0; p.hp = 100;
  }
  // chamado por match.kill antes de dar a morte: o rewind salva-o
  saves(p) {
    if (p.rewind && this.m.tick < p.rewind.until) { p.alive = false; this.doRewind(p); return true; }
    return false;
  }
  clear() {
    for (const e of this.ents) if (e.ks) for (const k of e.ks) { this.m.world.dynOff(k); this.dynFree.push(k); }
    this.ents = []; this.fx = [];
  }

  // ---------------- rede ----------------
  // entidades: [u16 id][u8 vk][u8 team<<4|state][u8 owner][f32 x y z a b][u8 r*10][u16 ticks restantes /4][u16 ticks até ativar /4]
  write(w) {
    const tick = this.m.tick;
    const list = this.ents.filter(e => e.vk);
    w.u8(Math.min(255, list.length));
    for (const e of list.slice(0, 255)) {
      const st = (BREAKABLE[e.kind] || e.kind === 'cove') ? Math.min(15, Math.max(0, Math.ceil(e.hp / (e.P.hp / 15))))
        : e.kind === 'hive' ? (tick >= e.t0 && tick >= e.next && e.left > 0 ? 1 : 0) : 0;
      w.u16(e.id).u8(e.vk).u8((e.team << 4) | st).u8(e.owner);
      const lw = LINE_WALLS[e.kind];
      w.f32(e.x).f32(e.y).f32(e.z).f32(lw ? e.x + (e.a - e.x) * ((e.grown || 0) / Math.max(0.01, Math.hypot(e.a - e.x, e.b - e.z))) : e.a)
        .f32(lw ? e.z + (e.b - e.z) * ((e.grown || 0) / Math.max(0.01, Math.hypot(e.a - e.x, e.b - e.z))) : e.b);
      w.u8(Math.min(255, Math.round(e.r * 10))).u16(Math.max(0, Math.ceil((e.end - tick) / 4))).u16(Math.max(0, Math.ceil((e.t0 - tick) / 4)));
    }
  }
  flushFx() {
    for (const f of this.fx) {
      this.m.pushEvent(4, w => {
        w.u8(f[0]).u8(f[1]).f32(f[2]).f32(f[3]).f32(f[4]).u8(f[5] & 255);
        const ex = f[6]; w.u8(ex ? 1 : 0); if (ex) w.f32(ex[0]).f32(ex[1]).f32(ex[2]);
      });
    }
    this.fx = [];
  }
}

function wrap(a) { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; }
const LAMP_HW = 0.22, LAMP_H = 1.5;     // poste do farol: meia largura e altura (m)
const BELL_HW = 0.24, BELL_H = 0.6;     // sino da Suzu: meia largura e altura (m)
const TURRET_HW = 0.22, TURRET_H = 0.7;  // torre da Halmi
const LOCK_HW = 0.4, LOCK_H = 1.3;       // máquina do lockdown da Halmi
const COCOON_HW = 0.55, COCOON_H = 2.1;  // casulo de gelo do Tapio
const RUN_MIN = 4.3;                    // m/s: acima disto é correr (a andar o mais rápido é 6,75 × 0,6 = 4,05)
function segSphere(ax, ay, az, bx, by, bz, cx, cy, cz, r) {
  const dx = bx - ax, dy = by - ay, dz = bz - az, L2 = dx * dx + dy * dy + dz * dz;
  let t = L2 > 0 ? ((cx - ax) * dx + (cy - ay) * dy + (cz - az) * dz) / L2 : 0;
  t = Math.max(0, Math.min(1, t));
  const px = ax + dx * t - cx, py = ay + dy * t - cy, pz = az + dz * t - cz;
  return px * px + py * py + pz * pz < r * r;
}
function segSeg2(ax, az, bx, bz, cx, cz, dx, dz) {
  const o = (px, pz, qx, qz, rx, rz) => Math.sign((qx - px) * (rz - pz) - (qz - pz) * (rx - px));
  return o(ax, az, bx, bz, cx, cz) !== o(ax, az, bx, bz, dx, dz) && o(cx, cz, dx, dz, ax, az) !== o(cx, cz, dx, dz, bx, bz);
}
