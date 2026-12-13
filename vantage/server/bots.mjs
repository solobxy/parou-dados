// VANTAGE - bots que jogam como pessoas (jogador médio a bom de ranked), sem batota.
// - Perceção: só sabem o que veem (campo de visão de 103°, linha de vista, distância, fumos, clarões), o que ouvem
//   (passos a correr até ~30 m, tiros, habilidades, plantar/desarmar) e o que a equipa lhes diz (calls com atraso,
//   marcações, revelações). Lembram-se da última posição conhecida e esquecem com o tempo; apanhados pelas costas
//   reagem tarde.
// - Pontaria: reação de pessoa (mais lenta quando não esperam), mira à altura da cabeça nos ângulos comuns, arranques
//   que ficam aquém ou passam e corrigem, recuo aprendido só nas primeiras balas, param para disparar (counter-strafe),
//   toques ao longe e rajadas a meia distância; não seguem alvos através de fumos ou paredes.
// - Táticas: compras da equipa pela economia (pistola, eco, force, compra cheia, armas pedidas e pagas), ataque com
//   plano (default, rápido ou dividido) com lurker, execução com utilitários, plantar com cobertura e pós-planta,
//   retomas em grupo, desarme com finta, guardar a arma em rondas perdidas, trocas, retirada com pouca vida, rotações
//   com informação.
// Custo baixo no servidor: perceção a cada 4 ticks, decisões a cada 0,25–0,5 s, sítios e caminhos em cache.
// Cada bot tem o seu perfil (skill e personalidade): não jogam todos igual.
import { BTN, eyeH } from './sim.mjs';

const DEG = Math.PI / 180;
const wrap = a => { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; };
const rnd = (a, b) => a + Math.random() * (b - a);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const gauss = () => { let u = 0; while (u === 0) u = Math.random(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * Math.random()); };
const pickOf = a => a[Math.floor(Math.random() * a.length)];

// alcances (metros) e memória (segundos)
const FOV = 52 * DEG;      // metade do campo de visão horizontal (103° como no Valorant)
const SIGHT = 90;          // mais longe que isto não se distingue ninguém
const STEP_R = 30;         // passos a correr (o cliente toca-os até ~30 m: remote.gd)
const ABIL_R = 25;         // som de lançar uma habilidade
const SPIKE_R = 32;        // som de plantar / desarmar
const MEM_S = { see: 9, reveal: 7, call: 7, hear: 5, hurt: 5 };
// alerta (última posição conhecida): o que o bot faz depois de ouvir tiros, levar dano ou perder o inimigo de vista.
// Só usa o que ouviu ou viu (posição com erro, tirada no momento do som); nunca a posição viva do inimigo.
const ALERT = {
  shotR: 40, shotWallR: 28,   // tiros ouvem-se até 40 m (28 m com paredes pelo meio); mais longe não faz o bot reagir
  stepR: 20,                  // passos a correr (só se ouvem, nunca andar devagar) até 20 m: só seguram o ângulo
  hurtErr: 2.5,               // dano: sabe a direção do tiro mas não a distância exata (erro por eixo, m)
  minS: 4, maxS: 8, capS: 14, // dura 4–8 s (renovado por novos sons, no máximo 14 s no total)
  checkEvery: 2.2, checkPause: 0.45,   // a avançar: pára 0,45 s de 2,2 em 2,2 s a olhar esquinas e ângulos comuns
};
// tarefas do plano que um alerta nunca interrompe
const ALERT_KEEP = new Set(['plant', 'defuse', 'pick', 'save', 'flee', 'retreat', 'trade', 'regroup']);

// ---------- perfil de cada bot ----------
// skill 0..1 (0,5 = jogador médio de ranked); cada valor tem um pouco de ruído próprio, por isso dois bots com a mesma
// skill não jogam igual. Números e alvos medidos em test/bots_human_test.mjs e test/bot_duel.mjs.
function profile(mode) {
  const practice = mode === 'practice';
  const s = clamp((practice ? 0.2 : 0.52) + gauss() * (practice ? 0.08 : 0.17), 0.02, 0.97);
  const j = (lo, hi) => lo + (hi - lo) * clamp(s + gauss() * 0.08, 0, 1);
  const P = {
    skill: s,
    react: j(0.285, 0.195),      // reação base (s) a um alvo esperado no centro do ecrã
    surprise: j(0.1, 0.045),     // a mais quando não o esperava
    turn: j(250, 470),           // rodar no máximo (°/s), dedo no ecrã
    fitts: j(0.075, 0.045),      // arranque da mira (lei de Fitts, s por bit)
    endK: j(0.11, 0.05),         // erro no fim do arranque, proporcional ao ângulo (lei de Schmidt)
    under: j(-0.07, -0.02),      // arranques ficam aquém (negativo) ou passam (positivo), em média
    flickSd: j(0.09, 0.035),     // espalhamento do fim do arranque ao longo do movimento (fração do ângulo)
    base: j(1.0, 0.4),           // erro mínimo (°)
    fix: j(0.2, 0.11),           // tempo para corrigir o erro do arranque (s)
    lag: j(0.15, 0.08), lead: j(0.05, 0.45), tremor: j(0.85, 0.35),
    drop: j(0.36, 0.17),         // onde mira em média: metros abaixo do centro da cabeça (peito alto/pescoço)
    dropSd: j(0.15, 0.09),
    learn: Math.round(j(2, 6)),  // balas da rajada cujo recuo conhece bem
    compA: j(0.6, 0.92), compB: j(0.35, 0.7),   // compensação do recuo: nas balas que conhece e depois (com deriva)
    trig: j(1.3, 0.75),          // dispara quando a mira está a menos de trig× meia largura do alvo (pior: dispara cedo)
    cstrafe: j(0.4, 0.95),       // trava com a tecla contrária antes de disparar
    adad: j(0.1, 0.55),          // anda de lado entre rajadas
    crouch: rnd(0, 0.3),         // agacha a meio das trocas de tiros
    aggro: rnd(0.15, 0.9),       // personalidade: vai buscar lutas ou espera
    util: j(0.55, 0.95),         // usa os utilitários nos momentos certos
    jiggle: j(0.15, 0.65),
    lurk: Math.random(),
    sniper: Math.random() < 0.22,
    rifle: Math.random() < 0.55 ? 'vanguard' : 'phase',
  };
  if (practice) { P.react *= 1.45; P.surprise *= 1.3; P.turn *= 0.72; P.base *= 1.5; P.tremor *= 1.4; P.drop += 0.12; P.fix *= 1.3; P.trig *= 1.6; }
  return P;
}

// pontos de entrada e de defesa, a partir dos callouts do mapa (meta.bots; sem isso, nomes genéricos)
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
  const sites = meta.sites || {};
  const cen = k => sites[k] ? [(sites[k][0] + sites[k][2]) / 2, (sites[k][1] + sites[k][3]) / 2, 0] : null;
  // sem meta.bots: nomes genéricos (X Main, X Site) e o centro de cada site
  const out = {};
  for (const k of Object.keys(sites)) out[k] = { entry: keep([P(k + ' Main')]), hold: keep([P(k + ' Site', 2, 2), cen(k)]), look: P(k + ' Main') || cen(k) };
  out.mid = { entry: [], hold: keep([P('Mid'), [0, 0, 0]]), look: P('Mid') || [0, 0, 0] };
  return out;
}

// ---------- sítios calculados uma vez por mapa (guardados na grelha de navegação) ----------
function cacheOf(m) { const n = m.nav; return n._bot || (n._bot = { cover: new Map(), plants: {}, stage: new Map() }); }
// quantas direções têm parede a menos de 1,2 m (à altura da cintura)
function coverAt(w, x, y, z) {
  let c = 0;
  for (let j = 0; j < 8; j++) { const b = j / 8 * 2 * Math.PI; if (w.ray(x, y + 0.9, z, Math.cos(b), 0, Math.sin(b), 1.2) !== Infinity) c++; }
  return c;
}
// ponto perto de (x, z) encostado a uma parede e, se look for dado, com linha de vista para lá
function coverNear(m, x, z, y = 0, look = null) {
  const K = cacheOf(m), key = Math.round(x * 2) + ',' + Math.round(z * 2) + ',' + Math.round(y * 2) + (look ? ',' + Math.round(look[0]) + ',' + Math.round(look[1]) : '');
  const hit = K.cover.get(key); if (hit) return hit;
  const nav = m.nav, w = m.world;
  let best = [x, z, y], bs = -1e9;
  for (const r of [0, 1.2, 2.4, 3.4]) for (let k = 0; k < (r ? 10 : 1); k++) {
    const a = k / 10 * 2 * Math.PI, px = x + Math.cos(a) * r, pz = z + Math.sin(a) * r;
    const gx = nav.gx(px), gz = nav.gz(pz);
    if (!nav.walk(gx, gz)) continue;
    const fy = nav.h(gx, gz); if (Math.abs(fy - y) > 0.7) continue;
    let sc = Math.min(3, coverAt(w, px, fy, pz)) - r * 0.35;
    if (look) sc += w.clearFast(px, fy + 1.62, pz, look[0], (look[2] || 0) + 1.3, look[1]) ? 3 : 0;
    if (sc > bs) { bs = sc; best = [px, pz, fy]; }
  }
  if (K.cover.size > 4000) K.cover.clear();
  K.cover.set(key, best);
  return best;
}
// sítios para plantar: dentro da zona, encostados a caixas/paredes (o «default plant» de cada site)
function plantSpots(m, site) {
  const K = cacheOf(m); if (K.plants[site]) return K.plants[site];
  const meta = m.world.map.meta, r = meta.sites[site], sy = (meta.siteY || {})[site] || 0, nav = m.nav;
  const out = [];
  for (let x = r[0] + 0.8; x <= r[2] - 0.8; x += 1.2) for (let z = r[1] + 0.8; z <= r[3] - 0.8; z += 1.2) {
    const gx = nav.gx(x), gz = nav.gz(z);
    if (!nav.walk(gx, gz)) continue;
    const fy = nav.h(gx, gz); if (Math.abs(fy - sy) > 0.5) continue;
    const c = coverAt(m.world, x, fy, z);
    out.push([x, z, fy, c]);
  }
  out.sort((a, b) => b[3] - a[3]);
  const good = out.filter(o => o[3] >= 2);
  K.plants[site] = (good.length >= 3 ? good : out).slice(0, 10);
  if (!K.plants[site].length) K.plants[site] = [[(r[0] + r[2]) / 2, (r[1] + r[3]) / 2, sy, 0]];
  return K.plants[site];
}
// ponto do caminho de «from» até «to» a «back» metros antes de chegar (sítio para juntar a equipa antes de entrar)
function before(m, from, to, back, ty = 0) {
  const K = cacheOf(m), key = 'b' + Math.round(from[0]) + ',' + Math.round(from[1]) + ',' + Math.round(to[0]) + ',' + Math.round(to[1]) + ',' + back;
  const hit = K.stage.get(key); if (hit) return hit;
  if (m.navBudget <= 0) return null;
  m.navBudget--;
  const path = m.nav.path(from[0], from[1], to[0], to[1], ty);
  let out = [to[0], to[1], ty];
  if (path && path.length > 1) {
    let left = back;
    for (let i = path.length - 1; i > 0; i--) {
      const a = path[i], b = path[i - 1], L = Math.hypot(a[0] - b[0], a[2] - b[2]);
      if (L >= left) { const f = left / L; out = [a[0] + (b[0] - a[0]) * f, a[2] + (b[2] - a[2]) * f, a[1] + (b[1] - a[1]) * f]; left = 0; break; }
      left -= L;
    }
    if (left > 0) out = [path[0][0], path[0][2], path[0][1]];
    const c = coverNear(m, out[0], out[1], out[2], [to[0], to[1], ty]);
    out = [c[0], c[1], c[2]];
  }
  K.stage.set(key, out);
  return out;
}

