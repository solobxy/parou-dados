// Real-money VIP without Stripe: the one-time link, a signed webhook grants 30 days once, a bad signature is refused,
// and secrets sealed with /seal.pub are readable only by the server. Dev server with TURF_PAY_TEST.
import { spawn, execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
const HERE = path.dirname(new URL(import.meta.url).pathname);
const PORT = 3296, DIR = fs.mkdtempSync('/tmp/turfvip-'), WH = 'whsec_testsecret';
const srv = spawn('node', [path.join(HERE, '..', 'server.mjs')], { env: { ...process.env, PORT, STATE_DIRECTORY: DIR, TURF_DEV: '1', TURF_PAY_TEST: '1', STRIPE_WEBHOOK_SECRET: WH, TURF_PUBLIC_URL: `http://127.0.0.1:${PORT}` }, stdio: ['ignore', 'pipe', 'inherit'] });
await new Promise(r => srv.stdout.once('data', r));
let fails = 0;
const step = (ok, msg) => { console.log((ok ? 'ok   ' : 'FAIL ') + msg); if (!ok) fails++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const ws = new WebSocket(`ws://127.0.0.1:${PORT}/ws`); let rid = 0; const wait = new Map(); const me = { msgs: [] };
ws.onmessage = e => { const m = JSON.parse(e.data); me.msgs.push(m); if (m.t === 'me') Object.assign(me, m); if (m.t === 'r' && wait.has(m.rid)) { wait.get(m.rid)(m); wait.delete(m.rid); } };
await new Promise(r => ws.onopen = r);
const act = (t, o = {}) => new Promise(r => { const id = ++rid; wait.set(id, r); ws.send(JSON.stringify({ t, rid: id, ...o })); });
ws.send(JSON.stringify({ t: 'hello', pv: 4, name: 'Payer' + (Date.now() % 1000), pass: 'pass1234', look: { v: 2, b: 'm' } }));
await sleep(500);
step(me.vipPay && me.vipPay.price === '2,99 €', `price shown in the game: ${JSON.stringify(me.vipPay)}`);
const r = await act('vip_link');
step(r.ok && /\/vip\/pay\?t=/.test(r.url), `one-time link ${r.url}`);
// the pay page tries Stripe (no key here): a clean error page, never a crash
const pay = await fetch(r.url, { redirect: 'manual' });
step(pay.status === 502 || pay.status === 303, `pay page answers ${pay.status}`);
const bad = await fetch(`http://127.0.0.1:${PORT}/vip/pay?t=nope`);
step(bad.status === 410, `unknown link: ${bad.status}`);
// webhook: find our public id the way Stripe would carry it (metadata.pid)
const state = () => JSON.parse(fs.readFileSync(path.join(DIR, 'state.json'), 'utf8'));
await act('ping'); ws.send(JSON.stringify({ t: 'perf' })); await sleep(16000);   // state is saved every 15 s
const pid = Object.values(state().acc).find(a => a.name === me.name).pid;
const hook = async (body, secret = WH, t = Math.floor(Date.now() / 1000)) => {
  const raw = JSON.stringify(body); const sig = crypto.createHmac('sha256', secret).update(`${t}.${raw}`).digest('hex');
  return (await fetch(`http://127.0.0.1:${PORT}/vip/stripe`, { method: 'POST', headers: { 'stripe-signature': `t=${t},v1=${sig}`, 'content-type': 'application/json' }, body: raw })).status;
};
const ev = { type: 'checkout.session.completed', data: { object: { id: 'cs_test_1', payment_status: 'paid', amount_total: 299, metadata: { pid } } } };
step(await hook(ev, 'whsec_wrong') === 400, 'bad signature refused');
step(await hook(ev, WH, Math.floor(Date.now() / 1000) - 3600) === 400, 'old signature refused');
const vip0 = me.vip || 0;
step(await hook(ev) === 200, 'signed webhook accepted');
await sleep(300);
const days = (me.vip - Date.now()) / 864e5;
step(vip0 === 0 && days > 29.9 && days < 30.1, `VIP for ${days.toFixed(2)} days`);
step(me.msgs.some(m => m.t === 'toast' && /VIP activated/.test(m.m)), 'thank-you toast in the game');
await hook(ev); await sleep(300);
step(Math.abs((me.vip - Date.now()) / 864e5 - days) < 0.01, 'the same payment twice gives nothing more');
const unpaid = { type: 'checkout.session.completed', data: { object: { id: 'cs_test_2', payment_status: 'unpaid', metadata: { pid } } } };
await hook(unpaid); await sleep(200);
step(Math.abs((me.vip - Date.now()) / 864e5 - days) < 0.01, 'Multibanco not paid yet: nothing');
await hook({ type: 'checkout.session.async_payment_succeeded', data: { object: { id: 'cs_test_2', metadata: { pid } } } }); await sleep(300);
step((me.vip - Date.now()) / 864e5 > 59.9, 'Multibanco paid later: 30 more days');
// sealed secrets
const pub = await (await fetch(`http://127.0.0.1:${PORT}/seal.pub`)).text();
step(pub.includes('BEGIN PUBLIC KEY'), 'public key at /seal.pub');
const ct = crypto.publicEncrypt({ key: pub, padding: crypto.constants.RSA_PKCS1_OAEP_PADDING, oaepHash: 'sha256' }, Buffer.from('sk_test_abc')).toString('base64');
const priv = fs.readFileSync(path.join(DIR, 'seal.pem'), 'utf8');
const back = crypto.privateDecrypt({ key: priv, padding: crypto.constants.RSA_PKCS1_OAEP_PADDING, oaepHash: 'sha256' }, Buffer.from(ct, 'base64')).toString();
step(back === 'sk_test_abc' && (fs.statSync(path.join(DIR, 'seal.pem')).mode & 0o777) === 0o600, 'only the server can open a sealed secret (key file 600)');
console.log(fails ? `VIP FAILED (${fails})` : 'VIP OK');
srv.kill(); process.exit(fails ? 1 : 0);
