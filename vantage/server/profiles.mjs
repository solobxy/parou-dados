// VANTAGE - contas (chave do dispositivo), progresso, inventário de skins e loja (Prism ganho a jogar).
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { COS, SPRAY, BUDDY_WEAPONS, parseCos, ownedSet, defaultWheel, sprayDef, buddyDef, allCos, FREE_BUDDIES, sprayLoadout, buddyLoadout } from './cosmetics.mjs';
export { sprayLoadout, buddyLoadout };
import { SEASON, TIER_MAX, tierOf, tierProgress, tierRewards, seasonActive, seasonEndsIn, seasonStartsIn, passCardOrTitle } from './season.mjs';

const START_PRISM = 999999;   // contas novas começam com 999 999 (pedido do Dinis, 10/12)
// Radianite: 2.ª moeda (como no Valorant), só para desbloquear variantes de cor e níveis das skins Premium+. Ganha-se a jogar.
const START_RAD = 999999;
export const RAD_WIN = 3, RAD_LOSS = 2;
const HISTORY_MAX = 50;   // partidas guardadas por jogador (carreira)
// contas de teste (mesmo nome que dá dinheiro infinito na partida): todas as skins e Prism à vontade
const TESTERS = new Set((process.env.VANTAGE_TESTERS ?? 'dinis').split(',').map(x => x.trim().toLowerCase()).filter(Boolean));

// Competitivo (como no Valorant): 8 escalões × 3 divisões e Radiante; 0–99 RR por divisão. Começa em Prata 1.
export const RANKS = ['Iron', 'Bronze', 'Silver', 'Gold', 'Platinum', 'Diamond', 'Ascendant', 'Immortal'];
export const RANK_MAX = RANKS.length * 3;   // 24 = Radiante
export function rankName(r) { return r >= RANK_MAX ? 'Radiant' : RANKS[Math.floor(r / 3)] + ' ' + (r % 3 + 1); }
// RR de uma partida: ganhar +15..+28, perder −8..−22; o desempenho (ACS) mexe até ±6
export function rrDelta(won, acs, draw = false) {
  const perf = Math.max(-6, Math.min(6, Math.round(((acs || 0) - 200) / 25)));
  if (draw) return perf;   // empate: só o desempenho mexe (como no Valorant)
  return won ? 20 + Math.max(-5, perf) + 3 : -(15 - perf);
}
export function applyRR(rank, d) {
  let r = rank.r | 0, rr = (rank.rr | 0) + d;
  while (rr >= 100 && r < RANK_MAX) { rr -= 100; r++; }
  if (r >= RANK_MAX) { r = RANK_MAX; rr = Math.max(0, rr); }
  while (rr < 0 && r > 0) { r--; rr += 100; }
  if (rr < 0) rr = 0;
  return { r, rr };
}

// Desafios diários: 4 por dia para cada jogador, tirados do dia (UTC, muda à meia-noite como as ofertas da loja) e do
// id do jogador: iguais o dia todo, diferentes entre jogadores. O 1.º é sempre jogar/ganhar partidas; os outros 3 são
// de jogo (abates, cabeças, spike...). Contam em todos os modos menos Prática; ao completar dão XP uma vez.
// stat = campo da linha do jogador no fim da partida ('matches' e 'wins' contam a partida); goals e xp vão aos pares.
export const DAILY_POOL = [
  { id: 'play', stat: 'matches', goals: [2, 3], xp: [1500, 2000], text: 'Play {n} matches' },
  { id: 'win', stat: 'wins', goals: [1, 2], xp: [1500, 2500], text: 'Win {n} matches', one: 'Win a match' },
  { id: 'kills', stat: 'k', goals: [10, 15, 25], xp: [1000, 1500, 2500], text: 'Get {n} kills' },
  { id: 'hs', stat: 'hs', goals: [10, 20], xp: [1200, 2000], text: 'Land {n} headshots' },
  { id: 'assists', stat: 'a', goals: [5, 10], xp: [1000, 1800], text: 'Get {n} assists' },
  { id: 'plants', stat: 'plants', goals: [2, 3], xp: [1500, 2000], text: 'Plant the spike {n} times' },
  { id: 'defuses', stat: 'defuses', goals: [1, 2], xp: [1500, 2500], text: 'Defuse the spike {n} times', one: 'Defuse the spike once' },
  { id: 'fb', stat: 'fb', goals: [2, 3], xp: [1500, 2000], text: 'Get {n} first bloods' },
  { id: 'dmg', stat: 'dmg', goals: [3000, 5000], xp: [1200, 2000], text: 'Deal {n} damage' },
];
export const DAILY_N = 4;
const dayOf = now => Math.floor(now / 86400000);
// os desafios de um jogador num dia (só a escolha; o progresso fica no perfil)
export function dailyPick(pid, day) {
  const h = crypto.createHash('sha256').update('daily:' + day + ':' + pid).digest();
  let i = 0; const rnd = n => h[i++ % h.length] % n;
  const first = DAILY_POOL.filter(c => c.id === 'play' || c.id === 'win');
  const rest = DAILY_POOL.filter(c => c.id !== 'play' && c.id !== 'win');
  const picks = [first[rnd(first.length)]];
  while (picks.length < DAILY_N) picks.push(rest.splice(rnd(rest.length), 1)[0]);
  return picks.map(c => {
    const g = rnd(c.goals.length), n = c.goals[g];
    const num = n >= 1000 ? n.toLocaleString('en-US') : String(n);
    return { id: c.id, stat: c.stat, goal: n, xp: c.xp[g], text: n === 1 && c.one ? c.one : c.text.replace('{n}', num) };
  });
}

// Missões semanais (como as do Valorant): 3 por semana (UTC, de segunda a domingo, como o destaque da loja) para cada
// jogador, tiradas da semana e do id (iguais a semana toda, diferentes entre jogadores). Objetivos maiores do que os
// diários e mais XP (vai para a conta e para o passe). Contam como os diários: todos os modos menos a Prática.
export const WEEKLY_POOL = [
  { id: 'wplay', stat: 'matches', goals: [8, 10], xp: [6000, 7000], text: 'Play {n} matches' },
  { id: 'wwin', stat: 'wins', goals: [4, 5], xp: [7000, 8000], text: 'Win {n} matches' },
  { id: 'wkills', stat: 'k', goals: [60, 80], xp: [6500, 8000], text: 'Get {n} kills' },
  { id: 'whs', stat: 'hs', goals: [40, 60], xp: [6500, 8000], text: 'Land {n} headshots' },
  { id: 'wassists', stat: 'a', goals: [25, 35], xp: [6000, 7500], text: 'Get {n} assists' },
  { id: 'wplants', stat: 'plants', goals: [8, 10], xp: [7000, 8500], text: 'Plant the spike {n} times' },
  { id: 'wdefuses', stat: 'defuses', goals: [4, 5], xp: [7500, 9000], text: 'Defuse the spike {n} times' },
  { id: 'wfb', stat: 'fb', goals: [8, 10], xp: [7000, 8500], text: 'Get {n} first bloods' },
  { id: 'wdmg', stat: 'dmg', goals: [15000, 20000], xp: [7000, 8500], text: 'Deal {n} damage' },
];
export const WEEKLY_N = 3;
// semana UTC a começar à segunda-feira (o dia 0, 1/1/1970, foi uma quinta)
export const weekOf = now => Math.floor((Math.floor(now / 86400000) + 3) / 7);
export function weeklyPick(pid, week) {
  const h = crypto.createHash('sha256').update('weekly:' + week + ':' + pid).digest();
  let i = 0; const rnd = n => h[i++ % h.length] % n;
  const pool = WEEKLY_POOL.slice(), picks = [];
  while (picks.length < WEEKLY_N) picks.push(pool.splice(rnd(pool.length), 1)[0]);
  return picks.map(c => {
    const g = rnd(c.goals.length), n = c.goals[g];
    return { id: c.id, stat: c.stat, goal: n, xp: c.xp[g], text: c.text.replace('{n}', n >= 1000 ? n.toLocaleString('en-US') : String(n)) };
  });
}