// sem orçamento de A* neste tick: espera no sítio e volta a decidir no tick seguinte
const WAIT = st => ({ to: [st.x, st.z, st.y], why: 'wait' });
// na fase de compras da 1.ª ronda: calcula os sítios de cada site (um por tick, sem picos no início da ronda)
function warm(m) {
  if (!m.botWarm) {
    const meta = m.world.map.meta, PLAN = m.botPlan || (m.botPlan = planFor(meta)), q = [];
    const sp = meta.spawns && meta.spawns.atk && meta.spawns.atk[0];
    for (const k of Object.keys(meta.sites || {})) {
      q.push(() => plantSpots(m, k));
      if (sp) for (const e of (PLAN[k] || {}).entry || []) for (const back of [4, 6, 7]) q.push(() => before(m, [sp[0], sp[2]], e, back));
      for (const h of (PLAN[k] || {}).hold || []) q.push(() => coverNear(m, h[0], h[1], h[2] || 0, PLAN[k].look));
    }
    m.botWarm = q;
  }
  if (m.botWarm.length && m.navBudget > 0) { const f = m.botWarm.pop(); if (f() === null) m.botWarm.push(f); }
}

// ---------- plano da equipa (partilhado pelos bots da mesma equipa, refeito em cada ronda) ----------
function tactic(m, team) {
  const all = m.botTac || (m.botTac = {});
  let t = all[team];
  if (!t || t.round !== m.round || t.atk !== (team === m.atk)) t = all[team] = newTactic(m, team);
  return t;
}
function newTactic(m, team) {
  const atk = team === m.atk, meta = m.world.map.meta;
  if (!m.botSite || m.botSiteRound !== m.round) m.pickBotSite();
  const t = { round: m.round, team, atk, site: m.botSite, roles: new Map(), state: 'setup', ver: 0, next: 0, liveAt: null, deaths: [], claimed: [], alert: null, smoked: new Set() };
  const bots = m.team(team).filter(q => q.alive).sort((a, b) => a.pid - b.pid);
  if (atk) {
    const r = Math.random();
    t.strat = r < 0.2 ? 'fast' : r < 0.42 ? 'split' : 'default';
    t.delay = t.strat === 'fast' ? 0 : t.strat === 'split' ? rnd(14, 28) : rnd(22, 48);
    if (t.strat === 'fast') t.state = 'exec';
    // lurker: um que vai sozinho para o outro lado (não no rápido, nem com poucos vivos)
    const cand = bots.filter(q => q.bot && !q.conn);
    if (t.strat !== 'fast' && bots.length >= 4 && Math.random() < 0.7 && cand.length) {
      const l = cand.reduce((a, b) => (a.bot.P.lurk > b.bot.P.lurk ? a : b));
      t.roles.set(l.pid, 'lurk');
    }
    let k = 0;
    for (const q of bots) if (!t.roles.has(q.pid)) t.roles.set(q.pid, t.strat === 'split' && (k++ % 2) ? 'split' : 'main');
  } else {
    // dois sites: A, B, A, meio, B (como sempre); três sites: um em cada, depois o segundo no A e no C (2-1-2, como no
    // Valorant), o meio só com 6 ou mais. O primeiro de cada site é a âncora; os outros rodam com informação.
    const keys = Object.keys(meta.sites || { A: 0, B: 0 });
    const order = keys.length > 2 ? [...keys, keys[0], keys[keys.length - 1], 'mid'] : ['A', 'B', 'A', 'mid', 'B'];
    const used = {};
    bots.forEach((q, i) => {
      const where = order[i % order.length], hi = used[where] || 0; used[where] = hi + 1;
      t.roles.set(q.pid, { where, hi, anchor: hi === 0 && where !== 'mid' });
    });
  }
  return t;
}
function tacUpdate(m, t) {
  const now = m.tick, T = m.T;
  if (now < t.next) return;
  t.next = now + 16;
  if (t.atk) {
    // um humano da equipa pediu outro site (roda de marcações): os bots vão lá
    if (m.botSite && m.botSiteRound === m.round && m.botSite !== t.site) { t.site = m.botSite; if (t.state === 'exec') t.state = 'stage', t.stageAt = now; t.ver++; }
    if (m.phase !== 'live') return;
    if (t.liveAt == null) { t.liveAt = m.liveSince != null ? m.liveSince : now; t.execAt = t.liveAt + Math.round(t.delay * T); }
    const left = (m.phaseEnd - now) / T;
    if (t.state === 'setup' && (now >= t.execAt - 8 * T || left < 48)) { t.state = 'stage'; t.stageAt = now; t.ver++; }
    if (t.state === 'stage') {
      const grp = m.team(t.team).filter(q => q.alive && t.roles.get(q.pid) !== 'lurk');
      const bots = grp.filter(q => q.bot && !q.conn);
      const ready = bots.filter(q => q.bot.atStage).length;
      // perderam dois a caminho do site antes de entrar: vão para outro (como uma equipa que muda de ideias)
      const lost = t.deaths.filter(d => d.tick > t.stageAt - 6 * T).length;
      if (lost >= 2 && grp.length >= 2 && left > 40 && !t.switched) {
        const keys = Object.keys(m.world.map.meta.sites).filter(k => k !== t.site);
        t.site = m.botSite = pickOf(keys); t.switched = true; t.stageAt = now; t.ver++;
      } else if (ready >= Math.max(1, Math.ceil(bots.length * 0.6)) || now >= t.stageAt + 12 * T || left < 32) { t.state = 'exec'; t.execStart = now; t.ver++; }
    }
  } else {
    // informação da equipa: dois ou mais inimigos vistos/ouvidos perto de um site nos últimos 5 s -> os que rodam vão lá
    const meta = m.world.map.meta, sites = meta.sites, cnt = {};
    const seen = new Set();
    for (const q of m.team(t.team)) {
      const b = q.bot && !q.conn ? q.bot : null; if (!b || !q.alive) continue;
      for (const [pid, e] of b.mem) {
        if (now - e.t > 5 * T || seen.has(pid)) continue;
        for (const [k, r] of Object.entries(sites)) {
          const cx = (r[0] + r[2]) / 2, cz = (r[1] + r[3]) / 2;
          if (Math.hypot(e.x - cx, e.z - cz) < 30) { cnt[k] = (cnt[k] || 0) + 1; seen.add(pid); break; }
        }
      }
    }
    let best = null; for (const [k, n] of Object.entries(cnt)) if (n >= 2 && (!best || n > cnt[best])) best = k;
    if (best && (!t.alert || t.alert.site !== best)) { t.alert = { site: best, at: now }; t.ver++; }
    else if (best) t.alert.at = now;
    else if (t.alert && now - t.alert.at > 20 * T) { t.alert = null; t.ver++; }
    // retoma: juntar e entrar
    const s = m.spike;
    if (s && s.state === 'planted') {
      if (!t.retake) {
        const sp = (meta.spawns && meta.spawns.def && meta.spawns.def[0]) || [s.x, 0, s.z];
        const stage = before(m, [sp[0], sp[2]], [s.x, s.z], 15, meta.siteY ? s.y : 0);
        if (stage) { t.retake = { stage, at: now, go: false }; t.ver++; }
      }
      const R = t.retake;
      if (R && !R.go) {
        const left = (m.phaseEnd - now) / T;
        const def = m.team(t.team).filter(q => q.alive);
        const near = def.filter(q => Math.hypot(q.st.x - R.stage[0], q.st.z - R.stage[1]) < 9).length;
        if (near >= Math.min(2, def.length) || now - R.at > 9 * T || left < m.cfg.rounds.defuseS + 13) { R.go = true; t.ver++; }
      }
    }
  }
}

export class Bot {
  constructor(m, pid) {
    this.m = m; this.pid = pid;
    this.P = profile(m.mode);
    // nomes antigos (test/bot_duel.mjs e outros leem-nos)
    this.react = this.P.react; this.turn = this.P.turn;
    this.nx = 0; this.ny = 0;          // tremor da mão (graus), processo de Ornstein-Uhlenbeck
    this.ix = 0; this.iy = 0;          // mão parada (fora de combate): mexe-se um pouco, nunca fica imóvel
    this.yaw = 0; this.pitch = 0;
    this.mem = new Map();              // pid -> última posição conhecida { x, y, z, t, src, seenT, vx, vz }
    this.alert = null;                 // { kind, pid, x, y, z, born, until, pref, prev, moved }: onde o último som / dano / inimigo perdido
    this.inbox = [];                   // calls dos colegas que ainda vão chegar
    this.newRound();
  }
  get p() { return this.m.players.get(this.pid); }
  // keep = reviveu a meio da ronda (mantém a mira e o que sabe)
  newRound(keep = false) {
    this.path = null; this.pi = 0; this.goal = null; this.target = null; this.inbox.length = 0;
    if (!keep) this.mem.clear();
    this.vis = new Set(); this.firstVis = new Map();
    this.bought = false; this.buyAt = this.m.tick + Math.round(rnd(0.6, 3) * this.m.T);
    this.holdPos = null; this.holdLook = null; this.stuck = 0; this.lastPos = null; this.burst = 0; this.pauseUntil = 0;
    this.alert = null; this.heard = null; this.strafe = 0; this.strafeUntil = 0; this.reloadWant = false; this.task = null; this.useHold = false;
    this.tver = -1; this.atStage = false; this.trail = []; this.trade = null; this.retreat = null; this.castQ = null;
    this.look = null; this.lookAt = 0; this.glance = null; this.jig = null; this.jigNext = 0; this.defTap = null;
    this.holdAngleUntil = 0; this.blindUntil = 0; this.abilAt = 0; this.sprayDrift = 0; this.compV = 0;
    const p = this.p; if (p && !keep) { this.yaw = p.spawnYaw || 0; this.pitch = 0; }
  }

