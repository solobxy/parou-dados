// Centro de alertas: uma fonte pendurada não pode parar os avisos para sempre.
// Falha vista no servidor a 8/12/2026: a sincronização de 5/12 às 12:51 começou e nunca acabou (o pedido às agências da TML
// não tinha prazo e o corpo da resposta da Carris Metropolitana e do IPMA era lido sem prazo). Como só corre uma sincronização
// de cada vez, todos os pedidos seguintes ficaram à espera dessa: greves, alterações e avisos parados durante 3 dias.
// Simula fontes que nunca respondem e que nem ligam ao sinal de cancelar: a sincronização tem de acabar na mesma,
// com as outras fontes lidas, e a seguinte tem de poder correr.
// Uso: APP=<pasta da app> tsx auditoria/alertas-fonte-pendurada.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'alertas-pendurada-'));
process.env.PAROU_PRAZO_FONTE_AVISOS_MS = '3000';
const nunca = () => new Promise(() => {});
const corpoSemFim = () => new Response(new ReadableStream({ start() {} }), { status: 200, headers: { 'content-type': 'application/json' } });
let lidasCp = 0;
globalThis.fetch = async (url) => {
  const u = String(url);
  if (u.includes('/agencies')) return nunca(); // TML: nunca responde
  if (u.includes('api.carrismetropolitana.pt/v2/alerts')) return corpoSemFim(); // cabeçalhos chegam, o corpo não
  if (u.includes('ipma.pt')) return corpoSemFim();
  if (u.includes('cp.pt')) { lidasCp++; return new Response('[]', { status: 200, headers: { 'content-type': 'application/json' } }); }
  return new Response('[]', { status: 200, headers: { 'content-type': 'application/json' } });
};
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const log = console.log;
console.log = (...a) => { if (!String(a[0]).startsWith('[')) log(...a); };
console.warn = () => {}; console.error = () => {};
const A = await import(path.join(APP, 'src/server/centralAlertsEngine.ts'));
const comLimite = (p, ms) => Promise.race([p.then((v) => ({ v })), new Promise((r) => setTimeout(() => r(null), ms))]);
let t0 = Date.now();
const r1 = await comLimite(A.runCentralAlertsSync(), 15_000);
ok('com fontes penduradas, a sincronização acaba', r1 !== null, `${Date.now() - t0} ms`);
ok('as outras fontes foram lidas', lidasCp >= 1, `CP lida ${lidasCp} vez(es)`);
const emFalha = A.saudeDasFontes().map((f) => f.fonte).join(' | ');
ok('as fontes penduradas contam como em falha', /Carris Metropolitana/.test(emFalha) && /IPMA/.test(emFalha), emFalha);
t0 = Date.now();
const r2 = await comLimite(A.runCentralAlertsSync(), 15_000);
ok('a sincronização seguinte também corre e acaba', r2 !== null && lidasCp >= 2, `${Date.now() - t0} ms, CP lida ${lidasCp} vez(es)`);
t0 = Date.now();
const lista = await comLimite(A.getCentralAlerts({}), 15_000);
ok('um pedido aos avisos responde', lista !== null && Array.isArray(lista.v), `${Date.now() - t0} ms`);
ok('a hora da última leitura está disponível', typeof A.ultimaSincronizacao === 'function' && Date.now() - A.ultimaSincronizacao() < 60_000);
console.log = log;
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
