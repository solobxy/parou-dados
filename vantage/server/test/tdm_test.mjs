// Combate em equipa (TDM): sem spike, quem morre renasce na base ao fim de TDM.respawnS com créditos para comprar,
// cada morte de um inimigo conta para a equipa, acaba aos TDM.kills (ou ao fim do tempo) e o resultado diz o modo.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH, TDM } from '../match.mjs';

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
for (const t of [0, 1]) for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b', bot: true, team: t });
for (const p of m.players.values()) { p.locked = true; p.agent = agents[0].key; }
m.startRound();
ok(m.spike.state === 'none' && m.spike.carrier === 0, 'sem spike');
ok([...m.players.values()].every(p => p.credits === TDM.credits), 'todos com ' + TDM.credits + ' créditos');
m.phase = PH.LIVE; m.phaseEnd = m.sec(TDM.timeS); m.liveSince = m.tick;
for (const p of m.players.values()) p.spawnTick = m.tick;
const [a] = m.team(0), [b] = m.team(1);
const w = weapons.find(x => x && !x.ability);
m.kill(a, b, w, false);
ok(m.score[0] === 1 && m.score[1] === 0, 'morte de inimigo conta para a equipa');
ok(m.phase === PH.LIVE, 'a ronda continua depois de uma morte');
for (let i = 0; i < m.sec0(TDM.respawnS) + 2; i++) m.update();
ok(b.alive && b.hp === 100 && b.st.inv[0] >= 0, 'renasceu com vida cheia e o bot voltou a comprar arma (' + b.alive + ' ' + b.hp + ' ' + b.st.inv + ')');
ok(m.canBuy(b), 'pode comprar logo a seguir a renascer');
for (let i = 0; i < m.sec0(TDM.buyS) + 2; i++) m.update();
ok(!m.canBuy(b), 'compra fecha ao fim de ' + TDM.buyS + ' s');
m.score[0] = TDM.kills - 1;
const b2 = m.team(1).find(q => q.alive);
m.kill(a, b2, w, false);
ok(m.phase === PH.END && m.winner === 0, 'acaba aos ' + TDM.kills + ' e ganha a equipa 0');
for (let i = 0; i < m.sec0(4); i++) m.update();
ok(res && res.mode === 'tdm' && res.winner === 0, 'resultado com modo tdm');
console.log(fails ? 'TDM FALHA' : 'TDM OK');
process.exit(fails ? 1 : 0);