  // ---------- perceção ----------
  // guarda o que sabe de um inimigo; err = erro da posição (m) para o que é ouvido ou dito pela equipa
  remember(q, src, err = 0) {
    const m = this.m, now = m.tick, old = this.mem.get(q.pid);
    // o que se viu agora vale mais do que um som ou uma call
    if (old && src !== 'see' && old.src === 'see' && now - old.t < 1.5 * m.T) return;
    const ox = err ? gauss() * err : 0, oz = err ? gauss() * err : 0;
    const e = old || { seenT: -1e9 };
    e.x = q.st.x + ox; e.y = q.st.y; e.z = q.st.z + oz; e.t = now; e.src = src;
    if (src === 'see') { e.seenT = now; e.vx = q.st.vx; e.vz = q.st.vz; } else { e.vx = 0; e.vz = 0; }
    this.mem.set(q.pid, e);
  }
  // som de um inimigo (tiro, passos, habilidade): sabe mais ou menos de onde veio
  hear(src, radius) {
    const p = this.p; if (!p || !src || !src.st) return;
    const d = Math.hypot(src.st.x - p.st.x, src.st.z - p.st.z);
    if (d >= radius) return;
    if (!this.vis.has(src.pid)) this.remember(src, 'hear', 0.6 + d * 0.07);
    const e = this.mem.get(src.pid);
    this.heard = { x: e.x, y: e.y, z: e.z, tick: this.m.tick, pid: src.pid };
    // tiro ou habilidade ouvidos dentro do alcance realista: fica alerta para aquele sítio (posição aproximada)
    if (!this.vis.has(src.pid) && this.m.mode !== 'tdm') {
      const w = this.m.world, open = w.clearFast(p.st.x, p.st.y + 1.5, p.st.z, src.st.x, src.st.y + 1.5, src.st.z);
      if (d < (open ? ALERT.shotR : ALERT.shotWallR)) this.raise('shot', src.pid, e.x, e.y, e.z);
    }
  }
  // abre ou renova o alerta com uma posição aproximada (4–8 s; um som novo e mais recente vale mais que o velho)
  raise(kind, pid, x, y, z) {
    const m = this.m, now = m.tick, T = m.T, A = this.alert;
    const until = now + Math.round(rnd(ALERT.minS, ALERT.maxS) * T);
    if (A && now < A.until) {
      // passos não mexem num alerta de tiro/dano/perda mais forte
      if (kind === 'step' && A.kind !== 'step') return;
      if (Math.hypot(A.x - x, A.z - z) > 4) A.moved = true;
      A.x = x; A.y = y; A.z = z; A.pid = pid; A.kind = kind;
      A.until = Math.min(A.born + Math.round(ALERT.capS * T), Math.max(A.until, until));
      return;
    }
    this.alert = { kind, pid, x, y, z, born: now, until, pref: null, prev: null, moved: false };
    this.lookAt = 0;
  }
  // alerta ainda válido (acabou o tempo ou o inimigo morreu: esquece)
  alertOn() {
    const A = this.alert; if (!A) return null;
    const q = this.m.players.get(A.pid);
    if (this.m.tick >= A.until || (q && !q.alive)) { this.alert = null; return null; }
    return A;
  }
  // levou dano: o indicador mostra de onde veio
  hurt(att) {
    if (!att || !att.st) return;
    if (!this.vis.has(att.pid)) this.remember(att, 'hurt', ALERT.hurtErr);
    const e = this.mem.get(att.pid);
    this.heard = { x: e.x, y: e.y, z: e.z, tick: this.m.tick, pid: att.pid, hurt: true };
    if (!this.vis.has(att.pid) && this.m.mode !== 'tdm') this.raise('hurt', att.pid, e.x, e.y, e.z);
  }
  blinded(s) { this.blindUntil = this.m.tick + Math.round(s * this.m.T); if (this.target) this.target.lastSeen = -1e9; }
  spikePlanted() { this.path = null; this.task = null; }
  // um colega morreu: a equipa sabe onde (e quem estava perto diz de onde veio o tiro)
  mateDied(vic, att) {
    const m = this.m, p = this.p; if (!p || !p.alive || !vic.deathPos) return;
    if (m.mode !== 'tdm') { const t = tactic(m, p.team); if (!t.deaths.some(d => d.pid === vic.pid && d.tick === m.tick)) t.deaths.push({ pid: vic.pid, tick: m.tick, x: vic.deathPos[0], z: vic.deathPos[2] }); }
    const d = Math.hypot(vic.deathPos[0] - p.st.x, vic.deathPos[2] - p.st.z);
    if (!att || !att.alive || !m.hostile(p, att)) return;
    if (d < 40) this.inbox.push({ q: att, at: m.tick + Math.round(rnd(0.3, 0.8) * m.T), err: 2.5 });
    // trocar o colega: quem está perto e não está numa luta vai lá
    if (d < 24 && (!this.target || m.tick - this.target.lastSeen > m.T) && Math.random() < 0.35 + 0.6 * this.P.aggro && p.hp > 40) {
      this.trade = { x: vic.deathPos[0], z: vic.deathPos[2], y: vic.deathPos[1], pid: att.pid, until: m.tick + Math.round(rnd(3, 5) * m.T) };
      this.task = null;
    }
  }

  perceive() {
    const m = this.m, p = this.p, st = p.st, C = m.cfg.move, now = m.tick, T = m.T;
    const ex = st.x, ey = st.y + eyeH(st, C), ez = st.z;
    const blind = this.blindUntil && now < this.blindUntil;
    // calls dos colegas que já chegaram
    if (this.inbox.length) for (let i = this.inbox.length - 1; i >= 0; i--) {
      const c = this.inbox[i]; if (now < c.at) continue;
      this.inbox.splice(i, 1);
      if (c.q.alive && !this.vis.has(c.q.pid)) this.remember(c.q, 'call', c.err);
    }
    // esquecer o que é velho
    for (const [pid, e] of this.mem) if (now - e.t > (MEM_S[e.src] || 6) * T) this.mem.delete(pid);
    this.vis.clear();
    let best = null, bestS = -1e9;
    const s = m.spike;
    for (const q of m.players.values()) {
      if (!m.hostile(p, q) || !q.alive) { this.firstVis.delete(q.pid); continue; }
      const qs = q.st, dx = qs.x - ex, dz = qs.z - ez, d = Math.hypot(dx, dz);
      // revelado por uma habilidade da equipa (seta, câmara, drone…): todos veem no minimapa
      if (q.revealUntil > now) this.remember(q, 'reveal', 0);
      // passos: a correr, de pé e no chão ouve-se até ~30 m (sempre mais fácil perto)
      if (d < STEP_R && qs.ground && qs.duck < 0.5 && (now + this.pid) % 8 === 0) {
        const w = m.weapons[qs.inv[qs.slot]], walkS = (w ? w.speed : 5.4) * C.walkMul;
        const sp = Math.hypot(qs.vx, qs.vz);
        if (sp > walkS + 0.25 && Math.random() < 1.1 - d / STEP_R) {
          this.remember(q, 'hear', 0.8 + d * 0.09);
          if (!this.heard || now - this.heard.tick > T) { const e = this.mem.get(q.pid); this.heard = { x: e.x, y: e.y, z: e.z, tick: now, pid: q.pid }; }
          if (d < ALERT.stepR && m.mode !== 'tdm') { const e = this.mem.get(q.pid); this.raise('step', q.pid, e.x, e.y, e.z); }
        }
      }
      // plantar / desarmar faz barulho
      if (s && s.user === q.pid && Math.hypot(s.x - st.x, s.z - st.z) < SPIKE_R) {
        this.remember(q, 'hear', 1.0);
        this.heard = { x: s.x, y: s.y, z: s.z, tick: now, pid: q.pid, spike: true };
      }
      if (blind || d > SIGHT) { this.firstVis.delete(q.pid); continue; }
      const ang = Math.abs(wrap(Math.atan2(-dx, -dz) - this.yaw));
      if (ang > FOV && d > 1.2) { this.firstVis.delete(q.pid); continue; }
      const sc = 1 - 0.2778 * qs.duck;
      const qh = qs.y + 1.62 * sc, qb = qs.y + 1.15 * sc;
      if (this.smoked(ex, ey, ez, qs.x, qh, qs.z) && this.smoked(ex, ey, ez, qs.x, qb, qs.z)) { this.firstVis.delete(q.pid); continue; }
      if (!m.world.clearFast(ex, ey, ez, qs.x, qh, qs.z) && !m.world.clearFast(ex, ey, ez, qs.x, qb, qs.z)) { this.firstVis.delete(q.pid); continue; }
      // reparar: no canto do olho, muito longe ou agachado e parado demora mais a ser notado
      if (!this.firstVis.has(q.pid)) this.firstVis.set(q.pid, now);
      const still = Math.hypot(qs.vx, qs.vz) < 0.5;
      const need = (ang > 28 * DEG ? (ang / DEG - 28) / 24 * 0.12 : 0) + (d > 35 ? (d - 35) * 0.004 * (still ? 1.6 : 1) : 0) + (qs.duck > 0.5 && still && d > 20 ? 0.08 : 0);
      if (now - this.firstVis.get(q.pid) < need * T) continue;
      const known = this.mem.get(q.pid);
      const fresh = !known || known.src !== 'see' || now - known.t > 3 * T;
      this.remember(q, 'see', 0);
      this.vis.add(q.pid);
      // call para os colegas (chega com o atraso de quem fala) e marcação para os humanos da equipa
      if (fresh) this.callout(q);
      const score = -d - ang / DEG * 0.4 + (this.target && this.target.pid === q.pid ? 12 : 0);
      if (score > bestS) { bestS = score; best = q; }
    }
    if (best) {
      this.alert = null;   // viu alguém: a luta manda; se o perder de vista abre-se um alerta novo
      // alvo novo (o atual tem +12 na pontuação: só se muda para um bem mais perto/central, sem saltar entre alvos)
      if (!this.target || this.target.pid !== best.pid) this.newTarget(best, ex, ez);
      else if (now - this.target.lastSeen > 0.25 * T) {
        // voltou a aparecer (espreitou outra vez): nova reação, mais curta porque já o esperava ali
        const TG = this.target;
        TG.react = Math.max(TG.react, now + Math.round(clamp(this.P.react * 0.8 + gauss() * 0.02, 0.13, 0.5) * T));
        TG.flick = null; TG.drop = this.P.drop + gauss() * this.P.dropSd;
      }
      this.target.lastSeen = now; this.target.lostNoted = false;
    } else if (this.target) {
      const q = m.players.get(this.target.pid);
      if (!q || !q.alive || now - this.target.lastSeen > 1.4 * T) this.target = null;
    }
  }
  callout(q) {
    const m = this.m, p = this.p, now = m.tick;
    for (const mate of m.allies(p)) {
      const b = mate.afkBot || (mate.conn ? null : mate.bot);
      if (b && mate.alive) b.inbox.push({ q, at: now + Math.round(rnd(0.5, 1.1) * m.T), err: 1.5 });
    }
    // bot que vê um inimigo marca-o para os humanos da equipa (no máximo um a cada 6 s por bot, e não repete
    // o mesmo inimigo marcado há menos de 4 s por outro colega)
    if (now - (this.lastPing || -1e9) > 6 * m.T && m.allies(p).some(o => o.conn)) {
      const tp = m.teamPinged || (m.teamPinged = new Map()), key = p.team + ':' + q.pid;
      if (now - (tp.get(key) || -1e9) > 4 * m.T) {
        tp.set(key, now); this.lastPing = now;
        m.teamPing(p, 'enemy', q.st.x, q.st.y + 1.2, q.st.z);
      }
    }
  }
  // tempo de reação a um alvo novo: base da pessoa + longe + fora do centro + surpresa (sem informação daquele lado)
  newTarget(q, ex, ez) {
    const m = this.m, P = this.P, now = m.tick, T = m.T;
    const dx = q.st.x - ex, dz = q.st.z - ez, d = Math.hypot(dx, dz);
    const ang = Math.abs(wrap(Math.atan2(-dx, -dz) - this.yaw)) / DEG;
    const e = this.mem.get(q.pid);
    let expected = ang < 12 && this.preaimed;                                            // a segurar aquele ângulo
    for (const o of this.mem.values()) if (o !== e && now - o.t < 4 * T && Math.hypot(o.x - q.st.x, o.z - q.st.z) < 7) expected = true;
    if (e && e.src !== 'see' && now - e.t < 4 * T && Math.hypot(e.x - q.st.x, e.z - q.st.z) < 8) expected = true;   // ouvido/dito
    if (this.heard && now - this.heard.tick < 3 * T && Math.hypot(this.heard.x - q.st.x, this.heard.z - q.st.z) < 8) expected = true;
    let r = P.react + Math.min(0.07, ang / 52 * 0.07) + Math.min(0.05, d * 0.0015) + gauss() * 0.022;
    if (!expected) r += P.surprise * rnd(0.7, 1.3);
    r = clamp(r, 0.15, 0.75);
    const drop = P.drop + gauss() * P.dropSd;
    this.target = { pid: q.pid, since: now, react: now + Math.round(r * T), r, expected, flick: null, drop, lastSeen: now, fired: 0, crouch: Math.random() < P.crouch, cs: Math.random() < P.cstrafe };
    if (m.botStats) m.botStats.react.push({ r, expected, skill: P.skill, d, ang });
  }
  smoked(ax, ay, az, bx, by, bz) {
    return this.m.abil ? this.m.abil.visionBlocked(ax, ay, az, bx, by, bz) : false;
  }
  // memória mais recente (opcional: só deste tipo, até maxAge s, até maxD m)
  freshest(maxAge = 5, maxD = 1e9) {
    const m = this.m, p = this.p, now = m.tick; let best = null;
    for (const [pid, e] of this.mem) {
      if (now - e.t > maxAge * m.T) continue;
      const q = m.players.get(pid); if (!q || !q.alive) continue;
      if (Math.hypot(e.x - p.st.x, e.z - p.st.z) > maxD) continue;
      if (!best || e.t > best.t) best = e;
    }
    return best;
  }