// Mestria por agente (como o Agent Mastery do Valorant, com prémios nossos): XP ganho a jogar com esse agente
// (partida, rondas, abates, vitória; não conta na Prática), níveis 1–10 e um trilho por agente com cartões de jogador
// e títulos. Dados em game/data/mastery.json (o cliente lê o mesmo ficheiro).
export const MASTERY = JSON.parse(fs.readFileSync(new URL('../game/data/mastery.json', import.meta.url), 'utf8'));
export const MASTERY_MAX = MASTERY.need.length;
export function masteryLevel(xp) {
  let lv = 1;
  for (let i = 1; i < MASTERY.need.length; i++) if ((xp | 0) >= MASTERY.need[i]) lv = i + 1;
  return lv;
}
// XP de mestria de uma partida com um agente
export function masteryGain(row, won, rounds) {
  const X = MASTERY.xp;
  return X.match + Math.max(0, rounds | 0) * X.round + Math.max(0, row.k | 0) * X.kill + (won ? X.win : 0);
}
// prémios do trilho de um agente até ao nível lv: [{lv, kind: 'card'|'title', id}]
export function masteryRewards(agent, lv = MASTERY_MAX) {
  if (!MASTERY.agents[agent]) return [];
  return MASTERY.track.filter(t => t.lv <= lv).map(t => ({ lv: t.lv, kind: t.kind, id: agent + (t.kind === 'card' ? '_' : '_t') + t.n }));
}
// todos os cartões/títulos que existem (padrão + trilhos de todos os agentes)
export function cosmeticExists(kind, id) {
  if (typeof id !== 'string') return false;
  if (kind === 'card' && MASTERY.default_cards[id]) return true;
  if (kind === 'title' && MASTERY.default_titles[id]) return true;
  if (passCardOrTitle(kind, id)) return true;   // cartões e títulos do passe de temporada
  const m = /^([a-z]+)_(t?)(\d)$/.exec(id);
  if (!m || !MASTERY.agents[m[1]] || (m[2] === 't') !== (kind === 'title')) return false;
  return masteryRewards(m[1]).some(r => r.id === id && r.kind === kind);
}

