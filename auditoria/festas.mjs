// Felicitações e épocas do ano na Comunidade, todos os anos, sem ninguém fazer nada (src/utils/festas.ts e a decisão em
// src/server/comunidade/avisosDecisao.ts):
// - datas certas (Páscoa calculada, Carnaval, Corpo de Deus, Dia dos Açores) em vários anos;
// - as festas pedidas existem, cada uma com imagem própria válida, texto curto (sem cortes) e nota de horários quando é feriado;
// - num ano inteiro simulado hora a hora, cada festa sai UMA vez, no dia certo e na sua janela; nunca de madrugada;
// - greves passam à frente; a Passagem de ano dispensa o «Amanhã é feriado» do dia 1.
// Uso: APP=<pasta da app> node --import tsx festas.mjs
import path from 'path';
import { pathToFileURL } from 'url';

const APP = process.env.APP || '../app';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };
const imp = (f) => import(pathToFileURL(path.resolve(APP, f)).href);

const F = await imp('src/utils/festas.ts');
const D = await imp('src/server/comunidade/avisosDecisao.ts');
const C = await imp('src/utils/cartazAviso.ts');

// ---------------------------------------------------------------- datas
const iso = (d) => d.toISOString().slice(0, 10);
const pascoas = { 2024: '2024-03-31', 2025: '2025-04-20', 2026: '2026-04-05', 2027: '2027-03-28', 2028: '2028-04-16', 2030: '2030-04-21', 2038: '2038-04-25' };
for (const [ano, esperado] of Object.entries(pascoas)) ok(`[datas] Páscoa de ${ano} = ${esperado}`, iso(F.domingoDePascoa(Number(ano))) === esperado, iso(F.domingoDePascoa(Number(ano))));
const de = (ano, chave) => F.festasDoAno(ano).find((f) => f.id === `${chave}-${ano}`)?.data;
ok('[datas] Carnaval 2027 = 9/2 (Páscoa − 47)', de(2027, 'carnaval') === '2027-02-09', de(2027, 'carnaval'));
ok('[datas] Sexta-feira Santa 2027 = 26/3', de(2027, 'sexta-feira-santa') === '2027-03-26', de(2027, 'sexta-feira-santa'));
ok('[datas] Corpo de Deus 2027 = 27/5 (Páscoa + 60)', de(2027, 'corpo-de-deus') === '2027-05-27', de(2027, 'corpo-de-deus'));
ok('[datas] Dia dos Açores 2027 = 17/5 (segunda-feira do Espírito Santo)', de(2027, 'dia-dos-acores') === '2027-05-17', de(2027, 'dia-dos-acores'));
ok('[datas] Santo António sai na véspera (noite de 12 para 13/6)', de(2026, 'santo-antonio') === '2026-06-12');
ok('[datas] São João sai na véspera (noite de 23 para 24/6)', de(2026, 'sao-joao') === '2026-06-23');
ok('[datas] Natal 25/12, Ano Novo 1/1, Passagem de ano 31/12', de(2026, 'natal') === '2026-12-25' && de(2027, 'ano-novo') === '2027-01-01' && de(2026, 'passagem-de-ano') === '2026-12-31');

