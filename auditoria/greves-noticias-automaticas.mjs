// Greves anunciadas nas notícias entram na app sozinhas, e ficam até a greve acabar.
//
// O problema que isto impede (14–16/12/2026): o SMAQ convocou greves na CP (17, 18, 19–23/12 e passagem de ano), na Metro
// do Porto (31/12–9/1) e na Metro Transportes do Sul (22–23/12 e passagem de ano). A app tinha a da CP (aviso oficial) e
// a da Metro do Porto (RTP), mas não a da Metro Sul do Tejo: o site da MTS ainda não tinha aviso e as notícias diziam
// «Metro Sul» ou «dia 22, 23 e na Passagem de Ano», que o leitor não entendia. E o aviso tirado de uma notícia saía da app
// logo que a notícia saía do RSS (um ou dois dias depois), muito antes da greve.
// Fixture: RSS real do Google Notícias lido a 16/12/2026 (auditoria/fixtures/google-noticias-greves-2026-12-16.xml).
// Uso: APP=caminho-da-app tsx auditoria/greves-noticias-automaticas.mjs
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const caminho = process.env.APP || '../app';
// a memória das notícias vai para uma pasta só deste teste
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'greves-auto-'));
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };
const G = await import(`${caminho}/src/server/grevesNoticias.ts`);
const { DateTime } = await import(`${caminho}/node_modules/luxon/src/luxon.js`).catch(() => import('luxon'));
const aqui = path.dirname(fileURLToPath(import.meta.url));
const xml = fs.readFileSync(path.join(aqui, 'fixtures', 'google-noticias-greves-2026-12-16.xml'), 'utf8');

const AGORA = new Date('2026-12-16T03:00:00Z');
const dia = (iso) => DateTime.fromISO(iso).setZone('Europe/Lisbon').toISODate();
const resumo = (lista) => JSON.stringify(lista.map((a) => [a.operador, dia(a.start_datetime), dia(a.end_datetime)]));

// --- leitura do Google Notícias
const ns = G.noticiasDoRss(xml, G.FONTE_GOOGLE_NOTICIAS);
ok('lê as notícias de greve do RSS do Google Notícias', ns.length >= 40, String(ns.length));
ok('o jornal sai do fim do título («… - Público»)', ns.some((n) => n.fonte === 'Público' && n.titulo === 'Nova greve na Metro Transportes do Sul: dia 22, 23 e na Passagem de Ano'));
ok('«RTP» fica «RTP Notícias» (o mesmo nome das outras fontes)', ns.some((n) => n.fonte === 'RTP Notícias') && !ns.some((n) => n.fonte === 'RTP'));
ok('publicações de Facebook ficam de fora («31 de janeiro» errado)', !ns.some((n) => /facebook/i.test(n.fonte) || /31 de janeiro/.test(n.titulo)));
ok('no Google Notícias o resumo fica vazio (a descrição são títulos de outras notícias)', ns.every((n) => n.resumo === ''));
ok('as fontes de greves incluem o Google Notícias', G.FONTES_RSS_GREVES.some((f) => f.nome === G.FONTE_GOOGLE_NOTICIAS && /news\.google\.com\/rss\/search/.test(f.url)));

