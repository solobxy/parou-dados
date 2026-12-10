// Passe de temporada (como o do Valorant, só o trilho grátis) e missões semanais: contas dos escalões, prémios dados
// ao chegar ao escalão (cartões, títulos, sprays, buddies, moedas, skins), a Prática e fora da temporada não contam,
// missões semanais determinísticas e contadas como os diários, exclusivos do passe fora da loja, perfis antigos.
// Uso: node test/pass_test.mjs
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { Profiles, weeklyPick, weekOf, WEEKLY_POOL, WEEKLY_N, DAILY_POOL, matchIdentity } from '../profiles.mjs';
import { SEASON, TIER_MAX, tierCost, tierTotal, tierOf, tierProgress, seasonActive, checkSeason } from '../season.mjs';
import { COS, ownedSet } from '../cosmetics.mjs';

let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };
const here = path.dirname(new URL(import.meta.url).pathname);
const GAME = path.join(here, '../../game');
const skins = JSON.parse(fs.readFileSync(path.join(GAME, 'data/skins.json'), 'utf8'));
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'pass'));
const P = new Profiles(dir, skins);
const TS = Date.parse('2026-12-14T12:00:00Z');   // segunda-feira, dentro da temporada
const row = (o = {}) => ({ k: 0, d: 0, a: 0, hs: 0, bodyHits: 0, legs: 0, dmg: 0, acs: 0, agent: 'kairo', fb: 0, plants: 0, defuses: 0, ...o });

// ---------- dados da temporada ----------
ok(TIER_MAX === 30 && SEASON.tiers.length === 30, '30 escalões');
const bad = checkSeason(skins);
ok(bad.length === 0, 'cada prémio aponta para algo que existe' + (bad.length ? ': ' + bad.join('; ') : ''));
const kinds = k => SEASON.tiers.filter(r => r.kind === k);
ok(kinds('card').length >= 4 && kinds('title').length >= 4 && kinds('spray').length >= 4 && kinds('buddy').length >= 2, 'cartões, títulos, sprays e buddies novos: ' + ['card', 'title', 'spray', 'buddy'].map(k => k + ' ' + kinds(k).length).join(', '));
ok(kinds('rad').length > 0 && kinds('prism').length > 0, 'Radianite e Prism no trilho');
ok(seasonActive(Date.parse(SEASON.start)) && !seasonActive(Date.parse(SEASON.start) - 1) && !seasonActive(Date.parse(SEASON.end)), 'temporada de ' + SEASON.start + ' a ' + SEASON.end);
const weeks = (Date.parse(SEASON.end) - Date.parse(SEASON.start)) / (7 * 86400000);
ok(weeks >= 7 && weeks <= 9, 'dura ~8 semanas (' + weeks + ')');
// arte própria de cada prémio novo
const miss = [];
for (const r of SEASON.tiers) {
  if (r.kind === 'card') for (const s of ['', '_w']) if (!fs.existsSync(path.join(GAME, 'assets/ui/cards', r.id + s + '.jpg'))) miss.push(r.id + s);
  if (r.kind === 'spray' && !fs.existsSync(path.join(GAME, 'assets/cosmetics/sprays', r.id + '.png'))) miss.push(r.id);
  if (r.kind === 'buddy' && !fs.existsSync(path.join(GAME, 'assets/cosmetics/buddies', r.id + '.png'))) miss.push(r.id);
}
ok(miss.length === 0, 'cada cartão, spray e buddy do passe tem imagem' + (miss.length ? ' (falta ' + miss.join(', ') + ')' : ''));
const gd = fs.readFileSync(path.join(GAME, 'src/game/gun_buddy.gd'), 'utf8');
ok(kinds('buddy').every(r => gd.includes('"' + r.id + '":')), 'as buddies do passe têm modelo em gun_buddy.gd');

