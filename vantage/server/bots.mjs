// VANTAGE - bots com comportamento humano: veem só o que está à vista (campo de visão + linha de vista),
// reagem com atraso, apontam com erro e velocidade limitada, param para disparar (counter-strafe),
// disparam em rajadas curtas e compensam o recuo só em parte. Nunca sabem onde estão os inimigos sem os ver/ouvir.
import { BTN, eyeH } from './sim.mjs';

const DEG = Math.PI / 180;
const wrap = a => { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; };
const rnd = (a, b) => a + Math.random() * (b - a);
const gauss = () => { let u = 0; while (u === 0) u = Math.random(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * Math.random()); };

// pontos de entrada e de defesa, a partir dos callouts do mapa (meta.bots; sem isso, os nomes do LUMEN)
function planFor(meta) {
  const C = Object.fromEntries((meta.callouts || []).map(c => [c[0], [c[1], c[2]]]));
  const P = (n, dx = 0, dz = 0) => C[n] ? [C[n][0] + dx, C[n][1] + dz, 0] : null;
  const keep = a => a.filter(Boolean);
  // mapa com pontos próprios (meta.bots: {A|B|mid: {entry, hold: [[callout, dx, dz], ...], look: callout}})
  if (meta.bots) {
    // 4.º valor opcional: altura do ponto (ficar em cima do Gantry, por exemplo)
    const L = l => keep((l || []).map(e => { const q = P(e[0], e[1] || 0, e[2] || 0); if (q) q[2] = e[3] || 0; return q; }));
    const out = {};
    // um plano por site do mapa (A, B e, nos mapas de três sites, C) e o do meio
    for (const k of [...Object.keys(meta.sites || { A: 0, B: 0 }), 'mid']) { const d = meta.bots[k] || {}; out[k] = { entry: L(d.entry), hold: L(d.hold), look: d.look ? P(d.look) : null }; }
    return out;
  }
  return {
    A: { entry: keep([P('A Main'), P('Olive')]), hold: keep([P('A Site', 2, 2), P('Balcony'), P('Olive', -2, 0)]), look: P('A Main') },
    B: { entry: keep([P('B Main'), P('Bazaar')]), hold: keep([P('B Site', 2, -2), P('Dock'), P('Bazaar')]), look: P('B Main') },
    mid: { hold: keep([P('Bakery'), P('Plaza', -3, 0)]), look: P('Mid Top') },
  };
}

export class Bot {
  constructor(m, pid) {
    this.m = m; this.pid = pid;
    // pontaria de uma pessoa (modelo e números em test/bot_duel.mjs):
    // - reação: tempo base + mais tempo para alvos longe e fora do centro do ecrã (num telemóvel vê-se mal ao longe)
    // - arranque da mira pela lei de Fitts: tempo = a + b·log2(ângulo/largura do alvo + 1)
    // - o movimento rápido acaba com erro proporcional ao ângulo (lei de Schmidt) e depois corrige
    // - a seguir um alvo vê-o com atraso (perseguição visual) e com tremor; quem faz ADAD é difícil de acertar
    // - cabeça só às vezes: no Valorant a % de cabeça típica é 12–22%
    const S = m.mode === 'practice'
      // treino: quem está a começar no telemóvel tem de conseguir ganhar duelos
      ? { react: [0.36, 0.5], turn: [200, 300], fitts: [0.075, 0.1], endK: [0.1, 0.16], base: [1.2, 2.0], lag: [0.13, 0.19], lead: [0, 0.25], tremor: [0.8, 1.3], head: [0.12, 0.25], comp: [0.15, 0.4] }
      : { react: [0.22, 0.32], turn: [280, 440], fitts: [0.05, 0.07], endK: [0.06, 0.1], base: [0.6, 1.1], lag: [0.07, 0.11], lead: [0.3, 0.6], tremor: [0.35, 0.7], head: [0.4, 0.55], comp: [0.35, 0.65] };
    const pick = k => rnd(S[k][0], S[k][1]);
    this.react = pick('react'); this.turn = pick('turn'); this.fitts = pick('fitts'); this.endK = pick('endK');
    this.base = pick('base'); this.lag = pick('lag'); this.lead = pick('lead'); this.tremor = pick('tremor'); this.headRatio = pick('head'); this.comp = pick('comp');
    this.nx = 0; this.ny = 0;          // tremor da mão (graus), processo de Ornstein-Uhlenbeck
    this.yaw = 0; this.pitch = 0;
    this.newRound();
  }
  get p() { return this.m.players.get(this.pid); }
  newRound() {
    this.path = null; this.pi = 0; this.goal = null; this.target = null; this.seen = new Map();
    this.bought = false; this.buyAt = this.m.tick + Math.round(rnd(0.6, 3) * this.m.T);
    this.holdPos = null; this.holdLook = null; this.stuck = 0; this.lastPos = null; this.burst = 0; this.pauseUntil = 0;
    this.heard = null; this.strafe = 0; this.strafeUntil = 0; this.reloadWant = false; this.task = null; this.useHold = false;
    const p = this.p; if (p) { this.yaw = p.spawnYaw || 0; this.pitch = 0; }
  }
  hear(src, radius) {
    const p = this.p; if (!p) return;
    const d = Math.hypot(src.st.x - p.st.x, src.st.z - p.st.z);
    if (d < radius) this.heard = { x: src.st.x, y: src.st.y, z: src.st.z, tick: this.m.tick };
  }
  hurt(att) { if (att && att.st) this.heard = { x: att.st.x, y: att.st.y, z: att.st.z, tick: this.m.tick }; }
  blinded(s) { this.blindUntil = this.m.tick + Math.round(s * this.m.T); this.target = null; }
  spikePlanted() { this.path = null; this.task = null; }

