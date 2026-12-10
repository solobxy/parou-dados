// Gun buddies (como no Valorant): uma por arma (menos a faca), a grátis vai sozinha para a pistola de início,
// comprar com Prism, equipar validado no servidor, os outros veem-nas (roster da partida), ponto de prisão medido
// para todos os modelos de arma. Uso: node test/buddies_test.mjs
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { World } from '../world.mjs';
import { Nav } from '../nav.mjs';
import { Match } from '../match.mjs';
import { Profiles } from '../profiles.mjs';
import { COS, BUDDY_WEAPONS, buddyLoadout, FREE_BUDDIES } from '../cosmetics.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const G = p => path.join(here, '../../game', p);
const J = f => JSON.parse(fs.readFileSync(G('data/' + f), 'utf8'));
const cfg = J('config.json'), wj = J('weapons.json'), skins = J('skins.json');
const weapons = []; for (const w of wj.list) weapons[w.id] = w;
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };

// ---------- dados ----------
ok(COS.buddies.length >= 8 && new Set(COS.buddies.map(b => b.id)).size === COS.buddies.length, '8+ buddies sem ids repetidos');
ok(FREE_BUDDIES.length === 1, 'uma buddy grátis: ' + FREE_BUDDIES);
ok(COS.buddies.every(b => b.free || b.pass || b.price > 0), 'buddies pagas têm preço (as do passe não se vendem)');
ok(COS.buddies.every(b => fs.existsSync(G('assets/cosmetics/buddies/' + b.id + '.png'))), 'cada buddy tem ícone (assets/cosmetics/buddies)');
const gd = fs.readFileSync(G('src/game/gun_buddy.gd'), 'utf8');
ok(COS.buddies.every(b => gd.includes('"' + b.id + '":')), 'cada buddy tem modelo em gun_buddy.gd');
ok(!BUDDY_WEAPONS.has('edge') && BUDDY_WEAPONS.has('vanguard') && BUDDY_WEAPONS.has('pulse') && BUDDY_WEAPONS.size === wj.list.filter(w => w.cls !== 'melee').length, 'todas as armas levam buddy menos a faca');
// ponto de prisão medido em todos os modelos de arma (de origem e das skins)
const pts = J('buddy_points.json').points;
const models = fs.readdirSync(G('assets/weapons')).filter(f => f.endsWith('.glb')).map(f => f.slice(0, -4)).filter(m => !m.startsWith('knife') && !m.startsWith('edge'));
ok(models.every(m => Array.isArray(pts[m]) && pts[m].length === 3 && pts[m][0] < 0), 'ponto em todos os ' + models.length + ' modelos, no lado esquerdo (x<0)');

// ---------- perfil ----------
const pr = new Profiles(fs.mkdtempSync(path.join(os.tmpdir(), 'buddies-')), skins);
const key = 'e'.repeat(32);
const p = pr.get(key);
ok(pr.pub(p).buddies[COS.buddyDefault] === FREE_BUDDIES[0], 'perfil novo: a grátis na pistola de início (' + COS.buddyDefault + ')');
ok(pr.pub(p).cos.includes('buddy:' + FREE_BUDDIES[0]), 'perfil novo: tem a grátis');
ok(pr.equipBuddy(p, COS.buddyDefault, '').ok && !p.buddies[COS.buddyDefault], 'tirar a buddy');
pr.get(key);
ok(!p.buddies[COS.buddyDefault], 'tirada continua tirada (a grátis só vai sozinha uma vez)');
const paid = COS.buddies.find(b => !b.free);
ok(!pr.equipBuddy(p, 'vanguard', paid.id).ok, 'equipar buddy que não tem: recusa');
const prism0 = p.prism;
ok(pr.buyCosmetic(p, 'buddy:' + paid.id).ok && p.prism === prism0 - paid.price, 'comprar buddy: paga ' + paid.price);
ok(!pr.buyCosmetic(p, 'buddy:' + paid.id).ok, 'comprar outra vez: recusa');
ok(!pr.buyCosmetic(p, 'buddy:' + FREE_BUDDIES[0]).ok, 'comprar a grátis: recusa');
ok(pr.equipBuddy(p, 'vanguard', paid.id).ok && pr.equipBuddy(p, 'phase', paid.id).ok, 'a mesma buddy em duas armas');
ok(!pr.equipBuddy(p, 'edge', paid.id).ok, 'faca: sem buddy');
ok(!pr.equipBuddy(p, 'nada', paid.id).ok && !pr.equipBuddy(p, 7, paid.id).ok, 'arma desconhecida: recusa');
ok(!pr.equipBuddy(p, 'vanguard', 'nada').ok && !pr.equipBuddy(p, 'vanguard', 3).ok, 'buddy desconhecida: recusa');
ok(pr.equipBuddy(p, 'vanguard', FREE_BUDDIES[0]).ok && p.buddies.vanguard === FREE_BUDDIES[0], 'uma por arma: a nova substitui');
ok(JSON.stringify(pr.pub(p).buddies) === JSON.stringify({ vanguard: FREE_BUDDIES[0], phase: paid.id }), 'perfil público: ' + JSON.stringify(pr.pub(p).buddies));
p.buddies.halberd = COS.buddies.filter(b => !b.free)[1].id;   // adulterado no disco
ok(!('halberd' in buddyLoadout(p)), 'a partida só leva buddies que o jogador tem');
pr.get(key);
ok(!('halberd' in p.buddies), 'ao carregar, o perfil limpa buddies que não tem');
p.prism = 1;
ok(pr.buyCosmetic(p, 'buddy:' + COS.buddies.filter(b => !b.free)[2].id).why === 'Not enough Prism', 'sem Prism: recusa');
{ const t = pr.get('f'.repeat(32)); pr.setName(t, 'dinis'); ok(COS.buddies.every(b => pr.pub(t).cos.includes('buddy:' + b.id)), 'conta de teste: todas as buddies'); }

// ---------- na partida: os outros veem ----------
{
  const map = J(cfg.map), w = new World(map);
  const m = new Match({ id: 't', world: w, nav: new Nav(w), cfg, weapons, agents: J('agents.json').list, mode: 'unrated', penTable: wj.pen });
  const h = m.addPlayer({ name: 'eu', conn: { json() {}, realtime() {} }, profile: p, team: 0 });
  const b = m.addPlayer({ name: 'b', bot: true, team: 1 });
  const ro = m.roster();
  ok(JSON.stringify(ro.find(r => r.pid === h.pid).bud) === JSON.stringify(buddyLoadout(p)), 'roster leva as buddies do jogador');
  ok(ro.find(r => r.pid === b.pid).bud.vanguard === FREE_BUDDIES[0], 'bots com a grátis');
}

console.log(fails ? `\n${fails} FALHA(S)` : '\nBUDDIES OK');
process.exit(fails ? 1 : 0);
