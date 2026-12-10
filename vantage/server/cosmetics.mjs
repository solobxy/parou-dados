// VANTAGE - acessórios (como no Valorant): sprays e gun buddies.
// Dados em game/data/cosmetics.json (o cliente lê o mesmo ficheiro). Ids no perfil: "spray:<id>" e "buddy:<id>".
//  - sprays: roda de 4 lugares (p.sprays), 1 por ronda por omissão; o servidor escolhe o sítio (raio a partir dos olhos)
//    e manda a todos; quem entra a meio da ronda recebe os que já estão (info da partida)
//  - buddies: um por arma (p.buddies = { arma: id }); a mesma buddy pode ir em várias armas
import fs from 'node:fs';

export const COS = JSON.parse(fs.readFileSync(new URL('../game/data/cosmetics.json', import.meta.url), 'utf8'));
const WEAPONS = JSON.parse(fs.readFileSync(new URL('../game/data/weapons.json', import.meta.url), 'utf8')).list;
export const SPRAY = COS.spray;
const SPRAYS = new Map(COS.sprays.map(s => [s.id, s]));
const BUDDIES = new Map(COS.buddies.map(b => [b.id, b]));
// armas que levam buddy: todas menos a faca (no Valorant as facas não têm)
export const BUDDY_WEAPONS = new Set(WEAPONS.filter(w => w && w.cls && w.cls !== 'melee' && !w.ability).map(w => w.key));

export function sprayDef(id) { return typeof id === 'string' ? SPRAYS.get(id) || null : null; }
export function buddyDef(id) { return typeof id === 'string' ? BUDDIES.get(id) || null : null; }
// "spray:x" / "buddy:x" -> { kind, id, def }
export function parseCos(full) {
  if (typeof full !== 'string') return null;
  const i = full.indexOf(':');
  if (i < 0) return null;
  const kind = full.slice(0, i), id = full.slice(i + 1);
  const def = kind === 'spray' ? sprayDef(id) : kind === 'buddy' ? buddyDef(id) : null;
  return def ? { kind, id, def } : null;
}
export const FREE_SPRAYS = COS.sprays.filter(s => s.free).map(s => s.id);
export const FREE_BUDDIES = COS.buddies.filter(b => b.free).map(b => b.id);
export function allCos() { return [...COS.sprays.map(s => 'spray:' + s.id), ...COS.buddies.map(b => 'buddy:' + b.id)]; }

// roda de sprays por omissão: os grátis nos primeiros lugares
export function defaultWheel() {
  const w = Array(SPRAY.slots).fill('');
  FREE_SPRAYS.slice(0, SPRAY.slots).forEach((id, i) => { w[i] = id; });
  return w;
}

