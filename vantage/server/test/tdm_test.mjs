// Combate em equipa (TDM): sem spike, quem morre renasce na base ao fim de TDM.respawnS com créditos para comprar,
// cada morte de um inimigo conta para a equipa, acaba aos TDM.kills (ou ao fim do tempo) e o resultado diz o modo.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH, TDM } from '../match.mjs';
import { BTN } from '../sim.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json');
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const map = J(cfg.map), agents = J('agents.json').list;
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

let res = null;
const world = new World(map);
const m = new Match({ id: 't', world, nav: new Nav(world), cfg, weapons, agents, mode: 'tdm', penTable: wj.pen, onEnd: (_m, r) => { res = r; } });
const human = m.addPlayer({ name: 'h', conn: { json: () => {}, realtime: () => {} }, team: 1 });   // humano: os bots escolhem a arma deles
for (const t of [0, 1]) for (let k = m.team(t).length; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b', bot: true, team: t });
for (const p of m.players.values()) { p.locked = true; p.agent = agents[0].key; }
m.startRound();
ok(m.spike.state === 'none' && m.spike.carrier === 0, 'sem spike');
const key = (p, sl) => (weapons[p.st.inv[sl]] || {}).key;
ok([...m.players.values()].every(p => key(p, 1) === TDM.loadout[0][0] && p.armor > 0), 'fase 1: todos com a carga da fase (' + TDM.loadout[0].join(' + ') + ')');
ok([...m.players.values()].every(p => p.credits <= TDM.caps[0]), 'fase 1: teto de ' + TDM.caps[0] + ' créditos');
m.phase = PH.LIVE; m.phaseEnd = m.sec(TDM.timeS); m.liveSince = m.tick;
for (const p of m.players.values()) p.spawnTick = m.tick;
const [a] = m.team(0), b = m.team(1)[1];
const w = weapons.find(x => x && !x.ability);
m.kill(a, b, w, false);
ok(m.score[0] === 1 && m.score[1] === 0, 'morte de inimigo conta para a equipa');
ok(m.phase === PH.LIVE, 'a ronda continua depois de uma morte');
for (let i = 0; i < m.sec0(TDM.respawnS) + 2; i++) m.update();
ok(b.alive && b.hp === 100 && (b.st.inv[0] >= 0 || b.st.inv[1] >= 0), 'renasceu com vida cheia e arma (' + b.alive + ' ' + b.hp + ' ' + b.st.inv + ')');
ok(!m.buy(b, 'vanguard').ok, 'fase 1: uma espingarda passa do teto');
ok(m.canBuy(b), 'pode comprar logo a seguir a renascer');
for (let i = 0; i < m.sec0(TDM.buyS) + 2; i++) m.update();
ok(!m.canBuy(b), 'compra fecha ao fim de ' + TDM.buyS + ' s');
// o que se compra numa vida volta na seguinte (mesma fase)
const c = human;
c.spawnTick = m.tick; c.st.x = m.buyRect(1)[0] + 0.5; c.st.z = m.buyRect(1)[1] + 0.5;
const rb = m.buy(c, 'verdict');
m.kill(a, c, w, false);
for (let i = 0; i < m.sec0(TDM.respawnS) + 2; i++) m.update();
ok(rb.ok && c.alive && key(c, 1) === 'verdict', 'a escolha da vida anterior volta (' + key(c, 1) + ')');
// fase 2 aos 75 s: quem renasce sobe para a carga da fase 2
m.liveSince = m.tick - m.sec0(TDM.stages[0] + 1);
m.update();
ok(m.tdmStage() === 1, 'passados 75 s: fase 2');
m.kill(a, c, w, false);
for (let i = 0; i < m.sec0(TDM.respawnS) + 2; i++) m.update();
ok(c.alive && key(c, 0) === TDM.loadout[1][0] && c.credits <= TDM.caps[1], 'renasce com a carga da fase 2 (' + key(c, 0) + ')');
// orbes de recuperação: passar por cima cura em 6 s; voltam ao fim de 30 s
ok(m.orbs.length > 0 && m.orbs.every(o => o.heal), 'no TDM os orbes são de recuperação');
const o0 = m.orbs[0];
for (const q of m.players.values()) if (q !== c) { q.alive = false; q.respawnAt = null; }   // ninguém a disparar nem a apanhar
c.hp = 30; c.armor = 0; Object.assign(c.st, { x: o0.x, y: o0.y, z: o0.z });
m.update();
ok(!o0.up && c.healLeft > 0 && c.armor === 25, 'apanha o orbe ao passar: cura a correr e +25 de escudo');
for (let i = 0; i < m.sec0(6.2); i++) m.update();
ok(c.hp >= 99, 'em 6 s a vida volta (' + Math.round(c.hp) + ')');
c.st.x += 6;   // sai de cima do orbe (com escudo a meio voltaria a apanhá-lo)
for (let i = 0; i < m.sec0(30); i++) m.update();
ok(o0.up, 'o orbe volta ao fim de 30 s');
// postos de armas: aparecem no meio dos locais quando o jogo começa; trocar apanha; voltam 45 s depois
const m2 = new Match({ id: 't2', world, nav: new Nav(world), cfg, weapons, agents, mode: 'tdm', penTable: wj.pen });
const h2 = m2.addPlayer({ name: 'h2', conn: { json: () => {}, realtime: () => {} }, team: 0 });
const z2 = m2.addPlayer({ name: 'z2', conn: { json: () => {}, realtime: () => {} }, team: 1 });
for (const p of [h2, z2]) { p.locked = true; p.agent = agents[0].key; }
m2.startRound();
for (let i = 0; i < m2.sec0(120) && m2.phase !== PH.LIVE; i++) m2.update();
m2.update();
ok(m2.spawners.length >= 2 && m2.drops.length === m2.spawners.length, 'postos de armas nos locais (' + m2.spawners.length + ')');
const sd = m2.drops[0];
z2.alive = false; z2.respawnAt = null;
Object.assign(h2.st, { x: sd.x, y: sd.y, z: sd.z });
const hadPrim = h2.st.inv[0];
m2.dropTick(h2, BTN.USE);
ok(h2.st.inv[0] === sd.wid && !m2.drops.includes(sd), 'USAR troca pela arma do posto (' + (weapons[sd.wid] || {}).key + ')');
ok(m2.drops.length === m2.spawners.length - 1, 'a arma antiga não fica no chão no TDM');
h2.st.x += 8;
for (let i = 0; i < m2.sec0(46); i++) m2.update();
ok(m2.drops.length === m2.spawners.length, 'o posto volta a ter arma ao fim de 45 s');
m.score[0] = TDM.kills - 1;
const b2 = m.team(1).find(q => q.alive);
m.kill(a, b2, w, false);
ok(m.phase === PH.END && m.winner === 0, 'acaba aos ' + TDM.kills + ' e ganha a equipa 0');
for (let i = 0; i < m.sec0(4); i++) m.update();
ok(res && res.mode === 'tdm' && res.winner === 0, 'resultado com modo tdm');
console.log(fails ? 'TDM FALHA' : 'TDM OK');
process.exit(fails ? 1 : 0);
