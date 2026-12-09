// Testes da economia e das regras de ronda: bónus de derrota, regra de «guardar», bónus de plantar,
// ronda decisiva, troca de lados, tempo de compras e o ponto de nascimento livre.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match, PH } from '../match.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const J = f => JSON.parse(fs.readFileSync(path.join(here, '../../game/data', f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json');
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
const map = J(cfg.map), agents = J('agents.json').list;
const E = cfg.economy, R = cfg.rounds;
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

function mk() {
  const world = new World(map);
  const m = new Match({ id: 't', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
  for (const t of [0, 1]) for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b', bot: true, team: t });
  for (const p of m.players.values()) { p.locked = true; p.agent = agents[0].key; }
  m.startRound();
  m.phase = PH.LIVE;
  return m;
}
const team = (m, t) => m.team(t);
const set = (m, c) => { for (const p of m.players.values()) p.credits = c; };

// 1) tempo acaba sem plantar: atacantes vivos guardam (1000), mortos levam bónus de derrota, defensores 3000
{
  const m = mk(); set(m, 0);
  const atk = team(m, m.atk);
  atk[0].alive = false; atk[1].alive = false;
  m.spike.state = 'carried';
  m.endRound(1 - m.atk, 'time');
  ok(atk[0].credits === E.loss[0] && atk[2].credits === E.save, `tempo sem plantar: morto ${atk[0].credits}, vivo ${atk[2].credits} (esperado ${E.loss[0]} / ${E.save})`);
  ok(team(m, 1 - m.atk).every(p => p.credits === E.win), 'defensores ganham ' + E.win);
}
// 2) spike explode: defensores vivos guardam, atacantes ganham 3000 + 300 de plantar
{
  const m = mk(); set(m, 0);
  const def = team(m, 1 - m.atk);
  def[0].alive = false;
  m.spike.state = 'exploded';
  m.endRound(m.atk, 'detonation');
  ok(def[0].credits === E.loss[0] && def[1].credits === E.save, `detonação: defensor morto ${def[0].credits}, vivo ${def[1].credits}`);
  ok(team(m, m.atk).every(p => p.credits === E.win + E.plant), 'atacantes ganham vitória + plantar');
}
// 3) spike desarmada: atacantes vivos levam bónus de derrota normal + plantar (plantaram)
{
  const m = mk(); set(m, 0);
  m.spike.state = 'defused';
  m.endRound(1 - m.atk, 'defuse');
  ok(team(m, m.atk).every(p => p.credits === E.loss[0] + E.plant), `desarme: atacantes ${team(m, m.atk)[0].credits} (esperado ${E.loss[0] + E.plant})`);
}
// 4) sequência de derrotas: 1900, 2400, 2900, 2900; vitória repõe
{
  const m = mk(); const got = [];
  for (let i = 0; i < 4; i++) { set(m, 0); m.phase = PH.LIVE; m.spike.state = 'carried'; for (const p of team(m, m.atk)) p.alive = false; m.endRound(1 - m.atk, 'elimination'); got.push(team(m, m.atk)[0].credits); }
  ok(JSON.stringify(got) === JSON.stringify([1900, 2400, 2900, 2900]), 'bónus de derrota ' + got.join(', '));
  set(m, 0); m.phase = PH.LIVE; m.endRound(m.atk, 'elimination');
  set(m, 0); m.phase = PH.LIVE; for (const p of team(m, m.atk)) p.alive = false; m.endRound(1 - m.atk, 'elimination');
  ok(team(m, m.atk)[0].credits === E.loss[0], 'vitória repõe a sequência');
}
// 5) teto de créditos
{
  const m = mk(); set(m, 8500); m.endRound(m.atk, 'elimination');
  ok(team(m, m.atk)[0].credits === E.max, 'teto ' + E.max);
}
// 6) ronda decisiva: todos com 5000 e compras mais longas
{
  const m = mk(); m.score = [R.toWin - 1, R.toWin - 1]; m.round = R.toWin * 2 - 2; set(m, 123);
  m.startRound();
  ok([...m.players.values()].every(p => p.credits === E.decider), 'decisiva: todos com ' + E.decider);
  ok(m.phaseEnd - m.tick === Math.round(R.buyFirstS * m.T), 'decisiva: compras de ' + R.buyFirstS + ' s');
}
// 7) troca de lados: 800 para todos, compras longas; rondas normais com buyS
{
  const m = mk(); m.round = R.half; set(m, 7000); const atk0 = m.atk;
  m.startRound();
  ok(m.atk === 1 - atk0 && [...m.players.values()].every(p => p.credits === E.start), 'troca de lados repõe ' + E.start);
  ok(m.phaseEnd - m.tick === Math.round(R.buyFirstS * m.T), '1.ª ronda da metade: ' + R.buyFirstS + ' s');
  m.startRound();
  ok(m.phaseEnd - m.tick === Math.round(R.buyS * m.T), 'ronda normal: ' + R.buyS + ' s');
}
// 8) ninguém nasce dentro de caixas
{
  const m = mk(); let bad = 0;
  for (let i = 0; i < 30; i++) { m.startRound(); for (const p of m.players.values()) if (m.world.blocked(p.st.x, p.st.y + 0.01, p.st.z, cfg.move.radius, cfg.move.standH)) bad++; }
  ok(bad === 0, `nascimentos livres (${bad} dentro de caixas em 30 rondas)`);
}

// fase de compras: dispara-se sem fazer dano; na ronda ainda se compra uns segundos dentro da zona; carregadores cheios
{
  const world = new World(map);
  const m = new Match({ id: 't', world, nav: new Nav(world), cfg, weapons, agents, mode: 'unrated', penTable: wj.pen });
  for (const t of [0, 1]) for (let k = 0; k < cfg.match.teamSize; k++) m.addPlayer({ name: 'b', bot: true, team: t });
  for (const p of m.players.values()) { p.locked = true; p.agent = agents[0].key; }
  m.startRound();
  const a = team(m, 0)[0], b = team(m, 1)[0];
  let sent = 0; const pe = m.pushEvent.bind(m); m.pushEvent = (t, f) => { sent++; return pe(t, f); };
  const hp0 = b.hp;
  // tiro na fase de compras, de propósito para cima do inimigo (mesmo que não houvesse barreiras)
  const d = [b.st.x - a.st.x, b.st.y - a.st.y, b.st.z - a.st.z], L = Math.hypot(...d);
  m.resolveShot(a, { wid: a.st.inv[a.st.slot], ox: b.st.x - d[0] / L * 2, oy: b.st.y + 1.4, oz: b.st.z - d[2] / L * 2, dirs: [[d[0] / L, 0, d[2] / L]] }, null, true);
  ok(b.hp === hp0 && sent === 1, `tiro na fase de compras: evento enviado (${sent}) e sem dano (${hp0} → ${b.hp})`);
  ok(m.canBuy(a), 'compra na fase de compras');
  a.st.ammo[1] = 1; a.st.res[1] = 0;
  m.tick++;
  m.phase = PH.LIVE; m.liveSince = m.tick;
  for (const p of m.players.values()) if (p.alive) { const st = p.st; for (const s of [0, 1]) if (st.inv[s] >= 0) { const w = weapons[st.inv[s]]; st.ammo[s] = w.mag; st.res[s] = w.reserve; } }
  if (R.buyGraceS > 0) {
    ok(m.canBuy(a) && m.buyGrace(), `ainda compra no início da ronda (${R.buyGraceS} s de tolerância)`);
    m.tick += Math.round((R.buyGraceS + 0.1) * m.T);
    ok(!m.canBuy(a), 'depois da tolerância já não compra');
  } else ok(!m.canBuy(a), 'como no Valorant: as barreiras caem e o menu de compra fecha');
}


// orbes de ult: segurar USAR em cima durante orbS dá +1 ponto e o orbe desaparece até à ronda seguinte
{
  const m = mk();
  ok((m.orbs || []).length === (map.meta.orbs || []).length && m.orbs.length >= 1, `orbes na ronda: ${(m.orbs || []).length}`);
  const p = team(m, 0)[0], o = m.orbs[0];
  p.st.x = o.x; p.st.z = o.z; p.st.y = o.y; p.st.canUse = false; p.ult = 0;
  const T = Math.round((R.orbS || 1) * m.T);
  for (let k = 0; k < T - 1; k++) m.orbTick(p, { btn: 1 << 30 | 0xffff });
  ok(o.up && p.ult === 0, 'ainda não apanhou antes do tempo');
  m.orbTick(p, { btn: 0xffff });
  ok(!o.up && p.ult === 1, `apanhou o orbe: ult ${p.ult}`);
  const q = team(m, 1)[0]; q.st.x = o.x; q.st.z = o.z; q.st.y = o.y; q.ult = 0;
  for (let k = 0; k < T + 5; k++) m.orbTick(q, { btn: 0xffff });
  ok(q.ult === 0, 'um orbe já apanhado não volta a dar pontos');
  m.startRound();
  ok(m.orbs.every(x => x.up), 'orbes repostos na ronda seguinte');
}

// pedir arma e pagar pelo colega (como no Valorant)
{
  const m = mk(); set(m, 5000); m.phase = PH.BUY;
  const [a, b] = team(m, m.atk);
  for (const p of [a, b]) { const r = m.buyRect(p.team); p.st.x = (r[0] + r[2]) / 2; p.st.z = (r[1] + r[3]) / 2; }
  const ph = weapons.find(w => w && w.key === 'phase');
  ok(m.request(b, 'phase').ok && b.request === 'phase', 'pedido fica no jogador');
  ok(m.econMsg(a).mates.find(q => q.pid === b.pid).request === 'phase', 'colegas veem o pedido');
  ok(!m.buyFor(a, b.pid, 'vanguard').ok, 'não paga arma diferente da pedida');
  const r = m.buyFor(a, b.pid, 'phase');
  ok(r.ok && a.credits === 5000 - ph.cost && b.credits === 5000, `quem paga perde ${ph.cost}, o colega fica igual (${a.credits}/${b.credits})`);
  ok(b.st.inv[ph.slot] === ph.id && b.request === null, 'colega recebe a arma e o pedido acaba');
  ok(!m.buyFor(a, b.pid, 'phase').ok, 'não paga duas vezes');
  ok(m.request(b, null).ok && b.request === null, 'cancelar o pedido');
  set(m, 100); ok(m.request(b, 'phase').ok === false || b.st.inv[ph.slot] === ph.id, 'não pede arma que já tem');
  b.request = 'vanguard'; ok(!m.buyFor(a, b.pid, 'vanguard').ok, 'sem dinheiro não paga');
  m.startRound(); ok(b.request === null, 'pedido limpo na ronda seguinte');
}

// escudos como no Valorant: leve/pesado absorvem 66% de cada tiro; o regenerativo 100% e volta a encher
{
  const m = mk(); m.phase = PH.LIVE;
  const [a, b] = team(m, m.atk); const v = team(m, 1 - m.atk)[0];
  v.armor = 50; v.armorKind = 'heavy'; v.hp = 100;
  m.damage(a, v, 26, 'body', null);
  ok(v.armor === 33 && v.hp === 91, `Classic 26 no escudo pesado: escudo ${v.armor}, vida ${v.hp} (esperado 33/91, como no teste da PC Gamer)`);
  v.armor = 25; v.armorKind = 'regen'; v.regenPool = 50; v.hp = 100;
  m.damage(a, v, 20, 'body', null);
  ok(v.armor === 5 && v.hp === 100, `regenerativo absorve tudo: escudo ${v.armor}, vida ${v.hp}`);
  for (let i = 0; i < Math.round(2 * m.T); i++) { m.tick++; m.regen(v); }
  ok(v.armor === 5, 'não regenera antes do atraso');
  for (let i = 0; i < Math.round(3 * m.T); i++) { m.tick++; m.regen(v); }
  ok(Math.round(v.armor) === 25 && Math.round(v.regenPool) === 30, `regenera da reserva: escudo ${v.armor}, reserva ${v.regenPool}`);
  set(m, 5000); m.phase = PH.BUY; const r = m.buyRect(a.team); a.st.x = (r[0] + r[2]) / 2; a.st.z = (r[1] + r[3]) / 2; a.armor = 0; a.armorKind = null;
  ok(m.buy(a, 'regen').ok && a.credits === 5000 - cfg.player.regenArmorCost && a.armor === 25 && a.regenPool === 50, 'comprar regenerativo: 650, 25 + reserva 50');
  ok(m.buy(a, 'regen').ok && a.credits === 5000 && a.armor === 0 && !a.armorKind, 'vender devolve tudo');
  const e = m.econMsg(a); ok(e.minNext >= 0 && e.minNext <= cfg.economy.max, 'mínimo da próxima ronda no econ: ' + e.minNext);
}
console.log(fails ? `ECONOMIA: ${fails} FALHAS` : 'ECONOMIA OK');
process.exit(fails ? 1 : 0);
