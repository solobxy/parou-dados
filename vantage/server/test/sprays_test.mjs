// Sprays (como no Valorant): roda de 4 lugares, sprays grátis para todos, comprar com Prism, sítio escolhido pelo
// servidor (parede/chão até 5 m, quadrado todo encostado a uma superfície), 1 por ronda, a todos os jogadores,
// quem entra a meio recebe os que já estão, limpos no início da ronda; os bots também deixam alguns.
// Uso: node test/sprays_test.mjs
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';
import { Profiles } from '../profiles.mjs';
import { COS, SPRAY, placeSpray, aimDir, sprayLoadout, defaultWheel } from '../cosmetics.mjs';
import { eyeH } from '../sim.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), skins = J('skins.json');
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const agents = J('agents.json').list;
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

// ---------- dados ----------
ok(COS.sprays.length >= 12, 'pelo menos 12 sprays: ' + COS.sprays.length);
ok(new Set(COS.sprays.map(s => s.id)).size === COS.sprays.length, 'ids dos sprays sem repetidos');
ok(COS.sprays.filter(s => s.free).length >= 2, 'pelo menos 2 sprays grátis');
ok(COS.sprays.every(s => s.free || s.pass || s.price > 0), 'sprays pagos têm preço (os do passe não se vendem)');
ok(COS.sprays.every(s => fs.existsSync(path.join(here, '../../game/assets/cosmetics/sprays', s.id + '.png'))), 'cada spray tem a sua imagem (assets/cosmetics/sprays)');
ok(SPRAY.perRound === 1 && SPRAY.range === 5 && SPRAY.slots === 4, 'regras: 1 por ronda, 5 m, roda de 4');

// ---------- sítio (placeSpray) ----------
const map = J(cfg.map);
const world = new World(map);
// procura uma parede: caixa alta, face +x larga, com 2 m livres à frente à altura dos olhos
let wall = null;
for (let i = 0; i < world.ns && !wall; i++) {
  const o = i * 6, b = world.b;
  if (b[o + 4] - b[o + 1] < 2.5 || b[o + 5] - b[o + 2] < 3) continue;
  const eye = [b[o + 3] + 2, b[o + 1] + 1.5, (b[o + 2] + b[o + 5]) / 2];
  const t = world.ray(eye[0], eye[1], eye[2], -1, 0, 0, 5);
  if (t > 1.9 && t < 2.1 && world.hitBox === i && !world.blocked(eye[0], eye[1] - 1.5, eye[2], 0.3, 1.8)) wall = { i, eye };
}
ok(!!wall, 'encontrou uma parede no mapa para testar');
if (wall) {
  const r = placeSpray(world, wall.eye, [-1, 0, 0], Math.PI / 2);
  ok(r.ok && r.n[0] === 1 && r.n[1] === 0 && r.u[1] === 1, 'parede: normal +x, desenho direito ' + JSON.stringify(r));
  ok(r.ok && Math.abs(r.x - world.b[wall.i * 6 + 3]) < 1e-6 && Math.abs(r.s - SPRAY.size) < 1e-6, 'parede: em cima da face e do tamanho todo');
  const far = placeSpray(world, [wall.eye[0] + 4, wall.eye[1], wall.eye[2]], [-1, 0, 0], Math.PI / 2);
  ok(!far.ok && /closer/i.test(far.why), 'a 6 m não dá: ' + far.why);
  // a apontar quase à aresta: o quadrado encosta-se para dentro da face (nunca fica a meio no ar)
  const o = wall.i * 6, b = world.b;
  const edgeEye = [b[o + 3] + 2, b[o + 1] + 1.5, b[o + 5] - 0.05];
  const e = placeSpray(world, edgeEye, [-1, 0, 0], Math.PI / 2);
  if (e.ok) ok(e.z + e.s / 2 <= b[o + 5] + 0.02 || e.z === edgeEye[2], 'perto da aresta: dentro da face (z ' + e.z + ' lado ' + e.s + ' fim ' + b[o + 5] + ')');
  else ok(/room/i.test(e.why), 'perto da aresta: recusa por falta de espaço');
}
// chão: a olhar para baixo, o cima do desenho aponta para onde o jogador olha
{
  const sp = map.meta.spawns.atk[0];
  const eye = [sp[0], sp[1] + 1.62, sp[2]];
  const yaw = 0.7;
  const r = placeSpray(world, eye, [0, -1, 0], yaw);
  ok(r.ok && r.n[1] === 1, 'chão: normal para cima ' + JSON.stringify(r));
  ok(r.ok && Math.abs(r.u[0] + Math.sin(yaw)) < 0.01 && Math.abs(r.u[2] + Math.cos(yaw)) < 0.01, 'chão: cima do desenho para a frente do jogador');
  const sky = placeSpray(world, eye, [0, 1, 0], yaw);
  ok(!sky.ok, 'céu aberto / teto longe: recusa (' + (sky.why || 'ok?') + ')');
}