// --- avisos tirados das notícias (sem avisos oficiais)
const av = G.grevesDasNoticias(ns, AGORA);
const mts = av.filter((a) => a.operador === 'Metro Sul do Tejo');
ok('Metro Sul do Tejo: greve de 22 e 23/12 (antes ficava de fora)', mts.some((a) => dia(a.start_datetime) === '2026-12-22' && dia(a.end_datetime) === '2026-12-23'), resumo(mts));
ok('Metro Sul do Tejo: passagem de ano à parte (31/12–1/1), não uma greve de 11 dias', mts.some((a) => dia(a.start_datetime) === '2026-12-31' && dia(a.end_datetime) === '2027-01-01') && mts.length === 2, resumo(mts));
ok('Metro Sul do Tejo: região e municípios certos', mts.every((a) => a.região === 'Área Metropolitana de Lisboa' && a.municípios.includes('Almada')));
const mp = av.filter((a) => a.operador === 'Metro do Porto');
ok('Metro do Porto: um aviso de 31/12 a 9/1 (total e depois parcial)', mp.length === 1 && dia(mp[0].start_datetime) === '2026-12-31' && dia(mp[0].end_datetime) === '2027-01-09', resumo(mp));
const cp = av.filter((a) => a.operador === 'CP');
ok('CP: 17–18/12 e passagem de ano, dois avisos', cp.length === 2 && cp.some((a) => dia(a.start_datetime) === '2026-12-17' && dia(a.end_datetime) === '2026-12-18') && cp.some((a) => dia(a.start_datetime) === '2026-12-31'), resumo(cp));
ok('«perturbações até 1 de janeiro» não cria uma greve só no dia 1/1', !av.some((a) => dia(a.start_datetime) === '2027-01-01'), resumo(av));
ok('«paralisação parcial até 9 de janeiro» não cria uma greve só no dia 9/1', !av.some((a) => dia(a.start_datetime) === '2027-01-09'), resumo(av));
ok('greves do Brasil (BH, «metrô») e de outros setores (easyJet, enfermeiros) ficam de fora', av.every((a) => ['CP', 'Metro do Porto', 'Metro Sul do Tejo'].includes(a.operador)), resumo(av));
ok('todos são greves, com fonte e ligação da notícia', av.every((a) => a.tipo === 'greve' && /^Notícia — /.test(a.source) && /^https:\/\//.test(a.source_url)));

// --- com o aviso oficial da CP (17/12 a 1/1), as notícias da CP não acrescentam nada
const oficialCp = { tipo: 'greve', operador: 'CP', start_datetime: '2026-12-17T00:00:00.000Z', end_datetime: '2027-01-01T23:59:59.999Z' };
const comOficial = G.grevesDasNoticias(ns, AGORA, [oficialCp]);
ok('com aviso oficial da CP, ficam só a Metro do Porto e a Metro Sul do Tejo', !comOficial.some((a) => a.operador === 'CP') && comOficial.some((a) => a.operador === 'Metro Sul do Tejo'), resumo(comOficial));

// --- vários operadores no mesmo título
const ed = ns.filter((n) => n.fonte === 'Executive Digest');
const deEd = G.grevesDasNoticias(ed, AGORA);
ok('«greves na CP, Metro do Porto e Metro Sul … Passagem de Ano»: um aviso para cada operador', ['CP', 'Metro do Porto', 'Metro Sul do Tejo'].every((o) => deEd.some((a) => a.operador === o && dia(a.start_datetime) === '2026-12-31')), resumo(deEd));

// --- datas como os jornais as escrevem
const P = DateTime.fromISO('2026-12-14T17:00:00Z');
const dias = (t) => G.diasDaGreve(t, P).map((d) => d.toISODate()).join(',');
ok('«dia 22, 23 e na Passagem de Ano»', dias('Nova greve na Metro Transportes do Sul: dia 22, 23 e na Passagem de Ano') === '2026-12-22,2026-12-23,2026-12-31,2027-01-01', dias('Nova greve na Metro Transportes do Sul: dia 22, 23 e na Passagem de Ano'));
ok('«de 31 de dezembro a 2 de janeiro» (muda de mês)', dias('greve total de 31 de dezembro a 2 de janeiro') === '2026-12-31,2027-01-01,2027-01-02');
ok('«entre as 4h00 de dia 31 de dezembro e as 4h00 de 2 de janeiro»: o dia 2 de madrugada não conta', dias('greve total entre as 4h00 de dia 31 de dezembro e as 4h00 de 2 de janeiro') === '2026-12-31,2027-01-01');
ok('«sexta-feira e na passagem de ano»', dias('greve total na sexta-feira e na passagem de ano') === '2026-12-18,2026-12-31,2027-01-01');
ok('«há 5 dias» ou «dias 22 de dezembro» não confundem', dias('Greve no Metro do Porto: plenário há 5 dias, greve nos dias 22 e 23 de dezembro') === '2026-12-22,2026-12-23');
ok('«18 de dezembro e passagem de ano»', dias('Maquinistas da CP marcam greve total para 18 de dezembro e passagem de ano') === '2026-12-18,2026-12-31,2027-01-01');
ok('periodosDosDias separa dias que não seguem', G.periodosDosDias(G.diasDaGreve('dia 22, 23 e na Passagem de Ano', P)).length === 2);

// --- greve desconvocada
const desc = { titulo: 'Greve na Metro Sul do Tejo de 22 e 23 de dezembro desconvocada', resumo: 'O SMAQ desconvocou a greve.', fonte: 'Lusa', url: 'https://x/desc', data: '2026-12-16T01:00:00Z' };
const semMts = G.grevesDasNoticias([...ns, desc], AGORA);
ok('greve desconvocada: a de 22–23/12 sai, a da passagem de ano fica', !semMts.some((a) => a.operador === 'Metro Sul do Tejo' && dia(a.start_datetime) === '2026-12-22') && semMts.some((a) => a.operador === 'Metro Sul do Tejo' && dia(a.start_datetime) === '2026-12-31'), resumo(semMts.filter((a) => a.operador === 'Metro Sul do Tejo')));

// --- memória: a notícia sai do RSS, a greve continua na app até acabar
G._limparMemoria();
G.juntarNaMemoria(ns, AGORA.getTime(), false);
const dia28 = new Date('2026-12-28T10:00:00Z');
const daMemoria = G.juntarNaMemoria([], dia28.getTime(), false); // RSS já sem nenhuma destas notícias
const a28 = G.grevesDasNoticias(daMemoria, dia28);
ok('a 28/12, com o RSS já sem a notícia, a greve da Metro do Porto (31/12) continua', a28.some((a) => a.operador === 'Metro do Porto' && dia(a.start_datetime) === '2026-12-31'), resumo(a28));
ok('a 28/12, a greve de 22–23/12 da MTS já não aparece (acabou)', !a28.some((a) => dia(a.start_datetime) === '2026-12-22'), resumo(a28));
const depois = G.juntarNaMemoria([], new Date('2027-02-15T00:00:00Z').getTime(), false);
ok(`a memória esquece notícias com mais de ${G.DIAS_NA_MEMORIA} dias`, depois.length === 0, String(depois.length));
G._limparMemoria();
G.juntarNaMemoria(ns.slice(0, 3), AGORA.getTime(), true);
const ficheiro = path.join(process.env.PAROU_DATA_DIR, 'noticias-greves.json');
ok('a memória fica guardada em disco (sobrevive a reinícios)', fs.existsSync(ficheiro) && JSON.parse(fs.readFileSync(ficheiro, 'utf8')).noticias.length === 3);

// --- todas as fontes em falha: as guardadas continuam, e as falhas ficam à vista
const fetchOriginal = globalThis.fetch;
globalThis.fetch = async () => { throw new Error('rede em baixo'); };
try {
  const lidas = await G.noticiasDeGreves();
  ok('jornais todos sem resposta: as notícias guardadas continuam a contar', lidas.length === 3, String(lidas.length));
  const est = G.estadoDasFontesDeGreves();
  ok('jornais todos sem resposta: as falhas ficam registadas (a vigia vê)', est.erros.length === est.total && est.total === G.FONTES_RSS_GREVES.length, `${est.erros.length}/${est.total}`);
} finally {
  globalThis.fetch = fetchOriginal;
}

// --- cada pedido às fontes tem prazo (o corpo incluído)
const fonte = fs.readFileSync(`${caminho}/src/server/grevesNoticias.ts`, 'utf8');
ok('pedidos aos jornais com prazo (AbortSignal.timeout)', /signal:\s*AbortSignal\.timeout\(\d+\)/.test(fonte));

fs.rmSync(process.env.PAROU_DATA_DIR, { recursive: true, force: true });
console.log(falhas ? `\n${falhas} FALHA(S)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
