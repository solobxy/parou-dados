// VANTAGE - uma partida 5v5 (rondas, economia, spike, tiros com compensação de latência, snapshots).
import { newState, step, eyeH, bodyH, BTN } from './sim.mjs';
import { rayAabb } from './world.mjs';
import { W, writeSelf, qYaw, qPitch, T_SNAP, EV_SHOT, EV_DMG } from './proto.mjs';
import { Bot } from './bots.mjs';
import { Abilities } from './abilities.mjs';
import { Doors } from './doors.mjs';
import { loadout, loadoutLevels, matchIdentity } from './profiles.mjs';
import { SPRAY, placeSpray, aimDir, sprayLoadout, buddyLoadout, defaultWheel, FREE_BUDDIES, BUDDY_WEAPONS } from './cosmetics.mjs';

const HIST = 64;
const TESTERS = new Set((process.env.VANTAGE_TESTERS ?? 'dinis').split(',').map(x => x.trim().toLowerCase()).filter(Boolean));
// Combate em equipa (TDM, como no Valorant): sem spike nem rondas, renasce-se, ganha a primeira equipa a TDM.kills
export const SWIFT = { toWin: 5, half: 4 };
// Spike Rush (versão TURF): primeiro a 4, troca depois da 3.ª, compra curta; todos recebem a mesma arma ao calhas em
// cada ronda, escudo pesado e habilidades cheias; não se compra
export const OT = { credits: 5000, voteS: 12 };
export const RUSH = { toWin: 4, half: 3, buyS: 8, buyFirstS: 8 };
// TDM como o do Valorant (patch 7.0): 100 abates, 9:30 em 4 fases (75/75/75/345 s), renascer em 1,5 s, sem economia:
// cada fase tem um teto de créditos (pistolas → SMG/Ares → espingardas → tudo) e uma carga por omissão; o que se compra
// numa vida volta na seguinte (na mesma fase); as habilidades C e Q recarregam com o tempo
export const TDM = { kills: 100, timeS: 570, respawnS: 1.5, credits: 9000, buyS: 8, stages: [75, 75, 75, 345],
  caps: [1200, 2000, 3900, 9000], loadout: [['needle', 'light'], ['wasp', 'light'], ['phase', 'light'], ['vanguard', 'heavy']], abilS: 30 };
// Campo de tiro (Range, como no Valorant): sozinho contra alvos (bots que não disparam e se mexem de lado), armas e
// habilidades à vontade, sem fim; corre por cima do TDM (renascer) com estes valores
// Escalada (Escalation, como no Valorant): equipas sobem 12 níveis de armas; 3 abates da equipa sobem um nível para
// todos; no último (faca) o primeiro abate ganha; sem compras nem habilidades; 10 min (ganha o nível mais alto)
export const ESC = { levels: ['titan', 'anvil', 'vanguard', 'phase', 'hornet', 'bruiser', 'gavel', 'kestrel', 'longbow', 'verdict', 'needle', 'edge'], perLevel: 3, timeS: 600, respawnS: 2.5 };
export const RANGE = { kills: 1e9, timeS: 3600, respawnS: 1.5, credits: 9000, buyS: 1e9, targets: 5 };
// Deathmatch (como o do Valorant): todos contra todos, primeiro a 40 abates ou 9 min; renasce em 1,5 s num sítio longe
// dos inimigos; as armas são de graça (escolhe-se principal e secundária nos primeiros segundos de cada vida e a escolha
// fica para a vida seguinte); escudo pesado sempre; sem habilidades; quem morre larga um orbe de vida (cura como os do TDM)
export const DM = { kills: 40, timeS: 540, respawnS: 1.5, credits: 9000, buyS: 8, startS: 10, orbS: 20, primary: 'vanguard' };
const PH = { SELECT: 'select', LOAD: 'load', BUY: 'buy', LIVE: 'live', PLANTED: 'planted', END: 'end', OVER: 'over' };
export { PH };

// bots: nível da conta fixo pelo nome (8–140), cartão padrão, sem título nem rank
// bots: a buddy grátis em todas as armas (vê-se nas armas dos outros na 3.ª pessoa)
function botBuddies() {
  const out = {};
  if (FREE_BUDDIES.length) for (const w of BUDDY_WEAPONS) out[w] = FREE_BUDDIES[0];
  return out;
}
function botIdentity(name) {
  let h = 2166136261;
  for (const ch of String(name || '')) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619) >>> 0; }
  return { card: h % 3 === 0 ? 'turf_night' : 'turf', title: '', lvl: 8 + h % 133, rank: -1, mast: {} };
}

export class Match {
  constructor(o) {
    Object.assign(this, o); // id, world, nav, cfg, weapons, agents, mode, log, onEnd
    // Swiftplay (como no Valorant): primeiro a 5 rondas, troca de lados depois da 4.ª; o resto igual
    if (this.mode === 'swift') this.cfg = { ...this.cfg, rounds: { ...this.cfg.rounds, ...SWIFT } };
    if (this.mode === 'rush') this.cfg = { ...this.cfg, rounds: { ...this.cfg.rounds, ...RUSH } };
    if (this.mode === 'range') { this.range = true; this.mode = 'tdm'; }
    // Replicação (Replication, como no Valorant): a equipa inteira joga com o mesmo agente (o mais escolhido por ela); primeiro a 5
    if (this.mode === 'replication') { this.repl = true; this.cfg = { ...this.cfg, rounds: { ...this.cfg.rounds, ...SWIFT } }; }
    if (this.mode === 'escalation') { this.esc = true; this.mode = 'tdm'; this.escLv = [0, 0]; this.escK = [0, 0]; }
    // Deathmatch corre por cima do TDM (renascer, sem spike nem rondas); p.team fica só para arrumar (0/1), quem é inimigo
    // de quem diz-o hostile()
    if (this.mode === 'deathmatch') { this.dm = true; this.mode = 'tdm'; }
    this.TD = this.range ? RANGE : this.dm ? DM : this.esc ? { ...TDM, kills: 1e9, timeS: ESC.timeS, respawnS: ESC.respawnS, buyS: 0, credits: 0 } : TDM;
    this.T = this.cfg.tick;
    this.tick = 0;
    this.seed = (Math.random() * 0xffffffff) >>> 0;
    this.players = new Map();
    this.nextPid = 1;
    this.round = 0;
    this.score = [0, 0];
    this.atk = 0;                 // equipa que ataca nesta metade (0 ou 1)
    this.lossStreak = [0, 0];
    this.phase = PH.SELECT;
    this.phaseEnd = this.sec(this.cfg.rounds.agentSelectS);
    this.hist = Array.from({ length: HIST }, () => new Map());
    this.events = [];
    this.eid = 1;
    this.spike = null;
    this.killLog = [];
    this.over = false;
    this.created = Date.now();
    this.abil = new Abilities(this);
    this.doors = new Doors(this);
    this.sprays = [];             // sprays desta ronda (todos os veem; quem entra a meio recebe-os em info)
  }
  sec(s) { return this.tick + Math.round(s * this.T); }
  ctx(p) { return { world: this.world, cfg: this.cfg, weapons: this.weapons, seed: this.seed, pid: p.pid, events: [], confine: this.phase === PH.BUY ? (this.dm ? p.dmBox : this.buyRect(p.team)) : null }; }
  // inimigos: equipas diferentes; no Deathmatch todos os outros
  hostile(a, b) { return !!a && !!b && a !== b && (this.dm || a.team !== b.team); }
  // colegas de p (sem ele): no Deathmatch ninguém
  allies(p) { return this.dm ? [] : this.team(p.team).filter(q => q !== p); }
  // p e os colegas (mensagens só da equipa: marcações, econ)
  squad(p) { return this.dm ? [p] : this.team(p.team); }
  side(team) { return team === this.atk ? 'atk' : 'def'; }
  buyRect(team) { return this.world.map.meta.buy[this.side(team)]; }

  addPlayer({ name, conn = null, profile = null, bot = false, team }) {
    const pid = this.nextPid++;
    const p = {
      pid, name, conn, profile, team, bot: bot ? new Bot(this, pid) : null, isBot: bot,
      st: newState(), alive: true, hp: 100, armor: 0, credits: this.cfg.economy.start,
      agent: null, locked: false, inputs: new Map(), last: null, missed: 0, lastSeen: Date.now(),
      k: 0, d: 0, a: 0, dmg: 0, hs: 0, bodyHits: 0, legs: 0, score: 0, fb: 0, tr: 0, plants: 0, defuses: 0,
      dmgFrom: new Map(), hitsFrom: new Map(), bought: [], skins: profile ? loadout(profile) : {}, lv: profile ? loadoutLevels(profile) : {}, ack: 0,
      ab: null, ult: 0, revealUntil: 0, blindUntil: 0, healLeft: 0, rewind: null, deathPos: null,
      ident: profile ? matchIdentity(profile) : botIdentity(name),
      // acessórios: roda de sprays e buddy de cada arma (validados no perfil); os bots têm os grátis
      sprayIds: profile ? sprayLoadout(profile) : defaultWheel(), sprayN: 0, sprayAt: -1e9,
      buddies: profile ? buddyLoadout(profile) : botBuddies(name),
    };
    // testes: jogadores com estes nomes têm dinheiro infinito (VANTAGE_TESTERS="dinis,outro"; vazio desliga)
    if (conn && TESTERS.has(String(name || '').trim().toLowerCase())) {
      Object.defineProperty(p, 'credits', { get: () => 99999, set: () => {}, enumerable: true });
      p.tester = true;
    }
    this.players.set(pid, p);
    if (bot) this.botPickLater(p);
    return p;
  }
  humans() { return [...this.players.values()].filter(p => p.conn); }
  team(t) { return [...this.players.values()].filter(p => p.team === t); }

  // ---------------- mensagens ----------------
  send(p, o) { if (p.conn) p.conn.json(o); }
  broadcast(o) { for (const p of this.players.values()) this.send(p, o); }
  roster() {
    return [...this.players.values()].map(p => ({ pid: p.pid, name: p.name, team: p.team, agent: p.agent, locked: p.locked, bot: !p.conn,
      skins: p.skins, lv: p.lv, bud: p.buddies, k: p.k, d: p.d, a: p.a, score: p.score, alive: p.alive,
      // cartão de jogador, título, nível da conta, rank (-1 nos bots) e mestria do agente escolhido (ecrã VS, tabela)
      card: p.ident.card, title: p.ident.title, lvl: p.ident.lvl, rank: p.ident.rank, ml: p.agent ? p.ident.mast[p.agent] || 0 : 0 }));
  }
  info(p) {
    return { t: 'match', id: this.id, map: this.world.map.meta.name, mode: this.modeName(), dm: !!this.dm, seed: this.seed, you: p.pid, team: p.team,
      atk: this.atk, phase: this.phase, phaseEnd: this.phaseEnd, tick: this.tick, round: this.round, score: this.score, players: this.roster(),
      orbs: this.orbMsg().list, drops: this.dropMsg().list, tdm: this.mode === 'tdm' ? this.TD : null, range: !!this.range, esc: this.esc ? { levels: ESC.levels, per: ESC.perLevel, lv: this.escLv, k: this.escK } : null, rounds: { toWin: this.cfg.rounds.toWin, half: this.cfg.rounds.half, ot: this.mode === 'comp' }, repl: !!this.repl, rush: this.mode === 'rush',
      sprays: this.sprays };
  }
  modeName() { return this.range ? 'range' : this.esc ? 'escalation' : this.dm ? 'deathmatch' : this.mode; }
  // ---------------- orbes de ult (como no Valorant): dois por ronda, segurar USAR em cima dá +1 ponto de ult ----------------
  // no TDM (como no do Valorant) os orbes são de recuperação: passar por cima cura vida e escudo em 6 s; voltam ao fim de 30 s
  resetOrbs() {
    const o = this.world.map.meta.orbs || [];
    const heal = this.mode === 'tdm' && !this.range && !this.esc;
    // Deathmatch: sem orbes fixos; os de vida aparecem onde alguém morre (dmOrb)
    if (this.dm) { this.orbs = []; this.broadcast(this.orbMsg()); return; }
    this.orbs = o.map(q => ({ x: q[0], y: q[1], z: q[2], up: true, heal }));
    this.broadcast(this.orbMsg());
  }
  orbMsg() { return { t: 'orbs', list: (this.orbs || []).map(o => [o.x, o.y, o.z, o.up ? 1 : 0, o.heal ? 1 : 0]) }; }
  // orbes de recuperação: apanha-se ao passar (sem USAR); cura 100 de vida em 6 s e +25 de escudo (até 50)
  healOrbs() {
    for (const o of this.orbs || []) {
      if (!o.heal) continue;
      if (!o.up) { if (this.tick >= (o.back || 0)) { o.up = true; this.broadcast(this.orbMsg()); } continue; }
      for (const p of this.players.values()) {
        if (!p.alive || Math.hypot(p.st.x - o.x, p.st.z - o.z) > 1.3 || Math.abs(p.st.y - o.y) > 1.6) continue;
        if (p.hp >= 100 && p.armor >= 50) continue;   // cheio: não gasta o orbe
        o.up = false; o.back = this.tick + this.sec0(30);
        p.healLeft = 100; p.healRate = 100 / (6 * this.T);
        if (p.armor < 50) { p.armor = Math.min(50, p.armor + 25); if (!p.armorKind) p.armorKind = 'light'; }
        this.broadcast(this.orbMsg());
        this.broadcast({ t: 'orbtake', pid: p.pid, x: o.x, y: o.y, z: o.z, heal: true });
        this.send(p, this.econMsg(p));
        break;
      }
    }
    // Deathmatch: os orbes largados por quem morre só servem uma vez e somem ao fim de DM.orbS segundos
    const gone = (this.orbs || []).filter(o => o.once && (!o.up || this.tick >= o.until));
    if (gone.length) { this.orbs = this.orbs.filter(o => !gone.includes(o)); this.broadcast(this.orbMsg()); }
  }
  // Deathmatch: orbe de vida no sítio onde alguém morreu (no chão; quem cai ao mar não larga)
  dmOrb(at) {
    if (!at || !this.orbs) return;
    const f = this.world.ray(at[0], at[1] + 1, at[2], 0, -1, 0, 6);
    if (f > 6) return;
    this.orbs.push({ x: at[0], y: at[1] + 1 - f, z: at[2], up: true, heal: true, once: true, until: this.tick + this.sec0(DM.orbS) });
    while (this.orbs.length > 16) this.orbs.shift();
    this.broadcast(this.orbMsg());
  }
  orbNear(st) {
    for (const o of this.orbs || []) if (o.up && !o.heal && Math.hypot(st.x - o.x, st.z - o.z) < 1.2 && Math.abs(st.y - o.y) < 1.6) return o;
    return null;
  }
  orbTick(p, inp) {
    const live = this.phase === PH.LIVE || this.phase === PH.PLANTED;
    const o = live && p.alive && (inp.btn & BTN.USE) && !p.st.canUse ? this.orbNear(p.st) : null;
    if (!o) { p.orbT = 0; return; }
    p.orbT = (p.orbT || 0) + 1;
    if (p.orbT < Math.round((this.cfg.rounds.orbS || 1) * this.T)) return;
    o.up = false; p.orbT = 0;
    this.abil.addUlt(p, 1);
    this.broadcast(this.orbMsg());
    this.broadcast({ t: 'orbtake', pid: p.pid, x: o.x, y: o.y, z: o.z });
  }
  phaseMsg() {
    return { t: 'phase', phase: this.phase, phaseEnd: this.phaseEnd, tick: this.tick, round: this.round, score: this.score, atk: this.atk };
  }
  econMsg(p) {
    const mates = this.squad(p).map(q => ({ pid: q.pid, credits: q.credits, inv: q.st.inv, armor: q.armor, request: q.request || null }));
    // mínimo que a equipa terá na próxima ronda se a perder (como no menu de compra do Valorant)
    const E = this.cfg.economy, lb = E.loss[Math.min(this.lossStreak[p.team] || 0, E.loss.length - 1)];
    const minNext = Math.min(...this.team(p.team).map(q => Math.min(E.max, q.credits + lb)));
    return { t: 'econ', credits: p.credits, armor: p.armor, armorKind: p.armorKind || null, regenPool: p.regenPool || 0, minNext, charges: this.abil.charges(p), ult: p.ult || 0, ultReady: !!(p.ab && p.ab.x.ready), mates, bought: p.bought.map(b => b.item) };
  }
  sendEcon() { for (const p of this.players.values()) this.send(p, this.econMsg(p)); }