// ---------- perfis: roda, compra e equipar ----------
const pr = new Profiles(fs.mkdtempSync(path.join(os.tmpdir(), 'sprays-')), skins);
const p = pr.get('c'.repeat(32));
const pub = pr.pub(p);
ok(JSON.stringify(pub.sprays) === JSON.stringify(defaultWheel()) && pub.sprays.filter(Boolean).length >= 2, 'perfil novo: sprays grátis na roda ' + pub.sprays);
ok(COS.sprays.filter(s => s.free).every(s => pub.cos.includes('spray:' + s.id)), 'perfil novo: tem os grátis');
const paid = COS.sprays.find(s => !s.free);
ok(!pr.equipSpray(p, 2, paid.id).ok, 'equipar spray que não tem: recusa');
ok(pr.buyCosmetic(p, 'spray:' + COS.sprays[0].id).ok === false, 'comprar um grátis: recusa');
ok(pr.buyCosmetic(p, 'spray:nada').ok === false && pr.buyCosmetic(p, 'skin:x').ok === false && pr.buyCosmetic(p, 42).ok === false, 'ids desconhecidos: recusa');
const prism0 = p.prism;
const b1 = pr.buyCosmetic(p, 'spray:' + paid.id);
ok(b1.ok && p.prism === prism0 - paid.price, 'comprar spray: paga ' + paid.price + ' Prism');
ok(!pr.buyCosmetic(p, 'spray:' + paid.id).ok, 'comprar outra vez: recusa');
ok(pr.equipSpray(p, 2, paid.id).ok && p.sprays[2] === paid.id, 'equipar no lugar 3');
ok(pr.equipSpray(p, 0, paid.id).ok && p.sprays[0] === paid.id && p.sprays[2] === defaultWheel()[0], 'mesmo spray noutro lugar: os dois trocam ' + p.sprays);
ok(pr.equipSpray(p, 0, '').ok && p.sprays[0] === '', 'tirar do lugar');
ok(!pr.equipSpray(p, 4, paid.id).ok && !pr.equipSpray(p, -1, paid.id).ok && !pr.equipSpray(p, 1.5, paid.id).ok, 'lugar fora da roda: recusa');
p.prism = 10;
const other = COS.sprays.filter(s => !s.free)[1];
ok(pr.buyCosmetic(p, 'spray:' + other.id).why === 'Not enough Prism', 'sem Prism: recusa');
p.sprays[3] = other.id;   // perfil adulterado no disco
ok(sprayLoadout(p)[3] === '', 'a partida só leva sprays que o jogador tem');
pr.get('c'.repeat(32));
ok(p.sprays[3] === '', 'ao carregar, o perfil limpa sprays que não tem');
{ const t = pr.get('d'.repeat(32)); pr.setName(t, 'dinis'); ok(COS.sprays.every(s => pr.pub(t).cos.includes('spray:' + s.id)), 'conta de teste: todos os sprays'); }

