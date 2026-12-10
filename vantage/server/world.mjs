// VANTAGE - mundo estático (caixas do mapa): colisão de jogadores e raios (tiros, linha de vista).
// O cliente tem uma cópia exata disto em game/src/core/world.gd: qualquer mudança aqui tem de ir para lá.

const CELL = 4.0;
export const EPS = 1e-4;
export const DYN = 14;          // caixas dinâmicas no fim: 0..11 habilidades (paredes, farol, sino, torre, gelo...), 12..13 portas do mapa (começam fora do mapa e sem célula)
export const ABIL_DYN = 12;
const FAR = -100000;

export class World {
  constructor(map) {
    this.map = map;
    const b = map.boxes;
    this.ns = b.length;              // caixas estáticas
    this.n = this.ns + DYN;
    this.b = new Float64Array(this.n * 6);
    this.mat = new Uint8Array(this.n);
    for (let i = 0; i < this.ns; i++) {
      for (let k = 0; k < 6; k++) this.b[i * 6 + k] = b[i][k];
      this.mat[i] = b[i][6];
    }
    for (let i = this.ns; i < this.n; i++) { for (let k = 0; k < 6; k++) this.b[i * 6 + k] = FAR; this.mat[i] = 200; }
    this.dynOn = new Uint8Array(DYN);
    const [x0, z0, x1, z1] = map.meta.bounds;
    this.gx0 = x0; this.gz0 = z0;
    this.gw = Math.ceil((x1 - x0) / CELL) + 1;
    this.gd = Math.ceil((z1 - z0) / CELL) + 1;
    this.cells = Array.from({ length: this.gw * this.gd }, () => []);
    for (let i = 0; i < this.ns; i++) {
      const o = i * 6;
      const cx0 = this.cx(this.b[o]), cx1 = this.cx(this.b[o + 3]);
      const cz0 = this.cz(this.b[o + 2]), cz1 = this.cz(this.b[o + 5]);
      for (let cz = cz0; cz <= cz1; cz++) for (let cx = cx0; cx <= cx1; cx++) this.cells[cz * this.gw + cx].push(i);
    }
    this.stamp = new Uint32Array(this.n);
    this.stampId = 1;
    this.tmp = [];
  }
  // liga a caixa dinâmica k (0..DYN-1) com estas coordenadas; desliga com dynOff(k)
  dynSet(k, x0, y0, z0, x1, y1, z1) {
    if (this.dynOn[k]) this.dynOff(k);
    const i = this.ns + k, o = i * 6;
    this.b[o] = x0; this.b[o + 1] = y0; this.b[o + 2] = z0; this.b[o + 3] = x1; this.b[o + 4] = y1; this.b[o + 5] = z1;
    for (let cz = this.cz(z0); cz <= this.cz(z1); cz++) for (let cx = this.cx(x0); cx <= this.cx(x1); cx++) this.cells[cz * this.gw + cx].push(i);
    this.dynOn[k] = 1;
  }
  dynOff(k) {
    if (!this.dynOn[k]) return;
    const i = this.ns + k, o = i * 6;
    for (let cz = this.cz(this.b[o + 2]); cz <= this.cz(this.b[o + 5]); cz++) for (let cx = this.cx(this.b[o]); cx <= this.cx(this.b[o + 3]); cx++) {
      const c = this.cells[cz * this.gw + cx], j = c.indexOf(i); if (j >= 0) c.splice(j, 1);
    }
    for (let q = 0; q < 6; q++) this.b[o + q] = FAR;
    this.dynOn[k] = 0;
  }
  cx(x) { return Math.min(this.gw - 1, Math.max(0, Math.floor((x - this.gx0) / CELL))); }
  cz(z) { return Math.min(this.gd - 1, Math.max(0, Math.floor((z - this.gz0) / CELL))); }

  // índices das caixas cuja área XZ pode tocar no retângulo (sem repetidos)
  near(minx, minz, maxx, maxz) {
    const out = this.tmp; out.length = 0;
    const id = ++this.stampId;
    const cx0 = this.cx(minx), cx1 = this.cx(maxx), cz0 = this.cz(minz), cz1 = this.cz(maxz);
    for (let cz = cz0; cz <= cz1; cz++) for (let cx = cx0; cx <= cx1; cx++) {
      const c = this.cells[cz * this.gw + cx];
      for (let k = 0; k < c.length; k++) { const i = c[k]; if (this.stamp[i] !== id) { this.stamp[i] = id; out.push(i); } }
    }
    return out;
  }

