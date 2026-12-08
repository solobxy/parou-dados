// Pedidos à plataforma GO da TML com prazo: o serviço falha muitas vezes e às vezes nem responde.
// Sem prazo, um pedido às agências pendurou a sincronização dos avisos de 5 a 8/12/2026, e o mesmo podia parar
// as posições da UNIR. Simula a TML sem resposta (mas a respeitar o sinal de cancelar, como o fetch verdadeiro):
// cada leitura tem de desistir sozinha e devolver uma lista vazia.
// Uso: APP=<pasta da app> tsx auditoria/tml-pedidos-com-prazo.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'tml-prazo-'));
globalThis.fetch = (url, op = {}) => new Promise((_, rej) => {
  const s = op.signal;
  if (s) s.addEventListener('abort', () => rej(s.reason || new Error('abortado')));
});
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
console.error = () => {}; console.warn = () => {};
const T = await import(path.join(APP, 'src/server/tmlGoHubService.ts'));
const comLimite = (p, ms) => Promise.race([p.then((v) => ({ v })), new Promise((r) => setTimeout(() => r(null), ms))]);
// todos ao mesmo tempo (cada um tem o seu prazo; assim o teste demora o do mais lento, não a soma)
const t0 = Date.now();
const nomes = ['getTmlAgencies', 'getTmlLines', 'getTmlStops', 'getTmlEtas', 'getTmlAlerts'];
const rs = await Promise.all([...nomes.map((n) => comLimite(T[n](), 30_000).then((r) => [n, r, Date.now() - t0])), comLimite(T.getTmlVehiclesAudited(), 50_000).then((r) => ['getTmlVehiclesAudited', r, Date.now() - t0])]);
for (const [n, r, ms] of rs) {
  if (n === 'getTmlVehiclesAudited') ok('posições dos veículos: desiste sozinho', r !== null, `${ms} ms`);
  else ok(`${n}: desiste sozinho e devolve lista vazia`, r !== null && Array.isArray(r.v) && r.v.length === 0, `${ms} ms`);
}
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