// ---------- na partida ----------
function mk(mode = 'unrated') {
  const w = new World(map);
  const m = new Match({ id: 't', world: w, nav: new Nav(w), cfg, weapons, agents, mode, penTable: wj.pen });
  for (const t of [0, 1]) for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b', bot: true, team: t });
  for (const q of m.players.values()) { q.locked = true; q.agent = agents[0].key; }
  const got = [];
  for (const q of m.team(0).slice(0, 2)) { q.conn = { json: x => got.push([q.pid, x]), realtime() {} }; q.bot = null; }
  for (const q of m.players.values()) q.botSprayAt = -1;
  m.startRound();
  for (const q of m.players.values()) q.botSprayAt = -1;
  m.got = got;
  return m;
}
if (wall) {
  const m = mk();
  const a = m.team(0)[0], b = m.team(0)[1];
  const put = q => { q.st.x = wall.eye[0]; q.st.z = wall.eye[2]; q.st.y = wall.eye[1] - eyeH(q.st, cfg.move); q.yaw = Math.PI / 2; q.pitch = 0; };
  put(a);
  ok(m.phase === PH.BUY, 'fase de compras');
  m.got.length = 0;
  const r = m.spray(a, 0);
  const seen = m.got.filter(([, x]) => x.t === 'spray' && x.ok);
  ok(r.ok && seen.length === 2 && seen.every(([, x]) => x.pid === a.pid && x.id === a.sprayIds[0]), 'spray chega aos 2 humanos (o próprio e o colega)');
  ok(seen.length && Math.abs(seen[0][1].x - world.b[wall.i * 6 + 3]) < 1e-6, 'no sítio da parede');
  const again = m.spray(a, 1);
  ok(!again.ok && /left this round/.test(again.why), '2.º spray na mesma ronda: ' + again.why);
  ok(m.info(b).sprays.length === 1 && m.info(b).sprays[0].pid === a.pid, 'quem entra a meio recebe os sprays da ronda (info)');
  put(b);
  ok(!m.spray(b, 3).ok, 'lugar vazio da roda: recusa');
  ok(!m.spray(b, 9).ok && !m.spray(b, -1).ok, 'lugar fora da roda: recusa');
  b.alive = false;
  ok(!m.spray(b, 0).ok, 'morto: recusa');
  b.alive = true;
  ok(m.spray(b, 1).ok && m.sprays.length === 2, 'o colega também pode (1 dele)');
  // ronda nova: limpa (mensagem a todos) e volta a poder
  m.got.length = 0;
  m.phase = PH.END; m.startRound();
  for (const q of m.players.values()) q.botSprayAt = -1;
  ok(m.sprays.length === 0 && m.got.some(([, x]) => x.t === 'sprays' && x.list.length === 0), 'ronda nova: sprays limpos e avisados');
  put(a);
  ok(m.spray(a, 0).ok, 'ronda nova: pode outra vez');
  // intervalo entre sprays (com mais de 1 por ronda)
  const keep = SPRAY.perRound; SPRAY.perRound = 3;
  const w2 = m.spray(a, 0);
  ok(!w2.ok && /moment/.test(w2.why), 'intervalo de ' + SPRAY.cooldownS + ' s: ' + w2.why);
  m.tick += Math.ceil(SPRAY.cooldownS * m.T) + 1;
  ok(m.spray(a, 0).ok, 'depois do intervalo: pode');
  SPRAY.perRound = keep;
  // mira do cliente: é a que conta (o raio parte dos olhos que o servidor tem)
  {
    const keep = SPRAY.perRound; SPRAY.perRound = 9;
    const face = world.b[wall.i * 6 + 3];
    a.sprayN = 0; m.tick += 1000; put(a); a.yaw = Math.PI / 2 + 0.3;
    const r1 = m.spray(a, 0, null, { yaw: Math.PI / 2, pitch: 0 });
    ok(r1.ok && Math.abs(m.sprays[m.sprays.length - 1].z - wall.eye[2]) < 0.02, 'mira do cliente: usada (spray em frente)');
    m.tick += 1000; a.yaw = Math.PI / 2 + 2.5;
    ok(m.spray(a, 0, null, { yaw: Math.PI / 2, pitch: 0 }).ok && Math.abs(m.sprays[m.sprays.length - 1].x - face) < 1e-6, 'mira do cliente mesmo longe da do servidor: usada');
    m.tick += 1000;
    const n0 = m.sprays.length;
    const r3 = m.spray(a, 0, null, { yaw: NaN, pitch: 0 });
    ok(!r3.ok || m.sprays.length === n0 + 1 && Math.abs(m.sprays[n0].x - face) > 0.01, 'mira do cliente inválida: fica a do servidor (de costas para a parede)');
    SPRAY.perRound = keep; a.yaw = Math.PI / 2;
  }
  // longe da parede
  a.sprayN = 0; m.tick += 1000;
  a.st.x += 5;
  const far = m.spray(a, 0);
  ok(!far.ok && /closer/i.test(far.why), 'longe: ' + far.why);
  // fora de jogo (escolha de agente)
  m.phase = PH.SELECT; a.st.x -= 5;
  ok(!m.spray(a, 0).ok, 'fora das rondas: recusa');
}
// os bots deixam sprays na fase de compras (com probabilidade 1 para o teste)
{
  const keep = SPRAY.botChance; SPRAY.botChance = 1;
  const m = mk();
  m.phase = PH.END; m.startRound();
  const planned = [...m.players.values()].filter(q => q.botSprayAt > 0).length;
  for (let k = 0; k < 6 * m.T && m.phase === PH.BUY; k++) m.update();
  ok(planned >= 8 && m.sprays.length >= 1, 'bots: ' + planned + ' marcados, ' + m.sprays.length + ' sprays na fase de compras');
  ok(m.sprays.every(s => m.players.get(s.pid).isBot), 'sprays dos bots são dos bots');
  SPRAY.botChance = keep;
}
// TDM: um spray por vida
if (wall) {
  const m = mk('tdm');
  const a = m.team(0)[0];
  a.st.x = wall.eye[0]; a.st.z = wall.eye[2]; a.st.y = wall.eye[1] - eyeH(a.st, cfg.move); a.yaw = Math.PI / 2; a.pitch = 0;
  ok(m.spray(a, 0).ok, 'TDM: spray');
  const r2 = m.spray(a, 0);
  ok(!r2.ok && /life/.test(r2.why), 'TDM: 2.º na mesma vida recusa');
  m.phase = PH.LIVE; m.tdmRespawn(a);
  ok(a.sprayN === 0, 'TDM: renascer dá outro');
}

console.log(fails ? `\n${fails} FALHA(S)` : '\nSPRAYS OK');
process.exit(fails ? 1 : 0);