  // ---------- decisões ----------
  plan() {
    const m = this.m, p = this.p, s = m.spike;
    const atk = p.team === m.atk;
    const PLAN = m.botPlan || (m.botPlan = planFor(m.world.map.meta));
    // TDM: caça — vai para perto de um inimigo vivo ao calhas (sem spike para atacar ou defender)
    if (m.mode === 'tdm') {
      const foes = [...m.players.values()].filter(q => m.hostile(p, q) && q.alive);   // Deathmatch: todos
      const f = foes[Math.floor(Math.random() * foes.length)];
      if (f) return { to: this.near(f.st.x, f.st.z, 4), why: 'hunt', at: m.tick };
    }
    if (!m.botSite || m.botSiteRound !== m.round) m.pickBotSite();
    if (atk) {
      // alturas dos destinos (sites elevados, como o cais B do KILN: meta.siteY); sem isso, o chão (LUMEN)
      const hy = y => (m.world.map.meta.siteY ? y : 0);
      if (s && s.state === 'dropped') return { to: [s.x, s.z, hy(s.y)], why: 'pick' };
      if (s && s.state === 'planted') return { to: [...this.near(s.x, s.z, 6), hy(s.y)], why: 'post', look: [s.x, s.z] };
      const site = m.botSite, P = PLAN[site], sy = (m.world.map.meta.siteY || {})[site] || 0;
      if (s && s.carrier === p.pid) {
        const r = m.world.map.meta.sites[site];
        return { to: [(r[0] + r[2]) / 2 + rnd(-3, 3), (r[1] + r[3]) / 2 + rnd(-3, 3), sy], why: 'plant', via: P.entry[0] };
      }
      const e = P.entry[Math.random() < 0.7 ? 0 : 1];
      const r = m.world.map.meta.sites[site];
      return { to: [rnd(r[0] + 2, r[2] - 2), rnd(r[1] + 2, r[3] - 2), sy], via: e, why: 'push' };
    }
    if (s && s.state === 'planted') return { to: [s.x, s.z, m.world.map.meta.siteY ? s.y : 0], why: 'defuse' };
    // defensores: dois em cada site, um pode ir para mid
    const mates = m.team(p.team).filter(q => q.alive).map(q => q.pid).sort((a, b) => a - b);
    const idx = mates.indexOf(p.pid);
    // dois sites: A, B, A, meio (como sempre); três sites: um em cada, depois o segundo no A e no C (2-1-2, como no
    // Valorant), o meio só com 6 ou mais
    const keys = Object.keys(m.world.map.meta.sites || {});
    let where, hi;
    if (keys.length > 2) {
      const order = [...keys, keys[0], keys[keys.length - 1], 'mid'];
      const j = idx % order.length; where = order[j];
      hi = order.slice(0, j).filter(w => w === where).length;
    } else { where = ['A', 'B', 'A', 'mid'][idx % 4]; hi = idx >> 1; }
    const P = PLAN[where] && PLAN[where].hold.length ? PLAN[where] : PLAN.A;
    const h = P.hold[hi % P.hold.length];
    return { to: [h[0], h[1], h[2] || 0], why: 'hold', look: P.look };
  }
  near(x, z, r) { const a = rnd(0, 2 * Math.PI); return [x + Math.cos(a) * r * rnd(0.3, 1), z + Math.sin(a) * r * rnd(0.3, 1)]; }