  // ---------------- entradas ----------------
  onInputs(p, inputs, ack = 0) {
    p.lastSeen = Date.now();
    for (const i of inputs) {
      if (process.env.VANTAGE_NETLOG) { p.dbg = p.dbg || { late: 0, early: 0, ok: 0, lead: 0 }; if (i.tick <= this.tick) p.dbg.late++; else if (i.tick > this.tick + 96) p.dbg.early++; else p.dbg.ok++; p.dbg.lead = i.tick - this.tick; }
      if (i.tick <= this.tick || i.tick > this.tick + 96) continue;
      // ack = último snapshot que o cliente tinha quando enviou (serve para limitar a compensação de latência)
      if (!p.inputs.has(i.tick)) { i.ack = ack; p.inputs.set(i.tick, i); }
    }
  }

  // ---------------- agentes ----------------
  botPickLater(p) { p.pickAt = this.tick + Math.round((1 + Math.random() * 6) * this.T); }
  pickAgent(p, key, lock) {
    if (this.phase !== PH.SELECT || p.locked) return;
    if (!this.agents.find(a => a.key === key)) return;
    if (!this.repl && !this.dm && this.team(p.team).some(q => q !== p && q.agent === key && q.locked)) return;   // Deathmatch: repetir pode   // na Replicação é um voto
    p.agent = key;
    if (lock) p.locked = true;
    this.broadcast({ t: 'agents', players: this.roster() });
    if ([...this.players.values()].every(q => q.locked)) this.phaseEnd = Math.min(this.phaseEnd, this.sec(2));
  }
  // Replicação: em cada equipa ganha o agente mais votado (empate: o voto de um humano, senão o primeiro)
  replicate() {
    for (const t of [0, 1]) {
      const team = this.team(t), n = new Map();
      for (const q of team) if (q.agent) n.set(q.agent, (n.get(q.agent) || 0) + (q.conn ? 1.01 : 1));
      let best = null, bv = -1;
      for (const [k, v] of n) if (v > bv) { bv = v; best = k; }
      if (!best) continue;
      for (const q of team) { q.agent = best; q.locked = true; }
      const ag = this.agents.find(a => a.key === best);
      for (const q of team) this.send(q, { t: 'notice', text: 'REPLICATION', sub: 'Your whole team plays ' + (ag ? ag.name : best) });
    }
  }
  autoPick(p) {
    if (this.repl) {   // bots votam no que os colegas já escolheram (ou ao calhas)
      const votes = this.team(p.team).filter(q => q !== p && q.locked && q.agent).map(q => q.agent);
      p.agent = votes.length ? votes[Math.floor(Math.random() * votes.length)] : this.agents[Math.floor(Math.random() * this.agents.length)].key;
      p.locked = true; return;
    }
    const taken = new Set(this.allies(p).filter(q => q.locked).map(q => q.agent));
    const free = this.agents.filter(a => !taken.has(a.key));
    const a = (p.agent && !taken.has(p.agent)) ? p.agent : (free[Math.floor(Math.random() * free.length)] || this.agents[0]).key;
    p.agent = a; p.locked = true;
  }

  // ---------------- compras ----------------
  inBuyZone(p) {
    if (this.range || this.dm) return true;   // campo de tiro e Deathmatch: compra-se em qualquer sítio
    const r = this.buyRect(p.team);
    return p.st.x >= r[0] && p.st.x <= r[2] && p.st.z >= r[1] && p.st.z <= r[3];
  }
  // como no Valorant: alguns segundos depois de as barreiras caírem ainda se compra, se continuar na zona de compra
  buyGrace() { return this.phase === PH.LIVE && this.liveSince != null && this.tick - this.liveSince < this.sec0(this.cfg.rounds.buyGraceS || 0); }
  canBuy(p) {
    if (this.mode === 'rush' || this.esc) return false;
    if (this.mode === 'tdm' && this.phase === PH.LIVE) return p.alive && p.spawnTick != null && this.tick - p.spawnTick < this.sec0(this.TD.buyS);
    return p.alive && (this.phase === PH.BUY || this.buyGrace());
  }
  sec0(s) { return Math.round(s * this.T); }
  buy(p, item) {
    if (!this.canBuy(p)) return { ok: false, why: p.alive ? 'Buy phase is over' : 'You are dead' };
    if (!this.inBuyZone(p)) return { ok: false, why: 'Not in buy zone' };
    const E = this.cfg.player;
    // vender carga de habilidade: 'c-' / 'q-' devolve a última comprada nesta ronda
    let undo = p.bought.findIndex(b => b.item === item);
    if (item === 'c-' || item === 'q-') { const sl = item[0]; for (let k = p.bought.length - 1; k >= 0; k--) if (p.bought[k].kind === 'ability' && p.bought[k].slot === sl) { undo = k; break; } if (undo < 0) return { ok: false, why: 'Nothing to sell' }; }
    if (undo >= 0) { // vender o que comprou nesta ronda
      const b = p.bought[undo]; p.bought.splice(undo, 1);
      p.credits += b.cost;
      if (b.kind === 'armor') { p.armor = b.prev; p.armorKind = b.prevKind || null; p.regenPool = b.prevPool || 0; }
      else if (b.kind === 'ability') this.abil.setN(p, b.slot, b.prev);
      else { const st = p.st; st.inv[b.slot] = b.prev; st.ammo[b.slot] = b.prevAmmo; st.res[b.slot] = b.prevRes; if (st.slot === b.slot && b.prev < 0) st.slot = 1; }
      this.send(p, this.econMsg(p)); return { ok: true, sold: item };
    }
    if (this.dm && ['light', 'heavy', 'regen', 'c', 'q'].includes(item)) return { ok: false, why: item.length > 1 ? 'Heavy shields are free in Deathmatch' : 'No abilities in Deathmatch' };
    if (item === 'light' || item === 'heavy' || item === 'regen') {
      const cost = { light: E.lightArmorCost, heavy: E.heavyArmorCost, regen: E.regenArmorCost }[item];
      const val = { light: E.lightArmor, heavy: E.heavyArmor, regen: E.regenArmor }[item];
      if (p.armor >= val && (item !== 'regen' || p.armorKind === 'regen')) return { ok: false, why: 'Already equipped' };
      const old = p.bought.findIndex(b => b.kind === 'armor');
      let refund = 0, prev = p.armor, prevKind = p.armorKind || null, prevPool = p.regenPool || 0;
      if (old >= 0) { const b = p.bought[old]; refund = b.cost; prev = b.prev; prevKind = b.prevKind; prevPool = b.prevPool; }
      if (p.credits + refund < cost) return { ok: false, why: 'Not enough credits' };
      if (old >= 0) p.bought.splice(old, 1);
      p.credits += refund - cost; p.armor = val; p.armorKind = item; p.regenPool = item === 'regen' ? E.regenPool : 0;
      p.bought.push({ item, kind: 'armor', cost, prev, prevKind, prevPool });
      this.send(p, this.econMsg(p)); return { ok: true };
    }
    if (item === 'c' || item === 'q') {
      const prev = this.abil.charges(p)[item];
      const r = this.abil.buy(p, item);
      if (!r.ok) return r;
      // cada carga comprada é uma linha (vender devolve a última)
      p.bought.push({ item: item + ':' + (prev + 1), kind: 'ability', slot: item, cost: r.cost, prev });
      this.send(p, this.econMsg(p)); return { ok: true };
    }
    const w = this.weapons.find(x => x && x.key === item);
    if (!w || w.cls === 'melee') return { ok: false, why: 'Unknown item' };
    const st = p.st;
    if (st.inv[w.slot] === w.id) return { ok: false, why: 'Already equipped' };
    const cost = this.dm ? 0 : w.cost;   // Deathmatch: armas de graça
    // trocar o que comprou nesta ronda no mesmo slot devolve o dinheiro
    const old = p.bought.findIndex(b => b.kind === 'weapon' && b.slot === w.slot);
    let refund = 0, prev = st.inv[w.slot], prevAmmo = st.ammo[w.slot], prevRes = st.res[w.slot];
    if (old >= 0) { const b = p.bought[old]; refund = b.cost; prev = b.prev; prevAmmo = b.prevAmmo; prevRes = b.prevRes; }
    if (p.credits + refund < cost) return { ok: false, why: 'Not enough credits' };
    if (old >= 0) p.bought.splice(old, 1);
    p.credits += refund - cost;
    st.inv[w.slot] = w.id; st.ammo[w.slot] = w.mag; st.res[w.slot] = w.reserve;
    st.slot = w.slot; st.equipT = Math.round(w.equipS * this.T); st.reloadT = 0; st.zoom = 0; st.spray = 0; st.burst = 0; st.spin = 0;
    p.bought.push({ item, kind: 'weapon', slot: w.slot, cost, prev, prevAmmo, prevRes });
    this.send(p, this.econMsg(p));
    return { ok: true };
  }

  // escudo regenerativo: uns segundos depois do último tiro, volta a encher a partir da reserva
  regen(p) {
    if (p.armorKind !== 'regen' || !(p.regenPool > 0)) return;
    const E = this.cfg.player;
    if (p.armor >= E.regenArmor || this.tick - (p.hitT || 0) < this.sec0(E.regenDelayS)) return;
    const add = Math.min(p.regenPool, E.regenArmor - p.armor, E.regenRate / this.T);
    p.armor += add; p.regenPool -= add;
    if (p.armor >= E.regenArmor - 1e-6 || p.regenPool <= 1e-6) { p.armor = Math.round(p.armor); p.regenPool = Math.round(p.regenPool); }
  }

  // pedir arma à equipa (como no Valorant): fica no cartão do jogador até alguém pagar ou ele cancelar
  teamEcon(team) { for (const q of this.team(team)) if (q.conn) this.send(q, this.econMsg(q)); }
  request(p, item) {
    if (this.dm) return { ok: false, why: 'No team in Deathmatch' };
    if (!this.canBuy(p)) return { ok: false, why: 'Buy phase is over' };
    const w = item ? this.weapons.find(x => x && x.key === item) : null;
    if (item && (!w || w.cls === 'melee')) return { ok: false, why: 'Unknown item' };
    if (w && p.st.inv[w.slot] === w.id) return { ok: false, why: 'Already equipped' };
    p.request = w ? w.key : null;
    this.teamEcon(p.team);
    return { ok: true, request: p.request };
  }
  // pagar a arma que um colega pediu: o dinheiro sai de quem paga e a arma vai para a mão do colega
  buyFor(p, pid, item) {
    if (!this.canBuy(p)) return { ok: false, why: 'Buy phase is over' };
    if (!this.inBuyZone(p)) return { ok: false, why: 'Not in buy zone' };
    const q = this.players.get(+pid);
    if (!q || q === p || this.hostile(p, q) || !q.alive) return { ok: false, why: 'Can\'t buy for them' };
    if (!q.request || q.request !== item) return { ok: false, why: 'They no longer want that' };
    const w = this.weapons.find(x => x && x.key === item);
    if (!w || w.cls === 'melee') return { ok: false, why: 'Unknown item' };
    const st = q.st;
    if (st.inv[w.slot] === w.id) { q.request = null; this.teamEcon(p.team); return { ok: false, why: 'They already have it' }; }
    if (p.credits < w.cost) return { ok: false, why: 'Not enough credits' };
    p.credits -= w.cost;
    // se o colega já tinha comprado algo nesse slot nesta ronda, recebe esse dinheiro de volta
    const old = q.bought.findIndex(b => b.kind === 'weapon' && b.slot === w.slot);
    if (old >= 0) { q.credits += q.bought[old].cost; q.bought.splice(old, 1); }
    st.inv[w.slot] = w.id; st.ammo[w.slot] = w.mag; st.res[w.slot] = w.reserve;
    st.slot = w.slot; st.equipT = Math.round(w.equipS * this.T); st.reloadT = 0; st.zoom = 0; st.spray = 0; st.burst = 0; st.spin = 0;
    q.request = null;
    this.teamEcon(p.team);
    if (q.conn) q.conn.json({ t: 'gift', from: p.pid, item });
    return { ok: true, for: q.pid };
  }

