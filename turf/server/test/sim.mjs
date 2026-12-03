// Plays the core loop against a local server: claim, place, plant, water, wait, harvest, bag, deal, bank, casino.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
const HERE = path.dirname(new URL(import.meta.url).pathname);
const PORT = 3297, DIR = fs.mkdtempSync('/tmp/turfsim-');
const srv = spawn('node', [path.join(HERE, '..', 'server.mjs')], { env: { ...process.env, PORT, STATE_DIRECTORY: DIR }, stdio: ['ignore', 'pipe', 'inherit'] });
await new Promise(r => srv.stdout.once('data', r));
const city = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'city.json')));
let fails = 0; const check = (c, msg) => { console.log((c ? 'ok   ' : 'FAIL ') + msg); if (!c) fails++; };
function client(name) {
  const ws = new WebSocket(`ws://127.0.0.1:${PORT}/ws`); let rid = 0; const wait = new Map(); const me = { msgs: [] };
  ws.onmessage = e => { const m = JSON.parse(e.data); me.msgs.push(m); if (m.t === 'me') Object.assign(me, m); if (m.t === 'ok') me.ok = m; if (m.t === 'r' && wait.has(m.rid)) { wait.get(m.rid)(m); wait.delete(m.rid); } };
  me.open = new Promise(r => ws.onopen = r);
  me.act = (t, o = {}) => new Promise(r => { const id = ++rid; wait.set(id, r); ws.send(JSON.stringify({ t, rid: id, ...o })); });
  me.move = (x, y, z) => ws.send(JSON.stringify({ t: 'st', p: [x, y, z], y: 0, a: 0 }));
  me.hello = (pass = 'pass1234') => ws.send(JSON.stringify({ t: 'hello', pv: 4, name, pass, look: { v: 2, b: 'm', sk: 2, hr: 'buns', hc: 'vip_gold', w: { top: ['puffer', 'gold'], legs: ['jeans', 'denim'], feet: ['sneakers', 'white'] } } }));
  me.ws = ws; return me;
}
const sleep = ms => new Promise(r => setTimeout(r, ms));
const A = client('Tester'); await A.open; A.hello(); await sleep(300);
check(A.ok && A.cash === 400, 'joined with $400');
// walk (teleport in small steps) helper
const walk = async (C, x, y, z) => { const p = C.pos || C.ok.pos; let [cx, cy, cz] = p; const n = Math.ceil(Math.hypot(x - cx, z - cz) / 3); for (let i = 1; i <= n; i++) { C.move(cx + (x - cx) * i / n, y, cz + (z - cz) * i / n); await sleep(260); } C.pos = [x, y, z]; };
const studio = city.units.find(u => u.type === 'studio');
await walk(A, studio.wpos[0], studio.wpos[1], studio.wpos[2]);
let r = await A.act('claim', { u: studio.id }); check(r.ok, 'claimed ' + studio.id + ' for $' + studio.price + ' ' + (r.e || ''));
const shopPos = k => { const b = Object.entries(city.buildings).find(([, b]) => b.shop === k)[1]; return [b.x, 0.1, b.z]; };
await walk(A, ...shopPos('growshop'));
r = await A.act('buy', { k: 'pot', n: 1 }); check(r.ok, 'bought pot ' + (r.e || ''));
r = await A.act('buy', { k: 'seed_og', n: 2 }); check(r.ok, 'bought seeds ' + (r.e || ''));
r = await A.act('buy', { k: 'baggies', n: 10 }); check(r.ok, 'bought baggies ' + (r.e || ''));
await walk(A, studio.wpos[0], studio.wpos[1], studio.wpos[2]);
r = await A.act('place', { u: studio.id, k: 'pot', x: 1, y: 0, z: 1, r: 0 }); check(r.ok, 'placed pot ' + (r.e || ''));
const pid = r.id;
r = await A.act('plant', { u: studio.id, id: pid, seed: 'seed_og' }); check(r.ok, 'planted ' + (r.e || ''));
r = await A.act('water', { u: studio.id, id: pid }); check(r.ok, 'watered ' + (r.e || ''));
r = await A.act('harvest', { u: studio.id, id: pid }); check(!r.ok, 'cannot harvest early');
const B = client('Burglar'); await B.open; B.hello(); await sleep(300);
await walk(B, studio.wpos[0], studio.wpos[1], studio.wpos[2]);
r = await B.act('door', { d: 'd_' + studio.id, o: 1 }); check(!r.ok, 'claimed door is locked for others');
r = await A.act('door', { d: 'd_' + studio.id, o: 1 }); check(r.ok, 'owner opens own door');
r = await B.act('pick_start', { u: studio.id }); check(!r.ok, 'no lockpick, no picking: ' + r.e);
// slots and roulette need the casino
await walk(A, ...shopPos('casino'));
r = await A.act('slot', { bet: 5 }); check(r.ok && r.r.length === 3, 'slot spin ' + JSON.stringify(r.r) + ' win ' + r.win);
r = await A.act('roulette', { bets: [{ t: 'red', a: 5 }] }); check(r.ok, 'roulette ' + r.n + ' win ' + r.win);
r = await A.act('bj', { a: 'deal', bet: 5 }); check(r.ok, 'blackjack deal ' + JSON.stringify(r.p));
if (r.ok && !r.res) { r = await A.act('bj', { a: 'stand' }); check(r.ok && r.res, 'blackjack result ' + r.res); }
await walk(A, ...shopPos('bank'));
const cash = A.cash; r = await A.act('deposit', { n: 100 }); await sleep(300); check(r.ok && A.bank === 100 && A.cash === cash - 100, 'deposit $100');
r = await A.act('withdraw', { n: 40 }); await sleep(300); check(r.ok && A.bank === 60, 'withdraw $40');
r = await A.act('deposit', { n: 40 }); await sleep(300); check(r.ok && A.bank === 100, 'deposit back');
// food heals, lockers keep things, the pawn shop buys, clothes change
await walk(A, ...shopPos('food'));
r = await A.act('buy', { k: 'burger', n: 1 }); check(r.ok, 'bought a burger ' + (r.e || ''));
r = await A.act('eat', { k: 'burger' }); await sleep(300); check(r.ok && !(A.inv.burger > 0), 'ate the burger ' + (r.e || ''));
await walk(A, ...shopPos('lockup'));
r = await A.act('stash', { k: 'seed_og', n: 1 }); await sleep(300); check(r.ok && A.stash.seed_og === 1, 'seed stored in the locker ' + (r.e || ''));
r = await A.act('unstash', { k: 'seed_og', n: 1 }); await sleep(300); check(r.ok && !A.stash.seed_og && A.inv.seed_og >= 1, 'seed taken back ' + (r.e || ''));
await walk(A, ...shopPos('pawn'));
const c0 = A.cash; r = await A.act('sell', { k: 'seed_og', n: 1 }); await sleep(300); check(r.ok && A.cash === c0 + 8, 'pawn bought a seed for $8 ' + (r.e || ''));
await walk(A, ...shopPos('clothing'));
check(A.look && A.look.v === 2 && A.look.w.top[0] === 'tee' && A.look.hr === 'buzz' && A.look.hc === 'darkbrown', 'new account: locked items in the first look fall back to free ones');
r = await A.act('look', { look: { ...A.look, w: { ...A.look.w, top: ['muscle', 'black'] } } }); await sleep(300); check(r.ok && A.look.w.top[0] === 'tee', 'unowned muscle tee not worn');
r = await A.act('wd_buy', { k: 'w:muscle' }); await sleep(300); check(r.ok && A.wd['w:muscle'], 'bought a muscle tee ' + (r.e || ''));
r = await A.act('look', { look: { ...A.look, w: { ...A.look.w, top: ['muscle', 'black'], head: ['cap', 'red'] } } }); await sleep(300); check(r.ok && A.look.w.top[0] === 'muscle' && !A.look.w.head, 'muscle tee worn, unowned cap dropped');
r = await A.act('wd_buy', { k: 'w:puffer' }); check(!r.ok && /level/.test(r.e), 'puffer needs a level: ' + r.e);
r = await A.act('wd_buy', { k: 'p:gold' }); check(!r.ok && /VIP/.test(r.e), 'gold is VIP only: ' + r.e);
r = await A.act('wd_buy', { k: 'p:crew' }); check(!r.ok && /crew/.test(r.e), 'crew colours need a crew: ' + r.e);
r = await A.act('look', { look: { ...A.look, w: { ...A.look.w, legs: null } } }); await sleep(300); check(r.ok && A.look.w.legs, 'trousers can not be taken off');
// courier job: pick up, deliver at the address
await walk(A, ...shopPos('jobs'));
r = await A.act('courier', {}); await sleep(300); check(r.ok && A.inv.package === 1, 'courier job taken ' + (r.e || ''));
if (r.ok) {
  await walk(A, r.to[0], 0.1, r.to[1]);
  const c1 = A.cash; r = await A.act('courier', {}); await sleep(300); check(r.ok && A.cash > c1 && !A.inv.package, 'package delivered for $' + (r.pay || 0) + ' ' + (r.e || ''));
}
await walk(A, ...shopPos('bank'));
// casino outside the casino refused
r = await A.act('slot', { bet: 5 }); check(!r.ok, 'no slots outside the casino');
// fight: B punches A outside a safe zone -> B wanted
await walk(A, shopPos('bank')[0], 0.1, shopPos('bank')[2] + 20); await walk(B, shopPos('bank')[0] + 1, 0.1, shopPos('bank')[2] + 20);
r = await B.act('hit', { id: A.ok.id, w: 'fists' }); check(r.ok && r.dmg > 0, 'punch lands ' + (r.e || ''));
await sleep(200); check(B.wanted && B.wanted.why === 'Assault', 'attacker is wanted for assault');
// beat A down: carried cash goes into a bag that B can loot, A wakes at the clinic
const aCash = A.cash;
for (let i = 0; i < 40 && A.msgs.every(x => x.t !== 'down'); i++) { await B.act('hit', { id: A.ok.id, w: 'fists' }); await sleep(450); }
check(A.msgs.some(x => x.t === 'down'), 'A goes down after enough punches');
const drop = B.msgs.filter(x => x.t === 'drop' && !x.gone).pop();
check(!!drop && A.cash === 0, 'A dropped the $' + aCash + ' they carried');
if (drop) { r = await B.act('loot', { id: drop.id }); check(r.ok && r.cash === aCash, 'B looted $' + (r.cash || 0) + ' ' + (r.e || '')); }
r = await A.act('respawn', {}); await sleep(300); check(A.msgs.some(x => x.t === 'pos'), 'A wakes up at the clinic');
// release
r = await A.act('unclaim', { u: studio.id }); check(r.ok && A.inv.pot === 1, 'unclaim returns the pot');
// log back in from a 'new phone'
A.ws.close(); await sleep(200);
const A2 = client('Tester'); await A2.open; A2.hello('wrong'); await sleep(300); check(!A2.ok, 'wrong password refused');
const A3 = client('Tester'); await A3.open; A3.hello('pass1234'); await sleep(300); check(A3.ok && A3.bank === 100, 'logged back in with name and password');
srv.kill(); console.log(fails ? `${fails} FAILED` : 'ALL OK'); process.exit(fails ? 1 : 0);