  setPath(to, via) {
    const p = this.p, nav = this.m.nav;
    if (this.m.navBudget <= 0) { this.path = null; this.pendingPath = [to, via]; return; }
    this.m.navBudget--; this.pendingPath = null;
    let pts = null;
    if (via) {
      const a = nav.path(p.st.x, p.st.z, via[0], via[1]), b = nav.path(via[0], via[1], to[0], to[1], to[2] || 0);
      if (a && b) pts = a.concat(b.slice(1));
    }
    if (!pts) pts = nav.path(p.st.x, p.st.z, to[0], to[1], to[2] || 0);
    if (!pts && to[2] > 0.5) pts = nav.path(p.st.x, p.st.z, to[0], to[1]);   // altura sem caminho (topo de uma caixa): o chão perto
    this.path = pts; this.pi = 1;
  }

  buy() {
    const p = this.p, m = this.m, c = p.credits;
    // Deathmatch: armas de graça; cada bot tem a sua preferida e às vezes muda (sem escudo nem habilidades para comprar)
    if (m.dm) {
      if (p.st.inv[0] >= 0 && Math.random() < 0.7) return;
      const pool = ['vanguard', 'vanguard', 'phase', 'phase', 'halberd', 'hornet', 'mastiff', 'kestrel', 'outrider', 'gavel', 'longbow'];
      m.buy(p, pool[Math.floor(Math.random() * pool.length)]);
      if (Math.random() < 0.4) m.buy(p, ['needle', 'jackal', 'verdict'][Math.floor(Math.random() * 3)]);
      return;
    }
    const opts = [];
    if (c >= 3900) opts.push(['vanguard', 'phase'][Math.floor(Math.random() * 2)], 'heavy');
    else if (c >= 3300) opts.push(['vanguard', 'phase'][Math.floor(Math.random() * 2)], 'light');
    else if (c >= 2000 && m.round > 1) opts.push(['hornet', 'mastiff', 'kestrel'][Math.floor(Math.random() * 3)], 'light');
    else if (m.round === 1 || m.round === m.cfg.rounds.half + 1) opts.push(['light', 'needle', 'verdict', 'jackal', 'buzz'][Math.floor(Math.random() * 5)]);
    else if (c >= 1300 && Math.random() < 0.5) opts.push('verdict', 'light');
    for (const it of opts) m.buy(p, it);
    // habilidades: compra o que puder depois das armas (primeiro c, depois q)
    for (let k = 0; k < 2; k++) for (const s of ['c', 'q']) if (p.credits >= 500 || m.round === 1 || Math.random() < 0.5) m.buy(p, s);
  }

