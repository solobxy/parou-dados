// City police (NPC officers): dispatch when nobody is on duty, heat levels, being seen, losing them,
// getting caught or shot down, hitting an officer, no dispatch while a player cop is on duty, and the
// chase being shared with people nearby. Runs against a local dev server.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
const HERE = path.dirname(new URL(import.meta.url).pathname);
const PORT = 3298, DIR = fs.mkdtempSync('/tmp/turfpol-');
const srv = spawn('node', [path.join(HERE, '..', 'server.mjs')], { env: { ...process.env, PORT, STATE_DIRECTORY: DIR, TURF_DEV: '1' }, stdio: ['ignore', 'pipe', 'inherit'] });
await new Promise(r => srv.stdout.once('data', r));
const city = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'city.json')));
let fails = 0; const t0 = Date.now();
const sleep = ms => new Promise(r => setTimeout(r, ms));
const say = msg => console.log(`[${String(Math.round((Date.now() - t0) / 1000)).padStart(3)}s] ${msg}`);
const step = (ok, msg) => { say((ok ? 'ok   ' : 'FAIL ') + msg); if (!ok) fails++; };
const client = name => {
  const ws = new WebSocket(`ws://127.0.0.1:${PORT}/ws`); let rid = 0; const wait = new Map(); const me = { name, msgs: [] };
  ws.onmessage = e => { const m = JSON.parse(e.data); me.msgs.push(m); if (m.t === 'me') Object.assign(me, m); if (m.t === 'ok') me.id = m.id;
    if (m.t === 'r' && wait.has(m.rid)) { wait.get(m.rid)(m); wait.delete(m.rid); } };
  me.open = new Promise(r => ws.onopen = r);
  me.act = (t, o = {}) => new Promise(r => { const id = ++rid; wait.set(id, r); ws.send(JSON.stringify({ t, rid: id, ...o })); });
  me.raw = o => ws.send(JSON.stringify(o));
  me.at = (x, z) => ws.send(JSON.stringify({ t: 'st', p: [x, 0.1, z], y: 0, a: 0 }));
  me.last = t => [...me.msgs].reverse().find(m => m.t === t);
  me.hello = () => ws.send(JSON.stringify({ t: 'hello', pv: 4, name: name + (Date.now() % 1000), pass: 'pass1234', look: { v: 2, b: 'm' } }));
  return me;
};
const [sx, sz] = city.spawn;
const A = client('Ana'), B = client('Bru'), C = client('Cop'), D = client('Dan');
for (const x of [A, B, C, D]) { await x.open; x.hello(); }
await sleep(600);
// everyone on the street near the spawn, a metre apart
A.at(sx, sz); B.at(sx + 1, sz); C.at(sx + 2, sz); D.at(sx + 3, sz); await sleep(300);

