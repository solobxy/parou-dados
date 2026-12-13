// Escala dos mapas (tools/map_scale.py): converte posições da planta original (as dos geradores) para o mapa
// encolhido, pelas colunas e filas que foram tiradas (meta.scale). Sem meta.scale devolve tudo tal e qual.
const RES = 0.5;

export function mapScale(meta) {
  const s = meta.scale;
  if (!s || typeof s !== 'object') return { X: v => v, Z: v => v, P: (x, z) => [x, z], D: d => d, k: 1 };
  const [X0, Z0, X1, Z1] = s.from, [nX0, nZ0] = meta.bounds;
  const lines = (n, cut) => { const c = new Set(cut), o = [0]; for (let k = 0; k < n; k++) o.push(o[k] + (c.has(k) ? 0 : 1)); return { o, c }; };
  const lx = lines(Math.round((X1 - X0) / RES), s.cutX), lz = lines(Math.round((Z1 - Z0) / RES), s.cutZ);
  const conv = (v, a0, L, n0) => {
    const g = (v - a0) / RES, k = Math.floor(g + 1e-9), n = L.o.length - 1;
    if (k < 0) return n0 + g * RES;
    if (k >= n) return n0 + (L.o[n] + g - n) * RES;
    return n0 + (L.o[k] + (L.c.has(k) ? 0 : g - k)) * RES;
  };
  const X = v => conv(v, X0, lx, nX0), Z = v => conv(v, Z0, lz, nZ0);
  const k = (s.x + s.z) / 2;
  // P: ponto; D: distância ou comprimento de caminho (escala média)
  return { X, Z, P: (x, z) => [X(x), Z(z)], D: d => d * k, k };
}