  // ---------- perceção (só o que é visível) ----------
  perceive() {
    const m = this.m, p = this.p, st = p.st, C = m.cfg.move;
    if (this.blindUntil && m.tick < this.blindUntil) { this.target = null; return; }
    const ex = st.x, ey = st.y + eyeH(st, C), ez = st.z;
    let best = null, bestD = 1e9;
    for (const q of m.players.values()) {
      if (!m.hostile(p, q) || !q.alive) continue;
      const dx = q.st.x - ex, dz = q.st.z - ez, d = Math.hypot(dx, dz);
      const ang = Math.abs(wrap(Math.atan2(-dx, -dz) - this.yaw));
      if (ang > 55 * DEG && d > 2.5) continue;
      const qh = q.st.y + 1.5 - 0.45 * q.st.duck, qb = q.st.y + 1.1 - 0.35 * q.st.duck;
      if (this.smoked(ex, ey, ez, q.st.x, qh, q.st.z)) continue;
      if (!m.world.clear(ex, ey, ez, q.st.x, qh, q.st.z) && !m.world.clear(ex, ey, ez, q.st.x, qb, q.st.z)) continue;
      this.seen.set(q.pid, { x: q.st.x, y: q.st.y, z: q.st.z, tick: m.tick });
      // partilha com a equipa (como uma call de voz)
      for (const mate of m.allies(p)) if (mate.bot && !mate.bot.seen.has(q.pid)) mate.bot.heard = { x: q.st.x, y: q.st.y, z: q.st.z, tick: m.tick + Math.round(0.6 * m.T) };
      if (d < bestD) { bestD = d; best = q; }
    }
    if (best) {
      // bot que vê um inimigo marca-o para os humanos da equipa (no máximo um a cada 6 s por bot, e não repete
      // o mesmo inimigo marcado há menos de 4 s por outro colega)
      if ((!this.target || this.target.pid !== best.pid) && m.tick - (this.lastPing || -1e9) > 6 * m.T && m.allies(p).some(q => q.conn)) {
        const tp = m.teamPinged || (m.teamPinged = new Map()), key = p.team + ':' + best.pid;
        if (m.tick - (tp.get(key) || -1e9) > 4 * m.T) {
          tp.set(key, m.tick); this.lastPing = m.tick;
          m.teamPing(p, 'enemy', best.st.x, best.st.y + 1.2, best.st.z);
        }
      }
      if (!this.target || this.target.pid !== best.pid) {
        // ver custa mais longe e fora do centro; quem já o ouviu/esperava ali reage mais depressa
        const dx = best.st.x - ex, dz = best.st.z - ez, d = Math.hypot(dx, dz);
        const ang = Math.abs(wrap(Math.atan2(-dx, -dz) - this.yaw)) / DEG;
        const known = this.heard && Math.hypot(this.heard.x - best.st.x, this.heard.z - best.st.z) < 6 && m.tick - this.heard.tick < 3 * m.T;
        const r = (this.react + Math.min(0.15, d * 0.005) + Math.min(0.12, ang / 55 * 0.12) + rnd(0, 0.07)) * (known ? 0.82 : 1);
        this.target = { pid: best.pid, since: m.tick, react: m.tick + Math.round(r * m.T), head: Math.random() < this.headRatio, flick: null };
      }
      this.target.lost = 0;
    } else if (this.target) {
      this.target.lost = (this.target.lost || 0) + 1;
      if (this.target.lost > 6) this.target = null;
    }
  }
  smoked(ax, ay, az, bx, by, bz) {
    return this.m.abil ? this.m.abil.visionBlocked(ax, ay, az, bx, by, bz) : false;
  }

