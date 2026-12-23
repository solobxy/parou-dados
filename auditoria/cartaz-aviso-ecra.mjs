// Imagens dos avisos e das publicações desenhadas num browser a sério (Chromium): 8 avisos de zonas e tipos diferentes, as
// publicações automáticas e as novidades da app, nas 8 línguas. Nenhum texto sai das margens nem tapa o desenho. Não é num telemóvel.
// Uso: APP=<pasta da app> SAIDA=res node cartaz-aviso-ecra.mjs   (precisa do playwright e do esbuild da app)
import { chromium } from 'playwright';
import fs from 'node:fs';
import path from 'node:path';
import { LINGUAS, bem, paginaDeCartazes, resumo } from './ver-cartazes.mjs';

const APP = path.resolve(process.env.APP || path.join('..', 'app'));
const SAIDA = process.env.SAIDA || 'res';
fs.mkdirSync(SAIDA, { recursive: true });
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };

const base = { linhas: [], paragens: [], 'descrição': '', status: 'Futuro', end_datetime: null };
const AVISOS = [
  { id: 'porto-greve', tipo: 'greve', 'título': 'Greve reduz serviço do Metro esta sexta-feira', operador: 'Metro do Porto', 'região': 'Área Metropolitana do Porto', 'municípios': ['Porto'], start_datetime: '2026-11-27T00:00:00Z', end_datetime: '2026-11-27T23:59:00Z', status: 'Ativo', servico_na_greve: { linhas: [], trocos: [['Senhora da Hora', 'Estádio do Dragão'], ['Hospital São João', 'Santo Ovídio']] } },
  { id: 'coimbra-greve', tipo: 'greve', 'título': 'FESINAP convoca greve para a próxima 4ª feira', operador: 'SMTUC', 'região': 'Coimbra', 'municípios': ['Coimbra'], start_datetime: '2026-12-02T00:00:00Z', end_datetime: '2026-12-02T23:59:00Z' },
  { id: 'lisboa-avaria', tipo: 'interrupção', 'título': 'Avaria na catenária interrompe a circulação entre Benfica e Sintra durante toda a tarde de hoje', operador: 'CP', linhas: ['Sintra'], 'região': 'Área Metropolitana de Lisboa', 'municípios': ['Lisboa', 'Sintra'], start_datetime: '2026-11-27T20:10:00Z', status: 'Ativo' },
  { id: 'porto-desvio', tipo: 'desvio', 'título': 'Linhas desviadas na Avenida da Boavista por obras', operador: 'STCP', linhas: ['201', '203', '502', '505', '506', '507', '508', '600', '601', '602'], 'região': 'Área Metropolitana do Porto', 'municípios': ['Porto'], start_datetime: '2026-11-30T07:00:00Z', end_datetime: '2026-12-12T20:00:00Z' },
  { id: 'braga-obras', tipo: 'obras', 'título': 'Obras na Avenida da Liberdade alteram paragens', operador: 'TUB', linhas: ['2', '7', '43'], 'região': 'Braga', 'municípios': ['Braga'], start_datetime: '2026-11-28T08:00:00Z', end_datetime: '2026-12-20T20:00:00Z' },
  { id: 'lisboa-normal', tipo: 'outros alertas oficiais', 'título': 'Circulação normalizada na ligação Cais do Sodré – Cacilhas', operador: 'Transtejo Soflusa', 'região': 'Área Metropolitana de Lisboa', 'municípios': ['Lisboa', 'Almada'], start_datetime: '2026-11-27T19:00:00Z', status: 'Ativo' },
  { id: 'acores-tempo', tipo: 'outros alertas oficiais', 'título': 'Aviso amarelo de chuva forte e vento no arquipélago', operador: 'AzoresBus', 'região': 'Açores', 'municípios': ['Ponta Delgada'], start_datetime: '2026-11-28T06:00:00Z', end_datetime: '2026-11-28T23:00:00Z' },
  { id: 'portugal-greve', tipo: 'greve', 'título': 'Greve na CP: serviços mínimos de 8 a 10 de dezembro', operador: 'CP', 'região': 'Nacional', 'municípios': ['Portugal'], start_datetime: '2026-12-08T00:00:00Z', end_datetime: '2026-12-11T00:00:00Z' },
].map((a) => ({ ...base, ...a, external_id: a.id, published_datetime: '', source: '', source_url: '', last_update: '' }));

