// TURF - portas mecânicas do mapa (como as do Ascent): uma persiana metálica em cada site que qualquer jogador abre ou
// fecha no interruptor (lado do site). Fechada bloqueia passagem, tiros e vista; tem vida e parte-se com tiros.
// Cada porta usa uma caixa dinâmica do mundo (slots ABIL_DYN..DYN-1), espelhada no cliente para a previsão.
// Tábuas (kind "boards", mapa ADEGA): parede de tábuas sem interruptor que começa FECHADA em todas as rondas, para as
// balas e só se abre partindo-a (tiros, faca, habilidades); partida fica aberta até ao fim da ronda.
import { ABIL_DYN, DYN } from './world.mjs';

const MOVE_S = 1.4;        // tempo a abrir ou a fechar
const SOLID_AT = 0.55;     // a partir daqui a persiana já bloqueia (só fica sólida sem ninguém debaixo)
const USE_R = 1.9;         // alcance do interruptor (m, desde o peito do jogador)
const COOLDOWN_S = 0.8;

export class Doors {
  constructor(m) {
    this.m = m;
    const defs = m.world.map.meta.doors || [];
    this.list = defs.slice(0, DYN - ABIL_DYN).map((d, i) => ({
      id: d.id, box: d.box, sw: d.sw, boards: d.kind === 'boards', hp0: d.hp || 500, k: ABIL_DYN + i,
      p: 0, target: 0, solid: false, hp: d.hp || 500, broken: false, cd: 0, by: 0,
    }));
    this.navBlocked = new Set();
  }

  reset() {
    for (const d of this.list) {
      d.hp = d.hp0; d.broken = false; d.cd = 0; d.by = 0;
      d.p = d.target = d.boards ? 1 : 0;
      this.setSolid(d, d.boards);
    }
  }

  // índice da caixa no mundo -> porta (para os tiros)
  byBox(bi) { const k = bi - this.m.world.ns; return this.list.find(d => d.k === k) || null; }

  // interruptor ao alcance (o mais perto), para o botão USAR
  near(st) {
    let best = null, bd = USE_R;
    for (const d of this.list) {
      if (d.broken || d.boards) continue;
      const dist = Math.hypot(st.x - d.sw[0], st.y + 1.0 - d.sw[1], st.z - d.sw[2]);
      if (dist < bd) { bd = dist; best = d; }
    }
    return best;
  }

  use(p) {
    const d = this.near(p.st);
    if (!d || this.m.tick < d.cd) return false;
    d.target = d.target ? 0 : 1; d.by = p.pid;
    d.cd = this.m.tick + Math.round(COOLDOWN_S * this.m.T);
    return true;
  }

  setSolid(d, on) {
    if (on === d.solid) return;
    d.solid = on;
    const w = this.m.world;
    if (on) w.dynSet(d.k, ...d.box); else w.dynOff(d.k);
    // os bots deixam de planear caminhos pela porta fechada
    const nav = this.m.nav;
    if (nav && nav.block) nav.block(d.box[0], d.box[2], d.box[3], d.box[5], on);
  }

  // alguém debaixo da porta? (não a deixa ficar sólida em cima de um jogador)
  occupied(d) {
    const b = d.box, r = this.m.cfg.move.radius || 0.4;
    for (const q of this.m.players.values()) {
      if (!q.alive) continue;
      const s = q.st;
      if (s.x + r > b[0] && s.x - r < b[3] && s.z + r > b[2] && s.z - r < b[5] && s.y < b[4]) return true;
    }
    return false;
  }

  update() {
    const step = 1 / (MOVE_S * this.m.T);
    for (const d of this.list) {
      if (d.broken || d.boards) continue;
      if (d.target === 1) {
        let np = Math.min(1, d.p + step);
        if (np >= SOLID_AT && !d.solid) {
          if (this.occupied(d)) np = Math.min(np, SOLID_AT - 1e-3);   // espera que saiam de baixo
          else this.setSolid(d, true);
        }
        d.p = np;
      } else {
        d.p = Math.max(0, d.p - step);
        if (d.p < SOLID_AT && d.solid) this.setSolid(d, false);
      }
    }
  }

  // dano de tiros e habilidades; devolve true se a porta absorveu o tiro
  hit(bi, dmg) {
    const d = this.byBox(bi);
    if (!d || d.broken) return !!d;
    d.hp -= dmg;
    if (d.hp <= 0) { d.hp = 0; d.broken = true; d.target = 0; d.p = 0; this.setSolid(d, false); }
    return true;
  }

  // snapshot: n, depois por porta p (0..255), flags (1 sólida, 2 partida, 4 a fechar), vida (0..255)
  write(w) {
    w.u8(this.list.length);
    for (const d of this.list) {
      w.u8(Math.round(d.p * 255)).u8((d.solid ? 1 : 0) | (d.broken ? 2 : 0) | (d.target ? 4 : 0)).u8(Math.round(255 * d.hp / d.hp0));
    }
  }
}