  // ---------------- rondas ----------------
  startRound() {
    this.round++;
    if (this.round === this.cfg.rounds.half + 1) {          // troca de lados
      this.atk = 1 - this.atk;
      this.lossStreak = [0, 0];
      for (const p of this.players.values()) { p.credits = this.cfg.economy.start; p.wipe = true; }
      this.broadcast({ t: 'notice', text: 'SWITCHING SIDES', sub: 'Economy has been reset' });
    }
    // prolongamento no Competitivo (como no Valorant): a partir de 12-12 ganha-se por 2, os lados trocam em cada ronda,
    // todos começam com 5000 e a 4 pontos da ultimate; de 2 em 2 rondas empatadas há votação para acabar empatado
    const R0 = this.cfg.rounds, E0 = this.cfg.economy;
    const ot = this.isOT();
    if (ot) {
      this.atk = 1 - this.atk; this.lossStreak = [0, 0];
      for (const p of this.players.values()) {
        p.credits = OT.credits;
        const ag = this.abil.agentOf(p);
        if (ag && p.ab && !p.ab.x.ready) p.ult = Math.max(p.ult || 0, Math.max(0, ag.abilities.x.pts - 4));
      }
      this.broadcast({ t: 'notice', text: 'OVERTIME', sub: 'Win by two · sides swap every round · 5,000 credits' });
    }
    const decider = !ot && this.mode !== 'comp' && this.score[0] === R0.toWin - 1 && this.score[1] === R0.toWin - 1;
    if (decider && E0.decider) {
      for (const p of this.players.values()) p.credits = E0.decider;
      this.broadcast({ t: 'notice', text: 'DECIDER ROUND', sub: 'Everyone has ' + E0.decider.toLocaleString('en-US') + ' credits' });
    }
    if (this.mode === 'tdm') for (const p of this.players.values()) p.credits = this.TD.caps && !this.range && !this.esc ? this.TD.caps[0] : this.TD.credits;
    // o que cada um ganhou na ronda que acabou (explicação na fase de compra); nada quando o dinheiro foi reposto
    const reset = this.round === 1 || this.round === this.cfg.rounds.half + 1 || (decider && E0.decider) || ot || this.mode === 'tdm' || this.mode === 'rush';
    for (const p of this.players.values()) { p.lastEarn = reset || !p.earn ? null : p.earn; p.earn = Match.newEarn(); p.rk = 0; }
    this.roundDeaths = [0, 0]; this.roundVal = [0, 0];
    const firstOfHalf = this.round === 1 || this.round === R0.half + 1 || decider;
    this.phase = PH.BUY; this.phaseEnd = this.sec(this.dm ? DM.startS : firstOfHalf && R0.buyFirstS ? R0.buyFirstS : R0.buyS);
    this.abil.clear();
    this.doors.reset();
    this.resetOrbs();
    this.drops = []; this.broadcast({ t: 'drops', list: [] });
    // sprays (como no Valorant): saem todos no início da ronda e cada um volta a ter o seu
    this.sprays = [];
    this.broadcast({ t: 'sprays', list: [] });
    const idx = [0, 0];
    for (const p of this.players.values()) {
      const side = this.side(p.team);
      const sps = this.world.map.meta.spawns[side], sp = sps[idx[p.team]++ % sps.length];
      const keep = p.alive && !p.wipe && this.round > 1;
      const st = p.st;
      const inv = keep ? st.inv.slice() : [-1, 1, 0], ammo = keep ? st.ammo.slice() : [0, 12, 0], res = keep ? st.res.slice() : [0, 36, 0];
      if (keep) { for (const s of [0, 1]) if (inv[s] >= 0) { const w = this.weapons[inv[s]]; ammo[s] = w.mag; res[s] = w.reserve; } }
      const shots = st.shots;
      Object.assign(st, newState());
      const fp = this.freeSpot(sp[0] + (Math.random() - 0.5) * 0.2, sp[1], sp[2]);
      st.x = fp[0]; st.y = sp[1]; st.z = fp[1]; st.ground = true;
      st.inv = inv; st.ammo = ammo; st.res = res; st.shots = shots; st.slot = inv[0] >= 0 ? 0 : 1;
      p.spawnYaw = sp[3];
      if (!keep) { p.armor = 0; p.armorKind = null; p.regenPool = 0; }
      p.alive = true; p.hp = 100; p.wipe = false; p.bought = []; p.request = null; p.dmgFrom.clear(); p.hitsFrom.clear();
      p.revealUntil = 0; p.blindUntil = 0; p.healLeft = 0; p.rewind = null; p.deathPos = null;
      this.abil.setupPlayer(p, keep);
      p.inputs.clear(); p.last = null;
      if (p.bot) p.bot.newRound();
      if (p.afkBot) p.afkBot.newRound();
      p.sprayN = 0; p.sprayAt = -1e9;
      // alguns bots deixam um spray na fase de compras (dá vida ao mapa e mostra os sprays dos outros)
      p.botSprayAt = p.bot && !p.conn && Math.random() < (SPRAY.botChance ?? 0.3) ? this.sec(1.5 + Math.random() * 3) : -1;
    }
    // Spike Rush: a mesma arma para todos (ao calhas, sem facas nem habilidades), escudo pesado e cargas cheias
    if (this.mode === 'rush') {
      const pool = this.weapons.filter(w => w && !w.ability && w.cls && !['melee', 'sidearm'].includes(w.cls));
      const w = pool[Math.floor(Math.random() * pool.length)];
      this.rushWeapon = w ? w.key : null;
      for (const p of this.players.values()) {
        const st = p.st;
        if (w) { st.inv[0] = w.id; st.ammo[0] = w.mag; st.res[0] = w.reserve; st.slot = 0; }
        p.armor = this.cfg.player.heavyArmor; p.armorKind = 'heavy'; p.regenPool = 0;
        const ag = this.abil.agentOf(p);
        if (ag && p.ab) { for (const sl of ['c', 'q']) if (p.ab[sl]) p.ab[sl].n = ag.abilities[sl].charges; this.abil.syncMove(p); }
      }
      if (w) this.broadcast({ t: 'notice', text: 'SPIKE RUSH', sub: 'Everyone has the ' + (w.name || w.key) });
    }
    if (this.esc) for (const p of this.players.values()) this.escArm(p);   // escalada: já na compra sem habilidades
    // Deathmatch: cada um num sítio longe dos outros (um a um, para se afastarem), com a arma por omissão, escudo pesado
    // e sem habilidades; na contagem inicial só se mexe 1,5 m à volta do sítio
    if (this.dm) this.dmPlacing = true;
    for (const p of this.dm ? this.players.values() : []) {
      const at = this.dmSpot(p), st = p.st;
      p.dmPlaced = true;
      st.x = at[0]; st.y = at[1]; st.z = at[2]; p.spawnYaw = at[3];
      p.dmBox = [at[0] - 1.5, at[2] - 1.5, at[0] + 1.5, at[2] + 1.5];
      if (st.inv[0] < 0) { const w = this.weapons.find(x => x && x.key === DM.primary); if (w) { st.inv[0] = w.id; st.ammo[0] = w.mag; st.res[0] = w.reserve; st.slot = 0; } }
      this.dmArm(p);
    }
    if (this.mode === 'tdm' && this.TD.caps && !this.range && !this.esc) for (const p of this.players.values()) { p.pickStage = 0; for (const it of this.TD.loadout[0]) this.buy(p, it); }
    // spike para um atacante ao calhas
    const atks = this.team(this.atk);
    const carrier = atks[Math.floor(Math.random() * atks.length)];
    this.spike = { state: 'carried', carrier: carrier ? carrier.pid : 0, x: 0, y: 0, z: 0, prog: 0, user: 0, planted: 0, defHalf: false };
    if (this.mode === 'tdm') Object.assign(this.spike, { state: 'none', carrier: 0 });
    this.firstBlood = false;
    this.recentKills = [];
    this.broadcast(this.phaseMsg());
    for (const p of this.players.values()) this.send(p, { ...this.econMsg(p), spawnYaw: p.spawnYaw, carrier: this.spike.carrier, reset: true, earned: p.lastEarn || null });
  }

  // ---------------- explicação do dinheiro (como no Valorant, na fase de compra: «2x kill +400 · loss streak +500 …») ----------------
  // p.earn junta o que cada jogador ganhou na ronda (abates, vitória/derrota, sequência de derrotas, guardar, plantar);
  // no início da ronda seguinte passa a p.lastEarn e vai na mensagem econ (reset). Ronda 1, troca de lados, ronda decisiva
  // e TDM não levam explicação (o dinheiro é reposto).
  static newEarn() { return { kills: 0, kill: 0, win: 0, loss: 0, streak: 0, save: 0, plant: 0, got: 0 }; }
  earnAdd(p, k, nominal, got) {
    if (!p.earn) p.earn = Match.newEarn();
    p.earn[k] += nominal; p.earn.got += got;
  }
  // valor do equipamento de cada equipa quando a ronda começa (armas + escudo + cargas compradas): serve para o THRIFTY
  loadoutValue(team) {
    const P = this.cfg.player;
    let v = 0;
    for (const p of this.team(team)) {
      for (const s of [0, 1]) { const id = p.st.inv[s]; if (id >= 0 && this.weapons[id]) v += this.weapons[id].cost || 0; }
      if (p.armor > 0) v += ({ light: P.lightArmorCost, heavy: P.heavyArmorCost, regen: P.regenArmorCost }[p.armorKind] || 0);
      for (const b of p.bought) if (b.kind === 'ability') v += b.cost || 0;
    }
    return v;
  }
  // títulos de fim de ronda (como no Valorant): THRIFTY (ganhou com equipamento claramente mais barato: até 60% do
  // inimigo e pelo menos 2000 a menos), FLAWLESS (ninguém da equipa vencedora morreu), ACE (um só jogador matou a
  // equipa inimiga inteira, 3 ou mais). Os factos vão na mensagem 'round' para o HUD.
  roundTitles(winner, reason) {
    const val = this.roundVal || [0, 0], deaths = this.roundDeaths || [0, 0];
    const loser = 1 - winner;
    const out = { thrifty: false, flawless: false, ace: 0, val, deaths };
    if (reason === 'surrender' || this.mode === 'tdm') return out;
    out.thrifty = val[loser] > 0 && val[winner] <= val[loser] * 0.6 && val[loser] - val[winner] >= 2000;
    out.flawless = deaths[winner] === 0 && this.team(winner).length > 0;
    for (const p of this.players.values()) {
      const foes = this.team(1 - p.team).length;
      if (foes >= 3 && (p.rk || 0) >= foes) { out.ace = p.pid; break; }
    }
    return out;
  }

  // relatório de combate para quem morreu: quem o matou (agente, arma e skin, com quanta vida ficou), e o dano
  // dado e levado a cada inimigo nesta ronda, com os acertos por zona (cabeça, corpo, pernas)
  combatReport(att, vic, w, hs) {
    const rows = [];
    for (const q of this.players.values()) {
      if (!this.hostile(q, vic)) continue;
      const dealt = q.dmgFrom.get(vic.pid) || 0, taken = vic.dmgFrom.get(q.pid) || 0;
      if (!dealt && !taken && q !== att) continue;
      rows.push({ pid: q.pid, name: q.name, agent: q.agent, dealt, taken, hitsDealt: q.hitsFrom.get(vic.pid) || [0, 0, 0],
        hitsTaken: vic.hitsFrom.get(q.pid) || [0, 0, 0], alive: q.alive, hp: q.alive ? Math.max(0, q.hp) : 0, armor: q.alive ? q.armor : 0 });
    }
    rows.sort((a, b) => (b.pid === (att && att.pid)) - (a.pid === (att && att.pid)) || b.taken + b.dealt - a.taken - a.dealt);
    const by = att && att !== vic ? att : null;
    // skin que o assassino tinha na arma que matou ("coleção:arma", '' sem skin ou com habilidade)
    const sk = by && w && !w.ability && by.skins ? by.skins[w.key] : '';
    const skin = typeof sk === 'string' && sk.split(':')[1] === w?.key ? sk : '';
    return { t: 'report', killer: by ? by.pid : 0, killerName: by ? by.name : '', agent: by ? by.agent : null,
      wid: w ? (w.ability ? 255 : w.id) : -1, skin, hs: !!hs, rows };
  }

