// VANTAGE - grelha de navegação (0,5 m) para os bots: alturas do chão, A* e caminhos alisados.
const RES = 0.5;

export class Nav {
  constructor(world) {
    const [x0, z0, x1, z1] = world.map.meta.bounds;
    this.x0 = x0; this.z0 = z0;
    this.w = Math.round((x1 - x0) / RES); this.d = Math.round((z1 - z0) / RES);
    // mapas com beiras para saltar (meta.drops, SALINA): o A* também desce de uma beira para o chão 2 células à frente
    // (a célula do meio fica encostada à face da beira e não é caminhável pela folga do corpo); nos outros mapas nada muda
    this.drops = !!world.map.meta.drops;
    const N = this.w * this.d;
    this.floor = new Float32Array(N).fill(NaN);
    const b = world.b;
    for (let gz = 0; gz < this.d; gz++) for (let gx = 0; gx < this.w; gx++) {
      const x = x0 + (gx + 0.5) * RES, z = z0 + (gz + 0.5) * RES;
      let top = -Infinity;
      for (const i of world.near(x, z, x, z)) {
        const o = i * 6;
        if (b[o + 1] > 2.0) continue;   // caixas suspensas (lintéis das portas) não tapam o caminho
        if (x >= b[o] && x <= b[o + 3] && z >= b[o + 2] && z <= b[o + 5]) top = Math.max(top, b[o + 4]);
      }
      if (top > -Infinity && top <= 3.2) this.floor[gz * this.w + gx] = top;
    }
    // folga para o corpo: precisa de chão parecido à volta (raio ~0,5 m)
    this.ok = new Uint8Array(N);
    for (let gz = 1; gz < this.d - 1; gz++) for (let gx = 1; gx < this.w - 1; gx++) {
      const f = this.floor[gz * this.w + gx];
      if (Number.isNaN(f)) continue;
      let good = true;
      for (let dz = -1; dz <= 1 && good; dz++) for (let dx = -1; dx <= 1; dx++) {
        const g = this.floor[(gz + dz) * this.w + gx + dx];
        if (Number.isNaN(g) || g - f > 0.45) { good = false; break; }
      }
      if (good) this.ok[gz * this.w + gx] = 1;
    }
  }
  // portas fechadas: as células por baixo deixam de ser caminháveis (2) até a porta abrir
  block(x0, z0, x1, z1, on) {
    const a = this.gx(x0 - 0.5), b = this.gx(x1 + 0.5), c = this.gz(z0 - 0.5), d = this.gz(z1 + 0.5);
    for (let gz = Math.max(0, c); gz <= Math.min(this.d - 1, d); gz++) for (let gx = Math.max(0, a); gx <= Math.min(this.w - 1, b); gx++) {
      const i = gz * this.w + gx;
      if (on && this.ok[i] === 1) this.ok[i] = 2;
      else if (!on && this.ok[i] === 2) this.ok[i] = 1;
    }
    this.cache = null;   // os caminhos guardados podiam passar pela porta
  }
  gx(x) { return Math.floor((x - this.x0) / RES); }
  gz(z) { return Math.floor((z - this.z0) / RES); }
  cx(gx) { return this.x0 + (gx + 0.5) * RES; }
  cz(gz) { return this.z0 + (gz + 0.5) * RES; }
  walk(gx, gz) { return gx >= 0 && gz >= 0 && gx < this.w && gz < this.d && this.ok[gz * this.w + gx] === 1; }
  h(gx, gz) { return this.floor[gz * this.w + gx]; }

  // célula caminhável mais perto; ground=true evita os topos das caixas (destinos em cima de um caixote ficam
  // inalcançáveis porque só se sobe 0,45 m, e o A* esgotava-se à procura)
  nearestOk(x, z, ground = false) {
    const good = (gx, gz) => this.walk(gx, gz) && (!ground || this.floor[gz * this.w + gx] < 0.5);
    let gx = this.gx(x), gz = this.gz(z);
    if (good(gx, gz)) return [gx, gz];
    for (let r = 1; r < 12; r++) for (let dz = -r; dz <= r; dz++) for (let dx = -r; dx <= r; dx++) {
      if (Math.abs(dx) !== r && Math.abs(dz) !== r) continue;
      if (good(gx + dx, gz + dz)) return [gx + dx, gz + dz];
    }
    return ground ? this.nearestOk(x, z, false) : null;
  }

