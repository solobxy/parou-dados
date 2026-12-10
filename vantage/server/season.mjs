// VANTAGE - passe de temporada (como o passe de batalha do Valorant, só o trilho grátis).
// Dados em game/data/season.json (o cliente lê o mesmo ficheiro). O XP do passe é o mesmo XP que a conta ganha nas
// partidas (com desafios diários e missões semanais), contado à parte; a Prática não conta. Escalão 1 logo de início,
// o escalão n (n >= 2) pede tierXp.first + tierXp.step*(n-2) XP a mais do que o anterior. Os prémios são dados ao chegar
// ao escalão (no servidor; o cliente só mostra).
import fs from 'node:fs';
import { sprayDef, buddyDef } from './cosmetics.mjs';

export const SEASON = JSON.parse(fs.readFileSync(new URL('../game/data/season.json', import.meta.url), 'utf8'));
export const TIER_MAX = SEASON.tiers.length;
const T_START = Date.parse(SEASON.start), T_END = Date.parse(SEASON.end);

// XP que o escalão n pede a mais do que o anterior (o 1 não pede nada)
export function tierCost(n) { return n <= 1 ? 0 : SEASON.tierXp.first + SEASON.tierXp.step * (n - 2); }
// XP total para chegar ao escalão n
export function tierTotal(n) {
  n = Math.max(1, Math.min(TIER_MAX, n | 0));
  const a = SEASON.tierXp.first, s = SEASON.tierXp.step;
  return (n - 1) * a + s * (n - 2) * (n - 1) / 2;
}
// escalão com este XP (1..TIER_MAX)
export function tierOf(xp) {
  let t = 1;
  while (t < TIER_MAX && xp >= tierTotal(t + 1)) t++;
  return t;
}
// { tier, inTier, need } para a barra (no último escalão: need 0)
export function tierProgress(xp) {
  const t = tierOf(xp);
  if (t >= TIER_MAX) return { tier: t, inTier: 0, need: 0 };
  return { tier: t, inTier: xp - tierTotal(t), need: tierCost(t + 1) };
}

// a temporada está a decorrer? (start <= agora < end, UTC)
export function seasonActive(now = Date.now()) { return now >= T_START && now < T_END; }
export function seasonEndsIn(now = Date.now()) { return Math.max(0, Math.round((T_END - now) / 1000)); }
export function seasonStartsIn(now = Date.now()) { return Math.max(0, Math.round((T_START - now) / 1000)); }

// prémios do trilho até ao escalão t
export function tierRewards(t = TIER_MAX) { return SEASON.tiers.filter(r => r.tier <= t); }

// cartões e títulos do passe: escalão onde se ganham (0 se não for do passe)
export function passItemTier(kind, id) {
  if (typeof id !== 'string') return 0;
  const r = SEASON.tiers.find(r => r.kind === kind && r.id === id);
  return r ? r.tier : 0;
}
export function passCardOrTitle(kind, id) {
  return (kind === 'card' && !!SEASON.cards[id]) || (kind === 'title' && !!SEASON.titles[id]);
}

// validação dos dados (o teste chama isto): cada prémio aponta para algo que existe
export function checkSeason(skins) {
  const bad = [];
  const seen = new Set();
  SEASON.tiers.forEach((r, i) => {
    if (r.tier !== i + 1) bad.push('escalão fora de ordem: ' + JSON.stringify(r));
    const key = r.kind + ':' + (r.id ?? '');
    if (r.id && seen.has(key)) bad.push('prémio repetido: ' + key);
    seen.add(key);
    if (r.kind === 'card' && !SEASON.cards[r.id]) bad.push('cartão sem nome: ' + r.id);
    else if (r.kind === 'title' && !SEASON.titles[r.id]) bad.push('título sem texto: ' + r.id);
    else if (r.kind === 'spray' && !(sprayDef(r.id) && sprayDef(r.id).pass === SEASON.id)) bad.push('spray do passe em falta: ' + r.id);
    else if (r.kind === 'buddy' && !(buddyDef(r.id) && buddyDef(r.id).pass === SEASON.id)) bad.push('buddy do passe em falta: ' + r.id);
    else if (r.kind === 'skin') {
      const [col, w] = String(r.id).split(':');
      const c = skins && skins.collections.find(c => c.key === col);
      if (!c || !c.weapons.includes(w)) bad.push('skin que não existe: ' + r.id);
    } else if ((r.kind === 'rad' || r.kind === 'prism') && !(r.amount > 0)) bad.push('moeda sem quantidade: ' + JSON.stringify(r));
    else if (!['card', 'title', 'spray', 'buddy', 'skin', 'rad', 'prism'].includes(r.kind)) bad.push('tipo desconhecido: ' + r.kind);
  });
  return bad;
}
