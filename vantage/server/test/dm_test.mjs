// Deathmatch (todos contra todos, como o do Valorant): primeiro a DM.kills ou fim do tempo, todos são inimigos (mesmo
// com o mesmo p.team), abate conta para quem matou, sem imunidade a fogo «amigo», renascer longe dos inimigos com escudo
// pesado e a arma escolhida, armas de graça, sem habilidades, orbe de vida onde se morre e partida só de bots até ao fim.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH, DM } from '../match.mjs';
import { BTN } from '../sim.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json');
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const agents = J('agents.json').list;
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };
const key = (p, sl) => (weapons[p.st.inv[sl]] || {}).key;

// ---------- regras numa partida montada à mão ----------
let res = null;
const world = new World(J(cfg.map));
const m = new Match({ id: 'd', world, nav: new Nav(world), cfg, weapons, agents, mode: 'deathmatch', penTable: wj.pen, onEnd: (_m, r) => { res = r; } });
const sent = [];
const human = m.addPlayer({ name: 'h', conn: { json: o => sent.push(o), realtime: () => {} }, team: 0 });
for (const t of [0, 1]) for (let k = m.team(t).length; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b', bot: true, team: t });
for (const p of m.players.values()) { p.locked = true; p.agent = agents[0].key; }
ok(m.dm && m.info(human).mode === 'deathmatch' && m.info(human).dm === true, 'modo deathmatch no info');
ok(m.players.size === 2 * cfg.match.teamSize, 'até ' + m.players.size + ' jogadores');
m.startRound();
const all = [...m.players.values()];
ok(m.spike.state === 'none', 'sem spike');
ok(all.every(p => p.armor === cfg.player.heavyArmor && p.armorKind === 'heavy'), 'todos com escudo pesado');
ok(all.every(p => key(p, 0) === DM.primary), 'todos com a arma principal por omissão (' + DM.primary + ')');
ok(all.every(p => ['c', 'q', 'e', 'x'].every(s => m.abil.charges(p)[s] === 0) && !p.ab.x.ready), 'sem cargas de habilidades');
let minD = 1e9;
for (const a of all) for (const b of all) if (a !== b) minD = Math.min(minD, Math.hypot(a.st.x - b.st.x, a.st.z - b.st.z));
ok(minD > 6, 'começam espalhados pelo mapa (mais perto: ' + minD.toFixed(1) + ' m)');
const mate = m.team(0).find(q => q !== human);
ok(m.hostile(human, mate) && m.allies(human).length === 0, 'mesmo p.team também é inimigo');
ok(m.econMsg(human).mates.length === 1, 'econ sem colegas');
ok(!m.request(human, 'vanguard').ok, 'não se pede arma a ninguém');
// compras de graça (na contagem inicial)
const c0 = human.credits;
ok(m.buy(human, 'longbow').ok && key(human, 0) === 'longbow' && human.credits === c0, 'armas de graça (Longbow, créditos ' + human.credits + ')');
ok(m.buy(human, 'jackal').ok && key(human, 1) === 'jackal', 'escolhe também a secundária');
ok(!m.buy(human, 'light').ok && !m.buy(human, 'c').ok, 'escudos e habilidades não se compram');
// passa a ao vivo
for (let i = 0; i < m.sec0(DM.startS) + 2 && m.phase !== PH.LIVE; i++) m.update();
ok(m.phase === PH.LIVE, 'contagem de ' + DM.startS + ' s e começa');
// fogo «amigo»: o colega de p.team leva dano de um tiro de verdade
for (const q of all) if (q !== human && q !== mate) { q.alive = false; q.respawnAt = null; }   // ninguém no caminho
const E = cfg.move;
Object.assign(human.st, { x: 0, y: 0, z: 0, duck: 0 });
Object.assign(mate.st, { x: 0, y: 0, z: -6, duck: 0 });
human.hp = 100; mate.hp = 100; mate.armor = 50;
for (let i = 0; i < 70; i++) m.update();   // histórico com as posições novas
Object.assign(human.st, { x: 0, y: 0, z: 0 }); Object.assign(mate.st, { x: 0, y: 0, z: -6 });
mate.hp = 100; mate.armor = 50;
m.update();
const v = weapons.find(w => w.key === 'vanguard');
const eye = 1.5, tgt = [mate.st.x - human.st.x, 1.2 - eye, mate.st.z - human.st.z], L = Math.hypot(...tgt);
const wallT = world.ray(0, eye, 0, tgt[0] / L, tgt[1] / L, tgt[2] / L, L);
m.resolveShot(human, { wid: v.id, ox: 0, oy: eye, oz: 0, dirs: [tgt.map(x => x / L)] }, null);
ok(wallT < L || mate.hp + mate.armor < 150, 'tiro no colega de p.team faz dano (' + mate.hp + ' + ' + mate.armor + (wallT < L ? ', parede no caminho' : '') + ')');
// abate entre dois do mesmo p.team conta para quem matou
const k0 = human.k, d0 = mate.d;
m.kill(human, mate, v, false);
ok(human.k === k0 + 1 && mate.d === d0 + 1 && !mate.alive, 'abate a um do mesmo p.team conta para quem matou');
const orb = m.orbs.find(o => o.once);
ok(orb && orb.heal && Math.hypot(orb.x - mate.deathPos[0], orb.z - mate.deathPos[2]) < 0.1, 'larga um orbe de vida onde morreu');
const kmsg = sent.filter(o => o.t === 'kill').pop();
ok(kmsg && kmsg.k === human.pid && kmsg.v === mate.pid, 'mensagem de abate com o assassino certo');
// renascer: 1,5 s, longe do assassino, escudo pesado, sem habilidades, com a arma que tinha
for (let i = 0; i < m.sec0(DM.respawnS) + 2; i++) m.update();
ok(mate.alive && mate.hp === 100 && mate.armor === 50, 'renasce em ' + DM.respawnS + ' s com vida cheia e escudo pesado');
const dk = Math.hypot(mate.st.x - human.st.x, mate.st.z - human.st.z);
ok(dk > 15, 'renasce longe do inimigo (' + dk.toFixed(1) + ' m)');
ok(mate.st.inv[0] >= 0, 'renasce com arma principal (' + key(mate, 0) + ')');
ok(['c', 'q', 'e', 'x'].every(s => m.abil.charges(mate)[s] === 0), 'renasce sem habilidades');
// habilidades: carregar nos botões não faz nada, e não há pontos de ultimate
const nAb = m.abil.ents.length + m.abil.fx.length;
m.abil.setN(human, 'e', 1);
m.abil.input(human, BTN.AB3 | BTN.ULT, { yaw: 0, pitch: 0, btn: BTN.AB3 });
ok(m.abil.charges(human).e === 1 && (m.abil.ents.length + m.abil.fx.length) === nAb, 'botões de habilidades não fazem nada');
m.abil.setN(human, 'e', 0);
m.abil.addUlt(human, 5);
ok(!(human.ult > 0) && !human.ab.x.ready, 'sem pontos de ultimate');
// orbe: passar por cima cura e some
human.hp = 40; human.armor = 10;
Object.assign(human.st, { x: orb.x, y: orb.y, z: orb.z });
m.update();
ok(!m.orbs.includes(orb) && human.healLeft > 0 && human.armor === 35, 'apanha o orbe: cura a correr, +25 de escudo, e o orbe some (' + [human.alive, human.hp, human.armor, human.healLeft, m.orbs.includes(orb), orb.up, orb.y, human.st.y].join(' ') + ')');
// orbe que ninguém apanha some ao fim de DM.orbS
m.dmOrb([10, 0, 10]);
const o2 = m.orbs[m.orbs.length - 1];
for (let i = 0; i < m.sec0(DM.orbS) + 2; i++) m.update();
ok(!m.orbs.includes(o2), 'o orbe some ao fim de ' + DM.orbS + ' s');
// cair do mapa não dá abate a ninguém
const kk = all.map(p => p.k);
m.kill(null, human, null, false);
ok(all.every((p, i) => p.k === kk[i]), 'morrer sozinho não dá abates');
for (let i = 0; i < m.sec0(DM.respawnS) + 2; i++) m.update();
ok(human.alive && key(human, 0) === 'longbow' && key(human, 1) === 'jackal', 'renasce com a escolha da vida anterior (' + key(human, 0) + ' + ' + key(human, 1) + ')');
ok(m.canBuy(human) && m.buy(human, 'phase').ok && key(human, 0) === 'phase', 'pode trocar de arma logo a seguir a renascer');
for (let i = 0; i < m.sec0(DM.buyS) + 2; i++) m.update();
ok(!m.canBuy(human), 'a escolha fecha ao fim de ' + DM.buyS + ' s');
// primeiro a DM.kills ganha
const lead = m.team(1)[0];
lead.alive = true; lead.k = DM.kills - 1;
const vic = [...m.players.values()].find(q => q !== lead && q.alive);
m.kill(lead, vic, v, false);
ok(m.phase === PH.END && m.dmFirst === lead.pid && m.winner === -1, 'acaba aos ' + DM.kills + ' abates e o 1.º é quem lá chegou');
const rmsg = sent.filter(o => o.t === 'round').pop();
ok(rmsg && rmsg.dm && rmsg.dm.first === lead.pid && rmsg.dm.order.length === m.players.size, 'mensagem de fim com a ordem');
for (let i = 0; i < m.sec0(4); i++) m.update();
ok(res && res.mode === 'deathmatch' && res.dm && res.first === lead.pid, 'resultado com modo deathmatch');
const places = res ? res.players.map(r => r.place).sort((a, b) => a - b) : [];
ok(places.join(',') === Array.from({ length: m.players.size }, (_, i) => i + 1).join(','), 'lugares 1.º a ' + m.players.size + '.º');
ok(res && res.players.find(r => r.pid === lead.pid).place === 1, 'quem ganhou fica em 1.º');

// ---------- partida só de bots até ao fim ----------
for (const mapf of ['map_lumen.json', 'map_kiln.json', 'map_lota.json']) {
  let r2 = null;
  const w2 = new World(J(mapf));
  const m2 = new Match({ id: 'd2', world: w2, nav: new Nav(w2), cfg, weapons, agents, mode: 'deathmatch', penTable: wj.pen, onEnd: (_m, r) => { r2 = r; } });
  for (let i = 0; i < 10; i++) m2.addPlayer({ name: 'B' + i, bot: true, team: i % 2 });
  let sameTeamKills = 0, abil = 0;
  const kill0 = m2.kill.bind(m2);
  m2.kill = (a, vv, w, hs) => { if (a && a !== vv && a.team === vv.team) sameTeamKills++; if (w && w.ability) abil++; return kill0(a, vv, w, hs); };
  const t0 = Date.now();
  let ticks = 0;
  while (!r2 && ticks < cfg.tick * 60 * 12) { m2.update(); ticks++; }
  const top = r2 ? Math.max(...r2.players.map(p => p.k)) : 0;
  const total = r2 ? r2.players.reduce((a, p) => a + p.k, 0) : 0;
  console.log(`   ${mapf}: ${(ticks / cfg.tick / 60).toFixed(1)} min de jogo em ${((Date.now() - t0) / 1000).toFixed(1)} s; abates ${total}, melhor ${top}, entre o mesmo p.team ${sameTeamKills}`);
  if (r2) console.log('   ' + r2.players.slice().sort((a, b) => a.place - b.place).map(p => `${p.place}.º ${p.name} ${p.k}/${p.d}`).join('  '));
  ok(!!r2 && r2.mode === 'deathmatch', mapf + ': partida só de bots chega ao fim');
  ok(top >= DM.kills || ticks >= cfg.tick * DM.timeS, mapf + ': acaba aos ' + DM.kills + ' ou pelo tempo');
  ok(sameTeamKills > 0, mapf + ': bots matam-se mesmo com o mesmo p.team (' + sameTeamKills + ')');
  ok(abil === 0, mapf + ': ninguém usou habilidades');
}
console.log(fails ? 'DM FALHA' : 'DM OK');
process.exit(fails ? 1 : 0);