// ---------- contas dos escalões (como no Valorant: 2000 para o 2, +750 por escalão) ----------
ok(tierCost(1) === 0 && tierCost(2) === 2000 && tierCost(3) === 2750 && tierCost(30) === 2000 + 750 * 28, 'custo: 0, 2000, 2750 … ' + tierCost(30));
let sum = 0, allOk = true;
for (let n = 1; n <= TIER_MAX; n++) { sum += tierCost(n); if (tierTotal(n) !== sum) allOk = false; }
ok(allOk, 'XP total = soma dos custos (escalão 30: ' + tierTotal(30).toLocaleString('en-US') + ' XP)');
ok(tierOf(0) === 1 && tierOf(1999) === 1 && tierOf(2000) === 2 && tierOf(4749) === 2 && tierOf(4750) === 3, 'escalão nas fronteiras');
ok(tierOf(tierTotal(30)) === 30 && tierOf(tierTotal(30) * 5) === 30, 'para no 30');
const tp = tierProgress(3000);
ok(tp.tier === 2 && tp.inTier === 1000 && tp.need === 2750, 'barra: escalão 2, 1000 / 2750');
ok(tierProgress(tierTotal(30) + 5).need === 0, 'no último escalão a barra está cheia');

// ---------- perfil novo: escalão 1 dado logo ----------
const p = P.get('a'.repeat(32));
P.passFields(p, TS);
ok(p.pass.season === SEASON.id && p.pass.xp === 0 && p.pass.claimed.includes(1), 'perfil novo: passe a zero com o escalão 1');
const c1 = SEASON.tiers[0];
ok(c1.kind === 'card' && P.hasCosmetic(p, 'card', c1.id), 'cartão do escalão 1 já é dele');
ok(!P.hasCosmetic(p, 'title', 's1_t1') && P.setIdentity(p, { title: 's1_t1' }).why === 'Title locked', 'título do escalão 4 ainda trancado');
ok(P.setIdentity(p, { card: c1.id }).ok && p.card === c1.id, 'equipa o cartão do passe');
ok(matchIdentity(p).card === c1.id, 'os outros veem o cartão do passe na partida');
const pub = P.passPub(p, TS);
ok(pub.tier === 1 && pub.need === 2000 && pub.max === 30 && pub.active && pub.endsIn > 0, 'passe público: ' + JSON.stringify({ tier: pub.tier, need: pub.need, endsIn: pub.endsIn }));

