// Centro de alertas: uma sincronização de cada vez (falha vista nos registos de 29/11/2026: logo a seguir a um reinício,
// cada pedido a /api/central-alerts começava outra sincronização das 8 fontes oficiais, de 1,5 em 1,5 s).
// Simula 20 pedidos ao mesmo tempo com os avisos velhos e as fontes lentas (300 ms): tem de haver UMA sincronização,
// e todos os pedidos recebem a mesma lista. Depois de acabar, um pedido novo com os avisos frescos não sincroniza.
// Uso: APP=<pasta da app> tsx auditoria/alertas-uma-sincronizacao.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'alertas-'));
let pedidosRede = 0;
globalThis.fetch = async () => { pedidosRede++; await new Promise((r) => setTimeout(r, 300)); return new Response('[]', { status: 200, headers: { 'content-type': 'application/json' } }); };
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
let sincronizacoes = 0;
const log = console.log;
console.log = (...a) => { if (String(a[0]).includes('A sincronizar alertas oficiais')) sincronizacoes++; else if (!String(a[0]).startsWith('[')) log(...a); };
const A = await import(path.join(APP, 'src/server/centralAlertsEngine.ts'));
const respostas = await Promise.all(Array.from({ length: 20 }, () => A.getCentralAlerts({})));
ok('20 pedidos ao mesmo tempo com os avisos velhos: uma só sincronização', sincronizacoes === 1, `${sincronizacoes} sincronizações, ${pedidosRede} pedidos às fontes`);
ok('todos os pedidos recebem uma lista', respostas.every((r) => Array.isArray(r)));
const antes = sincronizacoes;
await A.getCentralAlerts({});
ok('logo a seguir, com os avisos frescos, um pedido novo não sincroniza', sincronizacoes === antes, `${sincronizacoes - antes} sincronizações`);
console.log = log;
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