// ---------------------------------------------------------------- conteúdo
const PEDIDAS = ['natal', 'ano-novo', 'pascoa', 'carnaval', '25-abril', '1-maio', 'santo-antonio', 'sao-joao'];
const NACIONAIS = ['ano-novo', 'sexta-feira-santa', 'pascoa', '25-abril', '1-maio', 'corpo-de-deus', '10-junho', '15-agosto', '5-outubro', '1-novembro', '1-dezembro', '8-dezembro', 'natal'];
for (const ano of [2026, 2027, 2031]) {
  const lista = F.festasDoAno(ano);
  const chaves = lista.map((f) => f.id.replace(`-${ano}`, ''));
  ok(`[${ano}] as festas pedidas estão todas (Natal, Ano Novo, Páscoa, Carnaval, 25 de Abril, 1.º de Maio, Santo António, São João)`, PEDIDAS.every((k) => chaves.includes(k)), PEDIDAS.filter((k) => !chaves.includes(k)).join(','));
  ok(`[${ano}] e todos os feriados nacionais`, NACIONAIS.every((k) => chaves.includes(k)), NACIONAIS.filter((k) => !chaves.includes(k)).join(','));
  ok(`[${ano}] ids únicos e com o ano (nunca se repete)`, new Set(lista.map((f) => f.id)).size === lista.length && lista.every((f) => f.id.endsWith(`-${ano}`)));
  const maus = lista.filter((f) => f.titulo.length > 90 || f.texto.length > 600 || !C.cartazValido(f.cartaz) || !f.whatsapp.includes('parou.pt') || !/^\*.+\*\n/.test(f.whatsapp) || f.janela[0] < 8 || f.janela[1] > 22);
  ok(`[${ano}] títulos ≤ 90, textos ≤ 600 (sem cortes), imagem válida, texto do WhatsApp pronto, só de dia`, maus.length === 0, maus.map((f) => f.id).join(','));
  const semNota = lista.filter((f) => NACIONAIS.includes(f.id.replace(`-${ano}`, '')) && !/horário|horários|viagens/.test(f.texto));
  ok(`[${ano}] feriados com nota sobre os horários dos transportes`, semNota.length === 0, semNota.map((f) => f.id).join(','));
  ok(`[${ano}] Santo António em Lisboa e São João no Porto (imagem da cidade)`, lista.find((f) => f.id.startsWith('santo-antonio')).cartaz.zona.silhueta === 'lisboa' && lista.find((f) => f.id.startsWith('sao-joao')).cartaz.zona.silhueta === 'porto');
  const repetidos = lista.filter((f, i) => lista.findIndex((g) => g.texto === f.texto) !== i);
  ok(`[${ano}] cada festa com texto próprio`, repetidos.length === 0);
}

