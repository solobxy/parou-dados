// A brand-new player's first hour, against a local server with normal starting money ($400, level 1):
// claim a cheap place, buy a pot and seeds, plant, water, harvest, bag, sell on the street, courier work,
// bank, clothes, a crew. Prints a journal (money, level, what went wrong) and fails on broken steps.
// Plants grow TURF_GROWX times faster so the run takes about a minute.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
const HERE = path.dirname(new URL(import.meta.url).pathname);
const PORT = 3297, DIR = fs.mkdtempSync('/tmp/turfnew-'), GROWX = 40;
const srv = spawn('node', [path.join(HERE, '..', 'server.mjs')], { env: { ...process.env, PORT, STATE_DIRECTORY: DIR, TURF_DEV: '1', TURF_NEWBIE: '1', TURF_GROWX: String(GROWX) }, stdio: ['ignore', 'pipe', 'inherit'] });
await new Promise(r => srv.stdout.once('data', r));
const city = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'city.json')));
const items = JSON.parse(fs.readFileSync(path.join(HERE, '..', '..', 'game', 'data', 'items.json')));
let fails = 0; const t0 = Date.now();
const C = (() => {
  const ws = new WebSocket(`ws://127.0.0.1:${PORT}/ws`); let rid = 0; const wait = new Map(); const me = { toasts: [] };
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.t === 'me') Object.assign(me, m); if (m.t === 'ok') me.ok = m; if (m.t === 'toast' || m.t === 'alert') me.toasts.push(m.m);
    if (m.t === 'claims') me.claims = m.c; if (m.t === 'cl') { me.claims = (me.claims || []).filter(x => x.u !== m.u).concat([m]); }
    if (m.t === 'r' && wait.has(m.rid)) { wait.get(m.rid)(m); wait.delete(m.rid); } };
  me.open = new Promise(r => ws.onopen = r);
  me.act = (t, o = {}) => new Promise(r => { const id = ++rid; wait.set(id, r); ws.send(JSON.stringify({ t, rid: id, ...o })); });
  me.at = (x, y, z) => { ws.send(JSON.stringify({ t: 'st', p: [x, y, z], y: 0, a: 0 })); me.pos = [x, y, z]; };
  me.hello = () => ws.send(JSON.stringify({ t: 'hello', pv: 4, name: 'Newbie' + (Date.now() % 10000), pass: 'pass1234', look: { v: 2, b: 'm' } }));
  return me;
})();
const sleep = ms => new Promise(r => setTimeout(r, ms));
const say = msg => console.log(`[${String(Math.round((Date.now() - t0) / 1000)).padStart(3)}s] $${String(C.cash).padStart(5)} LV${C.lvl} ${msg}`);
const step = (ok, msg) => { say((ok ? 'ok   ' : 'FAIL ') + msg); if (!ok) fails++; };
const go = async (x, y, z) => { C.at(x, y, z); await sleep(200); };
const shop = k => Object.values(city.buildings).find(b => b.shop === k);
const local = (u, wx, wz) => { const bl = city.buildings[u.b]; const a = bl.rot * Math.PI / 180; const dx = wx - bl.x, dz = wz - bl.z; return [dx * Math.cos(a) - dz * Math.sin(a), dx * Math.sin(a) + dz * Math.cos(a)]; };

