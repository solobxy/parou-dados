// Avisos dos sites dos operadores: uma página de lista (secção de notícias ou comunicados) não é um aviso.
// Visto a 8/12/2026: a ligação «Comunicados» da página de avisos da Transtejo Soflusa era lida como um aviso; o título era só
// o nome do site e o texto juntava as notícias do ano todo, uma delas com «greve». Resultado: uma «greve» da Transtejo
// Soflusa de 13/06/2026 a 26/05/2027, com o texto cheio de restos da página.
// fixtures/ttsl-2026-12-08.json.gz: as páginas reais desse dia (avisos, notícias e comunicados).
// Uso: APP=<pasta da app> node --import tsx auditoria/avisos-paginas-de-lista.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'avisos-lista-'));
globalThis.fetch = async () => new Response('sem rede no teste', { status: 503 });
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const A = await import(path.join(APP, 'src/server/avisosOperadores.ts'));
const DIR = path.join(path.dirname(fileURLToPath(import.meta.url)), 'fixtures');
const P = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(DIR, 'ttsl-2026-12-08.json.gz'))).toString('utf8'));
const agora = new Date('2026-12-08T18:00:00Z');
const site = A.SITES_OPERADORES.find((s) => s.operador === 'Transtejo Soflusa');
const base = 'https://ttsl.pt/avisos/';
const links = [...new Set([...A.ligacoesDeGreve(P[base], base), ...A.ligacoesDeServico(P[base], base)])];
ok('a secção «Comunicados» não é lida como um aviso', !links.includes('https://ttsl.pt/noticias/comunicados/'), links.filter((u) => !u.includes('/avisos/')).join(' '));
ok('os avisos da página continuam a ser lidos (plenários, Trafaria)', links.some((u) => u.includes('plenario-ttsl-9-dez')) && links.some((u) => u.includes('trafaria-porto-brandao-belem-6-dez')), String(links.length));
const a = A.avisoDoSite(site, 'https://ttsl.pt/noticias/comunicados/', P['https://ttsl.pt/noticias/comunicados/'], agora);
ok('a página de comunicados não dá greve nenhuma', !a, a ? `${a.tipo}: ${a.título} ${a.start_datetime} → ${a.end_datetime}` : '');
const b = A.avisoDoSite(site, 'https://ttsl.pt/noticias/', P['https://ttsl.pt/noticias/'], agora);
ok('nem a página de notícias', !b, b ? `${b.tipo}: ${b.título}` : '');
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