// ---------------------------------------------------------------- um ano inteiro, hora a hora
{
  const estado = { jaPublicados: new Set(), ultimoPorGrupo: new Map(), naoUrgentes: [], ultimoNaoUrgenteMs: 0 };
  const saidas = [];
  const inicio = Date.UTC(2027, 0, 1, 0, 0);
  for (let t = inicio; t < Date.UTC(2028, 0, 1); t += 3600_000) {
    const dia = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Lisbon' }).format(new Date(t));
    const hora = Number(new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Lisbon', hour: '2-digit', hourCycle: 'h23' }).format(new Date(t)));
    const s = {
      agoraMs: t, hora, jaPublicados: estado.jaPublicados, ultimoPorGrupo: estado.ultimoPorGrupo,
      naoUrgentes24h: estado.naoUrgentes.filter((x) => t - x < 86400_000).length, ultimoNaoUrgenteMs: estado.ultimoNaoUrgenteMs, fogos24h: 0, ultimoFogoMs: 0,
    };
    for (const p of D.decidirAvisos({ candidatos: [], incidentes: [], feriados: [], festas: F.festasDoDia(dia) }, s)) {
      for (const x of p.ids) estado.jaPublicados.add(x.id);
      estado.naoUrgentes.push(t); estado.ultimoNaoUrgenteMs = t;
      saidas.push({ dia, hora, tipo: p.tipo, ids: p.ids.map((x) => x.id), titulo: p.post.titulo, cartaz: p.post.cartaz });
    }
  }
  const festas2027 = F.festasDoAno(2027);
  const porFesta = festas2027.map((f) => ({ f, n: saidas.filter((x) => x.ids.includes(`festa:${f.id}`)) }));
  ok('[ano 2027] cada festa sai exatamente uma vez', porFesta.every((x) => x.n.length === 1), porFesta.filter((x) => x.n.length !== 1).map((x) => `${x.f.id}:${x.n.length}`).join(','));
  ok('[ano 2027] no dia certo e dentro da janela', porFesta.every((x) => x.n[0] && x.n[0].dia === x.f.data && x.n[0].hora >= x.f.janela[0] && x.n[0].hora < x.f.janela[1]),
    porFesta.filter((x) => !(x.n[0] && x.n[0].dia === x.f.data)).map((x) => x.f.id).join(','));
  ok('[ano 2027] cada publicação leva a imagem própria', saidas.every((x) => x.tipo !== 'festa' || C.cartazValido(x.cartaz)));
  ok('[ano 2027] nunca de madrugada', saidas.every((x) => x.hora >= 8));
  console.log(`        ${saidas.length} publicações em 2027: ${saidas.slice(0, 4).map((x) => `${x.dia} ${x.hora}h ${x.titulo}`).join(' | ')} …`);
}

// ---------------------------------------------------------------- prioridades
{
  const s = (hora, publicados = []) => ({ agoraMs: Date.UTC(2026, 11, 25, hora), hora, jaPublicados: new Set(publicados), ultimoPorGrupo: new Map(), naoUrgentes24h: 0, ultimoNaoUrgenteMs: 0, fogos24h: 0, ultimoFogoMs: 0 });
  const natal = F.festasDoDia('2026-12-25');
  const p1 = D.decidirAvisos({ candidatos: [], incidentes: [], feriados: [], festas: natal }, s(10));
  ok('[natal] 25/12 às 10h: sai «Dia de Natal»', p1.length === 1 && p1[0].tipo === 'festa' && p1[0].post.titulo === 'Dia de Natal', JSON.stringify(p1.map((x) => x.post.titulo)));
  ok('[natal] já publicado: não repete', D.decidirAvisos({ candidatos: [], incidentes: [], feriados: [], festas: natal }, s(11, ['festa:natal-2026'])).length === 0);
  ok('[natal] às 7h: espera', D.decidirAvisos({ candidatos: [], incidentes: [], feriados: [], festas: natal }, s(7)).length === 0);
  const vesp = F.festasDoDia('2026-12-24');
  const pV = D.decidirAvisos({ candidatos: [], incidentes: [], feriados: [{ data: '2026-12-25', nome: 'Natal', diaSemana: 'sexta-feira', emDias: 1 }], festas: vesp }, { ...s(9), agoraMs: Date.UTC(2026, 11, 24, 9) });
  ok('[véspera] 24/12 às 9h: sai «Feliz Natal!» e já não sai o «Amanhã é feriado»', pV.length === 1 && pV[0].post.titulo === 'Feliz Natal!' && pV[0].ids.some((x) => x.id === 'feriado:2026-12-25'), JSON.stringify(pV.map((x) => [x.post.titulo, x.ids])));
  const greve = { id: 'oficial:greve-x', categoria: 'greve', titulo: 'Greve na CP', corpo: 'x', distritos: [], urgente: false };
  const p2 = D.decidirAvisos({ candidatos: [greve], incidentes: [], feriados: [], festas: natal }, s(10));
  ok('[natal] uma greve passa à frente (a festa sai na passagem seguinte)', p2.length === 1 && p2[0].tipo === 'greve');
  const passagem = F.festasDoDia('2026-12-31');
  const sP = { ...s(12), agoraMs: Date.UTC(2026, 11, 31, 12) };
  const p3 = D.decidirAvisos({ candidatos: [], incidentes: [], feriados: [{ data: '2027-01-01', nome: 'Ano Novo', diaSemana: 'sexta-feira', emDias: 1 }], festas: passagem }, sP);
  ok('[passagem de ano] sai a Passagem de ano e fica marcado o feriado do dia 1', p3.length === 1 && p3[0].tipo === 'festa' && p3[0].ids.some((x) => x.id === 'feriado:2027-01-01'));
  const sP2 = { ...sP, agoraMs: Date.UTC(2026, 11, 31, 17), hora: 17, jaPublicados: new Set(p3[0].ids.map((x) => x.id)) };
  ok('[passagem de ano] às 17h já não sai também o «Amanhã é feriado»', D.decidirAvisos({ candidatos: [], incidentes: [], feriados: [{ data: '2027-01-01', nome: 'Ano Novo', diaSemana: 'sexta-feira', emDias: 1 }], festas: passagem }, sP2).length === 0);
}

// ---------------------------------------------------------------- painel do WhatsApp: prepara com 3 dias
{
  const p = F.proximasFestas('2026-12-22', 3).map((f) => f.id);
  ok('[WhatsApp] a 22/12 já aparece o Natal (até 3 dias antes)', p.includes('natal-2026') && !p.includes('passagem-de-ano-2026'), p.join(','));
  const q = F.proximasFestas('2026-12-30', 3).map((f) => f.id);
  ok('[WhatsApp] a 30/12 aparecem a Passagem de ano e o Ano Novo seguinte', q.includes('passagem-de-ano-2026') && q.includes('ano-novo-2027'), q.join(','));
}

console.log(falhas ? `\n${falhas} FALHA(S)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