  // a caixa do jogador sobrepõe-se a alguma caixa do mapa?
  blocked(x, y, z, r, h) {
    const l = this.near(x - r, z - r, x + r, z + r);
    for (let k = 0; k < l.length; k++) {
      const o = l[k] * 6, b = this.b;
      if (x + r > b[o] + EPS && x - r < b[o + 3] - EPS && z + r > b[o + 2] + EPS && z - r < b[o + 5] - EPS &&
          y + h > b[o + 1] + EPS && y < b[o + 4] - EPS) return true;
    }
    return false;
  }

  // raio (slab): devolve distância à primeira caixa ou Infinity. Guarda a caixa e a normal em this.hitBox/hitN.
  ray(ox, oy, oz, dx, dy, dz, maxD) {
    let best = maxD, bi = -1, bn = 0;
    const b = this.b;
    const ix = dx !== 0 ? 1 / dx : Infinity, iy = dy !== 0 ? 1 / dy : Infinity, iz = dz !== 0 ? 1 / dz : Infinity;
    for (let i = 0; i < this.n; i++) {
      const o = i * 6;
      let t0 = 0, t1 = best, axis = -1;
      // X
      let a = (b[o] - ox) * ix, c = (b[o + 3] - ox) * ix;
      if (a > c) { const t = a; a = c; c = t; }
      if (dx === 0) { if (ox < b[o] || ox > b[o + 3]) continue; } else { if (a > t0) { t0 = a; axis = 0; } if (c < t1) t1 = c; if (t0 > t1) continue; }
      // Y
      a = (b[o + 1] - oy) * iy; c = (b[o + 4] - oy) * iy;
      if (a > c) { const t = a; a = c; c = t; }
      if (dy === 0) { if (oy < b[o + 1] || oy > b[o + 4]) continue; } else { if (a > t0) { t0 = a; axis = 1; } if (c < t1) t1 = c; if (t0 > t1) continue; }
      // Z
      a = (b[o + 2] - oz) * iz; c = (b[o + 5] - oz) * iz;
      if (a > c) { const t = a; a = c; c = t; }
      if (dz === 0) { if (oz < b[o + 2] || oz > b[o + 5]) continue; } else { if (a > t0) { t0 = a; axis = 2; } if (c < t1) t1 = c; if (t0 > t1) continue; }
      if (t0 < best && axis >= 0) { best = t0; bi = i; bn = axis; }
    }
    this.hitBox = bi; this.hitAxis = bn;
    return bi < 0 ? Infinity : best;
  }

  // linha de vista livre entre dois pontos?
  clear(ax, ay, az, bx, by, bz) {
    const dx = bx - ax, dy = by - ay, dz = bz - az;
    const d = Math.hypot(dx, dy, dz);
    if (d < 1e-6) return true;
    return this.ray(ax, ay, az, dx / d, dy / d, dz / d, d) === Infinity;
  }
}

// raio contra caixa alinhada (hitboxes dos jogadores). Devolve t ou -1.
export function rayAabb(ox, oy, oz, dx, dy, dz, x0, y0, z0, x1, y1, z1, maxD) {
  let t0 = 0, t1 = maxD;
  for (let k = 0; k < 3; k++) {
    const o = k === 0 ? ox : k === 1 ? oy : oz, d = k === 0 ? dx : k === 1 ? dy : dz;
    const lo = k === 0 ? x0 : k === 1 ? y0 : z0, hi = k === 0 ? x1 : k === 1 ? y1 : z1;
    if (Math.abs(d) < 1e-12) { if (o < lo || o > hi) return -1; continue; }
    let a = (lo - o) / d, c = (hi - o) / d;
    if (a > c) { const t = a; a = c; c = t; }
    if (a > t0) t0 = a;
    if (c < t1) t1 = c;
    if (t0 > t1) return -1;
  }
  return t0;
}