// publicações automáticas da Comunidade (sem transporte: fica o ícone do tipo em grande)
const DADOS = [
  { id: 'comunidade-incendio', zona: { nome: 'AROUCA', silhueta: 'centro' }, modo: null, tipo: { rotulo: 'INCÊNDIO', cor: '#FF5A2A', icone: 'chama' }, operador: 'PROTEÇÃO CIVIL', quando: 'EM CURSO', titulo: 'Incêndio grave em Arouca', cena: 'incendio', grande: 'Incêndio', linha: 'Arouca', destaque: { etiqueta: 'MEIOS NO TERRENO', texto: '320 operacionais · 6 meios aéreos' } },
  { id: 'comunidade-feriado', zona: { nome: 'PORTUGAL', silhueta: 'portugal' }, modo: null, tipo: { rotulo: 'FERIADO', cor: '#4DA3FF', icone: 'calendario' }, operador: 'FERIADO NACIONAL', quando: 'TER 08/12', titulo: 'Imaculada Conceição', cena: 'feriado', grande: 'Amanhã é feriado', linha: 'Imaculada Conceição. Horário de domingos e feriados.', destaque: { etiqueta: 'TRANSPORTES', texto: 'Horário de domingos e feriados' } },
];

const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});
const { p, erros } = await paginaDeCartazes(browser, APP);
for (const lingua of LINGUAS) {
  const res = await p.evaluate(async ({ avisos, dados, lingua }) => {
    const agora = new Date('2026-11-27T21:50:00Z');
    const out = [];
    for (const a of avisos) out.push({ id: a.id, ...(await medir(Cartaz.dadosDoCartaz(a, undefined, agora), lingua, lingua === 'pt')) });
    for (const d of dados) out.push({ id: d.id, ...(await medir(Cartaz.cartazValido(d), lingua, lingua === 'pt')) });
    for (const n of Cartaz.NOVIDADES) out.push({ id: `novidade-${n.id}`, ...(await medir(Cartaz.cartazDaNovidade(n.titulo), lingua)) });
    return out;
  }, { avisos: AVISOS, dados: DADOS, lingua });
  for (const r of res) if (r.png) fs.writeFileSync(path.join(SAIDA, `cartaz_${r.id}.png`), Buffer.from(r.png.split(',')[1], 'base64'));
  const maus = res.filter((r) => !bem(r));
  ok(`[${lingua}] ${res.length} imagens: texto dentro das margens, acima do desenho, título grande e legível`, maus.length === 0, maus.map((r) => `${r.id}: ${resumo(r)}`).join(' | '));
  if (lingua === 'pt') {
    const cena = (id) => res.find((r) => r.id === id).cena;
    ok('cada assunto tem o seu desenho', cena('porto-greve') === 'greve' && cena('lisboa-avaria') === 'interrupcao' && cena('porto-desvio') === 'desvio' && cena('braga-obras') === 'obras' && cena('lisboa-normal') === 'normal' && cena('acores-tempo') === 'chuva' && cena('comunidade-incendio') === 'incendio' && cena('comunidade-feriado') === 'feriado',
      res.slice(0, 10).map((r) => `${r.id}=${r.cena}`).join(' '));
  }
}
const jpeg = await p.evaluate(async ({ aviso, dados }) => {
  const a = await Cartaz.gerarCartaz(aviso), b = await Cartaz.gerarCartazDeDados(Cartaz.cartazValido(dados));
  return { a: [a.type, a.size], b: [b.type, b.size], fontes: document.fonts.check('800 100px "Plus Jakarta Sans"') };
}, { aviso: AVISOS[0], dados: DADOS[0] });
ok('letras da marca carregadas', jpeg.fontes);
ok('JPEG final pronto a partilhar', jpeg.a[0] === 'image/jpeg' && jpeg.a[1] > 30000 && jpeg.b[1] > 30000, JSON.stringify(jpeg));
ok('sem erros na página', erros.length === 0, erros.join(' | '));
await browser.close();
console.log(falhas ? `\n${falhas} FALHAS` : '\nTUDO OK');
process.exit(falhas ? 1 : 0);