// ---------- uma partida: o XP da partida vai para o passe ----------
const rad0 = p.rad, prism0 = p.prism;
const r1 = P.reward(p, row({ k: 18, dmg: 2800 }), true, 13, { mode: 'unrated', now: TS });
ok(r1.pass && r1.pass.gain === r1.xp && p.pass.xp === r1.xp, 'XP do passe = XP da partida (' + r1.xp + ')');
ok(r1.pass.tier0 === 1 && r1.pass.tier === tierOf(r1.xp), 'escalão de antes e de depois: ' + r1.pass.tier0 + ' -> ' + r1.pass.tier);
ok(r1.pass.rewards.every(g => g.tier > 1 && g.tier <= r1.pass.tier) && r1.pass.rewards.length === r1.pass.tier - 1, 'prémios dados agora: ' + JSON.stringify(r1.pass.rewards));
const sprayT = SEASON.tiers.find(r => r.kind === 'spray');
if (r1.pass.tier >= sprayT.tier) ok(ownedSet(p).has('spray:' + sprayT.id) && P.equipSpray(p, 0, sprayT.id).ok, 'spray do escalão ' + sprayT.tier + ' é dele e equipa-se');
// até ao fim: tudo dado uma só vez
const rFull = P.passCount(p, tierTotal(30), TS + 1000);
ok(rFull.tier === 30 && p.pass.claimed.length === 30 && new Set(p.pass.claimed).size === 30, 'escalão 30: 30 prémios dados, sem repetir');
const allTiers = SEASON.tiers;
ok(allTiers.filter(r => r.kind === 'card' || r.kind === 'title').every(r => P.hasCosmetic(p, r.kind, r.id)), 'todos os cartões e títulos do passe são dele');
ok(allTiers.filter(r => r.kind === 'spray' || r.kind === 'buddy').every(r => ownedSet(p).has(r.kind + ':' + r.id)), 'todos os sprays e buddies do passe são dele');
const bud = allTiers.find(r => r.kind === 'buddy');
ok(P.equipBuddy(p, 'pulse', bud.id).ok, 'buddy do passe equipa-se na arma');
ok(allTiers.filter(r => r.kind === 'skin').every(r => p.owned.includes(r.id) && p.fresh.includes(r.id)), 'skins do passe na coleção (marcadas como novas)');
const radAll = allTiers.filter(r => r.kind === 'rad').reduce((a, r) => a + r.amount, 0);
const prismAll = allTiers.filter(r => r.kind === 'prism').reduce((a, r) => a + r.amount, 0);
ok(p.rad === rad0 + r1.rad + radAll, 'Radianite do trilho somada uma vez (+' + radAll + ')');
ok(p.prism === prism0 + r1.prism + prismAll, 'Prism do trilho somado uma vez (+' + prismAll + ')');
const again = P.passCount(p, 5000, TS + 2000);
ok(again.rewards.length === 0 && again.tier === 30, 'depois do 30 não dá mais nada');
// skin que já tinha: recebe o preço em Prism
const q = P.get('b'.repeat(32));
const skinT = allTiers.find(r => r.kind === 'skin');
q.owned.push(skinT.id);
const qp = q.prism;
P.passCount(q, tierTotal(skinT.tier), TS);
const col = skins.collections.find(c => c.key === skinT.id.split(':')[0]);
const price = skins.tiers[col.tier].price;
const prismBefore = allTiers.filter(r => r.kind === 'prism' && r.tier <= skinT.tier).reduce((a, r) => a + r.amount, 0);
ok(q.prism === qp + prismBefore + price && q.owned.filter(x => x === skinT.id).length === 1, 'skin repetida vira ◆ ' + price);

// ---------- Prática e fora da temporada não contam ----------
const z = P.get('c'.repeat(32));
P.passFields(z, TS);
const zx = z.pass.xp, zw = JSON.stringify(P.weeklies(z, TS));
const rp = P.reward(z, row({ k: 40, dmg: 9000, plants: 9 }), true, 13, { mode: 'practice', now: TS });
ok(rp.pass === null && rp.weekly === null && z.pass.xp === zx && JSON.stringify(P.weeklies(z, TS)) === zw, 'Prática: nem passe nem missões semanais');
ok(rp.xp > 0 && !rp.parts.some(q => q[0] === 'Weekly missions'), 'Prática continua a dar XP de conta (sem missões)');
const before = Date.parse(SEASON.start) - 86400000, after = Date.parse(SEASON.end) + 3600000;
const rb = P.reward(z, row({ k: 10 }), true, 13, { mode: 'unrated', now: before });
const ra = P.reward(z, row({ k: 10 }), true, 13, { mode: 'unrated', now: after });
ok(rb.pass === null && ra.pass === null && z.pass.xp === zx, 'antes e depois da temporada o passe não anda');
ok(!P.passPub(z, after).active && P.passPub(z, after).endsIn === 0, 'depois do fim: inativo');

