// VANTAGE - contas (chave do dispositivo), progresso, inventário de skins e loja (Prism ganho a jogar).
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const START_PRISM = 6000;
const HISTORY_MAX = 50;   // partidas guardadas por jogador (carreira)
// contas de teste (mesmo nome que dá dinheiro infinito na partida): todas as skins e Prism à vontade
const TESTERS = new Set((process.env.VANTAGE_TESTERS ?? 'dinis').split(',').map(x => x.trim().toLowerCase()).filter(Boolean));

// Competitivo (como no Valorant): 8 escalões × 3 divisões e Radiante; 0–99 RR por divisão. Começa em Prata 1.
export const RANKS = ['Iron', 'Bronze', 'Silver', 'Gold', 'Platinum', 'Diamond', 'Ascendant', 'Immortal'];
export const RANK_MAX = RANKS.length * 3;   // 24 = Radiante
export function rankName(r) { return r >= RANK_MAX ? 'Radiant' : RANKS[Math.floor(r / 3)] + ' ' + (r % 3 + 1); }
// RR de uma partida: ganhar +15..+28, perder −8..−22; o desempenho (ACS) mexe até ±6
export function rrDelta(won, acs) {
  const perf = Math.max(-6, Math.min(6, Math.round(((acs || 0) - 200) / 25)));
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
        owned: [], fresh: [], equipped: {}, stats: { matches: 0, wins: 0, kills: 0, deaths: 0, assists: 0, hs: 0, hits: 0, dmg: 0, rounds: 0 }, history: [] };
      this.byId.set(id, p); this.dirty = true;
    }
    if (!Array.isArray(p.fresh)) p.fresh = [];       // perfis antigos: nada conta como novo
    if (!Array.isArray(p.history)) p.history = [];
    if (!p.rank || typeof p.rank.r !== 'number') p.rank = { r: 6, rr: 0 };   // Prata 1
    this.unlockTester(p);
    this.cleanEquipped(p);
    return p;
  }
  unlockTester(p) {
    if (!TESTERS.has(String(p.name || '').trim().toLowerCase())) return;
    const all = this.allSkins().map(s => s.id);
    if (all.some(id => !p.owned.includes(id)) || p.prism < 500000) {
      for (const id of all) if (!p.owned.includes(id)) this.markFresh(p, id);
      p.owned = [...new Set([...p.owned, ...all])];
      p.prism = Math.max(p.prism, 999999);
      this.dirty = true;
    }
  }
  setName(p, name) {
    name = String(name || '').trim().replace(/\s+/g, ' ');
    if (!/^[\p{L}\p{N} _.-]{3,16}$/u.test(name)) return false;
    p.name = name; this.dirty = true; this.unlockTester(p); return true;
  }
  pub(p) {
    this.cleanEquipped(p);
    return { id: p.id, name: p.name, tag: p.tag, xp: p.xp, level: p.level, prism: p.prism, owned: this.ownedValid(p), fresh: this.freshValid(p), equipped: p.equipped, stats: p.stats, history: p.history.slice(-10),
      rank: { r: p.rank ? p.rank.r : 6, rr: p.rank ? p.rank.rr : 0, name: rankName(p.rank ? p.rank.r : 6) } };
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
    if (!p.equipped || typeof p.equipped !== 'object') { p.equipped = {}; this.dirty = true; return; }
    for (const [w, id] of Object.entries(p.equipped)) {
      if (!this.validSkin(id) || id.split(':')[1] !== w) { delete p.equipped[w]; this.dirty = true; }
    }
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
      daily, dailyEndsIn: Math.round((nextDay - now.getTime()) / 1000) };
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
  equip(p, weapon, skin) {
    if (skin && (!this.validSkin(skin) || !p.owned.includes(skin))) return false;
    if (skin && skin.split(':')[1] !== weapon) return false;
    if (skin) p.equipped[weapon] = skin; else delete p.equipped[weapon];
    this.dirty = true; return true;
  }

  // ---------- fim de partida ----------
  // res = resultado da partida (Match.finish); meta = { map, mode, rounds }
  matchResult(p, res, pid, team, meta = {}) {
    const row = res.players.find(r => r.pid === pid);
    if (!row) return null;
    const mine = res.score[team] | 0, theirs = res.score[1 - team] | 0;
    // desistência: 'us' (a minha equipa desistiu) ou 'them'
    const ff = res.surrender === 0 || res.surrender === 1 ? (res.surrender === team ? 'us' : 'them') : undefined;
    return this.reward(p, row, res.winner === team, meta.rounds | 0, { map: meta.map, mode: meta.mode, score: [mine, theirs], surrender: ff });
  }
  reward(p, row, won, rounds, meta = {}) {
    const s = p.stats;
    s.matches++; if (won) s.wins++;
    s.kills += row.k; s.deaths += row.d; s.assists += row.a; s.hs += row.hs; s.hits += row.hs + row.bodyHits + row.legs; s.dmg += row.dmg; s.rounds += rounds;
    const xp = (won ? 1000 : 500) + rounds * 40 + row.k * 20;
    const prism = (won ? 150 : 75) + Math.floor(row.k / 5) * 25;
    p.xp += xp; p.prism += prism;
    while (p.xp >= this.need(p.level)) { p.xp -= this.need(p.level); p.level++; }
    const h = { at: Date.now(), won, k: row.k, d: row.d, a: row.a, acs: row.acs, agent: row.agent, rounds };
    if (meta.map) h.map = String(meta.map);
    if (meta.mode) h.mode = String(meta.mode);
    if (Array.isArray(meta.score)) h.score = [meta.score[0] | 0, meta.score[1] | 0];
    if (meta.surrender) h.ff = meta.surrender;
    p.history.push(h);
    while (p.history.length > HISTORY_MAX) p.history.shift();
    let rr = null;
    if (meta.mode === 'comp') {
      if (!p.rank) p.rank = { r: 6, rr: 0 };
      const d = rrDelta(won, row.acs), before = p.rank.r;
      p.rank = applyRR(p.rank, d);
      h.rr = d;
      rr = { delta: d, r: p.rank.r, rr: p.rank.rr, name: rankName(p.rank.r), up: p.rank.r > before, down: p.rank.r < before };
    }
    this.dirty = true;
    return { xp, prism, rr };
  }
  need(level) { return 2000 + level * 250; }
}