  // ---------- decisões ----------
  plan() {
    const m = this.m, p = this.p, s = m.spike, st = p.st, now = m.tick, T = m.T;
    const meta = m.world.map.meta;
    const PLAN = m.botPlan || (m.botPlan = planFor(meta));
    if (m.mode === 'tdm') return this.planHunt();
    const t = tactic(m, p.team), atk = t.atk;
    this.tver = t.ver;
    const hy = y => (meta.siteY ? y : 0);
    const left = (m.phaseEnd - now) / T;
    // troca de um colega (vai ao sítio onde morreu, a correr)
    if (this.trade && now < this.trade.until) return { to: [...this.near(this.trade.x, this.trade.z, 2.5), this.trade.y || 0], why: 'trade', run: true, look: [this.trade.x, this.trade.z] };
    this.trade = null;
    // pouca vida e um inimigo perto: recua para onde ele não vê e espera
    if (this.retreat && now < this.retreat.until) return { to: this.retreat.to, why: 'retreat', run: true, look: this.retreat.look };
    // ronda perdida: guarda a arma
    const sv = this.shouldSave(t, left);
    if (sv) return sv;
    const R = m.cfg.rounds;
    if (atk) {
      const site = t.site, P = PLAN[site] || PLAN.A, sy = (meta.siteY || {})[site] || 0;
      const r = meta.sites[site];
      if (s && s.state === 'dropped') {
        // só o mais perto vai buscar a spike; os outros continuam
        const mates = m.team(p.team).filter(q => q.alive && q.bot && !q.conn);
        const me = Math.hypot(s.x - st.x, s.z - st.z);
        // e não vai a correr para onde um colega acabou de morrer com um inimigo à vista: espera que limpem (ou o tempo aperte)
        let hot = false;
        for (const q of m.team(p.team)) { const b = q.bot; if (!b || q.conn) continue; for (const e of b.mem.values()) if (now - e.t < 4 * T && Math.hypot(e.x - s.x, e.z - s.z) < 25) hot = true; }
        if (!mates.some(q => q !== p && Math.hypot(s.x - q.st.x, s.z - q.st.z) < me - 1) && (!hot || left < 40 || me < 4)) return { to: [s.x, s.z, hy(s.y)], why: 'pick', run: !hot, look: hot ? [s.x, s.z] : null };
      }
      if (s && s.state === 'planted') return this.planPost(t, P);
      const role = t.roles.get(p.pid) || 'main';
      const entry = (role === 'split' && P.entry[1]) || P.entry[0] || null;
      const spawn = (meta.spawns && meta.spawns.atk && meta.spawns.atk[0]) || [st.x, 0, st.z];
      // quem leva a spike planta durante a execução (ou cedo de mais se for o único vivo e o tempo acabar)
      if (s && s.carrier === p.pid && (t.state === 'exec' || left < 30)) {
        const spots = plantSpots(m, site);
        const sp = spots[Math.min(spots.length - 1, Math.floor(Math.random() * Math.min(3, spots.length)))];
        return { to: [sp[0], sp[1], sp[2]], why: 'plant', via: entry && Math.hypot(entry[0] - st.x, entry[1] - st.z) > 12 ? entry : null, run: true };
      }
      if (role === 'lurk' && !(t.state === 'exec' && now - (t.execStart || now) > 8 * T)) {
        // lurker: espera em silêncio no lado do outro site (corta rotações) e depois entra por trás
        const other = Object.keys(meta.sites).find(k => k !== site) || site;
        const O = PLAN[other] || P, e = O.entry[0] || entry;
        if (e) { const at = before(m, [spawn[0], spawn[2]], e, 4); return at ? { to: at, why: 'lurk', walk: true, look: [e[0], e[1]], threats: O.hold } : WAIT(st); }
      }
      if (t.state === 'setup' && entry) {
        // controlo do mapa: espalham-se pelas entradas (dois no site escolhido) sem mostrar para onde vão
        const all = []; for (const k of Object.keys(meta.sites)) for (const e of (PLAN[k] || {}).entry || []) all.push([k, e]);
        const mates = m.team(p.team).filter(q => q.alive && t.roles.get(q.pid) !== 'lurk').map(q => q.pid).sort((a, b) => a - b);
        const i = mates.indexOf(p.pid);
        const pick = i < 2 || !all.length ? entry : all[i % all.length][1];
        const at = before(m, [spawn[0], spawn[2]], pick, 7);
        if (!at) return WAIT(st);
        return { to: at, why: 'control', look: [pick[0], pick[1]], threats: (PLAN[(all.find(a => a[1] === pick) || [site])[0]] || P).hold };
      }
      if (t.state !== 'exec' && entry) {
        // juntar antes de entrar
        const at = before(m, [spawn[0], spawn[2]], entry, 6);
        return at ? { to: at, why: 'stage', look: [entry[0], entry[1]], threats: P.hold, walk: true } : WAIT(st);
      }
      // execução: entra no site e limpa os ângulos de defesa
      const holds = P.hold.length ? P.hold : [[(r[0] + r[2]) / 2, (r[1] + r[3]) / 2, sy]];
      const h = holds[(p.pid + t.round) % holds.length];
      const to = [clamp(h[0] + rnd(-2, 2), r[0] + 1, r[2] - 1), clamp(h[1] + rnd(-2, 2), r[1] + 1, r[3] - 1), sy];
      return { to, via: entry && Math.hypot(entry[0] - st.x, entry[1] - st.z) > 10 ? entry : null, why: 'push', run: true, threats: P.hold };
    }
    if (s && s.state === 'planted') return this.planRetake(t);
    // defensores: cada um no seu sítio; os que rodam vão para o site onde a equipa viu inimigos
    const role = t.roles.get(p.pid) || { where: 'A', hi: 0, anchor: true };
    let where = role.where, hi = role.hi;
    if (t.alert && !role.anchor && where !== t.alert.site) { where = t.alert.site; hi = 1 + (p.pid % 2); }
    const P = PLAN[where] && PLAN[where].hold.length ? PLAN[where] : PLAN.A;
    const h = P.hold[(hi + (role.anchor ? Math.floor(t.round / 3) : t.round)) % P.hold.length];
    const spot = coverNear(m, h[0], h[1], h[2] || 0, P.look);
    return { to: [spot[0], spot[1], h[2] || 0], why: 'hold', look: P.look, threats: P.entry.length ? P.entry : (P.look ? [P.look] : []), rotate: where !== role.where };
  }
  // TDM / Deathmatch: vai para onde ouviu luta ou viu alguém; senão anda pelo mapa
  planHunt() {
    const m = this.m, p = this.p, now = m.tick;
    const e = this.freshest(6);
    if (e) return { to: [...this.near(e.x, e.z, 4), 0], why: 'hunt', at: now, walk: Math.hypot(e.x - p.st.x, e.z - p.st.z) < 18 && Math.random() < 0.5 };
    const C = m.world.map.meta.callouts || [];
    let to = null;
    if (C.length && Math.random() < 0.7) { const c = pickOf(C); to = [...this.near(c[1], c[2], 3), 0]; }
    else { const g = m.nav.randomIn(m.world.map.meta.bounds); if (g) to = [g[0], g[2], 0]; }
    return { to: to || [p.st.x, p.st.z, 0], why: 'hunt', at: now, roam: true };
  }
  planPost(t, P) {
    const m = this.m, p = this.p, s = m.spike, st = p.st;
    // pós-planta: cada um num sítio com linha de vista para a spike, longe dela e com cobertura (não ficar em cima dela)
    if (!t.post || t.post.planted !== s.planted) t.post = { planted: s.planted, spots: this.postSpots(s, P) };
    const mine = t.claimed.find(c => c.pid === p.pid && c.planted === s.planted);
    let sp = mine && mine.sp;
    if (!sp) {
      const taken = t.claimed.filter(c => c.planted === s.planted).map(c => c.sp);
      const free = t.post.spots.filter(q => taken.every(o => Math.hypot(o[0] - q[0], o[1] - q[1]) > 4));
      sp = (free.length ? free : t.post.spots).sort((a, b) => Math.hypot(a[0] - st.x, a[1] - st.z) * 0.4 + a[3] - (Math.hypot(b[0] - st.x, b[1] - st.z) * 0.4 + b[3]))[0];
      if (sp) t.claimed.push({ pid: p.pid, planted: s.planted, sp });
    }
    if (!sp) return { to: [...this.near(s.x, s.z, 8), 0], why: 'post', look: [s.x, s.z] };
    // nos últimos segundos sai do raio da explosão
    const left = (m.phaseEnd - m.tick) / m.T;
    if (left < 3.5 && Math.hypot(sp[0] - s.x, sp[1] - s.z) < m.cfg.rounds.spikeRadius + 1) {
      const a = Math.atan2(sp[1] - s.z, sp[0] - s.x), R = m.cfg.rounds.spikeRadius + 4;
      return { to: [s.x + Math.cos(a) * R, s.z + Math.sin(a) * R, 0], why: 'flee', run: true };
    }
    return { to: [sp[0], sp[1], sp[2]], why: 'post', look: [s.x, s.z, s.y], threats: P.hold };
  }
  postSpots(s, P) {
    const m = this.m, nav = m.nav, w = m.world, out = [];
    const e = P.entry[0] || [s.x, s.z];
    for (const R of [8, 12, 16]) for (let k = 0; k < 12; k++) {
      if (out.length >= 14) break;
      const a = (k + R * 0.37) / 12 * 2 * Math.PI, x = s.x + Math.cos(a) * R, z = s.z + Math.sin(a) * R;
      const gx = nav.gx(x), gz = nav.gz(z); if (!nav.walk(gx, gz)) continue;
      const fy = nav.h(gx, gz);
      if (!w.clearFast(x, fy + 1.62, z, s.x, s.y + 0.35, s.z)) continue;
      const c = coverAt(w, x, fy, z);
      // melhor: com cobertura e do lado de onde vieram (longe de onde os defensores chegam)
      out.push([x, z, fy, -Math.min(c, 3) * 3 + Math.hypot(x - e[0], z - e[1]) * 0.25]);
    }
    out.sort((a, b) => a[3] - b[3]);
    return out.slice(0, 8);
  }
  planRetake(t) {
    const m = this.m, s = m.spike, meta = m.world.map.meta;
    const R = t.retake;
    if (R && !R.go) return { to: R.stage, why: 'regroup', look: [s.x, s.z, s.y] };
    return { to: [s.x, s.z, meta.siteY ? s.y : 0], why: 'defuse', run: true, look: [s.x, s.z, s.y] };
  }
  // guardar a arma: atacantes sem tempo nem gente para plantar; defensores que já não chegam a desarmar
  shouldSave(t, left) {
    const m = this.m, p = this.p, s = m.spike, st = p.st, meta = m.world.map.meta;
    const w = m.weapons[st.inv[0]], rich = w && w.cost >= 1600;
    const mine = m.team(p.team).filter(q => q.alive).length, foes = m.team(1 - p.team).filter(q => q.alive).length;
    const R = m.cfg.rounds;
    let save = false;
    if (t.atk) {
      if (s && s.state !== 'planted' && s.carrier !== p.pid && rich && ((mine === 1 && foes >= 3 && left < 30) || (left < 9 && !m.inSite(st)))) save = true;
    } else if (s && s.state === 'planted') {
      const need = s.defHalf ? R.defuseHalfS : R.defuseS;
      const dist = Math.hypot(s.x - st.x, s.z - st.z);
      const eta = Math.max(0, dist - 1) / 6.5;
      if (left < need + eta - 0.4 && !(s.user === p.pid)) save = true;
      if (rich && mine === 1 && foes >= 3 && left < 22) save = true;
    }
    if (!save) return null;
    const sp = meta.spawns && meta.spawns[t.atk ? 'atk' : 'def'] && meta.spawns[t.atk ? 'atk' : 'def'][0];
    const to = sp ? coverNear(m, sp[0], sp[2], sp[1] || 0) : [st.x, st.z, 0];
    return { to: [to[0], to[1], to[2] || 0], why: 'save', run: true };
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

  // ---------- compras (a equipa decide junta: pistola, eco, force, compra cheia, bónus) ----------
  teamBuy() {
    const m = this.m, p = this.p, R = m.cfg.rounds, E = m.cfg.economy;
    const key = 'botBuy', all = m[key] || (m[key] = {});
    const k = p.team + ':' + m.round;
    if (all[k]) return all[k];
    const mates = m.team(p.team);
    const has = q => q.st.inv[0] >= 0 && (m.weapons[q.st.inv[0]] || {}).cost >= 2000;
    const avg = mates.reduce((a, q) => a + q.credits + (has(q) ? 2900 : 0), 0) / Math.max(1, mates.length);
    const canFull = mates.filter(q => has(q) || q.credits >= 3300).length;
    const half = R.half, r = m.round;
    const pistol = r === 1 || r === half + 1;
    const streak = m.lossStreak ? m.lossStreak[p.team] : 0;
    const next = E.loss[Math.min(streak + 1, E.loss.length - 1)] || 1900;
    const foe = m.score ? m.score[1 - p.team] : 0;
    const must = r === half || r === 2 * half || foe === R.toWin - 1;
    let plan;
    if (pistol) plan = 'pistol';
    else if (canFull >= Math.ceil(mates.length * 0.6) || avg >= 3900) plan = 'full';
    else if (streak === 0 && (r === 2 || r === half + 2)) plan = 'bonus';
    else if (must) plan = 'force';
    else if (avg + next >= 3900 || avg < 1500) plan = 'eco';
    else plan = 'force';
    return (all[k] = plan);
  }
  buy() {
    const p = this.p, m = this.m;
    // Deathmatch: armas de graça; cada bot tem a sua preferida e às vezes muda (sem escudo nem habilidades para comprar)
    if (m.dm) {
      if (p.st.inv[0] >= 0 && Math.random() < 0.7) return;
      const pool = ['vanguard', 'vanguard', 'phase', 'phase', 'halberd', 'hornet', 'mastiff', 'kestrel', 'outrider', 'gavel', 'longbow'];
      m.buy(p, pickOf(pool));
      if (Math.random() < 0.4) m.buy(p, pickOf(['needle', 'jackal', 'verdict']));
      return;
    }
    const cost = k => { const w = m.weapons.find(x => x && x.key === k); return w ? w.cost : 1e9; };
    const try_ = k => p.credits >= cost(k) && m.buy(p, k).ok;
    const armor = (heavy) => { if (heavy && p.credits >= 1000) m.buy(p, 'heavy'); else if (p.credits >= 400) m.buy(p, 'light'); };
    const util = (keep) => { for (let k = 0; k < 2; k++) for (const s of ['c', 'q']) if (p.credits - keep >= 200) m.buy(p, s); };
    const P = this.P, st = p.st, hasGun = st.inv[0] >= 0;
    // TDM: carga por fases com teto de créditos (compra o melhor que pode)
    if (m.mode === 'tdm') {
      for (const k of [P.rifle, 'vanguard', 'phase', 'mastiff', 'hornet', 'wasp', 'needle']) if (!hasGun && try_(k)) break;
      armor(true); util(0);
      return;
    }
    const plan = this.teamBuy();
    const rifleish = () => (P.sniper && p.credits >= 5700 && !m.team(p.team).some(q => q !== p && q.st.inv[0] === (m.weapons.find(x => x && x.key === 'longbow') || {}).id) && try_('longbow')) || try_(P.rifle) || try_(P.rifle === 'vanguard' ? 'phase' : 'vanguard');
    if (plan === 'pistol') {
      const r = Math.random();
      if (r < 0.5) { armor(false); util(0); }
      else if (r < 0.8) { try_(pickOf(['needle', 'buzz'])); util(0); }
      else if (r < 0.9) try_('verdict');
      else util(0);
    } else if (plan === 'full') {
      if (!hasGun || (m.weapons[st.inv[0]] || {}).cost < 2000) {
        if (p.credits >= 2900) rifleish();
        else if (!p.conn && m.request) m.request(p, P.rifle);      // pede a um colega rico (como no Valorant)
      }
      armor(p.credits >= 1000 + 300);
      util(150);
    } else if (plan === 'bonus') {
      if (!hasGun) try_(pickOf(['hornet', 'hornet', 'mastiff', 'wasp'])) || try_('wasp');
      armor(false); util(300);
    } else if (plan === 'force') {
      if (!hasGun) {
        if (p.credits >= 3300) rifleish();
        else try_(pickOf(['hornet', 'mastiff', 'gavel'])) || try_(pickOf(['wasp', 'kestrel'])) || try_('verdict');
      }
      armor(false); util(100);
    } else {
      // eco: quase nada (às vezes uma pistola barata, quem tem muito dinheiro um escudo)
      if (!hasGun && Math.random() < 0.3 && p.credits >= 2600) try_(pickOf(['needle', 'verdict']));
      if (Math.random() < 0.35) util(Math.max(0, p.credits - 200));
    }
    // quem tem dinheiro a mais paga a arma que um colega pediu
    if (!p.conn && m.buyFor && plan !== 'eco') for (const q of m.allies(p)) {
      if (!q.request || p.credits < cost(q.request) + 1000) continue;
      m.buyFor(p, q.pid, q.request);
    }
  }

  // ---------- habilidades (decisões simples, como um jogador médio) ----------
  // Tabela por tipo (kind) de habilidade: cada linha diz quando e para onde. Para um agente novo, acrescentar linhas
  // para os tipos novos dentro do ciclo. press(slot, alvo, pitch) vira a mira para o alvo à velocidade de uma mão e
  // carrega no botão quando lá chega (alvo null = carrega já).
  // devolve true se decidiu usar alguma
  useAbilities(inp) {
    const m = this.m, p = this.p, st = p.st, ag = m.agents.find(a => a.key === p.agent);
    if (!ag || !p.ab || m.dm || m.tick < (this.abilAt || 0) || this.castQ) return false;
    if (m.tick % 16 !== this.pid % 16) return false;
    // nem sempre se lembram de usar (jogadores piores usam menos e mais tarde)
    if (Math.random() > this.P.util) { this.abilAt = m.tick + Math.round(rnd(0.5, 1.5) * m.T); return false; }
    const ch = m.abil.charges(p), atk = p.team === m.atk, s = m.spike;
    const tac = m.mode !== 'tdm' ? tactic(m, p.team) : null;
    const site = m.world.map.meta.sites[(tac && tac.site) || m.botSite || 'A'] || Object.values(m.world.map.meta.sites)[0];
    const siteC = [(site[0] + site[2]) / 2, (site[1] + site[3]) / 2];
    const dSite = Math.hypot(siteC[0] - st.x, siteC[1] - st.z);
    // momento da execução: a equipa está a entrar no site (fumos nas entradas dos defensores, clarões, granadas)
    const exec = atk && tac && tac.state === 'exec' && dSite < 30 && dSite > 6 && !(s && s.state === 'planted');
    const choke = this.chokeSpot(tac);
    const press = (slot, at, pitch = 0) => {
      inp.btn &= ~(BTN.AB1 | BTN.AB2 | BTN.AB3 | BTN.ULT);
      const b = { c: BTN.AB1, q: BTN.AB2, e: BTN.AB3, x: BTN.ULT }[slot];
      this.abilAt = m.tick + Math.round(rnd(1.5, 4) * m.T);
      if (!at) { inp.btn |= b; return true; }
      // vira-se primeiro (sem saltos de mira) e carrega quando está a apontar para lá
      const yaw = Math.atan2(-(at[0] - st.x), -(at[1] - st.z));
      if (this.fighting && Math.abs(wrap(yaw - this.yaw)) > 25 * DEG) return false;
      this.castQ = { b, yaw, pitch, until: m.tick + Math.round(0.9 * m.T), mv: inp.mz > 0.9 && inp.mx === 0 ? [0, 1] : null };
      if (tac && choke && at === choke) tac.smoked.add(choke.k);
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
      const tg = this.target && m.tick >= this.target.react && this.vis.has(this.target.pid) ? m.players.get(this.target.pid) : null;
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
      if (exec) {
        if (k === 'smoke' && a.p.place === 'aim' && choke) return press(slot, choke, -0.05);
        if ((k === 'smoke' && a.p.place === 'throw') || k === 'gaswall' || k === 'firewall' || k === 'tidewall' || k === 'cove') return press(slot, choke || siteC, 0.25);
        if (k === 'flash' || k === 'flashwall' || k === 'flashline' || k === 'recon' || k === 'drone' || k === 'concline' || k === 'guided' || k === 'eye' || k === 'decoy') return press(slot, siteC, 0.12);
        if (k === 'blast' || k === 'roller' || k === 'aftershock' || k === 'seize' || k === 'well' || k === 'jammer') return press(slot, siteC, 0.3);
        if (k === 'strike' || (k === 'conccone' && !a.p.blind) || k === 'pit' || k === 'wave' || k === 'divide' || k === 'anchor') return press(slot, siteC, 0);
        if (k === 'nova') return press(slot, choke || [siteC[0] + rnd(-3, 3), siteC[1] + rnd(-3, 3)], -0.05);
        if (k === 'lighthouse') return press(slot, siteC, -0.35);
      }
      // clarão antes de espreitar um inimigo que se sabe onde está (e que não está à vista)
      const peek = !this.target && this.peekAt && m.tick - this.peekAt.t < 2 * m.T ? this.peekAt : null;
      if (peek && Math.hypot(peek.x - st.x, peek.z - st.z) < 22 && (k === 'flash' || k === 'flashline' || k === 'flashwall')) return press(slot, [peek.x, peek.z], 0.1);
      // depois de plantar: impedir o desarme
      if (atk && s && s.state === 'planted' && hot && (k === 'molly' || k === 'strike' || k === 'blast')) return press(slot, [s.x, s.z], 0.35);
      // defensores: armadilha e câmara no início da ronda, fumos/lentos quando ouvem passos
      if (!atk && m.phase === 'live' && m.tick < m.phaseEnd - Math.round(80 * m.T)) {
        if ((k === 'trap' || k === 'cam' || k === 'hive' || k === 'lighthouse' || k === 'bell' || k === 'gravel' || k === 'mine' || k === 'alarm' || k === 'turret' || k === 'sensor') && !this.target) return press(slot, (this.task && this.task.look) || siteC, -0.2);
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
  // entrada dos defensores ainda sem fumo (os sítios de defesa do site escolhido)
  chokeSpot(tac) {
    if (!tac || !tac.atk) return null;
    const PLAN = this.m.botPlan || (this.m.botPlan = planFor(this.m.world.map.meta));
    const P = PLAN[tac.site]; if (!P) return null;
    const pts = [...(P.hold || [])].concat(P.look ? [P.look] : []);
    for (let i = 0; i < pts.length; i++) { const k = tac.site + i; if (!tac.smoked.has(k)) { const o = [pts[i][0], pts[i][1]]; o.k = k; return o; } }
    return null;
  }

  // ---------- um tick ----------
  think() {
    const m = this.m, p = this.p, st = p.st, C = m.cfg.move, T = m.T, now = m.tick;
    const inp = { tick: now, mx: 0, mz: 0, yaw: this.yaw, pitch: this.pitch, btn: 0, slot: 0, lag: 0 };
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
        const ph = Math.floor((now + this.pid * 53) / Math.round(1.3 * T)) % 2;
        inp.mx = ph ? 1 : -1;
        if (Math.floor((now + this.pid * 17) / Math.round(3.1 * T)) % 4 === 3) inp.btn |= BTN.CROUCH;
      }
      return this.finish(inp);
    }
    if (m.phase === 'buy') {
      if (!this.bought && now >= this.buyAt) { this.buy(); this.bought = true; }
      if (m.mode !== 'tdm' && m.nav) warm(m);
      inp.slot = st.inv[0] >= 0 ? 1 : 2;
      this.idle(inp, null);
      return this.finish(inp);
    }
    if (m.phase === 'end') { this.idle(inp, null); return this.finish(inp); }
    if ((now + this.pid) % 4 === 0) this.perceive();
    if (m.mode !== 'tdm') tacUpdate(m, tactic(m, p.team));
    if ((now + this.pid) % 64 === 0) { this.trail.push([st.x, st.z, st.y]); if (this.trail.length > 16) this.trail.shift(); }

    const w = m.weapons[st.inv[st.slot]];
    const want = st.inv[0] >= 0 ? 1 : 2;
    if (st.slot !== want - 1 && !(w && w.cls === 'sidearm' && st.ammo[0] === 0 && st.res[0] === 0)) inp.slot = want;

    let moveDir = null;
    const TG = this.target, tq = TG ? m.players.get(TG.pid) : null;
    const blind = this.blindUntil && now < this.blindUntil;
    let fighting = false;
    this.reacting = !!(TG && tq && tq.alive && now < TG.react);
    if (TG && tq && tq.alive && now >= TG.react && !blind) {
      const visNow = this.vis.has(TG.pid), lost = (now - TG.lastSeen) / T;
      if (visNow || lost < 0.7) { fighting = true; moveDir = this.fight(inp, tq, w, visNow, lost); }
      else if (!TG.lostNoted && TG.lx !== undefined && m.mode !== 'tdm') {
        // perdeu o inimigo de vista (esquina, fumo): lembra-se de onde ele desapareceu, não de onde está agora
        TG.lostNoted = true; this.raise('lost', TG.pid, TG.lx, TG.ly, TG.lz);
      }
    }
    this.fighting = fighting;
    // numa luta, uma habilidade que obrigava a virar para longe do alvo fica sem efeito
    if (fighting && this.castQ && Math.abs(wrap(this.castQ.yaw - this.yaw)) > 25 * DEG) this.castQ = null;
    if (blind) {
      // cego: recua um pouco e espera (sem rodar às voltas)
      moveDir = [Math.sin(this.yaw), Math.cos(this.yaw)];
      this.idle(inp, null);
    } else if (!fighting) {
      this.casting = !!this.castQ;
      this.burst = 0; this.sprayDrift = 0; this.compV = 0;
      if (st.zoom > 0 && !(this.task && this.task.why === 'hold' && w && w.cls === 'sniper' && !this.path)) inp.btn |= BTN.ALT;   // sai da mira telescópica para andar
      moveDir = this.navigate(inp, w);
    }
    if (moveDir) {
      const s = Math.sin(this.yaw), c = Math.cos(this.yaw);
      // direita = (c, -s), frente = (-s, -c)
      inp.mx = moveDir[0] * c - moveDir[1] * s;
      inp.mz = -moveDir[0] * s - moveDir[1] * c;
    }
    // habilidade em espera: vira-se e carrega quando aponta para lá (ou desiste ao fim de 0,9 s)
    if (this.castQ) {
      const q = this.castQ;
      if (!fighting) this.aimAt(q.yaw, q.pitch, 1);
      if (q.mv) { inp.mx = q.mv[0]; inp.mz = q.mv[1]; }
      if (Math.abs(wrap(q.yaw - this.yaw)) < 5 * DEG && Math.abs(q.pitch - this.pitch) < 5 * DEG) { inp.btn |= q.b; this.castQ = null; }
      else if (now > q.until) this.castQ = null;
    } else if (!fighting || (this.target && now >= this.target.react)) this.useAbilities(inp);
    inp.yaw = this.yaw; inp.pitch = this.pitch;
    return this.finish(inp);
  }

  // ---------- combate ----------
  // devolve a direção de movimento (mundo) ou null
  fight(inp, tgt, w, visNow, lost) {
    const m = this.m, p = this.p, st = p.st, C = m.cfg.move, T = m.T, now = m.tick, P = this.P, TG = this.target;
    const ex = st.x, ey = st.y + eyeH(st, C), ez = st.z;
    const dt = 1 / T;
    let sx, sy, sz, duck;
    if (visNow) {
      // vê o alvo com atraso (como os olhos a seguir algo que se mexe) e antecipa só em parte para onde ele vai
      const lagN = Math.round(P.lag * T), seen = m.rewound(tgt.pid, now - lagN) || tgt.st, prev = m.rewound(tgt.pid, now - lagN - 8);
      const k8 = prev ? P.lead * lagN / 8 : 0;
      sx = seen.x + (prev ? (seen.x - prev.x) * k8 : 0); sz = seen.z + (prev ? (seen.z - prev.z) * k8 : 0); sy = seen.y;
      duck = seen.duck !== undefined ? seen.duck : tgt.st.duck;
      TG.lx = sx; TG.ly = sy; TG.lz = sz; TG.ld = duck;
    } else {
      // deixou de o ver (parede, fumo): a mira fica onde ele estava; não o segue
      sx = TG.lx ?? tgt.st.x; sy = TG.ly ?? tgt.st.y; sz = TG.lz ?? tgt.st.z; duck = TG.ld ?? 0;
    }
    const sc = 1 - 0.2778 * duck;
    const ty = sy + 1.64 * sc - TG.drop * sc;
    const dx = sx - ex, dy = ty - ey, dz = sz - ez, d = Math.hypot(dx, dz);
    // tremor da mão
    const tau = 0.35, kq = Math.sqrt(2 / tau * dt);
    this.nx += -this.nx / tau * dt + P.tremor * kq * gauss(); this.ny += -this.ny / tau * dt + P.tremor * 0.7 * kq * gauss();
    const baseYaw = Math.atan2(-dx, -dz), basePitch = Math.atan2(dy, d);
    if (!TG.flick) {
      // arranque: tempo pela lei de Fitts; o fim fica aquém ou passa (ao longo do movimento) e desvia um pouco para o lado
      const uy = wrap(baseYaw - this.yaw), up = basePitch - this.pitch, A = Math.hypot(uy, up) / DEG;
      const W = Math.max(0.4, 2 * Math.atan2(0.3, Math.max(1, d)) / DEG);
      const along = A * (P.under + P.flickSd * gauss()), side = gauss() * (P.endK * A * 0.3 + P.base);
      const ny = A > 0.01 ? uy / DEG / A : 1, np = A > 0.01 ? up / DEG / A : 0;
      TG.flick = { start: now, mt: 0.05 + P.fitts * Math.log2(A / W + 1), ex: along * ny - side * np, ey: (along * np + side * ny) * 0.6 };
    }
    const F = TG.flick, t = (now - F.start) / T;
    // depois do arranque, corrige o erro (fica só o tremor)
    const keep = t < F.mt ? 1 : Math.exp(-(t - F.mt) / P.fix);
    const wantYaw = baseYaw + (F.ex * keep + this.nx + this.sprayDrift) * DEG;
    let wantPitch = basePitch + (F.ey * keep + this.ny) * DEG;
    // recuo: as primeiras balas da rajada sabe-as bem; depois perde-se (deriva)
    let upNow = 0;
    if (w && w.recoil && st.spray > 0) {
      const n = Math.floor(st.spray); upNow = Math.min(w.recoil.climbMax, w.recoil.climb * n);
      wantPitch -= upNow * (n <= P.learn ? P.compA : clamp(P.compB + this.compV, 0.1, 1.25)) * DEG;
    }
    // durante o arranque a mira chega ao ponto em ~mt; depois segue o alvo com um ganho de pessoa
    this.aimTo(wantYaw, wantPitch, t < F.mt ? Math.max(0.02, F.mt - t) / 3 : 0.06);
    // a mira está em cima do alvo? (onde vai a bala: a mira mais o recuo); quem é pior dispara antes de lá estar
    const errA = Math.hypot(wrap(baseYaw - this.yaw), basePitch - (this.pitch + upNow * DEG)) / DEG;
    // alvo a fugir para o lado: dispara-se quando ele passa pela mira (mais tolerância)
    const lat = visNow ? Math.abs((tgt.st.vx * dz - tgt.st.vz * dx) / (d || 1)) : 0;
    const tol = Math.max(1.15, Math.atan2(0.25, d) / DEG) * (lat > 2 ? 1.35 : 1);
    const speed = Math.hypot(st.vx, st.vz);
    const cls = w ? w.cls : 'sidearm';
    const accurateSpeed = (w ? w.speed : 5.4) * C.deadzone;
    // quem pode disparar a andar: SMG, caçadeiras, faca e pistolas muito perto
    const runGun = cls === 'smg' || cls === 'shotgun' || cls === 'melee' || (cls === 'sidearm' && d < 7);
    let moveDir = null;
    // parar para disparar: tecla contrária até parar (counter-strafe) ou só largar (para mais devagar)
    if (!runGun && speed > accurateSpeed * 0.9) {
      if (TG.cs) moveDir = [-st.vx / speed, -st.vz / speed];
    } else if (now < this.strafeUntil) moveDir = [Math.cos(this.yaw) * this.strafe, -Math.sin(this.yaw) * this.strafe];
    if (runGun && cls !== 'melee' && d > 4 && P.aggro > 0.5 && visNow) moveDir = moveDir || [dx / (d || 1), dz / (d || 1)];
    if (cls === 'melee') moveDir = [dx / (d || 1), dz / (d || 1)];
    if (cls === 'smg' || cls === 'shotgun') inp.btn |= BTN.WALK;
    // agachar a meio da rajada (alguns jogadores)
    if (TG.crouch && this.burst > 1 && d < 25) inp.btn |= BTN.CROUCH;
    // pesadas: agachado
    if (cls === 'heavy' && this.burst > 0) inp.btn |= BTN.CROUCH;
    // telescópica: entra antes de disparar
    const scoped = !w || !w.ads || cls !== 'sniper' || st.zoom > 0;
    if (w && w.ads && cls === 'sniper' && st.zoom === 0 && (st.prevBtn & BTN.ALT) === 0 && st.equipT === 0) inp.btn |= BTN.ALT;
    // colega na linha de tiro: não dispara
    let mateInLine = false;
    for (const q of m.players.values()) {
      if (q === p || m.hostile(p, q)) continue;
      if (!q.alive) continue;
      const ax = q.st.x - ex, az = q.st.z - ez, ad = Math.hypot(ax, az);
      if (ad < d && ad > 0.3 && Math.abs(wrap(Math.atan2(-ax, -az) - this.yaw)) < Math.atan2(0.45, ad)) { mateInLine = true; break; }
    }
    const ready = st.ammo[st.slot] > 0 || cls === 'melee';
    // deixou de ver: continua a rajada só uma fração de segundo (reação a ele desaparecer), nunca o segue
    const canSee = visNow || (lost < 0.14 && this.burst > 0 && w && w.auto);
    const stopped = runGun || speed <= accurateSpeed * 1.05;
    const inRange = cls !== 'shotgun' || d < (w.key === 'gavel' ? 11 : 8);
    if (ready && canSee && scoped && inRange && !mateInLine && errA < tol * (this.burst > 0 ? 2.4 : P.trig) && stopped && now >= this.pauseUntil) {
      if (w && w.auto) {
        inp.btn |= BTN.FIRE; this.burst++;
        // toques ao longe, rajadas curtas a meia distância, spray perto
        const per = d > 28 ? 1 : d > 17 ? rnd(2, 3) : d > 9 ? rnd(4, 6) : rnd(8, 14);
        const ticksPerShot = T / (w.rps || 10);
        if (this.burst >= per * ticksPerShot) {
          this.burst = 0;
          this.pauseUntil = now + Math.round((d > 28 ? rnd(0.24, 0.4) : rnd(0.13, 0.3)) * T);
          this.sprayDrift = 0; this.compV = 0;
          if (Math.random() < P.adad) { this.strafe = Math.random() < 0.5 ? 1 : -1; this.strafeUntil = now + Math.round(rnd(0.12, 0.25) * T); }
        }
        // depois das balas que conhece, a rajada vai fugindo (para o lado e a compensação vertical)
        if (Math.floor(st.spray) > P.learn) { this.sprayDrift += gauss() * 0.2 + (this.sprayDrift > 0 ? 0.03 : -0.03); this.compV += gauss() * 0.09; }
      } else if ((st.prevBtn & BTN.FIRE) === 0 && st.fireT <= 0) {
        inp.btn |= BTN.FIRE; TG.fired++;
        // cadência de pessoa: ao longe espera que a mira assente
        this.pauseUntil = now + Math.round((cls === 'sniper' ? rnd(0.5, 0.9) : d > 22 ? rnd(0.18, 0.35) : rnd(0.06, 0.18)) * T);
      }
    } else if (!(inp.btn & BTN.FIRE)) this.burst = Math.max(0, this.burst - (visNow ? 0 : 1));
    if (!ready && st.res[st.slot] > 0) inp.btn |= BTN.RELOAD;
    if (!ready && st.res[st.slot] === 0 && st.slot === 0) inp.slot = 2;
    // pouca vida e o inimigo inteiro: recua (para onde ele não vê)
    if (!visNow && p.hp < 35 && lost > 0.3) this.startRetreat(sx, sz, sy);
    return moveDir;
  }

  // recua para o último sítio por onde passou de onde não se vê o inimigo (x, z)
  startRetreat(x, z, y = 0) {
    const m = this.m, p = this.p, st = p.st;
    if (this.retreat && m.tick < this.retreat.until) return;
    for (let i = this.trail.length - 1; i >= 0; i--) {
      const q = this.trail[i];
      if (Math.hypot(q[0] - st.x, q[1] - st.z) < 2) continue;
      if (!m.world.clearFast(q[0], q[2] + 1.6, q[1], x, y + 1.5, z)) {
        this.retreat = { to: [q[0], q[1], q[2]], look: [x, z, y], until: m.tick + Math.round(rnd(4, 7) * m.T) };
        this.task = null;
        return;
      }
    }
  }

  // ---------- fora de combate: caminho, para onde olhar, andar em silêncio ----------
  navigate(inp, w) {
    const m = this.m, p = this.p, st = p.st, T = m.T, now = m.tick, s = m.spike, P = this.P;
    // memória fresca e perto: segura o ângulo onde o perdeu um bocado antes de continuar (ou vai buscá-lo)
    const tac = m.mode !== 'tdm' ? tactic(m, p.team) : null;
    const A = this.alertOn();
    if (!A && this.task && this.task.why === 'alert') { this.task = null; this.path = null; }   // acabou o alerta: volta ao plano
    if (!this.task || this.tver !== (tac ? tac.ver : this.tver) || ((now + this.pid) % 64 === 0 && this.taskStale())) {
      const old = this.task;
      this.task = this.plan();
      const same = old && old.why === this.task.why && Math.hypot(old.to[0] - this.task.to[0], old.to[1] - this.task.to[1]) < 1.5;
      if (!same || !this.path) { this.setPath(this.task.to, this.task.via); this.atStage = false; this.arrivedAt = 0; this.holdYaw = null; }
      else this.task = old;
    } else if (this.pendingPath) this.setPath(this.pendingPath[0], this.pendingPath[1]);
    if (A) this.applyAlert(A);
    let moveDir = null, lookAt = null, arrived = false;
    const task = this.task;
    if (this.path && this.pi < this.path.length) {
      const wp = this.path[this.pi];
      const dx = wp[0] - st.x, dz = wp[2] - st.z, d = Math.hypot(dx, dz);
      if (d < 0.6) this.pi++;
      else moveDir = [dx / d, dz / d];
      // a avançar para um alerta: pára um instante a olhar esquinas e ângulos comuns
      if (moveDir && A && task && task.why === 'alert' && this.alertPause(A)) moveDir = null;
      // preso? salta ou refaz o caminho
      if (this.lastPos && Math.hypot(st.x - this.lastPos[0], st.z - this.lastPos[1]) < 0.002 && moveDir) { if (++this.stuck > 40) { this.stuck = 0; inp.btn |= BTN.JUMP; if (m.doors && m.doors.near(st)) inp.btn |= BTN.USE; this.setPath(task.to, null); } }
      else this.stuck = 0;
      this.lastPos = [st.x, st.z];
    } else if (task) {
      arrived = true;
      if (!this.arrivedAt) this.arrivedAt = now;
      if (task.why === 'stage') this.atStage = true;
      // chegou: plantar, desarmar, segurar ângulo
      if (task.why === 'plant' && s && s.carrier === p.pid && st.canUse) inp.btn |= BTN.USE;
      if (task.why === 'plant' && s && s.carrier === p.pid && !st.canUse && now - this.arrivedAt > T) { this.task = null; this.path = null; }
      if (task.why === 'defuse' && s && s.state === 'planted') {
        if (Math.hypot(s.x - st.x, s.z - st.z) > 1.0) { moveDir = [s.x - st.x, s.z - st.z]; const L = Math.hypot(moveDir[0], moveDir[1]); moveDir = [moveDir[0] / L, moveDir[1] / L]; }
        else if (st.canUse && !this.target) this.defuse(inp);
      }
      if ((task.why === 'hunt' || task.why === 'trade') && now - this.arrivedAt > rnd(1, 3) * T) { this.task = null; this.trade = null; }
      if (task.why === 'wait') this.task = null;
      if (task.why === 'retreat' && this.retreat && now > this.retreat.until) { this.retreat = null; this.task = null; }
    }
    // para onde olhar: som recente, memória, ângulos comuns à vista, o fim do caminho
    lookAt = this.lookPoint(task, arrived);
    // ainda a reagir a um inimigo que acabou de aparecer: a mira não se mexe antes do tempo de reação
    // (e a virar para lançar uma habilidade: é essa que manda na mira)
    if (this.reacting || this.casting) lookAt = null;
    // caminho impossível (sítio fora do mapa caminhável): escolhe outro
    if (!this.path && !this.pendingPath && task && task.why === 'hunt' && now - (task.at || 0) > T) this.task = null;
    if (inp.btn & BTN.USE) moveDir = null;
    // espreitar (jiggle) quando segura um ângulo e ouviu alguém perto
    if (arrived && !moveDir && task && (task.why === 'hold' || task.why === 'post' || task.why === 'lurk' || task.why === 'alert')) moveDir = this.jiggle(task) || null;
    if (lookAt) {
      const dx = lookAt[0] - st.x, dz = lookAt[1] - st.z, d = Math.hypot(dx, dz);
      if (d > 0.5) {
        // mira à altura da cabeça de quem lá estiver
        const C = m.cfg.move, ey = st.y + eyeH(st, C), ly = (lookAt[2] || 0) + 1.5;
        const pitch = clamp(Math.atan2(ly - ey, Math.max(2, d)), -0.5, 0.5);
        const big = Math.abs(wrap(Math.atan2(-dx, -dz) - this.yaw)) > 60 * DEG;
        this.aimAt(Math.atan2(-dx, -dz), pitch, big ? 0.85 : 0.45);
      }
    }
    this.idle(inp, lookAt);
    // recarregar com calma
    if (w && w.mag && st.ammo[st.slot] < w.mag * 0.5 && st.res[st.slot] > 0 && !this.target) inp.btn |= BTN.RELOAD;
    // telescópica a segurar o ângulo
    if (arrived && w && w.cls === 'sniper' && w.ads && st.zoom === 0 && task && task.why === 'hold' && !(st.prevBtn & BTN.ALT) && now - this.arrivedAt > T) inp.btn |= BTN.ALT;
    // andar em silêncio: perto de inimigos que se conhecem, a juntar antes de entrar, a fazer lurk, perto do site
    if (moveDir && task && !task.run) {
      const e = this.freshest(5, 24);
      const nearEnd = this.path && this.pi >= this.path.length - 3;
      if (task.walk || (e && !task.rotate) || (A && A.eff && A.eff !== 'none' && Math.hypot(A.x - st.x, A.z - st.z) < 25) || ((task.why === 'push' || task.why === 'control') && nearEnd && tac && tac.strat !== 'fast') || (task.why === 'regroup' && nearEnd)) inp.btn |= BTN.WALK;
    }
    return moveDir;
  }
  // tocar no desarme e largar (finta) quando ainda há atacantes vivos e tempo; senão desarma de seguida
  defuse(inp) {
    const m = this.m, s = m.spike, T = m.T, now = m.tick, R = m.cfg.rounds;
    const foes = m.team(m.atk).filter(q => q.alive).length;
    const left = (m.phaseEnd - now) / T, need = s.defHalf ? R.defuseHalfS : R.defuseS;
    if (!foes || left < need + 1.0 || s.defHalf) { inp.btn |= BTN.USE; return; }
    if (!this.defTap) this.defTap = { until: now + Math.round(rnd(0.35, 0.7) * T), wait: 0, done: Math.random() < 0.35 };
    const D = this.defTap;
    if (D.done) { inp.btn |= BTN.USE; return; }
    if (now < D.until) { inp.btn |= BTN.USE; return; }
    if (!D.wait) D.wait = now + Math.round(rnd(0.5, 1.1) * T);
    if (now >= D.wait) D.done = true;
  }
  jiggle(task) {
    const m = this.m, now = m.tick, T = m.T, P = this.P;
    if (this.jig) {
      if (now > this.jig.end) { this.jig = null; return null; }
      const ph = Math.floor((now - this.jig.start) / this.jig.per) % 2;
      const s = ph ? -this.jig.side : this.jig.side;
      return [Math.cos(this.yaw) * s, -Math.sin(this.yaw) * s];
    }
    const h = this.heard;
    if (h && now - h.tick < 2 * T && now >= this.jigNext && Math.hypot(h.x - this.p.st.x, h.z - this.p.st.z) < 22 && Math.random() < P.jiggle) {
      this.jig = { start: now, end: now + Math.round(rnd(0.7, 1.4) * T), per: Math.round(rnd(0.16, 0.24) * T), side: Math.random() < 0.5 ? 1 : -1 };
      this.jigNext = now + Math.round(rnd(4, 8) * T);
      this.peekAt = { x: h.x, z: h.z, t: now };
    }
    return null;
  }
  // ponto para onde olhar (escolhido 8× por segundo): mira nos sítios de onde pode vir alguém, nunca para uma parede
  lookPoint(task, arrived) {
    const m = this.m, p = this.p, st = p.st, now = m.tick, T = m.T;
    if (this.look && now < this.lookAt) return this.look;
    this.lookAt = now + 16;
    const C = m.cfg.move, ey = st.y + eyeH(st, C);
    let look = null;
    this.preaimed = false;
    // alerta (som, dano ou inimigo perdido): pré-mira onde aconteceu e, a avançar, olha também esquinas e ângulos comuns
    const A = this.alertOn();
    if (A && A.eff && A.eff !== 'none') look = this.alertLook(A, task, arrived);
    // som recente: vira-se para lá
    if (!look && this.heard && now - this.heard.tick < 2.5 * T) look = [this.heard.x, this.heard.z, this.heard.y || 0];
    // onde se viu/ouviu alguém há pouco (pré-mira onde ele vai aparecer)
    if (!look) {
      const e = this.freshest(4, 35);
      if (e) { look = [e.x, e.z, e.y || 0]; this.preaimed = true; this.peekAt = { x: e.x, z: e.z, t: e.t }; }
    }
    // ângulos comuns (posições de defesa / entradas do plano) que se veem daqui, à frente de quem anda
    if (!look && task && task.threats && task.threats.length) {
      const mv = this.path && this.pi < this.path.length ? Math.atan2(-(this.path[this.pi][0] - st.x), -(this.path[this.pi][2] - st.z)) : this.yaw;
      let best = null, bs = -1e9;
      for (const q of task.threats) {
        const dx = q[0] - st.x, dz = q[1] - st.z, d = Math.hypot(dx, dz);
        if (d > 45 || d < 3) continue;
        const off = Math.abs(wrap(Math.atan2(-dx, -dz) - mv));
        if (!arrived && off > 110 * DEG) continue;
        if (!m.world.clearFast(st.x, ey, st.z, q[0], (q[2] || 0) + 1.5, q[1])) continue;
        const sc = -off * 8 - d * 0.1;
        if (sc > bs) { bs = sc; best = q; }
      }
      if (best) { look = [best[0], best[1], best[2] || 0]; this.preaimed = true; }
    }
    // a segurar: o ângulo do plano (ou a direção mais aberta perto dele, para não ficar a olhar para uma parede)
    if (!look && arrived && task && task.look) {
      if (this.holdYaw == null) this.holdYaw = this.openYaw(task.look);
      const a = this.holdYaw;
      look = [st.x - Math.sin(a) * 20, st.z - Math.cos(a) * 20, st.y];
      this.preaimed = true;
      // de vez em quando olha para outro ângulo (e volta)
      if (task.threats && task.threats.length > 1 && Math.random() < 0.04) {
        const g = pickOf(task.threats); this.look = [g[0], g[1], g[2] || 0]; this.lookAt = now + Math.round(rnd(0.6, 1.2) * T); return this.look;
      }
    }
    // a andar: uns metros à frente no caminho (não a próxima esquina colada)
    if (!look && this.path && this.pi < this.path.length) {
      let acc = 0, a = [st.x, st.z], pt = this.path[this.pi];
      for (let i = this.pi; i < this.path.length; i++) {
        const q = this.path[i]; acc += Math.hypot(q[0] - a[0], q[2] - a[1]); a = [q[0], q[2]]; pt = q;
        if (acc > 7) break;
      }
      look = [pt[0], pt[2], pt[1]];
    }
    this.look = look;
    return look;
  }
  // direção com mais espaço à frente, perto da direção do ponto look (12 raios, uma vez por posição)
  openYaw(look) {
    const m = this.m, st = this.p.st, ey = st.y + 1.5;
    const a0 = Math.atan2(-(look[0] - st.x), -(look[1] - st.z));
    if (m.world.clearFast(st.x, ey, st.z, look[0], (look[2] || 0) + 1.5, look[1])) return a0;
    let best = a0, bs = -1e9;
    for (let k = -6; k <= 6; k++) {
      const a = a0 + k * 12 * DEG;
      const t = m.world.ray(st.x, ey, st.z, -Math.sin(a), 0, -Math.cos(a), 30);
      const sc = Math.min(t, 30) - Math.abs(k) * 1.2;
      if (sc > bs) { bs = sc; best = a; }
    }
    return best;
  }
  // mão fora de combate: nunca imóvel, nunca a tremer — pequenos desvios lentos
  idle(inp, lookAt) {
    const dt = 1 / this.m.T, tau = 0.8, kq = Math.sqrt(2 / tau * dt);
    const ox = this.ix, oy = this.iy;
    this.ix += -this.ix / tau * dt + 0.5 * kq * gauss(); this.iy += -this.iy / tau * dt + 0.25 * kq * gauss();
    this.yaw = wrap(this.yaw + (this.ix - ox) * DEG);
    this.pitch = clamp(this.pitch + (this.iy - oy) * DEG, -1.4, 1.4);
  }
  // o que fazer com o alerta: avançar com cuidado até lá (push) ou segurar o ângulo a olhar para lá (hold)
  alertPref(A) {
    const m = this.m, p = this.p, s = m.spike, P = this.P, w = m.weapons[p.st.inv[p.st.slot]];
    const t = tactic(m, p.team), role = t.roles.get(p.pid), d = Math.hypot(A.x - p.st.x, A.z - p.st.z);
    if (A.kind === 'step' || (s && s.state === 'planted') || (w && w.cls === 'sniper') || P.sniper) return 'hold';
    if (t.atk) {
      if (role === 'lurk' || d > 35) return 'hold';
      return (t.state === 'exec' || P.aggro > 0.45 || (A.kind === 'lost' && P.aggro > 0.3)) ? 'push' : 'hold';
    }
    // defesa: só os mais agressivos saem do ângulo, e só para perto
    return role && !role.anchor && P.aggro > 0.8 && d < 16 ? 'push' : 'hold';
  }
  applyAlert(A) {
    const m = this.m, p = this.p, st = p.st, s = m.spike, task = this.task;
    if (!task) { A.eff = 'none'; return; }
    if (A.pref == null) A.pref = this.alertPref(A);
    const why = task.why === 'alert' ? (A.prev && A.prev.why) : task.why;
    const t = tactic(m, p.team);
    const blocked = ALERT_KEEP.has(why) || p.hp < 35 || (this.retreat && m.tick < this.retreat.until) || (s && s.state === 'planted' && !t.atk) || (s && s.state === 'dropped' && t.atk && why === 'pick');
    A.eff = blocked ? 'none' : A.pref;
    if (A.eff !== 'push') {
      if (task.why === 'alert') this.restorePlan(A);
      return;
    }
    if (task.why === 'alert' && !A.moved) return;
    // avançar: vai até perto da posição lembrada (com o erro dela), a andar com cuidado
    const spot = this.near(A.x, A.z, 2), d = Math.hypot(A.x - st.x, A.z - st.z);
    if (task.why !== 'alert') A.prev = task;
    A.moved = false;
    this.task = { to: [spot[0], spot[1], 0], why: 'alert', walk: d < 24, run: d >= 30, look: [A.x, A.z, A.y], threats: A.prev ? A.prev.threats : null };
    this.setPath(this.task.to, null);
    this.atStage = false; this.arrivedAt = 0; this.holdYaw = null;
    if (!this.path && !this.pendingPath) { A.pref = 'hold'; A.eff = 'hold'; this.restorePlan(A); }   // sem caminho: segura
  }
  restorePlan(A) {
    this.task = A && A.prev && A.prev.why !== 'alert' ? A.prev : this.plan();
    this.setPath(this.task.to, this.task.via);
    this.atStage = false; this.arrivedAt = 0; this.holdYaw = null;
  }
  // a avançar: parar um instante de vez em quando (olhar esquinas)
  alertPause(A) {
    const T = this.m.T, per = Math.round(ALERT.checkEvery * T);
    return (this.m.tick - A.born) % per < Math.round(ALERT.checkPause * T);
  }
  alertLook(A, task, arrived) {
    const m = this.m, st = this.p.st, T = m.T, now = m.tick, ey = st.y + eyeH(st, m.cfg.move);
    const spot = [A.x, A.z, A.y || 0];
    const open = m.world.clearFast(st.x, ey, st.z, A.x, (A.y || 0) + 1.5, A.z);
    let look = null;
    const pushing = A.eff === 'push' && task && task.why === 'alert' && !arrived;
    if (pushing && this.alertPause(A)) {
      // pausa: um ângulo comum (de onde pode vir alguém) que se veja daqui, senão a esquina do caminho
      const k = Math.floor((now - A.born) / Math.round(ALERT.checkEvery * T));
      const th = (task.threats || []).filter(q => Math.hypot(q[0] - st.x, q[1] - st.z) > 3 && m.world.clearFast(st.x, ey, st.z, q[0], (q[2] || 0) + 1.5, q[1]));
      if (th.length && k % 2 === 0) look = [th[k % th.length][0], th[k % th.length][1], th[k % th.length][2] || 0];
      return look;      // null: segue o caminho (esquina à frente)
    }
    if (open) look = spot;
    else if (!pushing) { const a = this.openYaw(spot); look = [st.x - Math.sin(a) * 20, st.z - Math.cos(a) * 20, st.y]; }
    if (look) this.preaimed = true;
    return look;
  }
  taskStale() {
    const m = this.m, s = m.spike, t = this.task, now = m.tick, T = m.T;
    if (!t) return true;
    if (t.why === 'alert') return false;
    if (t.why === 'hunt' && now - (t.at || 0) > (t.roam ? 12 : 5) * T) return true;
    if (s && s.state === 'planted' && !['post', 'defuse', 'regroup', 'save', 'flee', 'retreat'].includes(t.why)) return true;
    if (s && s.state === 'dropped' && this.p.team === m.atk && t.why !== 'pick') return true;
    if (t.why === 'pick' && s && s.state !== 'dropped') return true;
    if (t.why === 'post' && (m.phaseEnd - now) / T < 3.6) return true;
    if (m.mode !== 'tdm' && !['save', 'flee'].includes(t.why) && this.shouldSave(tactic(m, this.p.team), (m.phaseEnd - now) / T)) return true;
    return false;
  }
  // aproxima-se de (yaw, pitch) com constante de tempo tc (s), sem passar a velocidade máxima de rodar
  aimTo(yaw, pitch, tc) {
    const T = this.m.T, max = this.P.turn * DEG / T, g = 1 - Math.exp(-1 / (T * tc));
    const dy = wrap(yaw - this.yaw), dp = pitch - this.pitch;
    this.yaw = wrap(this.yaw + Math.max(-max, Math.min(max, dy * g)));
    this.pitch = Math.max(-1.4, Math.min(1.4, this.pitch + Math.max(-max, Math.min(max, dp * g))));
  }
  aimAt(yaw, pitch, mul = 1) {
    const T = this.m.T, max = this.P.turn * DEG / T * mul;
    const dy = wrap(yaw - this.yaw), dp = pitch - this.pitch;
    // aproxima-se depressa no início e abranda no fim (como uma mão)
    const k = 0.06;
    this.yaw = wrap(this.yaw + Math.max(-max, Math.min(max, dy * k + Math.sign(dy) * Math.min(Math.abs(dy), max * 0.08))));
    this.pitch += Math.max(-max, Math.min(max, dp * k + Math.sign(dp) * Math.min(Math.abs(dp), max * 0.08)));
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
