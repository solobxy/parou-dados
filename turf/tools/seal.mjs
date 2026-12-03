// Seals a secret for the TURF server: only the server (which holds the private key) can read it.
// usage: node tools/seal.mjs <public key file (from /srv/seal.pub)> NAME=value [NAME=value ...]
// Updates turf/server/secrets.sealed.json; commit that file (never the plain values).
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
const HERE = path.dirname(new URL(import.meta.url).pathname);
const [pubFile, ...pairs] = process.argv.slice(2);
if (!pubFile || !pairs.length) { console.error('usage: node tools/seal.mjs seal.pub NAME=value ...'); process.exit(1); }
const pub = fs.readFileSync(pubFile, 'utf8');
const out = path.join(HERE, '..', 'server', 'secrets.sealed.json');
let j = {}; try { j = JSON.parse(fs.readFileSync(out, 'utf8')); } catch (e) { }
for (const p of pairs) {
  const i = p.indexOf('='); if (i < 1) continue;
  j[p.slice(0, i)] = crypto.publicEncrypt({ key: pub, padding: crypto.constants.RSA_PKCS1_OAEP_PADDING, oaepHash: 'sha256' }, Buffer.from(p.slice(i + 1))).toString('base64');
}
fs.writeFileSync(out, JSON.stringify(j, null, 1) + '\n');
console.log('sealed:', Object.keys(j).join(', '));