// 1. assault with nobody on duty: wanted level 2, a patrol is sent
let r = await A.act('hit', { id: B.id, w: 'fists' }); await sleep(250);
step(r.ok && A.wanted && A.wanted.lvl === 2, `A hits B: wanted ${JSON.stringify(A.wanted)}`);
step(A.pol && A.pol.lvl === 2 && A.pol.eta >= 6 && A.pol.eta <= 22, `patrol sent: ${JSON.stringify(A.pol)}`);
// 2. seen by an officer: wanted for at least 20 s more
const left0 = A.wanted.left;
r = await A.act('npcpol', { k: 'seen' }); await A.act('ping'); await sleep(100);
r = await A.act('npcpol', { k: 'hit' }); await sleep(250);
step(A.wanted.lvl === 3 && A.pol.lvl === 3 && A.wanted.why === 'Assaulting an officer', `hit an officer: heat ${A.wanted.lvl}, patrol ${A.pol.lvl}`);
step(A.wanted.left >= Math.max(left0, 19), `still wanted ${A.wanted.left} s (was ${left0})`);
// 3. shot by an officer at heat 3
const hp0 = A.hp;
r = await A.act('npcpol', { k: 'hurt', dmg: 14 }); await sleep(200);
const hurt = A.last('hurt');
step(r.ok && hurt && hurt.dmg === 14, `shot: hp ${hp0} -> ${hurt && hurt.hp}`);
r = await A.act('npcpol', { k: 'hurt', dmg: 14 });
step(!r.ok && r.e === 'Too fast', `second shot right away refused (${r.e})`);
r = await A.act('npcpol', { k: 'hurt', dmg: 99 }); await sleep(500);
step(A.last('hurt').dmg <= 14, `damage capped at 14 (got ${A.last('hurt').dmg})`);
// 4. B: a fresh crime (hits D); can't lose the police in the first seconds
r = await B.act('hit', { id: D.id, w: 'fists' }); await sleep(250);
step(B.wanted && B.pol, `B hits D: wanted, patrol ${JSON.stringify(B.pol)}`);
r = await B.act('npcpol', { k: 'lost' });
step(!r.ok && r.e === 'Too soon', `lost at once refused (${r.e})`);
// 5. A gets caught: jail, fine, the patrol is called off, everyone hears about it
await sleep(2900);
const cash0 = A.cash;
r = await A.act('npcpol', { k: 'caught' }); await sleep(300);
const jail = A.last('jailed');
step(r.ok && jail && jail.by === 'Port Calder PD' && A.jail > 0 && !A.wanted && !A.pol, `caught: ${JSON.stringify(jail)} jail ${A.jail}s`);
step(A.cash < cash0 && jail.fine === cash0 - A.cash, `fined $${cash0 - A.cash} of $${cash0}`);
step(D.msgs.some(m => m.t === 'feed' && /Police arrested/.test(m.m)), 'the arrest is in the feed');
r = await A.act('npcpol', { k: 'caught' });
step(!r.ok, `caught again from jail refused (${r.e})`);
// 6. the chase is shared with people nearby
B.raw({ t: 'npcp', u: [[0, sx + 10, 0, sz, 1.2, 3], [1, sx + 6, 0, sz + 2, 0.4, 3], ['x']] }); await sleep(250);
const seen = D.last('npcp');
step(seen && seen.id === B.id && seen.u.length === 2 && seen.u[0][0] === 0, `D sees B's patrol: ${JSON.stringify(seen)}`);
// 7. B loses them: wanted ends soon, an achievement and a contract stat
await sleep(5000);
r = await B.act('npcpol', { k: 'lost' }); await sleep(300);
step(r.ok && B.wanted && B.wanted.left <= 12 && B.pol && B.pol.lost === 1, `B lost them: wanted ${B.wanted && B.wanted.left}s, patrol ${JSON.stringify(B.pol)}`);
step(B.ach.includes('getaway') && (B.stats.escapes || 0) === 1, `achievement ${B.ach.includes('getaway')}, escapes ${B.stats.escapes}`);
r = await B.act('npcpol', { k: 'caught' });
step(!r.ok && r.e === 'They gave up', `caught after losing them refused (${r.e})`);
// 8. a player cop on duty: no patrol for new crimes; when they go off duty a patrol is sent
const st = Object.values(city.buildings).find(b => b.shop === 'police');
C.at(st.x, st.z); await sleep(300);
r = await C.act('duty', { on: true }); await sleep(200);
step(r.ok && C.duty, `C on duty ${r.e || ''}`);
C.at(sx + 2, sz); await sleep(300);
r = await D.act('hit', { id: C.id, w: 'fists' }); await sleep(300);
step(D.wanted && !D.pol, `D hits a cop on duty: wanted, no NPC patrol (${JSON.stringify(D.pol)})`);
step(C.msgs.some(m => m.t === 'alert' && m.k === 'crime'), 'the cop on duty gets the alert');
r = await C.act('duty', { on: false }); await sleep(1600);
step(D.pol && D.pol.lvl >= 2, `cop off duty: patrol sent to D ${JSON.stringify(D.pol)}`);
// 9. performance report from a phone, summarised at /perf
D.raw({ t: 'perf', v: '0.6.0', dev: 'SM-A546B', gpu: 'Mali-G68', os: 'Android 14', cores: 8, mem: 5.6, scr: '2340x1080', q: 1, sc: 0.7, fps: 41, low: 22, spk: 3, worst: 180, wat: 'downtown · b123 apartment fl2', at: 'downtown', in: true, dr: 410, tr: 0.62 });
D.raw({ t: 'perf', fps: 99 });   // too soon after the first: ignored
await sleep(300);
const perf = await (await fetch(`http://127.0.0.1:${PORT}/perf`)).json();
const dev = perf.devices.find(x => x.device.startsWith('SM-A546B'));
step(perf.reports === 1 && dev && dev.fps_median === 41 && dev.worst_frames[0].at.includes('b123'), `/perf: ${JSON.stringify(dev)}`);
step(fs.readFileSync(path.join(DIR, 'perf.jsonl'), 'utf8').trim().split('\n').length === 1, 'kept in perf.jsonl');
// 10. hands up: arrested on the spot with half the fine and time
await sleep(3000);
const dc = D.cash;
r = await D.act('npcpol', { k: 'surrender' }); await sleep(300); if (!r.ok) console.log('surrender reply', JSON.stringify(r), JSON.stringify(D.pol), JSON.stringify(D.wanted));
const dj = D.last('jailed');
step(r.ok && dj && dj.gaveUp && dj.secs === 45 && dj.fine === Math.floor(dc * 0.2 * 0.5), `surrendered: ${JSON.stringify(dj)}`);
console.log(fails ? `POLICE FAILED (${fails})` : 'POLICE OK');
srv.kill(); process.exit(fails ? 1 : 0);