// ---------------- sítio de um spray ----------------
// Raio dos olhos na direção da mira até SPRAY.range contra as caixas fixas do mapa (paredes, chão, tetos; não as paredes
// de habilidades nem as portas, que mexem). O quadrado do spray (lado SPRAY.size) tem de ficar todo encostado a uma
// superfície: tenta onde se apontou; se um canto ficar no ar, encosta-o dentro da face da caixa atingida (e encolhe se a
// face for mais pequena). Paredes: o desenho fica direito (cima = cima). Chão/teto: o cima do desenho aponta para onde o
// jogador olha. Devolve { ok, x, y, z, n:[...], u:[...], s } ou { ok:false, why }.
export function placeSpray(world, eye, dir, yaw, opt = SPRAY) {
  const range = opt.range ?? 5, size = opt.size ?? 1, minSize = opt.minSize ?? 0.4;
  const t = world.ray(eye[0], eye[1], eye[2], dir[0], dir[1], dir[2], range);
  if (t === Infinity) return { ok: false, why: 'Get closer to a wall' };
  const bi = world.hitBox, axis = world.hitAxis;
  if (bi < 0 || bi >= world.ns) return { ok: false, why: "Can't spray there" };
  const n = [0, 0, 0]; n[axis] = dir[axis] > 0 ? -1 : 1;
  const h = [eye[0] + dir[0] * t, eye[1] + dir[1] * t, eye[2] + dir[2] * t];
  h[axis] = n[axis] > 0 ? world.b[bi * 6 + 3 + axis] : world.b[bi * 6 + axis];   // em cima da face (sem erro de arredondamento)
  // eixos do desenho: u (cima) e r (direita), no plano da face
  let u;
  if (axis === 1) { u = [-Math.sin(yaw), 0, -Math.cos(yaw)]; if (n[1] < 0) u = [-u[0], 0, -u[2]]; }
  else u = [0, 1, 0];
  const r = cross(u, n);
  // o quadrado assenta numa superfície em todos os cantos e meios das arestas?
  const backed = (c, s) => {
    for (const [a, b] of [[-1, -1], [1, -1], [-1, 1], [1, 1], [0, -1], [0, 1], [-1, 0], [1, 0]]) {
      const q = [0, 1, 2].map(k => c[k] + (r[k] * a + u[k] * b) * s * 0.48 + n[k] * 0.05);
      if (world.blocked(q[0], q[1] - 0.001, q[2], 0.001, 0.002)) return false;   // canto dentro de outra parede
      const d = world.ray(q[0], q[1], q[2], -n[0], -n[1], -n[2], 0.1);
      if (d === Infinity || world.hitBox >= world.ns) return false;
    }
    return true;
  };
  if (backed(h, size)) return done(h, n, u, size);
  // encostar dentro da face da caixa atingida (os 2 eixos da face)
  const o = bi * 6, c = h.slice();
  let s = size;
  for (let k = 0; k < 3; k++) if (k !== axis) s = Math.min(s, world.b[o + 3 + k] - world.b[o + k]);
  if (s < minSize) return { ok: false, why: 'Not enough room here' };
  for (let k = 0; k < 3; k++) {
    if (k === axis) continue;
    const lo = world.b[o + k] + s / 2, hi = world.b[o + 3 + k] - s / 2;
    c[k] = lo > hi ? (world.b[o + k] + world.b[o + 3 + k]) / 2 : Math.min(hi, Math.max(lo, c[k]));
  }
  if (!backed(c, s)) return { ok: false, why: 'Not enough room here' };
  return done(c, n, u, s);
}
function cross(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
function done(c, n, u, s) {
  const r3 = v => Math.round(v * 1000) / 1000;
  return { ok: true, x: r3(c[0]), y: r3(c[1]), z: r3(c[2]), n: n.slice(), u: u.map(r3), s: r3(s) };
}
// direção da mira (a mesma conta da simulação dos tiros)
export function aimDir(yaw, pitch) {
  const cp = Math.cos(pitch);
  return [-Math.sin(yaw) * cp, Math.sin(pitch), -Math.cos(yaw) * cp];
}

// ---------------- o que a partida usa ----------------
// sprays equipados (só os que tem); buddies por arma (só as que tem e em armas que as levam)
export function sprayLoadout(p) {
  const owned = ownedSet(p);
  const w = Array.isArray(p && p.sprays) ? p.sprays : defaultWheel();
  return w.slice(0, SPRAY.slots).map(id => (sprayDef(id) && owned.has('spray:' + id) ? id : ''));
}
export function buddyLoadout(p) {
  const out = {};
  if (!p || !p.buddies || typeof p.buddies !== 'object') return out;
  const owned = ownedSet(p);
  for (const [w, id] of Object.entries(p.buddies)) if (BUDDY_WEAPONS.has(w) && buddyDef(id) && owned.has('buddy:' + id)) out[w] = id;
  return out;
}
export function ownedSet(p) {
  const s = new Set([...FREE_SPRAYS.map(id => 'spray:' + id), ...FREE_BUDDIES.map(id => 'buddy:' + id)]);
  if (p && Array.isArray(p.cos)) for (const id of p.cos) if (parseCos(id)) s.add(id);
  return s;
}
