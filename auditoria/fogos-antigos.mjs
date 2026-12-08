// Ocorrências da Proteção Civil: as que começaram há semanas não são notícia para quem está na rua.
// Visto a 8/12/2026: o mapa mostrava «Operações Nacionais de Assistência» de 31/03 (Leiria, Coimbra) e um «Movimento de
// massa» de 5/02 como ocorrências ativas, porque a fonte ainda as tem «Em Curso». Passam a sair as que começaram há mais
// de 7 dias (os incêndios podem durar mais: só saem passados 21 dias).
// Uso: APP=<pasta da app> tsx auditoria/fogos-antigos.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'fogos-antigos-'));
const agora = Math.floor(Date.now() / 1000);
const dia = 86400;
const base = { lat: 40.1, lng: -8.3, status: 'Em Curso', man: 2, terrain: 1, aerial: 0, district: 'Leiria', concelho: 'Leiria', location: 'Leiria' };
const lista = [
  { ...base, id: 'novo', natureza: 'Despiste', dateTime: { sec: agora - 3600 } },
  { ...base, id: 'assistencia-marco', natureza: 'Operações Nacionais de Assistência', dateTime: { sec: agora - 250 * dia } },
  { ...base, id: 'massa-8-dias', natureza: 'Movimento de massa', dateTime: { sec: agora - 8 * dia } },
  { ...base, id: 'incendio-10-dias', natureza: 'Mato', isFire: true, dateTime: { sec: agora - 10 * dia } },
  { ...base, id: 'incendio-30-dias', natureza: 'Mato', isFire: true, dateTime: { sec: agora - 30 * dia } },
  { ...base, id: 'sem-data', natureza: 'Despiste' },
];
globalThis.fetch = async () => new Response(JSON.stringify({ data: lista }), { status: 200, headers: { 'content-type': 'application/json' } });
console.log = () => {}; console.warn = () => {};
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; process.stdout.write(`${c ? 'OK     ' : 'FALHOU '} ${n} ${e}\n`); };
const F = await import(path.join(APP, 'src/server/fogosEngine.ts'));
F.obterIncidentes();
await new Promise((r) => setTimeout(r, 300));
const ids = F.obterIncidentes().incidentes.map((i) => i.id);
ok('a ocorrência de há 1 hora aparece', ids.includes('novo'), ids.join(','));
ok('a de março (Operações de Assistência) não aparece', !ids.includes('assistencia-marco'));
ok('a de há 8 dias (não incêndio) não aparece', !ids.includes('massa-8-dias'));
ok('um incêndio de há 10 dias ainda aparece', ids.includes('incendio-10-dias'));
ok('um incêndio de há 30 dias não aparece', !ids.includes('incendio-30-dias'));
ok('sem data de início, fica (não se sabe a idade)', ids.includes('sem-data'));
process.stdout.write(falhas ? `\n${falhas} falha(s)\n` : '\nTudo OK\n');
process.exit(falhas ? 1 : 0);