  // ---------- habilidades (decisões simples, como um jogador médio) ----------
  // devolve true se usou alguma (o botão vai neste tick, com a mira virada para o alvo)
  useAbilities(inp) {
    const m = this.m, p = this.p, st = p.st, ag = m.agents.find(a => a.key === p.agent);
    if (!ag || !p.ab || m.dm || m.tick < (this.abilAt || 0)) return false;
    if (m.tick % 16 !== this.pid % 16) return false;
    const ch = m.abil.charges(p), atk = p.team === m.atk, s = m.spike;
    const site = m.world.map.meta.sites[m.botSite || 'A'];
    const siteC = [(site[0] + site[2]) / 2, (site[1] + site[3]) / 2];
    const dSite = Math.hypot(siteC[0] - st.x, siteC[1] - st.z);
    const press = (slot, at, pitch = 0) => {
      if (at) { inp.yaw = Math.atan2(-(at[0] - st.x), -(at[1] - st.z)); inp.pitch = pitch; this.yaw = inp.yaw; this.pitch = pitch; }
      inp.btn |= { c: BTN.AB1, q: BTN.AB2, e: BTN.AB3, x: BTN.ULT }[slot];
      this.abilAt = m.tick + Math.round(rnd(1.5, 4) * m.T);
      return true;
    };
    for (const slot of ['x', 'e', 'q', 'c']) {
      const a = ag.abilities[slot], k = a.kind;
      const ready = slot === 'x' ? (p.ab.x.ready || p.ab.x.active > 0) : ch[slot] > 0;
      // Zeca: com a fenda no chão (já longe), salta para ela
      if (k === 'anchor' && m.abil.ents.some(e => e.kind === 'anchor' && e.owner === p.pid && Math.hypot(e.x - st.x, e.z - st.z) > 12)) return press(slot, null);
      if (!ready) continue;
      if (k === 'heal' && p.hp < 65 && !this.target) return press(slot, null);
      if (k === 'reveal' && m.phase === 'live') return press(slot, null);
      if (k === 'rewind' && this.target && p.hp < 80) return press(slot, null);
      // Saba: a corte da rainha quando há luta perto (cura os colegas e abranda quem entra)
      if (k === 'nectar' && this.target && m.tick >= this.target.react) return press(slot, null);
      // Suzu: as badaladas quando há luta (ou para segurar o site depois de plantado); o amuleto quando o escudo está em baixo
      if (k === 'toll' && ((this.target && m.tick >= this.target.react) || (!atk && s && s.state === 'planted'))) return press(slot, null);
      if (k === 'ward' && p.armor < 25 && !this.target && m.phase === 'live') return press(slot, null);
      // Caju: perto de um inimigo à vista, areia, rasteira para cima dele e meia-lua quando está colado; a roda para entrar na luta
      const tg = this.target && m.tick >= this.target.react ? m.players.get(this.target.pid) : null;
      const tgD = tg && tg.alive ? Math.hypot(tg.st.x - st.x, tg.st.z - st.z) : 1e9;
      if (k === 'roda' && tg && tgD < 14) return press(slot, null);
      // elenco de 20: ultimates de luta, fantasma para fugir com pouca vida, gelo em quem está à vista
      if ((k === 'seekers' || k === 'overload') && tg && tgD < 30) return press(slot, null);
      if (k === 'ghost' && this.target && p.hp < 45) return press(slot, null);
      if (k === 'cocoon' && tg && tgD < a.p.len * 0.8) return press(slot, [tg.st.x, tg.st.z], 0);
      if (k === 'lockdown' && !atk && tg && tgD < a.p.r * 0.7) return press(slot, null, -0.5);
      if (k === 'spin' && tgD < a.p.r * 0.9) return press(slot, [tg.st.x, tg.st.z], 0);
      if (k === 'conccone' && a.p.blind && tgD < a.p.len * 0.9) return press(slot, [tg.st.x, tg.st.z], 0);
      if (k === 'dash' && a.p.ram && tgD > 2 && tgD < 7) { inp.mx = 0; inp.mz = 1; return press(slot, [tg.st.x, tg.st.z], 0); }
      const hot = this.heard && m.tick - this.heard.tick < 3 * m.T ? [this.heard.x, this.heard.z] : null;
      // atacantes a entrar no site: fumos para as entradas dos defensores, clarão, granada
      if (atk && m.phase === 'live' && dSite < 26 && dSite > 8) {
        if (k === 'smoke' && a.p.place === 'aim') return press(slot, [siteC[0] + rnd(-4, 4), siteC[1] + rnd(-4, 4)], -0.05);
        if ((k === 'smoke' && a.p.place === 'throw') || k === 'gaswall' || k === 'firewall' || k === 'tidewall' || k === 'cove') return press(slot, siteC, 0.25);
        if (k === 'flash' || k === 'flashwall' || k === 'flashline' || k === 'recon' || k === 'drone' || k === 'concline' || k === 'guided' || k === 'eye' || k === 'decoy') return press(slot, siteC, 0.12);
        if (k === 'blast' || k === 'roller' || k === 'aftershock' || k === 'seize' || k === 'well' || k === 'jammer') return press(slot, siteC, 0.3);
        if (k === 'strike' || (k === 'conccone' && !a.p.blind) || k === 'pit' || k === 'wave' || k === 'divide' || k === 'anchor') return press(slot, siteC, 0);
        if (k === 'nova') return press(slot, [siteC[0] + rnd(-3, 3), siteC[1] + rnd(-3, 3)], -0.05);
        if (k === 'lighthouse') return press(slot, siteC, -0.35);
      }
      // depois de plantar: impedir o desarme
      if (atk && s && s.state === 'planted' && hot && (k === 'molly' || k === 'strike' || k === 'blast')) return press(slot, [s.x, s.z], 0.35);
      // defensores: armadilha e câmara no início da ronda, fumos/lentos quando ouvem passos
      if (!atk && m.phase === 'live' && m.tick < m.phaseEnd - Math.round(80 * m.T)) {
        if ((k === 'trap' || k === 'cam' || k === 'hive' || k === 'lighthouse' || k === 'bell' || k === 'gravel' || k === 'mine' || k === 'alarm' || k === 'turret' || k === 'sensor') && !this.target) return press(slot, siteC, -0.2);
      }
      if (!atk && hot && !this.target) {
        if (k === 'slow' || k === 'molly' || k === 'blast' || k === 'gravnet' || k === 'well' || k === 'seize') return press(slot, hot, 0.3);
        if (k === 'mesh') return press(slot, hot, -0.3);
        if (k === 'smoke' && a.p.place === 'aim') return press(slot, hot, -0.05);
        if (k === 'flash' || k === 'flashwall') return press(slot, hot, 0.1);
      }
      if (!atk && s && s.state === 'planted' && (k === 'smoke' && a.p.place === 'aim')) return press(slot, [s.x, s.z], -0.05);
      // ultimates de combate
      if ((k === 'knives' || k === 'beams' || k === 'rocket') && this.target && m.tick >= this.target.react) return press(slot, null);
    }
    return false;
  }

