// Ocorrências da Proteção Civil na Comunidade: as que a fonte já não mostra têm de passar a «Resolvida».
// Visto a 8/12/2026: 205 acidentes de 30/11 e 1/12 continuavam «Ativa». A limpeza só mexe nas fontes que responderam bem,
// e reconhece-as pelo nome; o resumo da recolha dizia «Proteção Civil & ANEPC» e as ocorrências «Proteção Civil (via
// Fogos.pt)», por isso as da Proteção Civil nunca eram fechadas.
// Faz a recolha a sério (com a rede simulada), importa, e depois corre a limpeza sem a ocorrência na fonte.
// Uso: APP=<pasta da app> tsx auditoria/ocorrencias-anepc-resolvidas.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'anepc-'));
const agora = Math.floor(Date.now() / 1000);
const acidente = { id: '2026999', natureza: 'Colisão rodoviária', lat: 41.15, lng: -8.61, status: 'Em Curso', man: 4, terrain: 2, aerial: 0, district: 'Porto', concelho: 'Porto', location: 'Porto, Porto, Bonfim', dateTime: { sec: agora - 1800 } };
globalThis.fetch = async (url) => {
  if (String(url).includes('fogos.pt')) return new Response(JSON.stringify({ data: [acidente] }), { status: 200, headers: { 'content-type': 'application/json' } });
  return new Response('sem rede no teste', { status: 503 });
};
console.log = () => {}; console.warn = () => {}; console.error = () => {};
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; process.stdout.write(`${c ? 'OK     ' : 'FALHOU '} ${n} ${e}\n`); };
const F = await import(path.join(APP, 'src/server/fogosEngine.ts'));
F.obterIncidentes();
await new Promise((r) => setTimeout(r, 300));
const I = await import(path.join(APP, 'src/server/ingestionEngine.ts'));
const C = await import(path.join(APP, 'src/server/comunidade/conteudo.ts'));
const { result, occurrences } = await I.runAllPublicSourcesIngestion();
const daPC = occurrences.filter((o) => String(o.externalId || '').startsWith('anepc-'));
ok('a recolha traz o acidente da Proteção Civil', daPC.length === 1, String(daPC.length));
const fontesOk = (result?.details || []).filter((d) => d?.status === 'success').map((d) => String(d.sourceName));
ok('a Proteção Civil conta como fonte que respondeu, com o mesmo nome das ocorrências', daPC.length > 0 && fontesOk.includes(daPC[0].sourceName), `${fontesOk.join(' | ')} / ${daPC[0]?.sourceName}`);
C.importarOcorrenciasPublicas(occurrences);
const estado = () => C.listarOcorrencias ? (C.listarOcorrencias(false).find((o) => String(o.externalId || o.id).includes('anepc-2026999')) || {}).status : undefined;
// A fonte já não mostra o acidente: a limpeza tem de o fechar
const r = C.resolverOcorrenciasPublicasAusentes([], fontesOk);
ok('sem o acidente na fonte, a ocorrência passa a «Resolvida»', r.resolvidas >= 1, JSON.stringify(r));
if (typeof C.listarOcorrencias === 'function') ok('e aparece como «Resolvida»', estado() === 'Resolvida', String(estado()));
process.stdout.write(falhas ? `\n${falhas} falha(s)\n` : '\nTudo OK\n');
process.exit(falhas ? 1 : 0);