export class Profiles {
  constructor(dir, skins) {
    this.file = path.join(dir, 'profiles.json');
    this.skins = skins;
    this.byId = new Map();
    try { for (const p of JSON.parse(fs.readFileSync(this.file, 'utf8'))) this.byId.set(p.id, p); } catch (e) { }
    this.dirty = false;
    setInterval(() => this.save(), 10000).unref();
  }
  save() {
    if (!this.dirty) return;
    this.dirty = false;
    const tmp = this.file + '.tmp';
    fs.writeFileSync(tmp, JSON.stringify([...this.byId.values()]));
    fs.renameSync(tmp, this.file);
  }
  idFor(key) { return crypto.createHash('sha256').update('vantage:' + key).digest('hex').slice(0, 24); }
  get(key) {
    if (typeof key !== 'string' || !/^[a-f0-9]{32,64}$/.test(key)) return null;
    const id = this.idFor(key);
    let p = this.byId.get(id);
    if (!p) {
      p = { id, name: 'Agent', tag: String(1000 + crypto.randomInt(9000)), created: Date.now(), xp: 0, level: 1, prism: START_PRISM,
        rad: START_RAD, owned: [], fresh: [], chromas: [], variant: {}, levels: {}, lvsel: {}, equipped: {}, stats: { matches: 0, wins: 0, kills: 0, deaths: 0, assists: 0, hs: 0, hits: 0, dmg: 0, rounds: 0 }, history: [] };
      this.byId.set(id, p); this.dirty = true;
    }
    if (!Array.isArray(p.fresh)) p.fresh = [];       // perfis antigos: nada conta como novo
    if (!Array.isArray(p.history)) p.history = [];
    if (typeof p.rad !== 'number' || !Number.isFinite(p.rad)) p.rad = START_RAD;   // perfis de antes das variantes
    if (!Array.isArray(p.chromas)) p.chromas = [];
    if (!p.variant || typeof p.variant !== 'object' || Array.isArray(p.variant)) p.variant = {};
    this.levelFields(p);   // perfis de antes dos níveis: as skins que já tinham ficam no nível 1
    if (!p.rank || typeof p.rank.r !== 'number') p.rank = { r: 6, rr: 0 };   // Prata 1
    this.cosFields(p);       // perfis de antes dos acessórios: (antes do passe, que pode dar sprays/buddies)
    this.passFields(p);      // perfis de antes do passe: passe a zero com o prémio do escalão 1
    this.masteryFields(p);   // perfis de antes da mestria: tudo a zero, cartão padrão e sem título
    this.cosFields(p);       // perfis de antes dos acessórios: sprays grátis na roda e a buddy grátis na pistola
    this.unlockTester(p);
    this.cleanEquipped(p);
    return p;
  }
  unlockTester(p) {
    if (!TESTERS.has(String(p.name || '').trim().toLowerCase())) return;
    this.chromaFields(p);
    const all = this.allSkins().map(s => s.id);
    const allV = this.allVariants();
    this.levelFields(p);
    const top = this.levelMax(), withLv = all.filter(id => this.hasLevels(id));
    // conta de teste: mestria máxima em todos os agentes (para ver e equipar todos os cartões e títulos)
    this.masteryFields(p);
    const mtop = MASTERY.need[MASTERY.need.length - 1];
    for (const a of Object.keys(MASTERY.agents)) if ((p.mastery[a] | 0) < mtop) { p.mastery[a] = mtop; this.dirty = true; }
    // conta de teste: todos os sprays e buddies
    this.cosFields(p);
    for (const id of allCos()) if (!p.cos.includes(id)) { p.cos.push(id); this.dirty = true; }
    // conta de teste: os cartões e títulos do passe (o progresso do passe fica o verdadeiro)
    if (!Array.isArray(p.idents)) p.idents = [];
    for (const k of [...Object.keys(SEASON.cards).map(id => 'card:' + id), ...Object.keys(SEASON.titles).map(id => 'title:' + id)]) if (!p.idents.includes(k)) { p.idents.push(k); this.dirty = true; }
    if (all.some(id => !p.owned.includes(id)) || allV.some(id => !p.chromas.includes(id)) || withLv.some(id => (p.levels[id] | 0) < top) || p.prism < 500000 || p.rad < 5000) {
      for (const id of all) if (!p.owned.includes(id)) this.markFresh(p, id);
      p.owned = [...new Set([...p.owned, ...all])];
      p.chromas = [...new Set([...(p.chromas || []), ...allV])];
      for (const id of withLv) p.levels[id] = top;
      p.prism = Math.max(p.prism, 999999);
      p.rad = Math.max(p.rad | 0, 9999);
      this.dirty = true;
    }
  }
  // amigos (como no Valorant, por Nome#TAG): a lista guarda ids; adicionar liga os dois lados (fica na lista dos dois)
  findByNameTag(s) {
    const m = String(s || '').trim().match(/^(.{3,16})#(\d{4})$/u);
    if (!m) return null;
    const nm = m[1].trim().toLowerCase();
    for (const q of this.byId.values()) if (q.tag === m[2] && String(q.name).toLowerCase() === nm) return q;
    return null;
  }
  addFriend(p, nametag) {
    const q = this.findByNameTag(nametag);
    if (!q) return { ok: false, why: 'No player with that Name#TAG.' };
    if (q === p) return { ok: false, why: "That's you." };
    if (!Array.isArray(p.friends)) p.friends = [];
    if (!Array.isArray(q.friends)) q.friends = [];
    if (p.friends.includes(q.id)) return { ok: false, why: 'Already your friend.' };
    if (p.friends.length >= 100) return { ok: false, why: 'Friend list is full (100).' };
    p.friends.push(q.id);
    if (!q.friends.includes(p.id)) q.friends.push(p.id);
    this.dirty = true;
    return { ok: true, friend: q };
  }
  removeFriend(p, id) {
    const q = this.byId.get(String(id));
    p.friends = (p.friends || []).filter(x => x !== id);
    if (q) q.friends = (q.friends || []).filter(x => x !== p.id);
    this.dirty = true;
  }
  friendList(p) {
    return (p.friends || []).map(id => this.byId.get(id)).filter(Boolean);
  }
  setName(p, name) {
    name = String(name || '').trim().replace(/\s+/g, ' ');
    if (!/^[\p{L}\p{N} _.-]{3,16}$/u.test(name)) return false;
    p.name = name; this.dirty = true; this.unlockTester(p); return true;
  }
  pub(p) {
    this.cleanEquipped(p);
    return { id: p.id, name: p.name, tag: p.tag, xp: p.xp, level: p.level, prism: p.prism, rad: p.rad | 0, owned: this.ownedValid(p), fresh: this.freshValid(p),
      chromas: this.chromasValid(p), variant: p.variant, levels: this.levelsPub(p), lvshow: this.lvshowPub(p), equipped: p.equipped, stats: p.stats, history: p.history.slice(-10),
      rank: { r: p.rank ? p.rank.r : 6, rr: p.rank ? p.rank.rr : 0, name: rankName(p.rank ? p.rank.r : 6) }, daily: this.dailies(p),
      weekly: this.weeklies(p), pass: this.passPub(p), idents: Array.isArray(p.idents) ? p.idents.slice() : [],
      mastery: this.masteryPub(p), card: p.card || 'turf', title: p.title || '', ...this.cosPub(p) };
  }

  // ---------- acessórios: sprays e gun buddies (server/cosmetics.mjs, game/data/cosmetics.json) ----------
  // p.cos = ids comprados ("spray:x", "buddy:x"; os grátis não se guardam: são de todos), p.sprays = roda de 4 lugares
  // ('' = vazio), p.buddies = { arma: buddy }. A buddy grátis vai uma vez para a pistola de início (perfis novos e antigos).
  cosFields(p) {
    if (!Array.isArray(p.cos)) { p.cos = []; this.dirty = true; }
    const before = p.cos.length;
    p.cos = [...new Set(p.cos.filter(id => parseCos(id)))];
    if (p.cos.length !== before) this.dirty = true;
    if (!Array.isArray(p.sprays)) { p.sprays = defaultWheel(); this.dirty = true; }
    while (p.sprays.length < SPRAY.slots) p.sprays.push('');
    if (p.sprays.length > SPRAY.slots) p.sprays.length = SPRAY.slots;
    if (!p.buddies || typeof p.buddies !== 'object' || Array.isArray(p.buddies)) { p.buddies = {}; this.dirty = true; }
    if (!p.budInit) {
      p.budInit = true;
      const w = COS.buddyDefault;
      if (FREE_BUDDIES.length && BUDDY_WEAPONS.has(w) && !p.buddies[w]) p.buddies[w] = FREE_BUDDIES[0];
      this.dirty = true;
    }
    // só fica equipado o que ainda existe e o jogador tem
    const owned = ownedSet(p);
    for (let i = 0; i < p.sprays.length; i++) if (p.sprays[i] && !(sprayDef(p.sprays[i]) && owned.has('spray:' + p.sprays[i]))) { p.sprays[i] = ''; this.dirty = true; }
    for (const [w, id] of Object.entries(p.buddies)) if (!BUDDY_WEAPONS.has(w) || !buddyDef(id) || !owned.has('buddy:' + id)) { delete p.buddies[w]; this.dirty = true; }
  }
  cosPub(p) {
    this.cosFields(p);
    return { cos: [...ownedSet(p)], sprays: p.sprays.slice(), buddies: { ...p.buddies } };
  }
  // comprar um spray ou buddy com Prism: tem de existir, não ser grátis e o jogador não o ter
  buyCosmetic(p, full) {
    this.cosFields(p);
    const c = parseCos(full);
    if (!c) return { ok: false, why: 'Item not available' };
    if (c.def.pass) return { ok: false, why: 'Season pass reward' };   // exclusivos do passe não se vendem
    if (c.def.free || ownedSet(p).has(full)) return { ok: false, why: 'Already owned' };
    const price = Math.max(0, c.def.price | 0);
    if ((p.prism | 0) < price) return { ok: false, why: 'Not enough Prism' };
    p.prism -= price;
    p.cos.push(full);
    this.dirty = true;
    return { ok: true, id: full, prism: p.prism };
  }
  // pôr um spray num lugar da roda ('' tira); se já estava noutro lugar, os dois trocam
  equipSpray(p, slot, id) {
    this.cosFields(p);
    if (!Number.isInteger(slot) || slot < 0 || slot >= SPRAY.slots) return { ok: false, why: 'Bad slot' };
    if (id === undefined || id === null) id = '';
    if (typeof id !== 'string') return { ok: false, why: 'Unknown spray' };
    if (id && !sprayDef(id)) return { ok: false, why: 'Unknown spray' };
    if (id && !ownedSet(p).has('spray:' + id)) return { ok: false, why: 'Spray locked' };
    const was = id ? p.sprays.indexOf(id) : -1;
    if (was >= 0 && was !== slot) p.sprays[was] = p.sprays[slot];
    p.sprays[slot] = id;
    this.dirty = true;
    return { ok: true };
  }
  // pôr uma buddy numa arma ('' tira)
  equipBuddy(p, weapon, id) {
    this.cosFields(p);
    if (typeof weapon !== 'string' || !BUDDY_WEAPONS.has(weapon)) return { ok: false, why: 'This weapon has no buddy slot' };
    if (id === undefined || id === null) id = '';
    if (typeof id !== 'string' || (id && !buddyDef(id))) return { ok: false, why: 'Unknown buddy' };
    if (id && !ownedSet(p).has('buddy:' + id)) return { ok: false, why: 'Buddy locked' };
    if (id) p.buddies[weapon] = id; else delete p.buddies[weapon];
    this.dirty = true;
    return { ok: true };
  }

  // ---------- mestria por agente, cartões de jogador e títulos ----------
  // p.mastery = { agente: XP total }; p.card / p.title = o que está equipado (validado aqui)
  masteryFields(p) {
    if (!p.mastery || typeof p.mastery !== 'object' || Array.isArray(p.mastery)) p.mastery = {};
    for (const [a, x] of Object.entries(p.mastery)) if (!MASTERY.agents[a] || !Number.isFinite(x) || x < 0) delete p.mastery[a];
    if (typeof p.card !== 'string' || !this.hasCosmetic(p, 'card', p.card)) p.card = 'turf';
    if (typeof p.title !== 'string' || (p.title && !this.hasCosmetic(p, 'title', p.title))) p.title = '';
  }
  masteryPub(p) {
    const o = {};
    for (const a of Object.keys(MASTERY.agents)) { const xp = p.mastery ? p.mastery[a] | 0 : 0; o[a] = { xp, lv: masteryLevel(xp) }; }
    return o;
  }
  // tem este cartão/título? (os padrão são de todos; os do trilho pedem o nível de mestria desse agente)
  hasCosmetic(p, kind, id) {
    if (!cosmeticExists(kind, id)) return false;
    if (kind === 'card' && MASTERY.default_cards[id]) return true;
    if (kind === 'title' && MASTERY.default_titles[id]) return true;
    if (passCardOrTitle(kind, id)) return Array.isArray(p.idents) && p.idents.includes(kind + ':' + id);   // ganhos no passe
    const agent = id.split('_')[0];
    const lv = masteryLevel(p.mastery ? p.mastery[agent] | 0 : 0);
    return masteryRewards(agent, lv).some(r => r.id === id && r.kind === kind);
  }
  // equipar cartão e/ou título: { card?, title? }; título '' tira o título. Tudo ou nada.
  setIdentity(p, o) {
    this.masteryFields(p);
    if (!o || typeof o !== 'object') return { ok: false, why: 'Nothing to change' };
    const card = o.card === undefined ? undefined : o.card, title = o.title === undefined ? undefined : o.title;
    if (card === undefined && title === undefined) return { ok: false, why: 'Nothing to change' };
    if (card !== undefined && !this.hasCosmetic(p, 'card', card)) return { ok: false, why: cosmeticExists('card', card) ? 'Card locked' : 'Unknown card' };
    if (title !== undefined && title !== '' && !this.hasCosmetic(p, 'title', title)) return { ok: false, why: cosmeticExists('title', title) ? 'Title locked' : 'Unknown title' };
    if (card !== undefined) p.card = card;
    if (title !== undefined) p.title = title;
    this.dirty = true;
    return { ok: true, card: p.card, title: p.title };
  }
  // conta uma partida na mestria do agente usado (não na Prática); devolve o antes e o depois e os prémios novos
  masteryCount(p, row, won, rounds) {
    this.masteryFields(p);
    const agent = row.agent;
    if (!agent || !MASTERY.agents[agent]) return null;
    const xp0 = p.mastery[agent] | 0, gain = masteryGain(row, won, rounds);
    const lv0 = masteryLevel(xp0), xp = xp0 + gain, lv = masteryLevel(xp);
    p.mastery[agent] = xp;
    this.dirty = true;
    const fresh = masteryRewards(agent, lv).filter(r => r.lv > lv0);
    return { agent, gain, xp0, xp, lv0, lv, rewards: fresh };
  }

  // ---------- desafios diários ----------
  // estado no perfil: { day, prog: {id: n}, done: [id] }; um dia novo começa do zero
  dailyState(p, now = Date.now()) {
    const day = dayOf(now);
    if (!p.daily || typeof p.daily !== 'object' || p.daily.day !== day || typeof p.daily.prog !== 'object' || !Array.isArray(p.daily.done)) {
      p.daily = { day, prog: {}, done: [] }; this.dirty = true;
    }
    return p.daily;
  }
  // o que o cliente mostra: a lista com progresso e quanto falta para mudarem
  dailies(p, now = Date.now()) {
    const st = this.dailyState(p, now);
    const list = dailyPick(p.id, st.day).map(c => ({ id: c.id, text: c.text, goal: c.goal, xp: c.xp,
      prog: Math.min(c.goal, st.prog[c.id] | 0), done: st.done.includes(c.id) }));
    return { list, endsIn: Math.round(((st.day + 1) * 86400000 - now) / 1000) };
  }
  // conta uma partida nos desafios do dia; devolve os desafios (com o antes e o depois) e o XP dos que ficaram completos
  dailyCount(p, row, won, now = Date.now()) {
    const st = this.dailyState(p, now);
    let xp = 0;
    const out = dailyPick(p.id, st.day).map(c => {
      const before = Math.min(c.goal, st.prog[c.id] | 0);
      const add = c.stat === 'matches' ? 1 : c.stat === 'wins' ? (won ? 1 : 0) : Math.max(0, row[c.stat] | 0);
      const prog = Math.min(c.goal, before + add);
      st.prog[c.id] = prog;
      const fresh = prog >= c.goal && !st.done.includes(c.id);
      if (fresh) { st.done.push(c.id); xp += c.xp; }
      return { id: c.id, text: c.text, goal: c.goal, xp: c.xp, before, prog, done: st.done.includes(c.id), now: fresh };
    });
    this.dirty = true;
    return { list: out, xp };
  }

  // ---------- missões semanais ----------
  // estado no perfil: { week, prog: {id: n}, done: [id] }; uma semana nova começa do zero
  weeklyState(p, now = Date.now()) {
    const week = weekOf(now);
    if (!p.weekly || typeof p.weekly !== 'object' || p.weekly.week !== week || typeof p.weekly.prog !== 'object' || !p.weekly.prog || !Array.isArray(p.weekly.done)) {
      p.weekly = { week, prog: {}, done: [] }; this.dirty = true;
    }
    return p.weekly;
  }
  weeklies(p, now = Date.now()) {
    const st = this.weeklyState(p, now);
    const list = weeklyPick(p.id, st.week).map(c => ({ id: c.id, text: c.text, goal: c.goal, xp: c.xp,
      prog: Math.min(c.goal, st.prog[c.id] | 0), done: st.done.includes(c.id) }));
    return { list, endsIn: Math.round(((st.week + 1) * 7 - 3) * 86400 - now / 1000) };
  }
  // conta uma partida nas missões da semana (igual ao dailyCount)
  weeklyCount(p, row, won, now = Date.now()) {
    const st = this.weeklyState(p, now);
    let xp = 0;
    const out = weeklyPick(p.id, st.week).map(c => {
      const before = Math.min(c.goal, st.prog[c.id] | 0);
      const add = c.stat === 'matches' ? 1 : c.stat === 'wins' ? (won ? 1 : 0) : Math.max(0, row[c.stat] | 0);
      const prog = Math.min(c.goal, before + add);
      st.prog[c.id] = prog;
      const fresh = prog >= c.goal && !st.done.includes(c.id);
      if (fresh) { st.done.push(c.id); xp += c.xp; }
      return { id: c.id, text: c.text, goal: c.goal, xp: c.xp, before, prog, done: st.done.includes(c.id), now: fresh };
    });
    this.dirty = true;
    return { list: out, xp };
  }

  // ---------- passe de temporada (server/season.mjs, game/data/season.json) ----------
  // p.pass = { season, xp, claimed: [escalões já dados] }; p.idents = cartões/títulos ganhos no passe ("card:id",
  // "title:id"; ficam para sempre, mesmo quando a temporada acaba); sprays/buddies vão para p.cos, moedas para p.rad /
  // p.prism, skins para p.owned. Prémios dados ao chegar ao escalão (o 1 logo de início).
  passFields(p, now = Date.now()) {
    if (!Array.isArray(p.idents)) { p.idents = []; this.dirty = true; }
    p.idents = p.idents.filter(k => typeof k === 'string');
    const bad = !p.pass || typeof p.pass !== 'object' || Array.isArray(p.pass);
    if (bad) { p.pass = { season: SEASON.id, xp: 0, claimed: [] }; this.dirty = true; }
    if (!Number.isFinite(p.pass.xp) || p.pass.xp < 0) p.pass.xp = 0;
    if (!Array.isArray(p.pass.claimed)) p.pass.claimed = [];
    if (!seasonActive(now)) return p.pass;
    // temporada nova: o passe recomeça (o que se ganhou na anterior fica)
    if (p.pass.season !== SEASON.id) { p.pass = { season: SEASON.id, xp: 0, claimed: [] }; this.dirty = true; }
    this.passGrant(p);
    return p.pass;
  }
  // dá os prémios dos escalões já alcançados que ainda não foram dados; devolve-os
  passGrant(p) {
    const got = [];
    const t = tierOf(p.pass.xp);
    for (const r of tierRewards(t)) {
      if (p.pass.claimed.includes(r.tier)) continue;
      p.pass.claimed.push(r.tier);
      got.push(this.grantTier(p, r));
    }
    if (got.length) this.dirty = true;
    return got;
  }
  grantTier(p, r) {
    const out = { tier: r.tier, kind: r.kind };
    if (r.id !== undefined) out.id = r.id;
    if (r.amount !== undefined) out.amount = r.amount;
    switch (r.kind) {
      case 'card': case 'title': { const k = r.kind + ':' + r.id; if (!p.idents.includes(k)) p.idents.push(k); break; }
      case 'spray': case 'buddy': {
        if (!Array.isArray(p.cos)) p.cos = [];
        const k = r.kind + ':' + r.id; if (!p.cos.includes(k)) p.cos.push(k); break;
      }
      case 'rad': p.rad = (p.rad | 0) + (r.amount | 0); break;
      case 'prism': p.prism = (p.prism | 0) + (r.amount | 0); break;
      case 'skin': {
        if (!Array.isArray(p.owned)) p.owned = [];
        if (!this.validSkin(r.id)) break;
        if (p.owned.includes(r.id)) {
          // já a tinha (comprada na loja): recebe o preço dela em Prism
          const c = this.skins.collections.find(c => c.key === r.id.split(':')[0]);
          out.dup = this.skinPrice(c, r.id.split(':')[1]);
          p.prism = (p.prism | 0) + out.dup;
        } else { p.owned.push(r.id); this.markFresh(p, r.id); }
        break;
      }
    }
    return out;
  }
  // o que o cliente mostra
  passPub(p, now = Date.now()) {
    this.passFields(p, now);
    const active = seasonActive(now);
    const xp = p.pass.season === SEASON.id ? p.pass.xp : 0;
    const pr = tierProgress(xp);
    return { season: SEASON.id, name: SEASON.name, active, xp, tier: pr.tier, inTier: pr.inTier, need: pr.need, max: TIER_MAX,
      endsIn: seasonEndsIn(now), startsIn: seasonStartsIn(now), claimed: p.pass.season === SEASON.id ? p.pass.claimed.slice() : [] };
  }
  // conta o XP de uma partida no passe; devolve o antes e o depois e os prémios dados agora (null fora da temporada)
  passCount(p, gain, now = Date.now()) {
    if (!seasonActive(now)) return null;
    this.passFields(p, now);
    const xp0 = p.pass.xp, tier0 = tierOf(xp0);
    p.pass.xp = xp0 + Math.max(0, gain | 0);
    const rewards = this.passGrant(p);
    this.dirty = true;
    const pr = tierProgress(p.pass.xp);
    return { season: SEASON.id, name: SEASON.name, gain: p.pass.xp - xp0, xp0, xp: p.pass.xp, tier0, tier: pr.tier, inTier: pr.inTier,
      need: pr.need, max: TIER_MAX, rewards };
  }

  // ---------- itens novos (ponto amarelo na coleção até o jogador os ver) ----------
  markFresh(p, id) {
    if (!Array.isArray(p.fresh)) p.fresh = [];
    if (!p.fresh.includes(id)) p.fresh.push(id);
  }
  freshValid(p) {
    if (!Array.isArray(p.fresh)) return [];
    const owned = new Set(this.ownedValid(p));
    return p.fresh.filter(id => owned.has(id));
  }
  // o cliente diz que já viu estas skins: deixam de ser novas
  markSeen(p, ids) {
    if (!Array.isArray(ids) || !Array.isArray(p.fresh) || !p.fresh.length) return false;
    const drop = new Set(ids.slice(0, 200).filter(x => typeof x === 'string'));
    const before = p.fresh.length;
    p.fresh = p.fresh.filter(id => !drop.has(id) && this.validSkin(id));
    if (p.fresh.length !== before) this.dirty = true;
    return true;
  }

  // ---------- carreira: histórico das partidas, a mais recente primeiro ----------
  career(p) {
    return { t: 'career', stats: p.stats, matches: (p.history || []).slice(-HISTORY_MAX).reverse() };
  }

  // ---------- loja ----------
  skinPrice(col, weapon) { const t = this.skins.tiers[col.tier]; return weapon === 'edge' ? t.knife : t.price; }
  // skin que ainda existe nos dados (coleção e arma). Ids de skins removidas (ex.: v25.1 tirou todas) ficam guardados
  // no perfil mas não contam: não aparecem, não se equipam e a arma volta ao aspeto de origem.
  validSkin(id) {
    if (typeof id !== 'string') return false;
    const [col, weapon] = id.split(':');
    const c = this.skins.collections.find(c => c.key === col);
    return !!c && c.weapons.includes(weapon);
  }
  ownedValid(p) { return Array.isArray(p.owned) ? p.owned.filter(id => this.validSkin(id)) : []; }
  cleanEquipped(p) {
    if (!p.equipped || typeof p.equipped !== 'object') { p.equipped = {}; this.dirty = true; }
    for (const [w, id] of Object.entries(p.equipped)) {
      if (!this.validSkin(id) || id.split(':')[1] !== w) { delete p.equipped[w]; this.dirty = true; }
    }
    // variante escolhida de cada skin: só se a variante ainda existir nos dados e o jogador a tiver
    if (!p.variant || typeof p.variant !== 'object' || Array.isArray(p.variant)) { p.variant = {}; this.dirty = true; }
    for (const [id, v] of Object.entries(p.variant)) {
      if (!this.validSkin(id) || !this.variantOf(id, v) || !(p.chromas || []).includes(id + ':' + v)) { delete p.variant[id]; this.dirty = true; }
    }
    // nível escolhido para mostrar: só de 1 até ao que tem (os níveis comprados ficam guardados mesmo que a skin saia dos dados)
    this.levelFields(p);
    for (const [id, n] of Object.entries(p.lvsel)) {
      if (!this.hasLevels(id) || !Number.isInteger(n) || n < 1 || n >= this.levelOf(p, id)) { delete p.lvsel[id]; this.dirty = true; }
    }
  }

  // ---------- variantes de cor (chromas), como no Valorant: só nas skins Premium+, pagas em Radianite ----------
  // definidas por coleção em skins.json ("variants": [{id, name, tint, glow, cost}]); cada arma desbloqueia-se à parte.
  // ids: "coleção:arma:variante"
  variantOf(skinId, v) {
    if (typeof skinId !== 'string' || typeof v !== 'string' || !v) return null;
    const c = this.skins.collections.find(c => c.key === skinId.split(':')[0]);
    return c && Array.isArray(c.variants) ? c.variants.find(x => x.id === v) || null : null;
  }
  allVariants() {
    const out = [];
    for (const c of this.skins.collections) for (const v of (c.variants || [])) for (const w of c.weapons) out.push(c.key + ':' + w + ':' + v.id);
    return out;
  }
  chromasValid(p) {
    return Array.isArray(p.chromas) ? p.chromas.filter(id => { const [c, w, v] = String(id).split(':'); return this.validSkin(c + ':' + w) && !!this.variantOf(c + ':' + w, v); }) : [];
  }
  // campos das variantes num perfil que não passou por get() (testes, perfis antigos em memória)
  chromaFields(p) {
    if (!Array.isArray(p.chromas)) p.chromas = [];
    if (!p.variant || typeof p.variant !== 'object' || Array.isArray(p.variant)) p.variant = {};
  }
  // desbloquear uma variante: tem de ter a skin, a variante tem de existir e chegar a Radianite
  unlockVariant(p, skin, v) {
    this.chromaFields(p);
    if (!this.validSkin(skin) || !p.owned.includes(skin)) return { ok: false, why: 'Skin not owned' };
    const vv = this.variantOf(skin, v);
    if (!vv) return { ok: false, why: 'Variant not available' };
    const id = skin + ':' + v;
    if (p.chromas.includes(id)) return { ok: false, why: 'Already unlocked' };
    const cost = Math.max(0, vv.cost | 0);
    if ((p.rad | 0) < cost) return { ok: false, why: 'Not enough Radianite' };
    p.rad = (p.rad | 0) - cost;
    p.chromas.push(id);
    this.dirty = true;
    return { ok: true, id, rad: p.rad };
  }
  // ---------- níveis das skins, como no Valorant: só nas skins Premium+ (as que têm efeitos), pagos em Radianite ----------
  // skins.json "levels": [{lv, name, cost, fx}] — o 1 é o que vem com a compra (modelo e acabamento); os seguintes
  // compram-se por ordem, cada arma à parte. p.levels["coleção:arma"] = nível comprado (sem entrada = 1);
  // p.lvsel["coleção:arma"] = nível escolhido para mostrar, só quando é mais baixo do que o comprado (como no Valorant)
  levelDefs() { return Array.isArray(this.skins.levels) ? this.skins.levels : []; }
  levelMax() { return Math.max(1, ...this.levelDefs().map(l => l.lv | 0)); }
  levelCost(lv) { const d = this.levelDefs().find(l => (l.lv | 0) === lv); return d ? Math.max(0, d.cost | 0) : null; }
  // skin com níveis: existe e é de um escalão com efeitos (Select e Deluxe só têm o nível 1)
  hasLevels(id) {
    if (!this.validSkin(id) || this.levelMax() < 2) return false;
    const c = this.skins.collections.find(c => c.key === id.split(':')[0]);
    return !['select', 'deluxe'].includes(c.tier);
  }
  levelFields(p) {
    if (!p.levels || typeof p.levels !== 'object' || Array.isArray(p.levels)) p.levels = {};
    if (!p.lvsel || typeof p.lvsel !== 'object' || Array.isArray(p.lvsel)) p.lvsel = {};
  }
  // nível comprado de uma skin que o jogador tem (1 se nunca comprou nenhum; 0 se não tem a skin)
  levelOf(p, id) {
    if (!Array.isArray(p.owned) || !p.owned.includes(id) || !this.validSkin(id)) return 0;
    if (!this.hasLevels(id)) return 1;
    const n = p.levels && Number.isInteger(p.levels[id]) ? p.levels[id] : 1;
    return Math.max(1, Math.min(this.levelMax(), n));
  }
  // nível que se vê na partida: o escolhido, ou o mais alto que tem
  levelShown(p, id) {
    const top = this.levelOf(p, id);
    const s = p.lvsel ? p.lvsel[id] : undefined;
    return Number.isInteger(s) && s >= 1 && s < top ? s : top;
  }
  levelsPub(p) { const o = {}; for (const id of this.ownedValid(p)) if (this.hasLevels(id)) o[id] = this.levelOf(p, id); return o; }
  lvshowPub(p) { const o = {}; for (const id of this.ownedValid(p)) if (this.hasLevels(id)) o[id] = this.levelShown(p, id); return o; }
  // comprar o nível seguinte: tem de ter a skin, a skin tem de ter níveis, por ordem e com Radianite
  unlockLevel(p, skin, lv) {
    this.levelFields(p);
    if (typeof skin !== 'string' || !this.validSkin(skin) || !Array.isArray(p.owned) || !p.owned.includes(skin)) return { ok: false, why: 'Skin not owned' };
    if (!this.hasLevels(skin)) return { ok: false, why: 'This skin has no levels' };
    const cur = this.levelOf(p, skin);
    if (lv === undefined || lv === null) lv = cur + 1;
    if (!Number.isInteger(lv) || lv < 2 || lv > this.levelMax()) return { ok: false, why: 'Level not available' };
    if (lv <= cur) return { ok: false, why: 'Already unlocked' };
    if (lv > cur + 1) return { ok: false, why: 'Unlock level ' + (cur + 1) + ' first' };
    const cost = this.levelCost(lv);
    if (cost === null) return { ok: false, why: 'Level not available' };
    if ((p.rad | 0) < cost) return { ok: false, why: 'Not enough Radianite' };
    p.rad = (p.rad | 0) - cost;
    p.levels[skin] = lv;
    delete p.lvsel[skin];   // como no Valorant: o nível novo passa a ser o que se vê
    this.dirty = true;
    return { ok: true, skin, lv, rad: p.rad };
  }
  allSkins() {
    const out = [];
    for (const c of this.skins.collections) for (const w of c.weapons) out.push({ id: c.key + ':' + w, col: c.key, weapon: w, price: this.skinPrice(c, w), tier: c.tier });
    return out;
  }
  // montra: coleção em destaque (muda à segunda-feira) + 4 ofertas diárias iguais para todos
  storefront(p) {
    const now = new Date();
    const day = Math.floor(now.getTime() / 86400000);
    const week = Math.floor((day + 3) / 7);
    const cols = this.skins.collections.filter(c => c.tier !== 'select');
    const nextDay0 = (day + 1) * 86400000;
    // sem coleções (v25.1): loja vazia, sem destaque nem ofertas
    if (!cols.length) return { t: 'store', prism: p.prism, owned: this.ownedValid(p), featured: null, daily: [], dailyEndsIn: Math.round((nextDay0 - now.getTime()) / 1000) };
    // coleção nova (campo "new" com a data de lançamento): fica em destaque nos primeiros 14 dias
    const fresh = cols.find(c => c.new && day >= Math.floor(Date.parse(c.new) / 86400000) && day < Math.floor(Date.parse(c.new) / 86400000) + 14);
    const feat = fresh || cols[week % cols.length];
    const all = this.allSkins().filter(s => s.col !== feat.key);
    let x = (day * 2654435761) >>> 0; const r = () => { x ^= x << 13; x >>>= 0; x ^= x >>> 17; x ^= x << 5; x >>>= 0; return x / 4294967296; };
    const daily = [];
    while (daily.length < 4 && all.length) { const i = Math.floor(r() * all.length); daily.push(all.splice(i, 1)[0]); }
    const bundleItems = feat.weapons.map(w => ({ id: feat.key + ':' + w, col: feat.key, weapon: w, price: this.skinPrice(feat, w), tier: feat.tier }));
    const full = bundleItems.reduce((a, s) => a + s.price, 0);
    const nextDay = (day + 1) * 86400000;
    const nextWeek = fresh ? (Math.floor(Date.parse(fresh.new) / 86400000) + 14) * 86400000 : ((week + 1) * 7 - 3) * 86400000;
    const endsIn = Math.round((nextWeek - now.getTime()) / 1000);
    // pacotes à venda ao mesmo tempo (coleções com "bundle": true), com o preço do Valorant: com faca, paga-se só
    // as armas (a faca e os extras vêm de graça); sem faca, ~33% de desconto
    // (um pacote tem de ter 2+ itens: uma coleção ainda com uma só arma vende-se como skin solta)
    const bundles = this.skins.collections.filter(c => c.bundle && c.weapons.length > 1).map(c => this.bundleOf(c, endsIn));
    const featured = bundles.length ? bundles[0] : { col: feat.key, items: bundleItems, price: bundleItems.length > 1 ? Math.round(full * 0.8 / 25) * 25 : full, full, endsIn };
    return { t: 'store', prism: p.prism, owned: this.ownedValid(p), featured, bundles,
      daily, dailyEndsIn: Math.round((nextDay - now.getTime()) / 1000), market: this.marketOf(p, now.getTime()) };
  }
  // ---------- After Hours (evento de loja): 6 ofertas escondidas por jogador, com desconto, que se viram ao tocar ----------
  // config.json "market": {name, start, end, n, offMin, offMax}; só existe entre start e end (UTC). As 6 ofertas de cada
  // jogador vêm de um sorteio fixo pelo evento e pelo id (iguais o evento todo); viradas ficam guardadas em p.market.
  marketWindow(now = Date.now()) {
    const m = this.marketCfg;
    if (!m) return null;
    const a = Date.parse(m.start), b = Date.parse(m.end) + 86400000;
    if (!(now >= a && now < b)) return null;
    return { m, endsIn: Math.round((b - now) / 1000) };
  }
  marketItems(p) {
    const m = this.marketCfg;
    const pool = this.allSkins().filter(s => s.tier !== 'select');
    const h = crypto.createHash('sha256').update('market:' + m.start + ':' + p.id).digest();
    let x = h.readUInt32LE(0) || 1; const rnd = () => { x ^= x << 13; x >>>= 0; x ^= x >>> 17; x ^= x << 5; x >>>= 0; return x / 4294967296; };
    const out = [];
    const n = Math.min(m.n || 6, pool.length);
    const steps = Math.floor(((m.offMax || 50) - (m.offMin || 15)) / 5) + 1;
    while (out.length < n && pool.length) {
      const s = pool.splice(Math.floor(rnd() * pool.length), 1)[0];
      const off = (m.offMin || 15) + 5 * Math.floor(rnd() * steps);
      out.push({ ...s, off, full: s.price, price: Math.max(5, Math.round(s.price * (1 - off / 100) / 5) * 5) });
    }
    return out;
  }
  marketState(p) {
    const ev = this.marketCfg ? this.marketCfg.start : '';
    if (!p.market || typeof p.market !== 'object' || p.market.ev !== ev || !Array.isArray(p.market.seen)) { p.market = { ev, seen: [] }; this.dirty = true; }
    return p.market;
  }
  // o que o cliente vê: as viradas com tudo, as outras só com o lugar
  marketOf(p, now = Date.now()) {
    const w = this.marketWindow(now);
    if (!w) return null;
    const st = this.marketState(p);
    const items = this.marketItems(p).map((s, i) => st.seen.includes(i) ? { i, revealed: true, ...s } : { i, revealed: false });
    return { name: w.m.name || 'After Hours', endsIn: w.endsIn, items };
  }
  marketReveal(p, i, now = Date.now()) {
    if (!this.marketWindow(now)) return false;
    const n = this.marketItems(p).length;
    if (!(i >= 0 && i < n)) return false;
    const st = this.marketState(p);
    if (!st.seen.includes(i)) { st.seen.push(i); this.dirty = true; }
    return true;
  }
  bundleOf(c, endsIn) {
    const items = c.weapons.map(w => ({ id: c.key + ':' + w, col: c.key, weapon: w, price: this.skinPrice(c, w), tier: c.tier }));
    const full = items.reduce((a, s) => a + s.price, 0);
    const guns = items.filter(s => s.weapon !== 'edge').reduce((a, s) => a + s.price, 0);
    const price = !guns ? full : (items.some(s => s.weapon === 'edge') ? guns : Math.round(full * 0.67 / 25) * 25);
    return { col: c.key, items, price, full, endsIn };
  }
  purchase(p, what) {
    const sf = this.storefront(p);
    if (!sf.featured) return { ok: false, why: 'Offer not available' };
    let items = [], price = 0;
    const bundles = sf.bundles && sf.bundles.length ? sf.bundles : [sf.featured];
    if (what === 'bundle' || String(what).startsWith('bundle:')) {
      const b = what === 'bundle' ? sf.featured : bundles.find(b => 'bundle:' + b.col === what);
      if (!b) return { ok: false, why: 'Offer not available' };
      // já tem parte do pacote: paga o preço do pacote menos o que já tem (a faca, que vinha de graça, não desconta)
      items = b.items.filter(s => !p.owned.includes(s.id));
      const knifeFree = b.items.some(x => x.weapon === 'edge') && b.items.some(x => x.weapon !== 'edge');
      const paidBase = knifeFree ? b.items.filter(x => x.weapon !== 'edge').reduce((a, x) => a + x.price, 0) : b.full;
      const ownedPaid = b.items.filter(s => p.owned.includes(s.id) && !(knifeFree && s.weapon === 'edge')).reduce((a, s) => a + s.price, 0);
      price = Math.max(0, Math.round((b.price - ownedPaid * b.price / Math.max(1, paidBase)) / 5) * 5);
    } else if (String(what).startsWith('market:')) {
      // oferta do After Hours: só depois de virada, ao preço com desconto
      const id = String(what).slice(7);
      const it = sf.market ? sf.market.items.find(x => x.revealed && x.id === id) : null;
      if (!it) return { ok: false, why: 'Offer not available' };
      items = [it]; price = it.price;
    } else {
      let s = sf.daily.find(s => s.id === what);
      for (const b of bundles) if (!s) s = b.items.find(x => x.id === what);
      if (!s) return { ok: false, why: 'Offer not available' };
      items = [s]; price = s.price;
    }
    items = items.filter(s => !p.owned.includes(s.id));
    if (!items.length) return { ok: false, why: 'Already owned' };
    if (p.prism < price) return { ok: false, why: 'Not enough Prism' };
    p.prism -= price;
    for (const s of items) { p.owned.push(s.id); this.markFresh(p, s.id); }
    this.dirty = true;
    return { ok: true, items: items.map(s => s.id), prism: p.prism };
  }
  // skin = "coleção:arma" (variante de origem) ou "coleção:arma:variante" (variante desbloqueada); '' tira a skin
  // lv (opcional) = nível a mostrar, de 1 até ao comprado
  equip(p, weapon, skin, lv) {
    this.chromaFields(p);
    this.levelFields(p);
    let v = '';
    if (typeof skin === 'string' && skin.split(':').length === 3) { const q = skin.split(':'); v = q[2]; skin = q[0] + ':' + q[1]; }
    if (skin && (!this.validSkin(skin) || !p.owned.includes(skin))) return false;
    if (skin && skin.split(':')[1] !== weapon) return false;
    if (v && (!this.variantOf(skin, v) || !p.chromas.includes(skin + ':' + v))) return false;
    const setLv = skin && lv !== undefined && lv !== null;
    if (setLv && (!Number.isInteger(lv) || lv < 1 || lv > this.levelOf(p, skin))) return false;
    if (skin) {
      p.equipped[weapon] = skin;
      if (v) p.variant[skin] = v; else delete p.variant[skin];
      if (setLv && this.hasLevels(skin)) { if (lv < this.levelOf(p, skin)) p.lvsel[skin] = lv; else delete p.lvsel[skin]; }
    } else delete p.equipped[weapon];
    this.dirty = true; return true;
  }

  // ---------- fim de partida ----------
  // res = resultado da partida (Match.finish); meta = { map, mode, rounds }
  matchResult(p, res, pid, team, meta = {}) {
    const row = res.players.find(r => r.pid === pid);
    if (!row) return null;
    // Deathmatch: ganha o 1.º lugar; o resultado guardado é «os meus abates – os do melhor dos outros»
    if (res.dm) {
      const top = Math.max(0, ...res.players.filter(r => r.pid !== pid).map(r => r.k | 0));
      return this.reward(p, row, row.place === 1, meta.rounds | 0, { map: meta.map, mode: meta.mode, score: [row.k | 0, top], now: meta.now, place: row.place | 0 });
    }
    const mine = res.score[team] | 0, theirs = res.score[1 - team] | 0;
    // desistência: 'us' (a minha equipa desistiu) ou 'them'
    const ff = res.surrender === 0 || res.surrender === 1 ? (res.surrender === team ? 'us' : 'them') : undefined;
    return this.reward(p, row, res.winner === team, meta.rounds | 0, { map: meta.map, mode: meta.mode, score: [mine, theirs], surrender: ff, now: meta.now, draw: !!res.draw });
  }
  reward(p, row, won, rounds, meta = {}) {
    const s = p.stats;
    s.matches++; if (won) s.wins++;
    s.kills += row.k; s.deaths += row.d; s.assists += row.a; s.hs += row.hs; s.hits += row.hs + row.bodyHits + row.legs; s.dmg += row.dmg; s.rounds += rounds;
    // XP por partes (o ecrã final mostra-as a encher a barra): resultado, rondas jogadas, abates e desafios do dia
    const parts = [[won ? 'Victory' : 'Match played', won ? 1000 : 500], ['Rounds played', rounds * 40], ['Kills', row.k * 20]];
    const prac = meta.mode === 'practice';
    const now = meta.now ?? Date.now();
    const daily = prac ? null : this.dailyCount(p, row, won, now);
    const weekly = prac ? null : this.weeklyCount(p, row, won, now);
    const mastery = prac ? null : this.masteryCount(p, row, won, rounds);
    if (daily && daily.xp > 0) parts.push(['Daily challenges', daily.xp]);
    if (weekly && weekly.xp > 0) parts.push(['Weekly missions', weekly.xp]);
    const xp = parts.reduce((a, q) => a + q[1], 0);
    // passe de temporada: o mesmo XP, contado à parte (não na Prática, nem fora da temporada)
    const pass = prac ? null : this.passCount(p, xp, now);
    const prism = (won ? 150 : 75) + Math.floor(row.k / 5) * 25;
    const rad = won ? RAD_WIN : RAD_LOSS;
    const level0 = p.level, xp0 = p.xp;
    p.xp += xp; p.prism += prism; p.rad = (p.rad | 0) + rad;
    while (p.xp >= this.need(p.level)) { p.xp -= this.need(p.level); p.level++; }
    const h = { at: Date.now(), won, k: row.k, d: row.d, a: row.a, acs: row.acs, agent: row.agent, rounds };
    if (meta.map) h.map = String(meta.map);
    if (meta.mode) h.mode = String(meta.mode);
    if (Array.isArray(meta.score)) h.score = [meta.score[0] | 0, meta.score[1] | 0];
    if (meta.surrender) h.ff = meta.surrender;
    if (meta.place) h.place = meta.place;
    p.history.push(h);
    while (p.history.length > HISTORY_MAX) p.history.shift();
    let rr = null;
    if (meta.mode === 'comp') {
      if (!p.rank) p.rank = { r: 6, rr: 0 };
      const d = rrDelta(won, row.acs, !!meta.draw), before = p.rank.r, rr0 = p.rank.rr | 0;
      p.rank = applyRR(p.rank, d);
      h.rr = d;
      rr = { delta: d, r: p.rank.r, rr: p.rank.rr, name: rankName(p.rank.r), up: p.rank.r > before, down: p.rank.r < before,
        from: { r: before, rr: rr0, name: rankName(before) } };
    }
    this.dirty = true;
    // xp0/level0: onde a barra começa; level/xpNow: onde acaba (o cliente calcula a necessidade de cada nível igual: need())
    return { xp, prism, rad, rr, parts, level0, xp0, level: p.level, xpNow: p.xp,
      daily: daily ? daily.list : null, dailyXp: daily ? daily.xp : 0, dailyOff: prac, mastery,
      weekly: weekly ? weekly.list : null, weeklyXp: weekly ? weekly.xp : 0, pass };
  }
  need(level) { return 2000 + level * 250; }
}

// skins que a partida usa: arma -> "coleção:arma" ou "coleção:arma:variante" (a variante escolhida dessa skin)
export function loadout(p) {
  const out = {};
  if (!p || !p.equipped) return out;
  const vm = p.variant && typeof p.variant === 'object' ? p.variant : {};
  for (const [w, id] of Object.entries(p.equipped)) out[w] = vm[id] ? id + ':' + vm[id] : id;
  return out;
}

// o que os outros veem de um jogador na partida (escolha de agente, ecrã VS, tabela): cartão, título, nível da conta,
// rank (índice, só humanos) e mestria de cada agente. Volta a validar o cartão e o título (perfil vindo do disco).
export function matchIdentity(p) {
  if (!p) return { card: 'turf', title: '', lvl: 1, rank: -1, mast: {} };
  const mast = {};
  for (const a of Object.keys(MASTERY.agents)) mast[a] = masteryLevel(p.mastery ? p.mastery[a] | 0 : 0);
  const has = (kind, id) => {
    if (!cosmeticExists(kind, id)) return false;
    if ((kind === 'card' && MASTERY.default_cards[id]) || (kind === 'title' && MASTERY.default_titles[id])) return true;
    if (passCardOrTitle(kind, id)) return Array.isArray(p.idents) && p.idents.includes(kind + ':' + id);
    return masteryRewards(id.split('_')[0], mast[id.split('_')[0]]).some(r => r.id === id);
  };
  return { card: has('card', p.card) ? p.card : 'turf', title: p.title && has('title', p.title) ? p.title : '',
    lvl: p.level | 0 || 1, rank: p.rank && typeof p.rank.r === 'number' ? p.rank.r : 6, mast };
}

// nível de cada skin que a partida usa: arma -> nível a mostrar (1..4). Os outros jogadores veem os mesmos efeitos.
// Só conta o que foi validado ao comprar (p.levels / p.lvsel); skins sem níveis (Select, Deluxe) ficam no 1.
export function loadoutLevels(p) {
  const out = {};
  if (!p || !p.equipped) return out;
  const lv = p.levels && typeof p.levels === 'object' ? p.levels : {};
  const sel = p.lvsel && typeof p.lvsel === 'object' ? p.lvsel : {};
  for (const [w, id] of Object.entries(p.equipped)) {
    const top = Number.isInteger(lv[id]) && lv[id] > 1 ? lv[id] : 1;
    out[w] = Number.isInteger(sel[id]) && sel[id] >= 1 && sel[id] < top ? sel[id] : top;
  }
  return out;
}