  // ---------------- AFK ----------------
  // Humano sem tocar em nada durante 35 s de ronda: um bot joga por ele (a equipa não fica com 3) até voltar a
  // mexer; nas rondas seguintes o bot entra logo, e também compra. Qualquer toque devolve o controlo.
  afk(p, real) {
    const T = this.T, live = this.phase === PH.LIVE || this.phase === PH.PLANTED;
    if (real) {
      p.lastRealTick = this.tick;
      const r0 = p.realLast;
      if (!r0 || real.mx !== r0.mx || real.mz !== r0.mz || real.btn !== r0.btn || Math.abs(real.yaw - r0.yaw) > 0.005 || Math.abs(real.pitch - r0.pitch) > 0.005) {
        p.lastAct = this.tick;
        if (p.afkBot) { p.afkBot = null; this.broadcast({ t: 'notice', text: p.name + ' is back', sub: '' }); }
      }
      p.realLast = real;
    }
    if (p.lastAct == null) p.lastAct = this.tick;
    // só conta como parado quem está a mandar entradas a tempo e iguais: se as entradas não chegam (rede, relógio
    // atrasado) a pessoa pode estar a tentar jogar, e um bot a tirar-lhe o controlo seria pior
    const AFK = 45 * T;
    const flowing = this.tick - (p.lastRealTick ?? -1e9) < T;
    if (!p.afkBot && live && flowing && this.tick - p.lastAct > AFK && this.tick - (this.liveSince || 0) > AFK) {
      p.afkBot = new Bot(this, p.pid);
      for (const q of this.players.values()) if (q !== p) this.send(q, { t: 'notice', text: p.name + ' is AFK', sub: 'A bot is playing for them' });
      this.send(p, { t: 'notice', text: 'YOU WERE IDLE', sub: 'A bot is playing for you. Touch anything to take control' });
    }
    if (p.afkBot && (live || this.phase === PH.BUY)) return p.afkBot.think();
    return real;
  }

  // ---------------- sprays (como no Valorant) ----------------
  // i = lugar da roda (0..3). O servidor valida (vivo, fase, quantos nesta ronda, intervalo), escolhe o sítio com a mira
  // que tem do jogador (até SPRAY.range metros) e manda o spray a todos. aim = { yaw, pitch } só para os bots.
  // want = mira que o cliente tinha ao largar o botão (como no Valorant, o spray vai para onde se estava a olhar; as
  // entradas e esta mensagem viajam por caminhos diferentes). O que conta para validar é a posição do servidor: o raio
  // parte dos olhos que o servidor tem e só vai até SPRAY.range.
  spray(p, i, aim = null, want = null) {
    if (!this.sprays) this.sprays = [];
    if (![PH.BUY, PH.LIVE, PH.PLANTED, PH.END].includes(this.phase)) return { ok: false, why: "Can't spray now" };
    if (!p.alive) return { ok: false, why: "Can't spray now" };
    const id = Number.isInteger(i) && i >= 0 && i < SPRAY.slots ? p.sprayIds[i] : '';
    if (!id) return { ok: false, why: 'No spray in that slot' };
    if (p.sprayN >= (SPRAY.perRound ?? 1)) return { ok: false, why: this.mode === 'tdm' ? 'No sprays left this life' : 'No sprays left this round' };
    if (this.tick - p.sprayAt < (SPRAY.cooldownS ?? 1) * this.T) return { ok: false, why: 'Wait a moment' };
    const st = p.st, C = this.cfg.move;
    let yaw = aim ? aim.yaw : (p.yaw ?? (p.last ? p.last.yaw : 0)), pitch = aim ? aim.pitch : (p.pitch ?? (p.last ? p.last.pitch : 0));
    if (!aim && want && Number.isFinite(want.yaw) && Number.isFinite(want.pitch)) {
      yaw = want.yaw; pitch = Math.max(-1.55, Math.min(1.55, want.pitch));
    }
    const eye = [st.x, st.y + eyeH(st, C), st.z];
    const pl = placeSpray(this.world, eye, aimDir(yaw, pitch), yaw, SPRAY);
    if (process.env.VANTAGE_SPRAYLOG) console.log('SPRAY', p.name, 'eye', eye.map(v => v.toFixed(2)).join(','), 'yaw', yaw.toFixed(2), 'pitch', pitch.toFixed(2), 'srv', (p.yaw ?? 0).toFixed(2), 'want', want ? JSON.stringify(want) : '-', pl.ok ? 'ok' : pl.why);
    if (!pl.ok) return pl;
    p.sprayN++; p.sprayAt = this.tick;
    const s = { pid: p.pid, id, x: pl.x, y: pl.y, z: pl.z, n: pl.n, u: pl.u, s: pl.s };
    this.sprays.push(s);
    while (this.sprays.length > (SPRAY.max ?? 40)) this.sprays.shift();
    this.broadcast({ t: 'spray', ok: true, ...s });
    return { ok: true };
  }
  // bot: procura uma parede à volta (8 direções, um pouco abaixo da linha dos olhos) e usa um spray ao calhas
  botSpray(p) {
    const ids = p.sprayIds.map((id, i) => id ? i : -1).filter(i => i >= 0);
    if (!ids.length) return false;
    const y0 = p.yaw ?? p.spawnYaw ?? 0;
    for (let k = 0; k < 8; k++) {
      const yaw = y0 + (k % 2 ? 1 : -1) * Math.ceil(k / 2) * Math.PI / 4;
      if (this.spray(p, ids[Math.floor(Math.random() * ids.length)], { yaw, pitch: -0.12 }).ok) return true;
      p.sprayAt = -1e9;
    }
    return false;
  }

  // ---------------- marcações da equipa (pings) ----------------
  // tipos: enemy (inimigo visto), look (olhar aqui), goa/gob/goc (vou para A/B/C), help, rotate, wait, nice
  teamPing(p, kind, x, y, z) {
    const KINDS = ['enemy', 'look', 'goa', 'gob', 'goc', 'help', 'rotate', 'wait', 'nice'];
    if (!KINDS.includes(kind)) return false;
    // A, B ou C: C só nos mapas de três sites
    const want = { goa: 'A', gob: 'B', goc: 'C' }[kind];
    if (want && !(this.world.map.meta.sites || {})[want]) return false;
    const now = this.tick, T = this.T;
    p.pings = (p.pings || []).filter(t => now - t < 4 * T);
    if (p.pings.length >= 3) return false;                // no máximo 3 a cada 4 s (sem spam)
    const b = this.world.map.meta.bounds;
    if (![x, y, z].every(Number.isFinite) || x < b[0] - 5 || x > b[2] + 5 || z < b[1] - 5 || z > b[3] + 5 || y < -5 || y > 40) {
      if (kind === 'enemy' || kind === 'look') return false;
      x = p.st.x; y = p.st.y; z = p.st.z;
    }
    p.pings.push(now);
    // um humano atacante que pede A, B ou C leva os bots da equipa para esse site (antes de plantar)
    if (want && p.conn && p.team === this.atk && (this.phase === PH.BUY || this.phase === PH.LIVE)) {
      this.botSite = want; this.botSiteRound = this.round;
      for (const q of this.team(p.team)) if (q.bot && !q.conn) { q.bot.task = null; q.bot.path = null; }
    }
    const msg = { t: 'mark', from: p.pid, name: p.name, kind, x: +x.toFixed(2), y: +y.toFixed(2), z: +z.toFixed(2) };
    for (const q of this.squad(p)) {
      if (q.conn) q.conn.json(msg);
      // os bots da equipa olham para o sítio marcado (como quem ouve a call)
      else if (q.bot && q.alive && q !== p && (kind === 'enemy' || kind === 'look')) q.bot.heard = { x, y, z, tick: now };
    }
    return true;
  }

  // ponto livre mais perto (até 1,5 m) para o corpo inteiro: um spawn encostado a uma caixa deixava o jogador
  // meio dentro dela e a andar por dentro (a colisão só trava caixas que estão à frente)
  freeSpot(x, y, z) {
    const C = this.cfg.move, w = this.world;
    if (!w.blocked(x, y + 0.01, z, C.radius + 0.01, C.standH)) return [x, z];
    for (let r = 0.05; r <= 1.5; r += 0.05) for (let k = 0; k < 16; k++) {
      const a = k / 16 * Math.PI * 2, nx = x + Math.cos(a) * r, nz = z + Math.sin(a) * r;
      if (!w.blocked(nx, y + 0.01, nz, C.radius + 0.01, C.standH)) return [nx, nz];
    }
    return [x, z];
  }

  endRound(winner, reason) {
    if (this.phase === PH.END || this.phase === PH.OVER) return;
    this.score[winner]++;
    const loser = 1 - winner, E = this.cfg.economy;
    this.lossStreak[winner] = 0;
    const lossBonus = E.loss[Math.min(this.lossStreak[loser], E.loss.length - 1)];
    this.lossStreak[loser]++;
    const planted = this.spike && (this.spike.state === 'planted' || this.spike.state === 'exploded' || this.spike.state === 'defused');
    // «guardar» (regra do Valorant): quem perde e sobrevive sem cumprir o objetivo leva só E.save, sem bónus de
    // derrota — atacantes vivos quando o tempo acaba sem plantar, defensores vivos quando a spike explode
    const saveRule = (p) => p.alive && p.team === loser && ((reason === 'time' && p.team === this.atk && !planted) || (reason === 'detonation' && p.team !== this.atk));
    for (const p of this.players.values()) {
      const save = p.team !== winner && E.save != null && saveRule(p);
      let add = p.team === winner ? E.win : (save ? E.save : lossBonus);
      if (planted && p.team === this.atk) add += E.plant;
      const before = p.credits;
      p.credits = Math.min(E.max, p.credits + add);
      // explicação: o que entrou, por motivo (o «got» é o que entrou de facto, com o teto de créditos)
      let got = p.credits - before;
      const part = (k, v) => { const g = Math.min(v, got); got -= g; this.earnAdd(p, k, v, g); };
      if (p.team === winner) part('win', E.win);
      else if (save) part('save', E.save);
      else { part('loss', E.loss[0]); if (lossBonus > E.loss[0]) part('streak', lossBonus - E.loss[0]); }
      if (planted && p.team === this.atk) part('plant', E.plant);
    }
    this.phase = PH.END; this.phaseEnd = this.sec(this.cfg.rounds.endS);
    this.broadcast({ t: 'round', winner, reason, score: this.score, round: this.round, atk: this.atk, players: this.roster(), titles: this.roundTitles(winner, reason) });
    this.broadcast(this.phaseMsg());
    if (this.score[winner] >= this.cfg.rounds.toWin && (this.mode !== 'comp' || this.score[winner] - this.score[1 - winner] >= 2)) { this.winner = winner; }
    else if (this.isOTPair()) this.drawVote();
  }
  // prolongamento: só no Competitivo, depois das 24 rondas com 12-12
  isOT() { return this.mode === 'comp' && this.round > 2 * this.cfg.rounds.half; }
  // fim de um par de rondas de prolongamento ainda empatado
  isOTPair() { const k = this.round - 2 * this.cfg.rounds.half; return this.mode === 'comp' && k > 0 && k % 2 === 0 && this.score[0] === this.score[1]; }
  // votação para acabar empatado: 6, 3 e depois 1 jogador (só humanos; menos humanos, menos votos); sem humanos, empate ao 6.º par
  drawVote() {
    const k = (this.round - 2 * this.cfg.rounds.half) / 2;
    const humans = [...this.players.values()].filter(q => q.conn);
    if (!humans.length) { if (k >= 6) this.endDraw(); return; }
    const need = Math.min(humans.length, [6, 3][k - 1] || 1);
    this.dvote = { k, need, yes: new Set(), no: new Set(), end: this.tick + Math.round(OT.voteS * this.T) };
    this.drawMsg();
  }
  drawMsg(extra = {}) {
    const v = this.dvote; if (!v) return;
    const humans = [...this.players.values()].filter(q => q.conn);
    const msg = { t: 'vote', kind: 'draw', yes: v.yes.size, no: v.no.size, total: humans.length, need: v.need, left: Math.max(0, Math.ceil((v.end - this.tick) / this.T)), voted: [...v.yes, ...v.no], ...extra };
    for (const q of humans) q.conn.json(msg);
  }
  voteDraw(p, yes) {
    const v = this.dvote; if (!v || !p.conn) return { ok: false, why: 'No draw vote' };
    v.yes.delete(p.pid); v.no.delete(p.pid); (yes ? v.yes : v.no).add(p.pid);
    this.drawCheck();
    return { ok: true };
  }
  drawCheck(timeout = false) {
    const v = this.dvote; if (!v) return;
    const humans = [...this.players.values()].filter(q => q.conn).length;
    if (v.yes.size >= v.need) { this.drawMsg({ done: true, passed: true }); this.dvote = null; this.endDraw(); }
    else if (timeout || humans - v.no.size < v.need) { this.drawMsg({ done: true, passed: false }); this.dvote = null; }
    else this.drawMsg();
  }
  endDraw() {
    this.winner = -1; this.drawn = true;
    this.broadcast({ t: 'notice', text: 'DRAW', sub: 'The match ended in a draw' });
    this.phase = PH.END; this.phaseEnd = this.sec(4);
    this.broadcast(this.phaseMsg());
  }

  checkElimination() {
    if (this.mode === 'tdm') return;   // no TDM renasce-se: a ronda não acaba por eliminação
    if (this.phase !== PH.LIVE && this.phase !== PH.PLANTED) return;
    const atkAlive = this.team(this.atk).some(p => p.alive), defAlive = this.team(1 - this.atk).some(p => p.alive);
    if (!defAlive) this.endRound(this.atk, 'elimination');
    else if (!atkAlive && this.phase === PH.LIVE) this.endRound(1 - this.atk, 'elimination');
  }

