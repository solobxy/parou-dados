// New systems against a local dev server: searching bins and furniture, crafting at a workbench, crews and turf.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
const HERE = path.dirname(new URL(import.meta.url).pathname);
const PORT = 3298, DIR = fs.mkdtempSync('/tmp/turfsim2-');
const srv = spawn('node', [path.join(HERE, '..', 'server.mjs')], { env: { ...process.env, PORT, STATE_DIRECTORY: DIR, TURF_DEV: '1', TURF_FAST: '1' }, stdio: ['ignore', 'pipe', 'inherit'] });
await new Promise(r => srv.stdout.once('data', r));
const city = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'city.json')));
const items = JSON.parse(fs.readFileSync(path.join(HERE, '..', '..', 'game', 'data', 'items.json')));
let fails = 0; const check = (c, msg) => { console.log((c ? 'ok   ' : 'FAIL ') + msg); if (!c) fails++; };
function client(name) {
  const ws = new WebSocket(`ws://127.0.0.1:${PORT}/ws`); let rid = 0; const wait = new Map(); const me = { msgs: [] };
  ws.onmessage = e => { const m = JSON.parse(e.data); me.msgs.push(m); if (m.t === 'me') Object.assign(me, m); if (m.t === 'ok') me.ok = m; if (m.t === 'r' && wait.has(m.rid)) { wait.get(m.rid)(m); wait.delete(m.rid); } };
  me.open = new Promise(r => ws.onopen = r);
  me.act = (t, o = {}) => new Promise(r => { const id = ++rid; wait.set(id, r); ws.send(JSON.stringify({ t, rid: id, ...o })); });
  me.move = (x, y, z) => ws.send(JSON.stringify({ t: 'st', p: [x, y, z], y: 0, a: 0 }));
  me.hello = (pass = 'pass1234') => ws.send(JSON.stringify({ t: 'hello', pv: 4, name, pass, look: { v: 2, b: 'm', sk: 2, hr: 'buns', hc: 'vip_gold', w: { top: ['puffer', 'gold'], legs: ['jeans', 'denim'], feet: ['sneakers', 'white'] } } }));
  return me;
}
const sleep = ms => new Promise(r => setTimeout(r, ms));
const walk = async (C, x, y, z) => { C.move(x, y, z); await sleep(150); C.pos = [x, y, z]; };   // dev server: no speed check
const A = client('Smith'); await A.open; A.hello(); await sleep(300);
const B = client('Jones'); await B.open; B.hello(); await sleep(300);
check(A.ok && A.lvl >= 5, 'dev accounts at level ' + A.lvl);
// --- bins
const b0 = city.bins[0], b1 = city.bins[1];
await walk(A, b0[0] + 1, 0.1, b0[1]);
let r = await A.act('search', { bin: 0 }); check(r.ok, 'searched a bin: ' + JSON.stringify(r.got || {}) + ' $' + (r.cash || 0) + ' ' + (r.e || ''));
await sleep(5200);
r = await A.act('search', { bin: 0 }); check(!r.ok && /Already/.test(r.e), 'same bin twice refused: ' + r.e);
await walk(A, b1[0] + 1, 0.1, b1[1]);
r = await A.act('search', { bin: 1 }); check(r.ok || /Easy/.test(r.e), 'second bin: ' + (r.e || 'ok'));
r = await A.act('search', { bin: 1 }); check(!r.ok, 'spam refused: ' + r.e);
r = await A.act('search', { bin: 5 }); check(!r.ok && /closer/.test(r.e), 'far bin refused: ' + r.e);
// --- furniture in an empty flat (unclaimed) and in your own place
const ci = city.containers.findIndex(c => c[1] === 'closet');
const ct = city.containers[ci], U = city.units.find(u => u.id === ct[0]);
await sleep(5200); await walk(A, ct[2], U.wpos[1] + 0.1, ct[3]);
r = await A.act('search', { i: ci }); check(r.ok, 'searched a closet in an empty flat ' + JSON.stringify(r.got || {}) + ' ' + (r.e || ''));
check(!A.wanted, 'empty flat: not wanted');
// --- crafting
const bpos = Object.values(city.buildings).find(b => b.shop === 'hardware');
await walk(A, bpos.x, 0.1, bpos.z);
r = await A.act('buy', { k: 'scrap_metal', n: 20 }); check(r.ok, 'bought scrap ' + (r.e || ''));
r = await A.act('buy', { k: 'workbench', n: 1 }); check(r.ok, 'bought a workbench ' + (r.e || ''));
r = await A.act('buy', { k: 'hammer', n: 1 }); check(r.ok, 'bought a hammer ' + (r.e || ''));
const home = city.units.find(u => u.type === 'studio' && u.id !== ct[0]);
await walk(A, home.wpos[0], home.wpos[1] + 0.1, home.wpos[2]);
r = await A.act('craft_start', { r: 'pipe' }); check(!r.ok && /workbench/.test(r.e), 'no bench, no crafting: ' + r.e);
r = await A.act('claim', { u: home.id }); check(r.ok, 'claimed ' + home.id + ' ' + (r.e || ''));
// place the bench at the door-side spot the player stands on (local coords of the unit centre)
const bl = city.buildings[home.b]; const a = bl.rot * Math.PI / 180;
const dx = home.wpos[0] - bl.x, dz = home.wpos[2] - bl.z; const lx = dx * Math.cos(a) - dz * Math.sin(a), lz = dx * Math.sin(a) + dz * Math.cos(a);
r = await A.act('place', { u: home.id, k: 'workbench', x: lx, y: home.wpos[1], z: lz, r: 0 }); check(r.ok, 'placed the bench ' + (r.e || ''));
r = await A.act('craft_start', { r: 'pipe' }); check(r.ok && r.secs === items.recipes.pipe.time, 'crafting a pipe takes ' + r.secs + 's ' + (r.e || ''));
r = await A.act('craft', { r: 'pipe' }); check(!r.ok && /quick/.test(r.e), 'instant craft refused: ' + r.e);
r = await A.act('craft_start', { r: 'pipe' }); await sleep(items.recipes.pipe.time * 1000);
const scrap0 = A.inv.scrap_metal;
r = await A.act('craft', { r: 'pipe' }); await sleep(250); check(r.ok && A.inv.pipe === 1 && A.inv.scrap_metal === scrap0 - 3, 'crafted a lead pipe ' + (r.e || ''));
r = await A.act('craft_start', { r: 'zip_gun' }); check(!r.ok && /Blueprint/.test(r.e), 'zip gun needs the blueprint: ' + r.e);
r = await A.act('craft_start', { r: 'sledgehammer' }); check(r.ok, 'sledgehammer recipe accepted ' + (r.e || ''));
// --- crews
r = await A.act('gang_create', { name: 'Calder Kings', tag: 'ck', col: 3 }); check(r.ok && r.g && r.g.tag === 'CK', 'crew founded ' + (r.e || ''));
const gid = r.g && r.g.id;
r = await B.act('gang_create', { name: 'Calder Kings', tag: 'CK' }); check(!r.ok, 'duplicate crew refused: ' + r.e);
r = await A.act('gang_invite', { name: 'Jones' }); check(r.ok, 'invited Jones ' + (r.e || ''));
await sleep(200); const inv = B.msgs.find(m => m.t === 'ginv'); check(!!inv && inv.g.id === gid, 'Jones got the invite');
r = await B.act('gang_join', { g: gid }); check(r.ok, 'Jones joined ' + (r.e || ''));
await sleep(200); check(B.gang && B.gang.id === gid && B.gang.rank === 'member', 'Jones is a member');
// friendly fire
const blk = city.blocks.find(b => b.district === 'industrial');
const cx = (blk.rect[0] + blk.rect[2]) / 2, cz = (blk.rect[1] + blk.rect[3]) / 2;
await walk(A, cx, 0.1, cz); await walk(B, cx + 1, 0.1, cz);
r = await B.act('hit', { id: A.ok.id, w: 'fists' }); check(!r.ok && /crew/.test(r.e), 'no hurting your own crew: ' + r.e);
r = await B.act('gang_chat', { m: 'yo' }); await sleep(200); check(A.msgs.some(m => m.t === 'gchat' && m.m === 'yo'), 'crew chat reaches the crew');
// take the block (TURF_FAST)
for (let i = 0; i < 20 && !A.msgs.some(m => m.t === 'turf' && m.b === blk.id && m.g === gid); i++) { A.move(cx, 0.1, cz); B.move(cx + 1, 0.1, cz); await sleep(1000); }
check(A.msgs.some(m => m.t === 'turf' && m.b === blk.id && m.g === gid), 'crew took block ' + blk.id);
// bank
r = await A.act('gang_bank', { n: 500 }); check(r.ok && r.bank === 500, 'crew bank deposit ' + (r.e || ''));
r = await B.act('gang_bank', { n: -100 }); check(!r.ok, 'members cannot withdraw: ' + r.e);
r = await A.act('gang_rank', { name: 'Jones' }); check(r.ok, 'Jones made lieutenant');
r = await B.act('gang_leave', {}); check(r.ok, 'Jones left');
r = await A.act('gang_leave', {}); await sleep(200); check(r.ok && A.msgs.some(m => m.t === 'gang' && m.del === gid), 'last one out disbands the crew');
srv.kill(); console.log(fails ? `${fails} FAILED` : 'ALL OK'); process.exit(fails ? 1 : 0);