  // célula caminhável mais perto com o chão perto da altura y (destinos em cima de alturas: o Gantry do KILN)
  nearestAt(x, z, y) {
    const good = (gx, gz) => this.walk(gx, gz) && Math.abs(this.floor[gz * this.w + gx] - y) < 0.6;
    const gx = this.gx(x), gz = this.gz(z);
    for (let r = 0; r < 12; r++) for (let dz = -r; dz <= r; dz++) for (let dx = -r; dx <= r; dx++) {
      if (Math.abs(dx) !== r && Math.abs(dz) !== r) continue;
      if (good(gx + dx, gz + dz)) return [gx + dx, gz + dz];
    }
    return this.nearestOk(x, z, true);
  }

  // A* (8 vizinhos). Pode subir até 0,45 m e descer até 3 m. Devolve [[x, y, z], ...] alisado.
  // ty: altura do destino (por omissão o chão; > 0,5 m procura uma célula a essa altura)
  path(ax, az, bx, bz, ty = 0) {
    const s = this.nearestOk(ax, az, true), t = ty > 0.5 ? this.nearestAt(bx, bz, ty) : this.nearestOk(bx, bz, true);
    if (!s || !t) return null;
    const W = this.w, N = W * this.d;
    const start = s[1] * W + s[0], goal = t[1] * W + t[0];
    // cache: os bots pedem muitas vezes o mesmo caminho (das mesmas posições de partida para os mesmos sítios, ronda
    // após ronda) e um A* de um lado ao outro do mapa custa 10-40 ms — picos de vários ticks no início das rondas.
    // A chave são as células de partida e de chegada, por isso o resultado é exatamente o mesmo que o A* daria.
    const ck = start * N + goal;
    if (!this.cache) this.cache = new Map();
    const hit = this.cache.get(ck);
    if (hit !== undefined) { this.cache.delete(ck); this.cache.set(ck, hit); return hit && hit.map(q => q.slice()); }
    const res = this._astar(start, goal, t, N);
    this.cache.set(ck, res);
    if (this.cache.size > 512) this.cache.delete(this.cache.keys().next().value);
    return res && res.map(q => q.slice());
  }
  _astar(start, goal, t, N) {
    const W = this.w;
    const g = this.g || (this.g = new Float32Array(N)), from = this.from || (this.from = new Int32Array(N)), seen = this.seen || (this.seen = new Uint32Array(N));
    this.run = (this.run || 0) + 1; const run = this.run;
    // monte binário em arrays tipados (sem trocas por desestruturação: ~5x mais rápido) e A* com peso 1,25
    // (caminhos quase ótimos com muito menos nós expandidos)
    const cap = this.hcap || 0;
    if (cap < N) { this.hn = new Int32Array(N); this.hfv = new Float32Array(N); this.hcap = N; }
    const hn = this.hn, hfv = this.hfv; let hl = 0;
    const push = (n, f) => { let i = hl++; while (i > 0) { const p = (i - 1) >> 1; if (hfv[p] <= f) break; hn[i] = hn[p]; hfv[i] = hfv[p]; i = p; } hn[i] = n; hfv[i] = f; };
    const pop = () => { const top = hn[0]; hl--; if (hl > 0) { const n = hn[hl], f = hfv[hl]; let i = 0; for (;;) { const l = 2 * i + 1; if (l >= hl) break; const r = l + 1; const c = (r < hl && hfv[r] < hfv[l]) ? r : l; if (hfv[c] >= f) break; hn[i] = hn[c]; hfv[i] = hfv[c]; i = c; } hn[i] = n; hfv[i] = f; } return top; };
    const tx = t[0], tz = t[1], WH = 1.25;
    const H = n => { const dx = Math.abs((n % W) - tx), dz = Math.abs(((n / W) | 0) - tz); return WH * (Math.max(dx, dz) + 0.414 * Math.min(dx, dz)); };
    const ok = this.ok, fl = this.floor, D = this.d;
    seen[start] = run; g[start] = 0; from[start] = -1; push(start, H(start));
    const closed = this.closed || (this.closed = new Uint32Array(N));
    let found = false, iter = 0;
    while (hl > 0 && iter++ < 60000) {
      const n = pop();
      if (closed[n] === run) continue;
      closed[n] = run;
      if (n === goal) { found = true; break; }
      const nx = n % W, nz = (n / W) | 0, hnn = fl[n], gn = g[n];
      for (let dz = -1; dz <= 1; dz++) {
        const mz = nz + dz; if (mz < 0 || mz >= D) continue;
        for (let dx = -1; dx <= 1; dx++) {
          if (!dx && !dz) continue;
          const mx = nx + dx; if (mx < 0 || mx >= W) continue;
          const m = mz * W + mx;
          if (ok[m] !== 1 || closed[m] === run) continue;
          if (dx && dz && (ok[nz * W + mx] !== 1 || ok[mz * W + nx] !== 1)) continue;
          const hm = fl[m];
          if (hm - hnn > 0.45 || hnn - hm > 3.0) continue;
          const c = gn + (dx && dz ? 1.414 : 1) + (hnn - hm > 0.5 ? 2 : 0);
          if (seen[m] !== run || c < g[m]) { seen[m] = run; g[m] = c; from[m] = n; push(m, c + H(m)); }
        }
      }
      if (this.drops) for (let q = 0; q < 4; q++) {
        const dx = q === 0 ? 1 : q === 1 ? -1 : 0, dz = q === 2 ? 1 : q === 3 ? -1 : 0;
        const mx = nx + 2 * dx, mz = nz + 2 * dz;
        if (mx < 0 || mz < 0 || mx >= W || mz >= D) continue;
        const m = mz * W + mx, mid = (nz + dz) * W + nx + dx;
        if (ok[m] !== 1 || ok[mid] === 1 || closed[m] === run) continue;
        const hm = fl[m], drop = hnn - hm;
        if (!(drop > 0.5 && drop <= 3.0 && Math.abs(fl[mid] - hm) < 0.2)) continue;
        const c = gn + 2 + 2;
        if (seen[m] !== run || c < g[m]) { seen[m] = run; g[m] = c; from[m] = n; push(m, c + H(m)); }
      }
    }
    if (!found) return null;
    const cells = [];
    for (let n = goal; n !== -1; n = from[n]) cells.push(n);
    cells.reverse();
    // alisar: salta pontos enquanto a linha reta for caminhável
    const out = [];
    let i = 0;
    out.push(this.pt(cells[0]));
    while (i < cells.length - 1) {
      let j = Math.min(cells.length - 1, i + 40);
      while (j > i + 1 && !this.lineOk(cells[i], cells[j])) j--;
      out.push(this.pt(cells[j]));
      i = j;
    }
    return out;
  }
  pt(n) { const gx = n % this.w, gz = (n / this.w) | 0; return [this.cx(gx), this.floor[n], this.cz(gz)]; }
  lineOk(a, b) {
    const W = this.w;
    const ax = a % W, az = (a / W) | 0, bx = b % W, bz = (b / W) | 0;
    const steps = Math.max(Math.abs(bx - ax), Math.abs(bz - az)) * 2;
    let ph = this.floor[a];
    for (let k = 1; k <= steps; k++) {
      const x = ax + (bx - ax) * k / steps, z = az + (bz - az) * k / steps;
      const gx = Math.round(x), gz = Math.round(z);
      if (!this.walk(gx, gz)) return false;
      // folga lateral
      if (!this.walk(Math.floor(x), Math.floor(z)) || !this.walk(Math.ceil(x), Math.ceil(z))) return false;
      const hh = this.floor[gz * W + gx];
      if (hh - ph > 0.45 || ph - hh > 0.45) return false;
      ph = hh;
    }
    return true;
  }
  // ponto aleatório caminhável dentro de um retângulo
  randomIn(rect, rnd = Math.random) {
    for (let k = 0; k < 200; k++) {
      const x = rect[0] + (rect[2] - rect[0]) * rnd(), z = rect[1] + (rect[3] - rect[1]) * rnd();
      if (this.walk(this.gx(x), this.gz(z))) return [x, this.h(this.gx(x), this.gz(z)), z];
    }
    return null;
  }
}