  // ---------------- tiros ----------------
  histAt(tick) { return this.hist[((tick % HIST) + HIST) % HIST]; }
  // posição de um jogador no tempo de visão v (tick fracionário), com interpolação
  rewound(pid, v) {
    const t0 = Math.floor(v), f = v - t0;
    const a = this.histAt(t0).get(pid), b = this.histAt(t0 + 1).get(pid);
    if (!a || a.tick !== t0) return null;
    if (!b || b.tick !== t0 + 1 || f <= 0) return a;
    return { x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f, z: a.z + (b.z - a.z) * f, duck: a.duck + (b.duck - a.duck) * f, alive: a.alive && b.alive };
  }
  hitboxes(s) {
    const H = this.cfg.hitbox, sc = 1 + (this.cfg.move.crouchH / this.cfg.move.standH - 1) * s.duck;
    return [['head', H.head], ['body', H.body], ['legs', H.legs]].map(([z, h]) => [z, s.x - h[2], s.y + h[0] * sc, s.z - h[2], s.x + h[2], s.y + h[1] * sc, s.z + h[2]]);
  }
  resolveShot(p, ev, inp, dry = false) {
    const w = this.weapons[ev.wid];
    // habilidades: o tiro acaba com o fantasma do Zeca; detido (lockdown) ou congelado = tiro sem efeito
    if (!dry && this.abil.onShoot(p) === false) dry = true;
    const maxRew = Math.round(this.cfg.maxRewindMs / 1000 * this.T);
    let v = this.tick - (inp && inp.lag ? inp.lag : 0);
    if (p.isBot || !p.conn) v = this.tick;
    // anti «lag falso»: ninguém pode ter visto o mundo muito antes do último snapshot que já tinha recebido
    // (interpolação de 5 ticks + folga para jitter). Sem isto, quem tem ping baixo podia dizer que tem 200 ms
    // e acertar em quem já se escondeu.
    if (inp && inp.ack > 0) v = Math.max(v, inp.ack - 14);
    v = Math.max(this.tick - maxRew, Math.min(this.tick, v));
    const range = w.cls === 'melee' ? w.range : 200;
    const targets = [];
    for (const q of dry ? [] : this.players.values()) {
      if (!q.alive || !this.hostile(p, q)) continue;
      const s = this.rewound(q.pid, v) || { x: q.st.x, y: q.st.y, z: q.st.z, duck: q.st.duck, alive: true };
      if (!s.alive) continue;
      targets.push([q, this.hitboxes(s)]);
    }
    const dmgBy = new Map();
    const ends = [];
    const pen = (this.penTable || {})[w.pen] || [0, 0];
    // Bucky (botão direito): o cartucho segue cdir e só abre em chumbos a ev.split m; se bater antes (parede ou
    // jogador), os chumbos todos acertam ali. Depois de abrir, os chumbos partem desse ponto (dano pela distância total).
    let ox = ev.ox, oy = ev.oy, oz = ev.oz, base = 0, dirList = ev.dirs;
    if (ev.split) {
      const c = ev.cdir;
      let hitT = this.world.ray(ox, oy, oz, c[0], c[1], c[2], ev.split);
      for (const [, boxes] of targets) for (const [, x0, y0, z0, x1, y1, z1] of boxes) {
        const t = rayAabb(ox, oy, oz, c[0], c[1], c[2], x0, y0, z0, x1, y1, z1, ev.split);
        if (t >= 0 && t < hitT) hitT = t;
      }
      if (hitT < ev.split) dirList = ev.dirs.map(() => c);
      else { ox += c[0] * ev.split; oy += c[1] * ev.split; oz += c[2] * ev.split; base = ev.split; }
    }
    for (const d of dirList) {
      // penetração: atravessa até pen[0] metros de material (caixas, portas, paredes finas) com dano reduzido
      let wallT = this.world.ray(ox, oy, oz, d[0], d[1], d[2], range), mul = 1, thick = 0, firstWall = wallT;
      let dynHitBox = wallT < range && this.world.hitBox >= this.world.ns ? this.world.hitBox : -1;
      while (wallT < range && pen[0] > 0 && dynHitBox < 0) {
        const bi = this.world.hitBox, b = this.world.b, o = bi * 6;
        // espessura da caixa ao longo do raio
        let tExit = Infinity;
        for (let k = 0; k < 3; k++) {
          const dk = d[k], ok = [ox, oy, oz][k] + dk * wallT;
          if (Math.abs(dk) < 1e-9) continue;
          const lim = dk > 0 ? b[o + 3 + k] : b[o + k];
          tExit = Math.min(tExit, (lim - ok) / dk);
        }
        thick += tExit;
        if (thick > pen[0]) break;
        mul = pen[1];
        const t0 = wallT + tExit + 0.01;
        const t2 = this.world.ray(ox + d[0] * t0, oy + d[1] * t0, oz + d[2] * t0, d[0], d[1], d[2], range - t0);
        wallT = t2 === Infinity ? Infinity : t0 + t2;
      }
      // bolha da Thuy e muro da Zorya param balas (e a bolha estraga-se)
      const bt = this.abil.shotBlock(ox, oy, oz, d, Math.min(wallT, range), dry ? 0 : w.dmg[0][2], p.pid);
      if (bt < Math.min(wallT, range)) { wallT = bt; firstWall = Math.min(firstWall, bt); dynHitBox = -1; }
      let best = Math.min(wallT, range), hitQ = null, zone = null;
      for (const [q, boxes] of targets) {
        for (const [z, x0, y0, z0, x1, y1, z1] of boxes) {
          const pad = w.cls === 'melee' ? 0.12 : 0;
          const t = rayAabb(ox, oy, oz, d[0], d[1], d[2], x0 - pad, y0, z0 - pad, x1 + pad, y1, z1 + pad, best);
          if (t >= 0 && t < best) { best = t; hitQ = q; zone = z; }
        }
      }
      if (!hitQ && dynHitBox >= 0 && !dry) { const row = w.dmg[0]; if (!this.doors.hit(dynHitBox, row[2]) && this.abil.dynHit(dynHitBox, row[2], p.pid)) this.send(p, { t: 'abhit' }); }   // tique de acerto para quem disparou
      const end = hitQ ? best : Math.min(firstWall, range);
      ends.push([ox + d[0] * end, oy + d[1] * end, oz + d[2] * end, hitQ ? (zone === 'head' ? 3 : zone === 'body' ? 2 : 4) : (firstWall < range ? 1 : 0)]);
      if (hitQ) {
        let row = w.dmg[0];
        for (const r of w.dmg) if (best + base >= r[0]) row = r;
        const dm = (zone === 'head' ? row[1] : zone === 'body' ? row[2] : row[3]) * (best > firstWall ? mul : 1) * (ev.mul || 1);
        const cur = dmgBy.get(hitQ) || { dmg: 0, zone, near: false };
        cur.dmg += dm; if (zone === 'head') cur.zone = 'head';
        if (best + base <= this.cfg.move.tagPelletRange) cur.near = true;
        dmgBy.set(hitQ, cur);
      }
    }
    this.pushEvent(EV_SHOT, wr => {
      wr.u8(p.pid).u8(ev.wid).f32(ev.ox).f32(ev.oy).f32(ev.oz);
      const n = Math.min(ends.length, 6); wr.u8(n);
      for (let k = 0; k < n; k++) wr.f32(ends[k][0]).f32(ends[k][1]).f32(ends[k][2]).u8(ends[k][3]);
    });
    if (dry) return;
    // som para os bots
    this.botsHear(p, w.silenced ? (w.quietHear || 18) : 45);
    // Valorant: dano arredondado para baixo; chumbos (mais de 1 projétil) só abrandam 30 % se todos acertarem a mais de 10 m
    const pellets = ev.dirs.length > 1;
    for (const [q, r] of dmgBy) this.damage(p, q, Math.floor(r.dmg + 1e-6), r.zone, w, pellets && !r.near ? this.cfg.move.tagPelletSlow : undefined);
  }
  // som feito por p (tiro, habilidade): os bots inimigos até r metros ouvem-no (sabem mais ou menos de onde veio)
  botsHear(p, r) {
    for (const q of this.players.values()) { const b = q.afkBot || (q.conn ? null : q.bot); if (b && q.alive && this.hostile(p, q)) b.hear(p, r); }
  }
  damage(att, vic, dmg, zone, w, tagSlow) {
    if (!vic.alive) return;
    dmg = this.abil.dmgMod(att, vic, dmg);         // fantasma (Zeca) e vulnerável (Zorya, Halmi)
    if (dmg <= 0) return;
    const before = vic.hp + vic.armor;
    let left = dmg;
    // escudo leve/pesado: 66% de cada tiro vai ao escudo (Valorant); o regenerativo absorve 100% e volta a encher
    if (vic.armor > 0) {
      const k = vic.armorKind === 'regen' ? 1 : (this.cfg.player.armorAbsorb || 1);
      const a = Math.min(vic.armor, Math.round(left * k)); vic.armor -= a; left -= a;
    }
    vic.hitT = this.tick;
    vic.hp -= left;
    const dealt = Math.min(dmg, before);
    att.dmg += dealt; att.score += dealt;
    if (!w || !w.ability) { if (zone === 'head') att.hs++; else if (zone === 'body') att.bodyHits++; else att.legs++; }
    vic.dmgFrom.set(att.pid, (vic.dmgFrom.get(att.pid) || 0) + dealt);
    if (!w || !w.ability) { const h = vic.hitsFrom.get(att.pid) || [0, 0, 0]; h[zone === 'head' ? 0 : zone === 'body' ? 1 : 2]++; vic.hitsFrom.set(att.pid, h); }
    // tagging: abranda quem leva tiro
    // Valorant (wiki Weapons, v3.0): cada bala abranda 72,5 % (tagMinMul 0,275); chumbos além de 10 m só 30 %.
    // Faca e habilidades mantêm o abrandamento proporcional ao seu 'tag'.
    if (w && w.tag) {
      const slow = (w.ability || w.cls === 'melee') ? w.tag * (1 - this.cfg.move.tagMinMul) : (tagSlow !== undefined ? tagSlow : 1 - this.cfg.move.tagMinMul);
      vic.st.tagT = this.cfg.move.tagTicks; vic.st.tagMul = Math.min(vic.st.tagMul, 1 - slow);
    }
    const killed = vic.hp <= 0;
    this.pushEvent(EV_DMG, wr => wr.u8(att.pid).u8(vic.pid).u8(Math.min(255, dealt)).u8(zone === 'head' ? 1 : zone === 'body' ? 2 : 3).u8(killed ? 1 : 0).f32(att.st.x).f32(att.st.z));
    if (!(w && w.quiet)) { const b = vic.afkBot || (vic.conn ? null : vic.bot); if (b) b.hurt(att); }
    if (killed) this.kill(att, vic, w, zone === 'head');
  }
  kill(att, vic, w, hs) {
    if (this.abil.saves(vic)) return;           // renascer (ultimate) salva a morte
    vic.alive = false; vic.hp = 0; vic.d++;
    if (this.roundDeaths) this.roundDeaths[vic.team]++;
    const st = vic.st;
    vic.deathPos = [st.x, st.y, st.z];
    vic.healLeft = 0;
    this.abil.addUlt(vic, 1);
    if (this.hostile(att, vic)) { this.abil.addUlt(att, 1); this.abil.killCredit(att); this.abil.onKill(att, vic); }
    this.dropOnDeath(vic);
    // larga a spike
    if (this.spike && this.spike.state === 'carried' && this.spike.carrier === vic.pid) {
      // caiu do mapa (ao mar do LOTA): a spike fica no chão mais perto, senão perdia-se lá em baixo
      const [x, y, z] = st.y < -5 ? this.floorNear(st.x, st.z) || [st.x, st.y, st.z] : [st.x, st.y, st.z];
      Object.assign(this.spike, { state: 'dropped', carrier: 0, x, y, z });
      this.broadcast({ t: 'spike', state: 'dropped', x, y, z });
    }
    if (att && att !== vic) {
      att.k++; att.score += 150;
      if (this.hostile(att, vic)) {
        const before = att.credits;
        att.credits = Math.min(this.cfg.economy.max, att.credits + this.cfg.economy.kill);
        att.rk = (att.rk || 0) + 1;
        if (this.mode !== 'tdm') { this.earnAdd(att, 'kill', this.cfg.economy.kill, att.credits - before); att.earn.kills++; }
      }
      if (!this.firstBlood) { this.firstBlood = true; att.fb++; }
      // troca (trade), como no Valorant: matar, até 3 s depois, o inimigo que acabou de matar um colega (no Deathmatch não há colegas)
      if (this.hostile(att, vic) && !this.dm) {
        const rk = this.recentKills || (this.recentKills = []);
        if (rk.some(e => e.k === vic.pid && e.team === att.team && this.tick - e.tick <= 3 * this.T)) { att.tr++; att.score += 25; }
        rk.push({ k: att.pid, team: vic.team, tick: this.tick });
        if (rk.length > 20) rk.shift();
      }
    }
    const assists = [];
    for (const [pid, dm] of vic.dmgFrom) if (att && pid !== att.pid && dm >= 50) { const q = this.players.get(pid); if (q) { q.a++; q.score += 25; assists.push(pid); } }
    this.broadcast({ t: 'kill', k: att ? att.pid : 0, v: vic.pid, wid: w ? (w.ability ? 255 : w.id) : -1, hs: !!hs, as: assists, players: this.roster() });
    // bots da equipa de quem morreu: sabem onde foi (e quem estava perto, de onde veio o tiro)
    for (const q of this.allies(vic)) { const b = q.afkBot || (q.conn ? null : q.bot); if (b && q.alive) b.mateDied(vic, att); }
    if (vic.conn) this.send(vic, this.combatReport(att, vic, w, hs));
    if (this.mode === 'tdm' && this.phase === PH.LIVE && this.dm) {
      vic.respawnAt = this.tick + this.sec0(this.TD.respawnS);
      this.dmOrb(vic.deathPos[1] < -5 ? null : vic.deathPos);
      if (this.hostile(att, vic) && att.k >= this.TD.kills) this.dmEnd('kills');
    } else if (this.mode === 'tdm' && this.phase === PH.LIVE) {
      vic.respawnAt = this.tick + this.sec0(this.TD.respawnS);
      if (this.hostile(att, vic)) {
        this.score[att.team]++;
        this.broadcast({ t: 'tdm', score: this.score });
        if (this.score[att.team] >= this.TD.kills) this.tdmEnd(att.team);
        if (this.esc) this.escKill(att.team);
      }
    }
    this.sendEcon();
    this.checkElimination();
  }

