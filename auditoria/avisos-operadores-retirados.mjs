// Avisos dos sites dos operadores: o que o site deixou de mostrar (ou que já não se lê como aviso) sai da lista.
// Visto a 8/12/2026: depois de corrigido o leitor, a «greve» falsa da Transtejo Soflusa continuou na app, porque os avisos
// destes sites nunca saíam da memória (nem da cópia em disco). Regra: com a página de avisos do operador a responder, um aviso
// sai se a ligação dele já não está na página, ou se a página dele foi lida e já não dá aviso. Se só a página do aviso falhar
// (ligação ainda lá), fica, para uma falha de rede não apagar uma greve verdadeira.
// Usa as páginas reais da Transtejo Soflusa (fixtures/ttsl-2026-12-08.json.gz).
// Uso: APP=<pasta da app> node --import tsx auditoria/avisos-operadores-retirados.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';
const APP = process.env.APP || '../parou';
const PASTA = fs.mkdtempSync(path.join(os.tmpdir(), 'avisos-retirados-'));
process.env.PAROU_DATA_DIR = PASTA;
const DIR = path.join(path.dirname(fileURLToPath(import.meta.url)), 'fixtures');
const P = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(DIR, 'ttsl-2026-12-08.json.gz'))).toString('utf8'));
const FONTE = 'Operadores — avisos oficiais';
globalThis.fetch = async (url) => {
  const u = String(url);
  if (P[u]) return new Response(P[u], { status: 200, headers: { 'content-type': 'text/html' } });
  return new Response('sem rede no teste', { status: 503 });
};
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; process.stdout.write(`${c ? 'OK     ' : 'FALHOU '} ${n} ${e}\n`); };
const agora = Date.now();
const ini = new Date(agora - 30 * 86400_000).toISOString(), fim = new Date(agora + 200 * 86400_000).toISOString();
const aviso = (id, url, titulo) => [`${FONTE}:${id}`, { id, external_id: id, tipo: 'greve', status: 'Ativo', operador: 'Transtejo Soflusa', título: titulo, descrição: 'x', source: FONTE, source_url: url, start_datetime: ini, end_datetime: fim, content_hash: 'h', municípios: [], região: 'AML', linhas_afetadas: [] }];
const entradas = [
  aviso('falsa', 'https://ttsl.pt/noticias/comunicados/', 'Transtejo Soflusa'), // página de lista: já não dá aviso
  aviso('sumiu', 'https://ttsl.pt/avisos/greve-que-ja-nao-esta-no-site/', 'Greve na Transtejo'), // ligação já não está na página
  aviso('rede', 'https://ttsl.pt/avisos/plenario-ttsl-9-dez/', 'Plenário TTSL | 9 dez.'), // ligação na página, mas a página falha
];
fs.writeFileSync(path.join(PASTA, 'avisos-em-memoria.json'), JSON.stringify({ em: agora - 60_000, versao: 2, entradas }));
console.log = () => {}; console.warn = () => {}; console.error = () => {};
const C = await import(path.join(APP, 'src/server/centralAlertsEngine.ts'));
// a página do plenário de 9/12 falha nesta leitura (para provar que um erro de rede não apaga o aviso)
delete P['https://ttsl.pt/avisos/plenario-ttsl-9-dez/'];
await C.runCentralAlertsSync();
const ids = (await C.getCentralAlerts({})).filter((a) => a.source === FONTE && a.operador === 'Transtejo Soflusa').map((a) => a.id);
ok('a «greve» falsa (página de comunicados) sai', !ids.includes('falsa'), ids.join(','));
ok('o aviso cuja ligação já não está no site sai', !ids.includes('sumiu'));
ok('o aviso cuja página só falhou nesta leitura fica', ids.includes('rede'));
process.stdout.write(falhas ? `\n${falhas} falha(s)\n` : '\nTudo OK\n');
process.exit(falhas ? 1 : 0);
