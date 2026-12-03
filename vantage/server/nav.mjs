// VANTAGE - grelha de navegação (0,5 m) para os bots: alturas do chão, A* e caminhos alisados.
const RES = 0.5;

export class Nav {
  constructor(world) {
    const [x0, z0, x1, z1] = world.map.meta.bounds;
    this.x0 = x0; this.z0 = z0;
    this.w = Math.round((x1 - x0) / RES); this.d = Math.round((z1 - z0) / RES);
    const N = this.w * this.d;
    this.floor = new Float32Array(N).fill(NaN);
    const b = world.b;
    for (let gz = 0; gz < this.d; gz++) for (let gx = 0; gx < this.w; gx++) {
      const x = x0 + (gx + 0.5) * RES, z = z0 + (gz + 0.5) * RES;
      let top = -Infinity;
      for (const i of world.near(x, z, x, z)) {
        const o = i * 6;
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
  gx(x) { return Math.floor((x - this.x0) / RES); }
  gz(z) { return Math.floor((z - this.z0) / RES); }
  cx(gx) { return this.x0 + (gx + 0.5) * RES; }
  cz(gz) { return this.z0 + (gz + 0.5) * RES; }
  walk(gx, gz) { return gx >= 0 && gz >= 0 && gx < this.w && gz < this.d && this.ok[gz * this.w + gx] === 1; }
  h(gx, gz) { return this.floor[gz * this.w + gx]; }

  nearestOk(x, z) {
    let gx = this.gx(x), gz = this.gz(z);
    if (this.walk(gx, gz)) return [gx, gz];
    for (let r = 1; r < 12; r++) for (let dz = -r; dz <= r; dz++) for (let dx = -r; dx <= r; dx++) {
      if (Math.abs(dx) !== r && Math.abs(dz) !== r) continue;
      if (this.walk(gx + dx, gz + dz)) return [gx + dx, gz + dz];
    }
    return null;
  }

  // A* (8 vizinhos). Pode subir até 0,45 m e descer até 3 m. Devolve [[x, y, z], ...] alisado.
  path(ax, az, bx, bz) {
    const s = this.nearestOk(ax, az), t = this.nearestOk(bx, bz);
    if (!s || !t) return null;
    const W = this.w, N = W * this.d;
    const start = s[1] * W + s[0], goal = t[1] * W + t[0];
    const g = this.g || (this.g = new Float32Array(N)), from = this.from || (this.from = new Int32Array(N)), seen = this.seen || (this.seen = new Uint32Array(N));
    this.run = (this.run || 0) + 1; const run = this.run;
    const heap = [], hf = [];
    const push = (n, f) => { heap.push(n); hf.push(f); let i = heap.length - 1; while (i > 0) { const p = (i - 1) >> 1; if (hf[p] <= hf[i]) break; [heap[p], heap[i]] = [heap[i], heap[p]]; [hf[p], hf[i]] = [hf[i], hf[p]]; i = p; } };
    const pop = () => { const top = heap[0]; const ln = heap.pop(), lf = hf.pop(); if (heap.length) { heap[0] = ln; hf[0] = lf; let i = 0; for (;;) { const l = 2 * i + 1, r = l + 1; let m = i; if (l < heap.length && hf[l] < hf[m]) m = l; if (r < heap.length && hf[r] < hf[m]) m = r; if (m === i) break; [heap[m], heap[i]] = [heap[i], heap[m]]; [hf[m], hf[i]] = [hf[i], hf[m]]; i = m; } } return top; };
    const H = n => { const dx = Math.abs((n % W) - t[0]), dz = Math.abs(((n / W) | 0) - t[1]); return Math.max(dx, dz) + 0.414 * Math.min(dx, dz); };
    seen[start] = run; g[start] = 0; from[start] = -1; push(start, H(start));
    const closed = this.closed || (this.closed = new Uint32Array(N));
    let found = false, iter = 0;
    while (heap.length && iter++ < 60000) {
      const n = pop();
      if (closed[n] === run) continue;
      closed[n] = run;
      if (n === goal) { found = true; break; }
      const nx = n % W, nz = (n / W) | 0, hn = this.floor[n];
      for (let dz = -1; dz <= 1; dz++) for (let dx = -1; dx <= 1; dx++) {
        if (!dx && !dz) continue;
        const mx = nx + dx, mz = nz + dz;
        if (!this.walk(mx, mz)) continue;
        if (dx && dz && (!this.walk(nx + dx, nz) || !this.walk(nx, nz + dz))) continue;
        const m = mz * W + mx, hm = this.floor[m];
        if (hm - hn > 0.45 || hn - hm > 3.0) continue;
        const c = g[n] + (dx && dz ? 1.414 : 1) + (hn - hm > 0.5 ? 2 : 0);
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
