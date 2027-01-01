// Estatísticas da PAROU: visitas vindas de servidores de centros de dados (Alibaba Cloud) não são pessoas.
// Visto a 10/12/2026: a partir das 17:00, ~3 000 «visitantes novos» por hora, cada um com uma só abertura, repartidos por
// inglês, alemão, francês e português, a correr as páginas das paragens. Os pedidos vinham de IPs 47.79.x e 47.82.x
// (Alibaba Cloud), um IP novo em cada visita, sem cookie, com um Chrome normal no User-Agent: passavam todos os filtros
// e o dia ficou com 21 903 visitantes (as pessoas foram as ~600–700 de sempre).
// Uso: APP=<pasta da app> node --import tsx auditoria/estatisticas-centros-de-dados.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
import http from 'node:http';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'estat-nuvem-'));
console.warn = () => {};
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const { createRequire } = await import('node:module');
const express = createRequire(path.join(path.resolve(APP), 'package.json'))('express');
const E = await import(path.join(APP, 'src/server/estatisticas.ts'));
const { base } = await import(path.join(APP, 'src/server/comunidade/baseDados.ts'));
const app = express();
app.use(express.json());
E.registarRotasEstatisticas(app, { eAdmin: () => false });
const srv = http.createServer(app).listen(0, '127.0.0.1');
await new Promise((r) => srv.once('listening', r));
const porta = srv.address().port;
const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36';
const visita = (ip) => fetch(`http://127.0.0.1:${porta}/api/estatisticas/visita`, {
  method: 'POST',
  headers: { 'content-type': 'application/json', 'user-agent': UA, 'x-forwarded-for': ip, 'sec-fetch-site': 'same-origin' },
  // com a prova de pessoa que as páginas mandam desde 30/12/2026 (sinalDePessoa): nem assim contam as de centros de dados
  body: JSON.stringify({ o: 'site', i: 'en', e: 'pagina', k: 'gesto', n: 3, ms: 2500, l: true }),
});
// a tabela só é criada na primeira visita contada: sem tabela, nenhuma contou
const contar = () => { try { return Number(base().prepare('SELECT COUNT(*) AS n FROM visitas_dia').get().n); } catch { return 0; } };
for (let k = 0; k < 20; k++) await visita(`47.82.${k}.${10 + k}`);
for (let k = 0; k < 5; k++) await visita(`47.79.${k}.${30 + k}`);
ok('visitas de servidores da Alibaba Cloud (47.79.x, 47.82.x) não contam', contar() === 0, `contadas ${contar()}`);
await visita('85.240.12.34'); // fibra em Portugal
await visita('2001:818:e2a1:1100::1'); // rede móvel portuguesa (IPv6)
ok('visitas de pessoas continuam a contar', contar() === 2, `contadas ${contar()}`);
srv.close();
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