// ---------- missões semanais ----------
const W = weekOf(TS);
const w1 = weeklyPick('abc', W), w2 = weeklyPick('abc', W);
ok(JSON.stringify(w1) === JSON.stringify(w2), 'mesmo jogador na mesma semana: mesmas missões');
ok(w1.length === WEEKLY_N && new Set(w1.map(c => c.id)).size === WEEKLY_N, WEEKLY_N + ' missões diferentes: ' + w1.map(c => c.text + ' (' + c.xp + ')').join(' | '));
let combos = new Set(), fine = true;
for (let i = 0; i < 40; i++) for (const c of weeklyPick('pl' + i, W)) {
  combos.add('pl' + i + c.id);
  if (c.xp < 6000 || c.xp > 9000 || c.text.includes('{n}') || !(c.goal > 0)) fine = false;
}
ok(fine, 'XP de 6000 a 9000, textos completos');
const sets = new Set(Array.from({ length: 40 }, (_, i) => weeklyPick('pl' + i, W).map(c => c.id + c.goal).join()));
ok(sets.size >= 10, 'jogadores diferentes, missões diferentes (' + sets.size + ' em 40)');
const wk = new Set(Array.from({ length: 6 }, (_, i) => weeklyPick('abc', W + i).map(c => c.id + c.goal).join()));
ok(wk.size >= 4, 'mudam de semana para semana (' + wk.size + ' em 6)');
// objetivos maiores do que os diários do mesmo tipo
ok(WEEKLY_POOL.every(w => { const d = DAILY_POOL.find(d => d.stat === w.stat); return !d || Math.min(...w.goals) > Math.max(...d.goals); }), 'objetivos semanais maiores do que os diários');
ok(weekOf(Date.parse('2026-12-14T00:00:00Z')) === weekOf(Date.parse('2026-12-20T23:59:59Z')) && weekOf(Date.parse('2026-12-21T00:00:00Z')) === weekOf(Date.parse('2026-12-14T00:00:00Z')) + 1, 'semana de segunda a domingo (UTC)');
const m = P.get('d'.repeat(32));
const wl = P.weeklies(m, TS);
ok(wl.list.length === 3 && wl.list.every(c => c.prog === 0 && !c.done) && wl.endsIn === 7 * 86400 - 12 * 3600, 'semana nova a zero; mudam daqui a ' + wl.endsIn + ' s');
ok(JSON.stringify(P.pub(m).weekly.list.map(c => c.id)) === JSON.stringify(weeklyPick(m.id, weekOf(Date.now())).map(c => c.id)), 'o perfil público leva as missões desta semana');
const huge = row({ k: 90, a: 40, hs: 70, dmg: 25000, fb: 12, plants: 11, defuses: 6 });
const passX0 = (P.passFields(m, TS), m.pass.xp);
const rw1 = P.reward(m, huge, true, 13, { mode: 'unrated', now: TS });
const many = c => c.id === 'wplay' || c.id === 'wwin';
ok(rw1.weekly.filter(c => !many(c)).every(c => c.done && c.now), 'partida enorme completa as missões que não pedem várias partidas');
const wx = rw1.weekly.filter(c => c.now).reduce((a, c) => a + c.xp, 0);
ok(rw1.weeklyXp === wx && rw1.parts.some(q => q[0] === 'Weekly missions' && q[1] === wx) && rw1.parts.reduce((a, q) => a + q[1], 0) === rw1.xp, 'XP das missões no XP da partida (' + wx + ')');
ok(m.pass.xp - passX0 === rw1.xp, 'e também no passe');
const rw2 = P.reward(m, huge, true, 13, { mode: 'unrated', now: TS + 60000 });
ok(rw2.weekly.filter(c => !many(c)).every(c => c.done && !c.now) && rw2.weeklyXp === rw2.weekly.filter(c => c.now).reduce((x, c) => x + c.xp, 0), 'missão completa não volta a dar XP');
const wp = rw2.weekly.find(c => c.id === 'wplay');
ok(!wp || wp.prog === 2, 'jogar N partidas conta 1 por partida');
const nx = P.weeklies(m, TS + 7 * 86400000);
ok(nx.list.every(c => c.prog === 0 && !c.done), 'semana seguinte: missões novas a zero');
// ganhar: derrota não conta
let ww = W; while (!weeklyPick(m.id, ww).some(c => c.id === 'wwin')) ww++;
const Tw = (ww * 7 - 3) * 86400000 + 3600000;
P.reward(m, row(), false, 13, { mode: 'unrated', now: Tw });
const winP = () => P.weeklies(m, Tw).list.find(c => c.id === 'wwin').prog;
ok(winP() === 0, 'derrota não conta para «ganhar»');
P.reward(m, row(), true, 13, { mode: 'unrated', now: Tw });
ok(winP() === 1, 'vitória conta');