await C.open; C.hello(); await sleep(500);
step(C.ok && C.cash === 400 && C.lvl === 1, `new player: $${C.cash}, level ${C.lvl}, pockets ${JSON.stringify(C.inv)}`);
const [sx, sz] = city.spawn;
// 1. a place: the cheapest free unit near the spawn
const cands = city.units.filter(u => u.price <= C.cash).map(u => [Math.hypot(u.wpos[0] - sx, u.wpos[2] - sz), u]).sort((a, b) => a[0] - b[0]);
const [dist0, home] = cands[0];
say(`nearest place I can afford: ${home.type} ${home.id} for $${home.price}, ${Math.round(dist0)} m away (${cands.length} affordable)`);
await go(home.wpos[0], home.wpos[1] + 0.1, home.wpos[2]);
let r = await C.act('claim', { u: home.id }); await sleep(200);
step(r.ok, `claimed ${home.id} ${r.e || ''}`);
// 2. grow shop
const gs = shop('growshop');
say(`Green Thumb is ${Math.round(Math.hypot(gs.x - home.wpos[0], gs.z - home.wpos[2]))} m from home`);
await go(gs.x, 0.1, gs.z);
for (const [k, n] of [['pot', 1], ['seed_og', 2], ['baggies', 10]]) {
  r = await C.act('buy', { k, n }); await sleep(150);
  step(r.ok, `bought ${n} × ${k} ($${items.items[k].price * n}) ${r.e || ''}`);
}
// 3. plant at home
await go(home.wpos[0], home.wpos[1] + 0.1, home.wpos[2]);
const [lx, lz] = local(home, home.wpos[0], home.wpos[2]);
r = await C.act('place', { u: home.id, k: 'pot', x: lx, y: home.wpos[1], z: lz, r: 0 }); await sleep(250);
step(r.ok, `placed the pot ${r.e || ''}`);
const mine = () => (C.claims || []).find(x => x.u === home.id);
const pot = () => ((mine() || {}).pl || []).find(p => p.k === 'pot');
const pid = (pot() || {}).id;
r = await C.act('plant', { u: home.id, id: pid, seed: 'seed_og' }); await sleep(250);
step(r.ok, `planted OG Kush ${r.e || ''}`);
// the objective says "plant, water": a newbie waters once, then goes off and doesn't come back to water
r = await C.act('water', { u: home.id, id: pid }); await sleep(250);
step(r.ok, `watered ${r.e || ''}`);
const growS = items.items.seed_og.grow.time / GROWX;
await go(gs.x, 0.1, gs.z);                    // wandering off
const tw = Date.now(); let lastProg = -1, stalled = false;
while (Date.now() - tw < growS * 2.2 * 1000) {
  await sleep(1000);
  const g = (pot() || {}).g; if (!g) break;
  if (g.ready) break;
  if (g.water <= 0 && g.prog === lastProg) { stalled = true; break; }
  lastProg = g.prog;
}
const g1 = (pot() || {}).g || {};
const dryToast = C.toasts.some(t => /water|dry|thirsty/i.test(t));
say(`after ${Math.round((Date.now() - tw) / 1000 * GROWX)} game-seconds away: progress ${Math.round((g1.prog || 0) * 100)}%, water ${Math.round((g1.water || 0) * 100)}%, ready ${!!g1.ready}`);
step(!stalled || dryToast, stalled ? `plant dried out at ${Math.round(g1.prog * 100)}%: ${dryToast ? 'the owner was told' : 'NOBODY TOLD THE PLAYER — it just stops growing'}` : 'plant grew without stalling');
if (!g1.ready) {
  await go(home.wpos[0], home.wpos[1] + 0.1, home.wpos[2]);
  r = await C.act('water', { u: home.id, id: pid }); await sleep(200);
  while (!((pot() || {}).g || {}).ready) { await sleep(500); const g = (pot() || {}).g || {}; if (g.water <= 0) await C.act('water', { u: home.id, id: pid }); }
}
await go(home.wpos[0], home.wpos[1] + 0.1, home.wpos[2]);
r = await C.act('harvest', { u: home.id, id: pid }); await sleep(250);
step(r.ok, `harvested ${r.n} buds ${r.e || ''}`);
// 4. bag at home, sell outside
r = await C.act('bag', { k: 'bud_og', n: 50 }); await sleep(250);
step(r.ok, `bagged ${r.n} ${r.e || ''} (inside? the server needs you in the building)`);
await go(sx, 0.1, sz);
let sold = 0, tries = 0, snitched = 0, cash0 = C.cash;
while ((C.inv.bag_og || 0) > 0 && tries < 12) {
  tries++;
  r = await C.act('deal', { k: 'bag_og', npc: 'ped' + tries }); await sleep(4100);
  if (r.ok) { sold += r.n; if (r.snitched) snitched++; }
}
step(sold > 0, `sold ${sold} bags in ${tries} offers for $${C.cash - cash0}${snitched ? `, snitched on ${snitched}×` : ''}`);
// 4b. skips and bins, pickpockets
const junk = JSON.parse(fs.readFileSync(path.join(HERE, '..', '..', 'game', 'data', 'clutter.json'))).filter(e => ['dumpster', 'wheelie_bin', 'trash_bags', 'boxes'].includes(e[0]));
step(junk.length > 100, `${junk.length} skips, bins, bags and boxes to search`);
const nearJ = junk.map((e, i) => [Math.hypot(e[1] - sx, e[3] - sz), i, e]).sort((a, b) => a[0] - b[0]).slice(0, 3);
let found = 0;
for (const [d, i, e] of nearJ) {
  await go(e[1] + 0.8, 0.1, e[3]);
  r = await C.act('search', { junk: i }); await sleep(5200);
  if (r.ok) found += Object.keys(r.got || {}).length + (r.cash ? 1 : 0);
  step(r.ok, `searched a ${e[0]} ${Math.round(d)} m from spawn: ${JSON.stringify(r.got || {})} $${r.cash || 0} ${r.e || ''}`);
}
r = await C.act('search', { junk: nearJ[0][1] }); step(!r.ok, `same skip again refused: ${r.e}`);
r = await C.act('search', { junk: 99999 }); step(!r.ok, `bad index refused: ${r.e}`);
await go(sx, 0.1, sz);
let lifted = 0, caught = 0;
for (let i = 0; i < 3; i++) {
  r = await C.act('pickpocket', { npc: 'pp' + i }); await sleep(6100);
  if (r.ok && r.caught) caught++; else if (r.ok) lifted += r.cash;
}
step(lifted > 0 || caught > 0, `pickpocketing: lifted $${lifted}, caught ${caught}×`);
r = await C.act('pickpocket', { npc: 'pp0' }); step(!r.ok, `same pocket again refused: ${r.e}`);
await sleep(300);
const dl = (C.daily || {}).list || [];
step(dl.length === 3, `today's contracts: ${dl.map(x => `${x.t} ${x.have}/${x.n} $${x.pay}${x.done ? ' DONE' : ''}`).join(' · ')}`);
// 5. courier work
const jc = shop('jobs');
await go(jc.x, 0.1, jc.z);
r = await C.act('courier'); await sleep(200);
step(r.ok && r.to, `courier job: deliver ${Math.round(Math.hypot(r.to[0] - jc.x, r.to[1] - jc.z))} m away ${r.e || ''}`);
if (r.ok) {
  await go(r.to[0], 0.1, r.to[1]);
  const c1 = C.cash; r = await C.act('courier'); await sleep(200);
  step(r.ok, `delivered for $${C.cash - c1} ${r.e || ''}`);
}
// 6. bank, clothes, crew
const bk = shop('bank'); await go(bk.x, 0.1, bk.z);
r = await C.act('deposit', { n: Math.floor(C.cash / 2) }); await sleep(200);
step(r.ok, `banked half: bank $${C.bank} ${r.e || ''}`);
const cl = shop('clothing'); await go(cl.x, 0.1, cl.z);
const cheap = Object.entries(items.wear).filter(([k, w]) => (w.price || 0) > 0 && !w.vip && !(w.lvl > 1) && !w.ach && !w.crew && !w.turf).sort((a, b) => a[1].price - b[1].price)[0];
if (cheap) { r = await C.act('wd_buy', { k: 'w:' + cheap[0] }); await sleep(200); step(r.ok, `bought ${cheap[1].name} ($${cheap[1].price}) ${r.e || ''}`); }
r = await C.act('gang_create', { name: 'Newbies' + (Date.now() % 1000), tag: 'NB' + (Date.now() % 100) }); await sleep(200);
say(`start a crew: ${r.ok ? 'ok' : r.e}`);
say(`contracts at the end: ${((C.daily || {}).list || []).map(x => `${x.k} ${x.have}/${x.n}${x.done ? ' DONE' : ''}`).join(' · ')}`);
say(`after the first loop: cash $${C.cash}, bank $${C.bank}, level ${C.lvl}, xp ${C.xp}, achievements ${JSON.stringify(C.ach)}`);
srv.kill();
console.log(fails ? `NEWBIE ${fails} FAILED` : 'NEWBIE OK');
process.exit(fails ? 1 : 0);