  // ---------- um tick ----------
  think() {
    const m = this.m, p = this.p, st = p.st, C = m.cfg.move, T = m.T;
    const inp = { tick: m.tick, mx: 0, mz: 0, yaw: this.yaw, pitch: this.pitch, btn: 0, slot: 0, lag: 0 };
    // campo de tiro: alvo que nunca dispara; metade fica parada, a outra metade anda de lado (2,6 s num sentido e no outro)
    // e de vez em quando agacha; vira-se para o humano mais perto
    if (m.range) {
      inp.slot = 2;
      if (m.phase !== 'live') return this.finish(inp);
      let best = null, bd = 1e9;
      for (const q of m.players.values()) if (!q.bot && q.alive) { const d = Math.hypot(q.st.x - st.x, q.st.z - st.z); if (d < bd) { bd = d; best = q; } }
      if (best) this.yaw = Math.atan2(-(best.st.x - st.x), -(best.st.z - st.z));
      inp.yaw = this.yaw;
      if (this.pid % 2 === 1) {
        const ph = Math.floor((m.tick + this.pid * 53) / Math.round(1.3 * T)) % 2;
        inp.mx = ph ? 1 : -1;
        if (Math.floor((m.tick + this.pid * 17) / Math.round(3.1 * T)) % 4 === 3) inp.btn |= BTN.CROUCH;
      }
      return this.finish(inp);
    }
    if (m.phase === 'buy') {
      if (!this.bought && m.tick >= this.buyAt) { this.buy(); this.bought = true; }
      inp.slot = st.inv[0] >= 0 ? 1 : 2;
      return this.finish(inp);
    }
    if (m.phase === 'end') return this.finish(inp);
    if (m.tick % 4 === this.pid % 4) this.perceive();
    if (this.blindUntil && m.tick < this.blindUntil) { this.yaw = wrap(this.yaw + rnd(-0.02, 0.02)); }

    const w = m.weapons[st.inv[st.slot]];
    const want = st.inv[0] >= 0 ? 1 : 2;
    if (st.slot !== want - 1) inp.slot = want;

    let moveDir = null;
    const tgt = this.target ? m.players.get(this.target.pid) : null;
    if (tgt && tgt.alive && m.tick >= this.target.react) {
      // ---- combate ----
      const ex = st.x, ey = st.y + eyeH(st, C), ez = st.z;
      // vê o alvo com atraso (como os olhos a seguir algo que se mexe)
      // e antecipa só em parte para onde ele vai (lead)
      const lagN = Math.round(this.lag * T), seen = m.rewound(tgt.pid, m.tick - lagN) || tgt.st, prev = m.rewound(tgt.pid, m.tick - lagN - 8);
      const k8 = prev ? this.lead * lagN / 8 : 0, sx = seen.x + (prev ? (seen.x - prev.x) * k8 : 0), sz = seen.z + (prev ? (seen.z - prev.z) * k8 : 0);
      const duck = seen.duck !== undefined ? seen.duck : tgt.st.duck;
      const ty = seen.y + (this.target.head ? 1.62 - 0.46 * duck : 1.15 - 0.33 * duck);
      const dx = sx - ex, dy = ty - ey, dz = sz - ez, d = Math.hypot(dx, dz);
      const dt = 1 / T, TG = this.target;
      // tremor da mão
      const tau = 0.35, kq = Math.sqrt(2 / tau * dt);
      this.nx += -this.nx / tau * dt + this.tremor * kq * gauss(); this.ny += -this.ny / tau * dt + this.tremor * 0.7 * kq * gauss();
      let baseYaw = Math.atan2(-dx, -dz), basePitch = Math.atan2(dy, d);
      if (!TG.flick) {
        // arranque: tempo pela lei de Fitts e erro no fim proporcional ao ângulo
        const A = Math.hypot(wrap(baseYaw - this.yaw), basePitch - this.pitch) / DEG;
        const W = Math.max(0.4, 2 * Math.atan2(0.3, Math.max(1, d)) / DEG);
        const sd = this.endK * A + this.base;
        TG.flick = { start: m.tick, mt: 0.05 + this.fitts * Math.log2(A / W + 1), ex: gauss() * sd, ey: gauss() * sd * 0.6 };
      }
      const F = TG.flick, t = (m.tick - F.start) / T;
      // depois do arranque, corrige o erro em ~0,15–0,25 s (fica só o tremor)
      const keep = t < F.mt ? 1 : Math.exp(-(t - F.mt) / 0.17);
      const wantYaw = baseYaw + (F.ex * keep + this.nx) * DEG;
      let wantPitch = basePitch + (F.ey * keep + this.ny) * DEG;
      // compensação parcial do recuo da arma
      if (w && w.recoil && st.spray > 0) wantPitch -= Math.min(w.recoil.climbMax, w.recoil.climb * Math.floor(st.spray)) * this.comp * DEG;
      // durante o arranque a mira chega ao ponto em ~mt; depois segue o alvo com um ganho de pessoa
      this.aimTo(wantYaw, wantPitch, t < F.mt ? Math.max(0.02, F.mt - t) / 3 : 0.06);
      const errA = Math.hypot(wrap(wantYaw - this.yaw), wantPitch - this.pitch) / DEG;
      const tol = Math.max(0.6, Math.atan2(this.target.head ? 0.14 : 0.25, d) / DEG * 1.1);
      const speed = Math.hypot(st.vx, st.vz);
      const accurateSpeed = (w ? w.speed : 5.6) * C.deadzone;
      // parar para disparar (rifles e pistolas); SMG pode andar
      const runGun = w && (w.cls === 'smg' || w.cls === 'shotgun' || w.cls === 'melee');
      if (m.tick < this.strafeUntil) moveDir = [Math.cos(this.yaw) * this.strafe, -Math.sin(this.yaw) * this.strafe];
      const ready = st.ammo[st.slot] > 0 || (w && w.cls === 'melee');
      if (w && w.cls === 'melee') moveDir = [dx / (d || 1), dz / (d || 1)];
      if (ready && errA < tol * 2.2 && (runGun || speed <= accurateSpeed * 1.05) && m.tick >= this.pauseUntil) {
        if (w.auto) {
          inp.btn |= BTN.FIRE; this.burst++;
          const maxBurst = d > 22 ? 2 : d > 12 ? 4 : 8;
          if (this.burst >= maxBurst * (w.rps / 10) + 1) { this.burst = 0; this.pauseUntil = m.tick + Math.round(rnd(0.12, 0.28) * T);
            if (Math.random() < 0.35) { this.strafe = Math.random() < 0.5 ? 1 : -1; this.strafeUntil = m.tick + Math.round(rnd(0.12, 0.25) * T); } }
        } else if ((st.prevBtn & BTN.FIRE) === 0 && st.fireT <= 0) { inp.btn |= BTN.FIRE; this.pauseUntil = m.tick + Math.round(rnd(0.05, 0.2) * T); }
      }
      if (!ready && st.res[st.slot] > 0) inp.btn |= BTN.RELOAD;
      if (!ready && st.res[st.slot] === 0 && st.slot === 0) inp.slot = 2;
    } else {
      // ---- navegação ----
      this.burst = 0;
      const s = m.spike;
      if (!this.task || (m.tick % 64 === this.pid % 64 && this.taskStale())) {
        this.task = this.plan(); this.setPath(this.task.to, this.task.via);
      } else if (this.pendingPath) this.setPath(this.pendingPath[0], this.pendingPath[1]);
      const sinceHeard = this.heard ? m.tick - this.heard.tick : 1e9;
      let lookAt = null;
      if (this.path && this.pi < this.path.length) {
        const wp = this.path[this.pi];
        const dx = wp[0] - st.x, dz = wp[2] - st.z, d = Math.hypot(dx, dz);
        if (d < 0.6) this.pi++;
        else { moveDir = [dx / d, dz / d]; lookAt = [wp[0], wp[2]]; }
        // preso? salta ou refaz o caminho
        if (this.lastPos && Math.hypot(st.x - this.lastPos[0], st.z - this.lastPos[1]) < 0.002 && moveDir) { if (++this.stuck > 40) { this.stuck = 0; inp.btn |= BTN.JUMP; if (this.m.doors && this.m.doors.near(st)) inp.btn |= BTN.USE; this.setPath(this.task.to, null); } }
        else this.stuck = 0;
        this.lastPos = [st.x, st.z];
      } else if (this.task) {
        // chegou: plantar, desarmar, segurar ângulo
        if (this.task.why === 'plant' && s && s.carrier === p.pid && st.canUse) inp.btn |= BTN.USE;
        if (this.task.why === 'defuse' && st.canUse && (!this.target)) inp.btn |= BTN.USE;
        if (this.task.why === 'defuse' && s && s.state === 'planted' && Math.hypot(s.x - st.x, s.z - st.z) > 1.0) { moveDir = [(s.x - st.x), (s.z - st.z)]; const L = Math.hypot(moveDir[0], moveDir[1]); moveDir = [moveDir[0] / L, moveDir[1] / L]; }
        if (this.task.look) lookAt = this.task.look;
        if (this.task.why === 'plant' && s && s.carrier === p.pid && !st.canUse) this.task = null;
      }
      if (sinceHeard < 3 * T && sinceHeard >= 0) lookAt = [this.heard.x, this.heard.z];
      if (inp.btn & BTN.USE) moveDir = null;
      if (lookAt) {
        const dx = lookAt[0] - st.x, dz = lookAt[1] - st.z;
        if (Math.hypot(dx, dz) > 0.5) this.aimAt(Math.atan2(-dx, -dz), 0, 0.35);
      }
      // recarregar com calma
      if (w && w.mag && st.ammo[st.slot] < w.mag * 0.5 && st.res[st.slot] > 0 && !this.target) inp.btn |= BTN.RELOAD;
      // andar em silêncio perto do site quando ataca
      if (p.team === m.atk && this.task && this.task.why === 'push' && this.path && this.pi >= this.path.length - 3) inp.btn |= BTN.WALK;
    }
    if (moveDir) {
      const s = Math.sin(this.yaw), c = Math.cos(this.yaw);
      // direita = (c, -s), frente = (-s, -c)
      inp.mx = moveDir[0] * c - moveDir[1] * s;
      inp.mz = -moveDir[0] * s - moveDir[1] * c;
    }
    inp.yaw = this.yaw; inp.pitch = this.pitch;
    this.useAbilities(inp);
    return this.finish(inp);
  }
  taskStale() {
    const s = this.m.spike, t = this.task;
    if (!t) return true;
    if (t.why === 'hunt' && this.m.tick - (t.at || 0) > 5 * this.m.T) return true;
    if (s && s.state === 'planted' && t.why !== 'post' && t.why !== 'defuse') return true;
    if (s && s.state === 'dropped' && this.p.team === this.m.atk && t.why !== 'pick') return true;
    if (t.why === 'pick' && s && s.state !== 'dropped') return true;
    return false;
  }
  // aproxima-se de (yaw, pitch) com constante de tempo tc (s), sem passar a velocidade máxima de rodar
  aimTo(yaw, pitch, tc) {
    const T = this.m.T, max = this.turn * DEG / T, g = 1 - Math.exp(-1 / (T * tc));
    const dy = wrap(yaw - this.yaw), dp = pitch - this.pitch;
    this.yaw = wrap(this.yaw + Math.max(-max, Math.min(max, dy * g)));
    this.pitch = Math.max(-1.4, Math.min(1.4, this.pitch + Math.max(-max, Math.min(max, dp * g))));
  }
  aimAt(yaw, pitch, mul = 1) {
    const T = this.m.T, max = this.turn * DEG / T * mul;
    const dy = wrap(yaw - this.yaw), dp = pitch - this.pitch;
    // aproxima-se depressa no início e abranda no fim (como uma mão)
    const k = 0.18;
    this.yaw = wrap(this.yaw + Math.max(-max, Math.min(max, dy * k + Math.sign(dy) * Math.min(Math.abs(dy), max * 0.15))));
    this.pitch += Math.max(-max, Math.min(max, dp * k + Math.sign(dp) * Math.min(Math.abs(dp), max * 0.15)));
    this.pitch = Math.max(-1.4, Math.min(1.4, this.pitch));
  }
  finish(inp) {
    // mesma quantização que os jogadores reais
    inp.mx = Math.round(Math.max(-1, Math.min(1, inp.mx)) * 127) / 127;
    inp.mz = Math.round(Math.max(-1, Math.min(1, inp.mz)) * 127) / 127;
    let q = Math.round(inp.yaw / (2 * Math.PI) * 65536) % 65536; if (q < 0) q += 65536;
    inp.yaw = q / 65536 * 2 * Math.PI;
    inp.pitch = Math.round(inp.pitch / (Math.PI / 2) * 32767) / 32767 * (Math.PI / 2);
    return inp;
  }
}