  // TDM: fim por mortes ou por tempo (empate fica com quem tiver mais; igual: os defensores da 1.ª metade)
  tdmEnd(winner) {
    if (this.phase === PH.END || this.phase === PH.OVER) return;
    this.winner = winner;
    this.phase = PH.END; this.phaseEnd = this.sec(3);
    this.broadcast({ t: 'round', winner, reason: 'kills', score: this.score, round: this.round, atk: this.atk, players: this.roster() });
    this.broadcast(this.phaseMsg());
  }
  // Deathmatch: tabela por abates (desempate: menos mortes, depois mais pontos de combate); o 1.º ganha
  dmRank() {
    return [...this.players.values()].sort((a, b) => b.k - a.k || a.d - b.d || b.score - a.score || a.pid - b.pid);
  }
  dmEnd(reason) {
    if (this.phase === PH.END || this.phase === PH.OVER) return;
    const rank = this.dmRank(), first = rank[0];
    this.winner = -1; this.dmFirst = first ? first.pid : 0;
    this.phase = PH.END; this.phaseEnd = this.sec(3);
    this.broadcast({ t: 'round', winner: -1, reason, dm: { first: this.dmFirst, k: first ? first.k : 0, order: rank.map(p => p.pid) }, score: this.score, round: this.round, atk: this.atk, players: this.roster() });
    this.broadcast(this.phaseMsg());
  }
  // Deathmatch: sem habilidades nem ultimate, escudo pesado
  dmArm(p) {
    p.armor = this.cfg.player.heavyArmor; p.armorKind = 'heavy'; p.regenPool = 0;
    if (p.ab) { for (const sl of ['c', 'q', 'e']) if (p.ab[sl]) this.abil.setN(p, sl, 0); if (p.ab.x) { p.ab.x.ready = false; p.ab.x.n = 0; } p.ult = 0; }
  }
  // Deathmatch: sítios onde se pode nascer: chão do mapa a cada 4 m, ligado ao resto (sem ilhas nem topos de caixas)
  dmSpots() {
    if (this._dms) return this._dms;
    const nav = this.nav, W = this.world, C = this.cfg.move, out = [];
    if (nav) {
      const sp = this.world.map.meta.spawns.atk[0], g0 = nav.nearestOk(sp[0], sp[2], true);
      const seen = new Uint8Array(nav.w * nav.d), q = g0 ? [g0[0] + g0[1] * nav.w] : [];
      if (g0) seen[q[0]] = 1;
      while (q.length) {   // células ligadas ao spawn (o mesmo critério de subida dos bots)
        const i = q.pop(), gx = i % nav.w, gz = (i / nav.w) | 0, h = nav.h(gx, gz);
        for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
          const x = gx + dx, z = gz + dz, j = x + z * nav.w;
          if (!nav.walk(x, z) || seen[j] || Math.abs(nav.h(x, z) - h) > 0.45) continue;
          seen[j] = 1; q.push(j);
        }
      }
      for (let gz = 4; gz < nav.d; gz += 8) for (let gx = 4; gx < nav.w; gx += 8) {
        if (!seen[gx + gz * nav.w] || nav.h(gx, gz) > 0.5) continue;
        const x = nav.cx(gx), z = nav.cz(gz), y = nav.h(gx, gz);
        if (W.blocked(x, y + 0.02, z, C.radius + 0.15, C.standH)) continue;
        out.push([x, y, z]);
      }
    }
    if (!out.length) for (const side of ['atk', 'def']) for (const s of this.world.map.meta.spawns[side]) out.push([s[0], s[1], s[2]]);
    return (this._dms = out);
  }
  // Deathmatch: o sítio mais longe dos inimigos vivos (e fora da vista deles), ao calhas entre os 4 melhores; olha para o meio do mapa
  dmSpot(p) {
    const spots = this.dmSpots(), C = this.cfg.move, W = this.world;
    const foes = [...this.players.values()].filter(q => q !== p && q.alive && q.st && (!this.dmPlacing || q.dmPlaced));
    const scored = spots.map(s => {
      let d = 1e9, seen = false;
      for (const q of foes) {
        const dd = Math.hypot(q.st.x - s[0], q.st.z - s[2]);
        if (dd < d) d = dd;
        if (!seen && dd < 45 && W.clear(s[0], s[1] + 1.5, s[2], q.st.x, q.st.y + 1.5, q.st.z)) seen = true;
      }
      return [s, (seen ? d * 0.3 : d) * (0.85 + Math.random() * 0.3)];
    }).sort((a, b) => b[1] - a[1]);
    const s = scored[Math.floor(Math.random() * Math.min(4, scored.length))][0];
    const fp = this.freeSpot(s[0], s[1], s[2]);
    const b = this.world.map.meta.bounds, cx = (b[0] + b[2]) / 2, cz = (b[1] + b[3]) / 2;
    return [fp[0], s[1], fp[1], Math.atan2(-(cx - fp[0]), -(cz - fp[1]))];
  }
  // TDM: renasce na própria base, vida cheia, as mesmas armas com carregadores cheios e créditos para voltar a comprar
  // escalada: abate da equipa t; no último nível (faca) ganha; a cada ESC.perLevel abates sobe a equipa toda
  escKill(t) {
    if (this.phase !== PH.LIVE) return;
    if (this.escLv[t] >= ESC.levels.length - 1) return this.tdmEnd(t);
    if (++this.escK[t] >= ESC.perLevel) {
      this.escK[t] = 0; this.escLv[t]++;
      for (const p of this.team(t)) if (p.alive) this.escArm(p);
    }
    this.broadcast({ t: 'esc', lv: this.escLv, k: this.escK, up: this.escK[t] === 0 ? t : -1 });
  }
  // escalada: a arma do nível da equipa (as outras saem), sem escudo nem habilidades
  escArm(p) {
    const key = ESC.levels[this.escLv[p.team]], w = this.weapons.find(x => x && x.key === key), st = p.st;
    if (!w) return;
    st.inv[0] = -1; st.inv[1] = -1; st.ammo[0] = st.ammo[1] = st.res[0] = st.res[1] = 0;
    const s = w.cls === 'melee' ? 2 : w.cls === 'sidearm' ? 1 : 0;
    if (s < 2) { st.inv[s] = w.id; st.ammo[s] = w.mag; st.res[s] = w.reserve; }
    st.slot = s; st.reloadT = 0; st.equipT = 32;
    p.armor = 0; p.armorKind = null; p.regenPool = 0;
    if (p.ab) { for (const sl of ['c', 'q', 'e']) this.abil.setN(p, sl, 0); p.ab.x.ready = false; p.ab.x.n = 0; p.ult = 0; }
    this.send(p, { ...this.econMsg(p) });
  }
  // sítios dos alvos: chão à altura do spawn, livres, à vista do spawn dos humanos, entre 8 e 32 m, afastados entre si
  rangeSpots() {
    if (this._rs) return this._rs;
    const W = this.world, sp = this.world.map.meta.spawns[this.side(0)][0], out = [];
    const ey = sp[1] + 1.6;
    for (let i = 0; i < 6000 && out.length < 8; i++) {
      const a = Math.random() * Math.PI * 2, d = 8 + Math.random() * 24;
      const x = sp[0] + Math.sin(a) * d, z = sp[2] + Math.cos(a) * d;
      const f = W.ray(x, sp[1] + 3, z, 0, -1, 0, 6); if (f > 6) continue;
      const y = sp[1] + 3 - f; if (Math.abs(y - sp[1]) > 1.6 || W.blocked(x, y + 0.02, z, 0.45, 1.8)) continue;
      const dx = x - sp[0], dy = y + 1.2 - ey, dz = z - sp[2], L = Math.hypot(dx, dy, dz);
      if (W.ray(sp[0], ey, sp[2], dx / L, dy / L, dz / L, L) < L - 0.3) continue;
      if (out.some(o => Math.hypot(o[0] - x, o[2] - z) < 4)) continue;
      out.push([x, y + 0.02, z, Math.atan2(dx, dz)]);
    }
    if (!out.length) out.push([sp[0], sp[1], sp[2] - 10, 0]);
    return (this._rs = out);
  }
  rangeSpot() { const r = this.rangeSpots(); return r[Math.floor(Math.random() * r.length)]; }
  // campo de tiro: créditos e habilidades sempre cheios para quem treina
  rangeRefill() {
    for (const p of this.players.values()) {
      if (p.bot || !p.alive || !p.ab) continue;
      if (p.credits < this.TD.credits) { p.credits = this.TD.credits; this.send(p, this.econMsg(p)); }
      const ag = this.abil.agentOf(p); if (!ag) continue;
      let ch = false;
      for (const sl of ['c', 'q', 'e']) if (this.abil.charges(p)[sl] < ag.abilities[sl].charges) { this.abil.setN(p, sl, ag.abilities[sl].charges); ch = true; }
      if (!p.ab.x.ready && !p.ab.x.active) { this.abil.addUlt(p, ag.abilities.x.pts); ch = false; }
      if (ch) this.send(p, { t: 'abil', charges: this.abil.charges(p), ult: p.ult || 0, ultReady: !!p.ab.x.ready });
    }
  }
  // ---------------- armas no chão (como no Valorant) ----------------
  // quem morre larga a arma principal (ou a secundária se não tiver principal, menos a Classic); passar por cima apanha
  // se esse lugar estiver vazio; USAR em cima troca (a arma que se tinha fica no chão); tudo some no início da ronda
  dropsOn() { return this.mode !== 'tdm' && this.mode !== 'rush'; }
  dropMsg() { return { t: 'drops', list: (this.drops || []).map(d => [d.id, d.wid, +d.x.toFixed(2), +d.y.toFixed(2), +d.z.toFixed(2), +(d.yaw || 0).toFixed(2)]) }; }
  addDrop(wid, ammo, res, x, y, z) {
    if (!this.drops) this.drops = [];
    if (this.drops.length >= 24) this.drops.shift();
    const f = this.world.ray(x, y + 1, z, 0, -1, 0, 30);
    const fy = f <= 30 ? y + 1 - f : y;
    this.dropSeq = (this.dropSeq || 0) + 1;
    this.drops.push({ id: this.dropSeq, wid, ammo, res, x, y: fy, z, yaw: Math.random() * Math.PI * 2 });
    this.broadcast(this.dropMsg());
  }
  dropOnDeath(vic) {
    if (!this.dropsOn()) return;
    const st = vic.st;
    let s = st.inv[0] >= 0 ? 0 : 1;
    const w = this.weapons[st.inv[s]];
    if (!w || w.cls === 'melee' || (s === 1 && w.key === 'pulse')) return;
    const at = st.y < -5 ? this.floorNear(st.x, st.z) : [st.x, st.y, st.z];
    if (!at) return;
    this.addDrop(w.id, st.ammo[s], st.res[s], at[0], at[1], at[2]);
    st.inv[s] = -1; st.ammo[s] = st.res[s] = 0;
  }
  dropNear(st) {
    let best = null, bd = 1.25;
    for (const d of this.drops || []) { const dd = Math.hypot(st.x - d.x, st.z - d.z); if (dd < bd && Math.abs(st.y - d.y) < 1.6) { bd = dd; best = d; } }
    return best;
  }
  // chamado em cada passo de quem está vivo, com os botões acabados de carregar
  dropTick(p, pressed) {
    if (!this.drops || !this.drops.length || !p.alive) return false;
    const d = this.dropNear(p.st); if (!d) return false;
    const w = this.weapons[d.wid], st = p.st, s = w.cls === 'sidearm' ? 1 : 0;
    const swap = (pressed & BTN.USE) && st.inv[s] >= 0 && st.inv[s] !== d.wid;
    if (st.inv[s] >= 0 && !swap) return false;
    this.drops = this.drops.filter(x => x !== d);
    if (d.sp != null && this.spawners && this.spawners[d.sp]) this.spawners[d.sp].back = this.tick + this.sec0(45);   // posto de armas do TDM
    if (swap && this.dropsOn()) {   // a que tinha fica no chão onde estava a outra
      const old = this.weapons[st.inv[s]];
      if (old && !(s === 1 && old.key === 'pulse')) this.addDrop(old.id, st.ammo[s], st.res[s], d.x, d.y, d.z);
    }
    p.bought = (p.bought || []).filter(b => !(b.kind === 'weapon' && b.slot === s));   // apanhada não se vende
    st.inv[s] = d.wid; st.ammo[s] = d.ammo; st.res[s] = d.res;
    if (s === 0 || st.slot === s || swap) { st.slot = s; st.reloadT = 0; st.equipT = 32; }
    this.broadcast(this.dropMsg());
    this.send(p, { t: 'pickup', wid: d.wid });
    this.send(p, this.econMsg(p));
    return swap;
  }
  // fase do TDM (0..3) pelo tempo desde o início da ronda
  tdmStage() {
    const st = this.TD.stages; if (!st || this.liveSince == null) return 3;
    let t = (this.tick - this.liveSince) / this.T, i = 0;
    while (i < st.length - 1 && t >= st[i]) { t -= st[i]; i++; }
    return i;
  }
  tdmRespawn(p) {
    const picks = (p.bought || []).map(b => b.item).filter(i => !String(i).includes(':'));   // o que comprou na vida anterior
    const sps = this.world.map.meta.spawns[this.side(p.team)], sp = sps[Math.floor(Math.random() * sps.length)];
    p.sprayN = 0;   // TDM: um spray por vida
    const st = p.st, inv = st.inv.slice(), shots = st.shots;
    const ammo = [0, 0, 0], res = [0, 0, 0];
    for (const s of [0, 1]) if (inv[s] >= 0) { const w = this.weapons[inv[s]]; ammo[s] = w.mag; res[s] = w.reserve; }
    Object.assign(st, newState());
    const fp = this.freeSpot(sp[0] + (Math.random() - 0.5) * 0.4, sp[1], sp[2]);
    st.x = fp[0]; st.y = sp[1]; st.z = fp[1]; st.ground = true;
    // alvo do campo de tiro: num dos sítios à vista do spawn; Deathmatch: longe dos inimigos
    const tsp = this.range && p.bot ? this.rangeSpot() : this.dm ? this.dmSpot(p) : null;
    if (tsp) { st.x = tsp[0]; st.y = tsp[1]; st.z = tsp[2]; }
    st.inv = inv; st.ammo = ammo; st.res = res; st.shots = shots; st.slot = inv[0] >= 0 ? 0 : 1;
    p.spawnYaw = tsp ? tsp[3] : sp[3]; p.spawnTick = this.tick; p.respawnAt = null;
    p.alive = true; p.hp = 100; p.credits = this.TD.credits; p.bought = [];
    if (this.TD.caps && !this.range && !this.esc) {   // TDM por fases: teto de créditos e a carga (a escolhida nesta fase ou a da fase)
      const sg = this.tdmStage(), keep = p.pickStage === sg && picks.length ? picks : this.TD.loadout[sg];
      p.credits = this.TD.caps[sg]; p.pickStage = sg;
      st.inv[0] = -1; st.ammo[0] = st.res[0] = 0;
      if (st.inv[1] >= 0) { const w1 = this.weapons[st.inv[1]]; if (w1 && w1.key !== 'pulse') { const cl = this.weapons.find(x => x && x.key === 'pulse'); if (cl) { st.inv[1] = cl.id; st.ammo[1] = cl.mag; st.res[1] = cl.reserve; } } }
      p.armor = 0; p.armorKind = null; p.regenPool = 0;
      st.slot = 1; p.spawnTick = this.tick;
      for (const it of keep) this.buy(p, it);
      if (st.inv[0] >= 0) st.slot = 0;
    }
    p.dmgFrom.clear(); p.hitsFrom.clear(); p.healLeft = 0; p.deathPos = null; p.blindUntil = 0;
    p.inputs.clear(); p.last = null;
    if (p.bot) { p.bot.newRound(); if (!this.range && !this.esc) p.bot.buy(); }
    if (this.esc) this.escArm(p);
    if (this.dm) this.dmArm(p);
    this.broadcast({ t: 'revive', pid: p.pid, players: this.roster() });
    this.send(p, { ...this.econMsg(p), spawnYaw: p.spawnYaw, carrier: 0, reset: true });
  }

  // volta à vida (ultimate de cura, renascer): mesmas armas, vida cheia
  revive(p, pos) {
    const at = pos || p.deathPos; if (!at) return;
    p.alive = true; p.hp = 100; p.healLeft = 0;
    const st = p.st; st.x = at[0]; st.y = at[1] + 0.02; st.z = at[2]; st.vx = st.vy = st.vz = 0; st.reloadT = 0; st.equipT = 32;
    p.inputs.clear(); p.last = null;
    this.broadcast({ t: 'revive', pid: p.pid, players: this.roster() });
    if (p.bot) p.bot.newRound(true);   // reviver: mantém a mira e o que sabia
  }
  // tiro direto sem compensação (lâminas da ultimate): devolve o fim e se matou
  hitscan(p, e, d, range, dmg, w) {
    let best = this.world.ray(e[0], e[1], e[2], d[0], d[1], d[2], range), hitQ = null, zone = null;
    const hitBox = this.world.hitBox;
    const blk = this.abil.shotBlock(e[0], e[1], e[2], d, Math.min(best, range), dmg[1], p.pid);
    const wallT = blk < Math.min(best, range) ? Infinity : best;   // parado pela bolha/muro: não estraga caixas atrás
    best = Math.min(best, blk);
    for (const q of this.players.values()) {
      if (!q.alive || !this.hostile(p, q)) continue;
      for (const [z, x0, y0, z0, x1, y1, z1] of this.hitboxes(q.st)) {
        const t = rayAabb(e[0], e[1], e[2], d[0], d[1], d[2], x0, y0, z0, x1, y1, z1, best);
        if (t >= 0 && t < best) { best = t; hitQ = q; zone = z; }
      }
    }
    const end = Math.min(best, range);
    let killed = false;
    if (hitQ) {
      const dm = zone === 'head' ? dmg[0] : zone === 'body' ? dmg[1] : dmg[2];
      this.damage(p, hitQ, dm, zone, { tag: 0.5, id: 255, ability: true });
      killed = !hitQ.alive;
    } else if (wallT < range && hitBox >= this.world.ns && this.abil.dynHit(hitBox, 50, p.pid)) this.send(p, { t: 'abhit' });
    return { end: [e[0] + d[0] * end, e[1] + d[1] * end, e[2] + d[2] * end], killed };
  }

  // ---------------- spike ----------------
  // site que os bots atacantes vão atacar nesta ronda: um ao calhas entre os do mapa (2 ou 3)
  pickBotSite() {
    const keys = Object.keys(this.world.map.meta.sites || { A: 0 });
    this.botSite = keys[Math.floor(Math.random() * keys.length)]; this.botSiteRound = this.round;
    return this.botSite;
  }
  inSite(st) {
    for (const [name, r] of Object.entries(this.world.map.meta.sites)) if (st.x >= r[0] && st.x <= r[2] && st.z >= r[1] && st.z <= r[3]) return name;
    return null;
  }
  updateCanUse(p) {
    const s = this.spike, st = p.st;
    let can = false;
    if (p.alive && s && st.ground) {
      if (this.phase === PH.LIVE && s.state === 'carried' && s.carrier === p.pid && this.inSite(st)) can = true;
      if (this.phase === PH.PLANTED && s.state === 'planted' && p.team !== this.atk && Math.hypot(st.x - s.x, st.z - s.z) < 1.4 && Math.abs(st.y - s.y) < 1.2) can = true;
    }
    st.canUse = can;
  }
  // chão caminhável mais perto de (x, z), a andar para o centro do mapa até o encontrar: [x, y, z] ou null
  floorNear(x, z) {
    const nav = this.nav; if (!nav) return null;
    const b = this.world.map.meta.bounds, mx = (b[0] + b[2]) / 2, mz = (b[1] + b[3]) / 2;
    // chão (abaixo de 0,5 m) em todo o caminho primeiro; só se não houver nenhum é que serve uma superfície alta (o topo
    // de um muro de 1,5 m deixava a spike onde os atacantes não a apanham: LOTA, muro do mar)
    let alto = null;
    for (let k = 0; k <= 40; k++) {
      const f = k / 40, g = nav.nearestOk(x + (mx - x) * f, z + (mz - z) * f, true);
      if (!g) continue;
      const at = [nav.cx(g[0]), nav.h(g[0], g[1]), nav.cz(g[1])];
      if (at[1] < 0.5) return at;
      if (!alto) alto = at;
    }
    return alto;
  }
  stepSpike() {
    const s = this.spike; if (!s) return;
    const R = this.cfg.rounds;
    if (s.state === 'dropped') {
      for (const p of this.team(this.atk)) if (p.alive && Math.hypot(p.st.x - s.x, p.st.z - s.z) < 1.1 && Math.abs(p.st.y - s.y) < 1.5) {
        s.state = 'carried'; s.carrier = p.pid; this.broadcast({ t: 'spike', state: 'picked', by: p.pid }); break;
      }
    }
    if (this.phase === PH.LIVE && s.state === 'carried') {
      const p = this.players.get(s.carrier);
      if (p && p.alive && p.st.lock) {
        s.prog += 1 / (R.plantS * this.T); s.user = p.pid;
        if (s.prog >= 1) {
          Object.assign(s, { state: 'planted', x: p.st.x, y: p.st.y, z: p.st.z, prog: 0, user: 0, site: this.inSite(p.st), planted: this.tick });
          p.plants++; p.score += 50; this.abil.addUlt(p, 1);
          this.phase = PH.PLANTED; this.phaseEnd = this.sec(R.spikeS);
          this.broadcast({ t: 'spike', state: 'planted', by: p.pid, x: s.x, y: s.y, z: s.z, site: s.site });
          this.broadcast(this.phaseMsg());
          for (const q of this.players.values()) { if (q.bot) q.bot.spikePlanted(); if (q.afkBot) q.afkBot.spikePlanted(); }
        }
      } else if (s.prog > 0) s.prog = 0;
    } else if (this.phase === PH.PLANTED && s.state === 'planted') {
      let defuser = null;
      for (const p of this.team(1 - this.atk)) if (p.alive && p.st.lock) { defuser = p; break; }
      if (defuser) {
        if (s.user !== defuser.pid) { s.user = defuser.pid; s.prog = s.defHalf ? 0.5 : 0; }
        s.prog += 1 / (R.defuseS * this.T);
        if (s.prog >= 0.5) s.defHalf = true;
        if (s.prog >= 1) {
          s.state = 'defused'; defuser.defuses++; defuser.score += 50; this.abil.addUlt(defuser, 1);
          this.broadcast({ t: 'spike', state: 'defused', by: defuser.pid });
          this.endRound(1 - this.atk, 'defuse');
        }
      } else { s.user = 0; s.prog = s.defHalf ? 0.5 : 0; }
    }
  }

  // ---------------- tick ----------------
  update() {
    this.tick++;
    const R = this.cfg.rounds;
    // fases
    if (this.phase === PH.SELECT) {
      let picked = false;
      for (const p of this.players.values()) if (!p.conn && !p.locked && this.tick >= (p.pickAt || 0)) { this.autoPick(p); picked = true; }
      if (picked) {   // os colegas veem os bots a escolher (antes só apareciam no fim do tempo)
        this.broadcast({ t: 'agents', players: this.roster() });
        if ([...this.players.values()].every(q => q.locked)) this.phaseEnd = Math.min(this.phaseEnd, this.sec(2));
      }
      if (this.tick >= this.phaseEnd) {
        for (const p of this.players.values()) if (!p.locked) this.autoPick(p);
        if (this.repl) this.replicate();
        this.broadcast({ t: 'agents', players: this.roster() });
        // ecrã VS (como o carregamento do Valorant): as duas equipas com cartões enquanto o cliente monta o mapa
        if ((R.loadS || 0) > 0) { this.phase = PH.LOAD; this.phaseEnd = this.sec(R.loadS); this.broadcast(this.phaseMsg()); }
        else this.startRound();
      }
    } else if (this.phase === PH.LOAD && this.tick >= this.phaseEnd) {
      this.startRound();
    } else if (this.phase === PH.BUY && this.tick >= this.phaseEnd) {
      this.phase = PH.LIVE; this.phaseEnd = this.sec(this.mode === 'tdm' ? this.TD.timeS : R.roundS); this.liveSince = this.tick;
      // só para testes (VANTAGE_SPECTATE=1): os humanos morrem no início da ronda e o cliente vê os bots pelos olhos deles
      if (process.env.VANTAGE_SPECTATE && this.mode !== 'tdm') for (const p of this.players.values()) if (p.conn && p.alive) { p.hp = 0; this.kill(null, p, null, false); }
      this.roundVal = [this.loadoutValue(0), this.loadoutValue(1)];
      if (this.mode === 'tdm') for (const p of this.players.values()) p.spawnTick = this.tick;
      this._stage = 0;
      // postos de armas do TDM (como no Valorant): no meio de cada local uma arma forte com balas contadas, volta 45 s depois de apanhada
      this.spawners = [];
      if (this.mode === 'tdm' && this.TD.caps && !this.range && !this.esc) {
        const pool = ['longbow', 'titan', 'outrider', 'kestrel', 'gavel'];
        for (const k of Object.keys(this.world.map.meta.sites || {})) {
          const r = this.world.map.meta.sites[k];
          const x = (r[0] + r[2]) / 2, z = (r[1] + r[3]) / 2;
          const at = this.floorNear(x, z) || [x, 0, z];
          const key = pool[Math.floor(Math.random() * pool.length)];
          const w = this.weapons.find(q => q && q.key === key);
          if (w) this.spawners.push({ x: at[0], y: at[1], z: at[2], wid: w.id, back: this.tick });
        }
      }
      if (this.esc) for (const p of this.players.values()) this.escArm(p);
      // campo de tiro: os alvos vão para os sítios à vista do spawn
      if (this.range) for (const p of this.players.values()) if (p.bot) {
        const t = this.rangeSpot(); Object.assign(p.st, { x: t[0], y: t[1], z: t[2], vx: 0, vy: 0, vz: 0, ground: true }); p.spawnYaw = t[3];
        if (p.bot) p.bot.newRound();
      }
      // os tiros da fase de compras não gastam nada: carregadores cheios quando a ronda começa
      for (const p of this.players.values()) if (p.alive) { const st = p.st; for (const s of [0, 1]) if (st.inv[s] >= 0) { const w = this.weapons[st.inv[s]]; st.ammo[s] = w.mag; st.res[s] = w.reserve; } st.reloadT = 0; }
      this.broadcast(this.phaseMsg());
    } else if (this.phase === PH.LIVE && process.env.VANTAGE_TEST_DIE && this.phaseEnd - this.tick === Math.round((this.cfg.rounds.roundS - 3) * this.T)) {
      for (const p of this.humans()) if (p.alive) { p.hp = 0; this.kill(null, p, null, false); }   // só testes: espectador
    } else if (this.phase === PH.LIVE && this.tick >= this.phaseEnd) {
      if (this.esc) this.tdmEnd(this.escLv[0] !== this.escLv[1] ? (this.escLv[0] > this.escLv[1] ? 0 : 1) : this.escK[0] !== this.escK[1] ? (this.escK[0] > this.escK[1] ? 0 : 1) : 1 - this.atk);
      else if (this.dm) this.dmEnd('time');
      else if (this.mode === 'tdm') this.tdmEnd(this.score[0] === this.score[1] ? 1 - this.atk : (this.score[0] > this.score[1] ? 0 : 1));
      else this.endRound(1 - this.atk, 'time');
    } else if (this.phase === PH.PLANTED && this.tick >= this.phaseEnd) {
      const s = this.spike; s.state = 'exploded';
      this.broadcast({ t: 'spike', state: 'exploded', x: s.x, y: s.y, z: s.z });
      for (const p of this.players.values()) if (p.alive && Math.hypot(p.st.x - s.x, p.st.y - s.y, p.st.z - s.z) < R.spikeRadius) { p.hp = 0; this.kill(null, p, null, false); }
      this.endRound(this.atk, 'detonation');
    } else if (this.phase === PH.END && this.tick >= this.phaseEnd) {
      if (this.winner !== undefined) return this.finish();
      this.startRound();
    } else if (this.phase === PH.OVER) return;

    if (this.mode === 'tdm' && this.phase === PH.LIVE) for (const p of this.players.values()) if (!p.alive && p.respawnAt != null && this.tick >= p.respawnAt) this.tdmRespawn(p);
    if (this.mode === 'tdm' && this.phase === PH.LIVE && this.TD.caps && !this.range && !this.esc) {
      const sg = this.tdmStage();
      if (sg !== this._stage) {
        this._stage = sg;
        this.broadcast({ t: 'notice', text: 'STAGE ' + (sg + 1), sub: ['Pistols', 'SMGs and the Ares', 'Rifles', 'Everything'][sg] + ' · loadouts upgrade when you respawn' });
      }
      this.healOrbs();
      for (let i = 0; i < (this.spawners || []).length; i++) {
        const sp = this.spawners[i];
        if (sp.back != null && this.tick >= sp.back) {
          sp.back = null; const w = this.weapons[sp.wid];
          this.addDrop(w.id, w.mag, w.mag, sp.x, sp.y, sp.z);
          this.drops[this.drops.length - 1].sp = i;
          this.broadcast(this.dropMsg());
        }
      }
      // C e Q recarregam uma carga a cada TD.abilS segundos (como no TDM do Valorant)
      if (this.tick % this.sec0(this.TD.abilS) === 0) for (const p of this.players.values()) {
        if (!p.alive || !p.ab) continue;
        const ag = this.abil.agentOf(p); if (!ag) continue;
        let ch = false;
        for (const sl of ['c', 'q']) { const n = this.abil.charges(p)[sl]; if (n < ag.abilities[sl].charges) { this.abil.setN(p, sl, n + 1); ch = true; } }
        if (ch) this.send(p, { t: 'abil', charges: this.abil.charges(p), ult: p.ult || 0, ultReady: !!p.ab.x.ready });
      }
    }
    if (this.dm && this.phase === PH.LIVE) this.healOrbs();
    if (this.range && this.tick % (this.T * 3) === 0 && (this.phase === PH.LIVE || this.phase === PH.BUY)) this.rangeRefill();
    if (this.vote && this.tick >= this.vote.end) this.ffCheck(true);
    if (this.dvote && this.tick >= this.dvote.end) this.drawCheck(true);
    this.navBudget = 1;
    const playing = this.phase === PH.BUY || this.phase === PH.LIVE || this.phase === PH.PLANTED || this.phase === PH.END;
    if (playing) {
      for (const p of this.players.values()) {
        if (!p.alive) { p.inputs.clear(); continue; }
        this.regen(p);
        let inp = p.inputs.get(this.tick);
        if (p.bot && !p.conn) inp = p.bot.think();
        else {
          if (inp) p.inputs.delete(this.tick);
          if (p.conn) inp = this.afk(p, inp);
        }
        if (!inp) { inp = p.last ? { ...p.last, tick: this.tick, slot: 0 } : { tick: this.tick, mx: 0, mz: 0, yaw: p.spawnYaw || 0, pitch: 0, btn: 0, slot: 0, lag: 0 }; p.missed++; }
        p.last = inp; p.ack = this.tick;
        for (const t of p.inputs.keys()) if (t <= this.tick) p.inputs.delete(t);
        this.updateCanUse(p);
        const c = this.ctx(p);
        if (this.phase === PH.END) inp = { ...inp, btn: inp.btn & ~BTN.USE };
        const pressed = inp.btn & ~p.st.prevBtn;
        p.yaw = inp.yaw; p.pitch = inp.pitch;
        step(p.st, inp, c);
        if (pressed & (BTN.AB1 | BTN.AB2 | BTN.AB3 | BTN.ULT)) { this.abil.input(p, pressed, inp); this.botsHear(p, 25); }
        const swapped = p.alive && this.dropTick(p, pressed);
        if ((pressed & BTN.USE) && !swapped && !p.st.canUse && !this.orbNear(p.st)) this.doors.use(p);
        this.orbTick(p, inp);
        p.yaw = inp.yaw; p.pitch = inp.pitch;
        // na fase de compras também se dispara (ouve-se e vê-se), mas sem dano nem alvos
        for (const ev of c.events) if (ev.type === 'shot') this.resolveShot(p, ev, inp, this.phase === PH.BUY);
        // cair do mapa
        if (p.st.y < -20 && p.alive) { p.hp = 0; this.kill(null, p, null, false); }
      }
      if (this.phase === PH.BUY) for (const p of this.players.values()) if (p.botSprayAt > 0 && this.tick >= p.botSprayAt) { p.botSprayAt = -1; this.botSpray(p); }
      this.stepSpike();
      this.abil.update();
      this.doors.update();
      this.abil.flushFx();
    }
    // histórico para a compensação de latência
    // reaproveita os objetos do histórico (antes criava 8 por tick que viviam 0,5 s: passavam para a memória
    // velha e obrigavam a recolhas de lixo grandes, com pausas de 10–35 ms no servidor)
    const h = this.histAt(this.tick);
    for (const p of this.players.values()) {
      let e = h.get(p.pid);
      if (!e) { e = { tick: 0, x: 0, y: 0, z: 0, duck: 0, alive: false }; h.set(p.pid, e); }
      e.tick = this.tick; e.x = p.st.x; e.y = p.st.y; e.z = p.st.z; e.duck = p.st.duck; e.alive = p.alive;
    }
    if (this.tick % this.cfg.snapshotEvery === 0) this.sendSnapshots();
    if (process.env.VANTAGE_NETLOG && this.tick % (this.T * 5) === 0) for (const p of this.humans()) { console.log(`NETLOG ${p.name} sem_entrada=${p.missed} vivo=${p.alive} fase=${this.phase} ${JSON.stringify(p.dbg || {})}`); p.missed = 0; p.dbg = null; }
    this.events = this.events.filter(e => this.tick - e.tick < 3 * this.cfg.snapshotEvery);
  }

  pushEvent(type, fill) {
    const w = new W(64); w.u16(this.eid).u8(type); fill(w);
    this.eid = (this.eid + 1) & 0xffff || 1;
    this.events.push({ tick: this.tick, buf: Buffer.from(w.done()) });
  }

  snapshotFor(p) {
    const w = new W(900);
    w.u8(T_SNAP).u32(this.tick).u32(p.ack);
    let buffered = 0; for (const t of p.inputs.keys()) if (t > this.tick) buffered++;
    w.i8(Math.min(127, buffered));
    w.u8(p.alive ? 1 : 0);
    if (p.alive) writeSelf(w, p.st, Math.max(0, p.hp), p.armor);
    const others = [...this.players.values()].filter(q => q !== p);
    w.u8(others.length);
    for (const q of others) {
      const st = q.st, mate = !this.hostile(p, q);
      w.u8(q.pid).f32(st.x).f32(st.y).f32(st.z).u16(qYaw(q.yaw || 0)).i16(qPitch(q.pitch || 0)).u8(Math.round(st.duck * 255));
      const spd = Math.hypot(st.vx, st.vz), qw = this.weapons[st.inv[st.slot]] || this.weapons[0];
      const quiet = spd > 0.1 && spd <= qw.speed * this.cfg.move.walkMul + 0.05;
      const shown = !mate && q.revealUntil > this.tick;
      w.u8((q.alive ? 1 : 0) | (st.ground ? 2 : 0) | (st.crouch ? 4 : 0) | (quiet ? 8 : 0) | (st.zoom > 0 ? 16 : 0) | (st.reloadT > 0 ? 32 : 0) | (st.lock ? 64 : 0) | (shown ? 128 : 0));
      w.u8(Math.max(0, st.inv[st.slot])).u8(mate ? Math.max(0, q.hp) : 255).u8(mate ? q.armor : 255);
      // munição de colegas (para quem os está a ver depois de morrer): carregador e reserva (255 = não se sabe)
      w.u8(mate ? Math.min(254, st.ammo[st.slot] | 0) : 255).u8(mate ? Math.min(254, st.res[st.slot] | 0) : 255);
    }
    const s = this.spike;
    if (s) {
      const st = { carried: 0, dropped: 1, planted: 2, defused: 3, exploded: 4 }[s.state];
      w.u8(st).u8(s.carrier || 0).f32(s.x).f32(s.y).f32(s.z).u16(Math.round(Math.min(1, s.prog) * 65535)).u8(s.user || 0);
    } else w.u8(255);
    this.abil.write(w);
    this.doors.write(w);
    w.u8(this.events.length);
    for (const e of this.events) { w.need(e.buf.length); e.buf.copy(w.b, w.o); w.o += e.buf.length; }
    return w.done();
  }
  sendSnapshots() {
    for (const p of this.players.values()) {
      if (!p.conn) continue;
      p.conn.realtime(this.snapshotFor(p));
    }
  }

  // ---------------- desistir (regras do Valorant em Unrated) ----------------
  // a partir do início da 4.ª ronda de cada metade, uma votação por equipa por metade; passa com 80% dos jogadores
  // presentes (bots não votam); quem não vota conta como «não»; a votação dura 15 s
  ffHalf() { return this.round <= this.cfg.rounds.half ? 1 : 2; }
  ffCanCall(p) {
    if (this.over || this.phase === PH.SELECT || this.phase === PH.LOAD || this.phase === PH.OVER) return 'Not now';
    if (this.winner !== undefined) return 'The match is already decided';
    const inHalf = this.round <= this.cfg.rounds.half ? this.round : this.round - this.cfg.rounds.half;
    if (inHalf < 4) return 'You can surrender from round 4 of each half';
    if (this.vote) return this.vote.team === p.team ? null : 'The other team is voting';
    if ((this.ffUsed || (this.ffUsed = {}))[p.team + ':' + this.ffHalf()]) return 'Your team already voted this half';
    return null;
  }
  ffVoters(team) { return this.team(team).filter(q => q.conn); }
  surrender(p, yes) {
    const why = this.ffCanCall(p);
    if (why) return { ok: false, why };
    if (!this.vote) {
      if (!yes) return { ok: false, why: 'No vote to answer' };
      this.ffUsed[p.team + ':' + this.ffHalf()] = true;
      this.vote = { team: p.team, caller: p.pid, yes: new Set(), no: new Set(), end: this.tick + Math.round(15 * this.T) };
    }
    const v = this.vote;
    v.yes.delete(p.pid); v.no.delete(p.pid);
    (yes ? v.yes : v.no).add(p.pid);
    this.ffCheck();
    return { ok: true };
  }
  ffMsg(v, extra = {}) {
    const n = this.ffVoters(v.team).length;
    return { t: 'vote', caller: v.caller, yes: v.yes.size, no: v.no.size, total: n, need: Math.ceil(0.8 * n - 1e-9), left: Math.max(0, Math.ceil((v.end - this.tick) / this.T)), voted: [...v.yes, ...v.no], ...extra };
  }
  ffCheck(timeout = false) {
    const v = this.vote; if (!v) return;
    const voters = this.ffVoters(v.team);
    for (const id of [...v.yes, ...v.no]) if (!voters.some(q => q.pid === id)) { v.yes.delete(id); v.no.delete(id); }
    const n = voters.length, need = Math.ceil(0.8 * n - 1e-9);
    const passed = n > 0 && v.yes.size >= need;
    const failed = !passed && (timeout || n - v.no.size < need);
    const send = (msg) => { for (const q of voters) q.conn.json(msg); };
    if (passed) {
      this.vote = null;
      send(this.ffMsg(v, { done: true, passed: true }));
      this.forfeit(v.team);
    } else if (failed) {
      this.vote = null;
      send(this.ffMsg(v, { done: true, passed: false }));
    } else send(this.ffMsg(v));
  }
  // a equipa que desiste perde já: a outra fica com as rondas que faltam até 13 e a partida acaba
  forfeit(team) {
    const win = 1 - team;
    this.score[win] = Math.max(this.score[win], this.cfg.rounds.toWin);
    this.winner = win; this.surrendered = team;
    this.broadcast({ t: 'notice', text: team === this.atk ? 'ATTACKERS SURRENDERED' : 'DEFENDERS SURRENDERED', sub: 'Match over' });
    this.broadcast({ t: 'round', winner: win, reason: 'surrender', score: this.score, round: this.round, atk: this.atk, players: this.roster() });
    this.phase = PH.END; this.phaseEnd = this.sec(4);
    this.broadcast(this.phaseMsg());
  }

  finish() {
    this.phase = PH.OVER; this.over = true;
    // Deathmatch: lugar de cada um (1.º, 2.º, …) pela tabela de abates
    const place = new Map(this.dm ? this.dmRank().map((p, i) => [p.pid, i + 1]) : []);
    const res = { t: 'over', mode: this.dm ? 'deathmatch' : this.mode, dm: !!this.dm, first: this.dmFirst || 0, winner: this.winner, draw: !!this.drawn, score: this.score, surrender: this.surrendered, players: this.roster().map(r => {
      const p = this.players.get(r.pid);
      const rounds = Math.max(1, this.round);
      return { ...r, place: place.get(r.pid) || 0, acs: Math.round(p.score / rounds), dmg: p.dmg, hs: p.hs, bodyHits: p.bodyHits, legs: p.legs, fb: p.fb, tr: p.tr, plants: p.plants, defuses: p.defuses };
    }) };
    if (this.onEnd) this.onEnd(this, res);
  }
}