// ---------- exclusivos do passe não se compram ----------
const ex = [...COS.sprays, ...COS.buddies].filter(d => d.pass);
ok(ex.length >= 6 && ex.every(d => !d.price && !d.free), 'exclusivos sem preço nem grátis (' + ex.length + ')');
const buyer = P.get('e'.repeat(32));
buyer.prism = 999999;
ok(ex.every(d => { const r = P.buyCosmetic(buyer, (COS.sprays.includes(d) ? 'spray:' : 'buddy:') + d.id); return !r.ok && /pass/i.test(r.why); }) && buyer.prism === 999999, 'loja recusa todos os exclusivos');
ok(!P.setIdentity(buyer, { card: 's1_c4' }).ok, 'cartão final do passe trancado sem o escalão');
const sf = P.storefront(buyer);
const ids = JSON.stringify(sf);
ok(!ex.some(d => ids.includes('"' + d.id + '"')), 'montra sem exclusivos');

// ---------- perfil antigo (gravado antes do passe) ----------
const d2 = fs.mkdtempSync(path.join(os.tmpdir(), 'pass_old'));
const key = 'f'.repeat(32);
const old = { id: P.idFor(key), name: 'Oldie', tag: '1234', created: 1, xp: 100, level: 3, prism: 500, rad: 10, owned: [], fresh: [], equipped: {},
  stats: { matches: 1, wins: 1, kills: 1, deaths: 1, assists: 0, hs: 0, hits: 0, dmg: 0, rounds: 13 }, history: [], card: 'turf', title: '' };
fs.writeFileSync(path.join(d2, 'profiles.json'), JSON.stringify([old]));
const P2 = new Profiles(d2, skins);
const o = P2.get(key);
ok(o && o.name === 'Oldie' && o.level === 3 && o.prism === 500, 'perfil antigo carrega sem perder nada');
ok(o.pass && o.pass.season === SEASON.id && o.pass.claimed.includes(1) && Array.isArray(o.idents) && P2.hasCosmetic(o, 'card', 's1_c1'), 'ganha passe com o escalão 1 e lista de cartões ganhos');
const op = P2.pub(o);
ok(op.pass && op.pass.tier >= 1 && op.weekly && op.weekly.list.length === 3 && Array.isArray(op.idents), 'perfil público com passe, missões e cartões ganhos');
// passe de uma temporada antiga: recomeça a zero, os prémios ganhos ficam
o.pass = { season: 's0', xp: 999999, claimed: [1, 2, 3] };
o.idents.push('card:s1_c3');
P2.passFields(o, TS);
ok(o.pass.season === SEASON.id && o.pass.xp === 0 && o.pass.claimed.join() === '1' && P2.hasCosmetic(o, 'card', 's1_c3'), 'temporada nova: passe a zero, cartões ganhos ficam');
// lixo no perfil não parte nada
o.pass = 'x'; o.idents = 'y';
P2.passFields(o, TS);
ok(o.pass.xp === 0 && Array.isArray(o.idents), 'campos estragados repostos');

// ---------- conta de teste ----------
const t = P.get('9'.repeat(32));
P.setName(t, 'dinis');
ok(['s1_c1', 's1_c4'].every(id => P.hasCosmetic(t, 'card', id)) && P.hasCosmetic(t, 'title', 's1_t4'), 'conta de teste com os cartões e títulos do passe');

P.dirty = true; P.save();
console.log(fails ? `\n${fails} FALHA(S)` : '\nPASS OK');
process.exit(fails ? 1 : 0);
