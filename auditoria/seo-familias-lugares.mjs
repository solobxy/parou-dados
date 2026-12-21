// Testa (ramo seo, dez. 2026):
//  1) Famílias da CP: uma página por linha com os dois sentidos e os percursos curtos; os outros endereços dão 301.
//  2) Próximas partidas no topo das páginas das linhas.
//  3) Resposta «há greve hoje?» no topo de /greves (e /en/greves).
//  4) Páginas de hospitais e universidades: só indexam com linhas e uma paragem com o nome do sítio.
// Parte pura (sempre): src/seo/familiasLinhas.ts, proximas.ts, respostaGreves.ts, lugares.ts.
// Parte do servidor (com BASE=http://127.0.0.1:3000): as páginas a sério.
// Uso: APP=<pasta da app> [BASE=…] tsx auditoria/seo-familias-lugares.mjs
import path from 'node:path';
const APP = process.env.APP || '../parou';
const BASE = process.env.BASE || '';
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const imp = (f) => import(path.join(APP, f));

// ---------- 1) famílias (puro) ----------
const F = await imp('src/seo/familiasLinhas.ts');
const cp = (slug, codigo, nome) => ({ feedId: 'cp', slug, codigo, nome, routeId: `cp:${slug}` });
const cascais = [
  cp('linha-de-cascais-cais-do-sodre-cascais', 'Linha de Cascais', 'Cais do Sodré – Cascais'),
  cp('linha-de-cascais-cascais-cais-do-sodre', 'Linha de Cascais', 'Cascais – Cais do Sodré'),
  cp('linha-de-cascais-cais-do-sodre-caxias', 'Linha de Cascais', 'Cais do Sodré – Caxias'),
  cp('linha-de-cascais-caxias-cais-do-sodre', 'Linha de Cascais', 'Caxias – Cais do Sodré'),
];
const regionais = [
  cp('regional-coimbra-b-figueira', 'Regional', 'Coimbra-B – Figueira da Foz'),
  cp('regional-figueira-coimbra-b', 'Regional', 'Figueira da Foz – Coimbra-B'),
  cp('regional-castelo-branco-entroncamento', 'Regional', 'Castelo Branco – Entroncamento'),
];
const viagens = new Map([['cp:linha-de-cascais-cais-do-sodre-cascais', 90], ['cp:linha-de-cascais-cascais-cais-do-sodre', 88], ['cp:linha-de-cascais-cais-do-sodre-caxias', 20]]);
const fam = F.familias([...cascais, ...regionais], viagens);
ok('[famílias] Linha de Cascais: os 4 percursos numa família', fam.get(cascais[2])?.length === 4);
ok('[famílias] principal = percurso com mais viagens', F.principal(cascais[3], fam).slug === 'linha-de-cascais-cais-do-sodre-cascais', F.principal(cascais[3], fam).slug);
ok('[famílias] «Regional» não junta linhas diferentes (só os dois sentidos das mesmas pontas)', fam.get(regionais[0])?.length === 2 && !fam.has(regionais[2]));
ok('[famílias] outros operadores ficam sozinhos', F.chaveFamilia({ feedId: 'stcp', codigo: '305', nome: 'A – B', slug: 'x', routeId: 'x' }) === null);
const maratona = cp('linha-de-cascais-maratona', 'Linha de Cascais', 'Cais do Sodré – Cascais Maratona');
const famM = F.familias([...cascais, maratona], viagens, (l) => /maratona/.test(l.slug));
ok('[famílias] percurso de evento fica de fora (sozinho, com noindex)', !famM.has(maratona) && famM.get(cascais[0]).length === 4);
ok('[famílias] sem viagens: escolha estável (endereço mais curto)', F.principal(cascais[0], F.familias(cascais, new Map())).slug === 'linha-de-cascais-cais-do-sodre-caxias');

// ---------- 2) próximas (puro) ----------
const P = await imp('src/seo/proximas.ts');
const h = (x) => { const [a, b] = x.split(':').map(Number); return a * 3600 + b * 60; };
const lista = [h('06:00'), h('06:30'), h('07:00'), h('07:30'), h('24:15')];
ok('[próximas] as 3 seguintes', P.proximasDoDia(lista, h('06:10')).join() === [h('06:30'), h('07:00'), h('07:30')].join());
ok('[próximas] conta a que sai neste minuto', P.proximasDoDia(lista, h('06:30') + 30)[0] === h('06:30'));
ok('[próximas] depois da meia-noite (24:15) entra', P.proximasDoDia(lista, h('23:50')).join() === String(h('24:15')));
ok('[próximas] sem mais partidas: vazio', P.proximasDoDia(lista, h('24:30')).length === 0);
ok('[próximas] hora de Lisboa', P.segundosEmLisboa(new Date('2026-07-01T11:00:00Z')) === h('12:00') && P.segundosEmLisboa(new Date('2026-12-16T11:00:00Z')) === h('11:00'));

// ---------- 3) resposta das greves (puro) ----------
const G = await imp('src/seo/respostaGreves.ts');
const nada = [{ nome: 'CP', estado: 'nenhuma', dias: '' }, { nome: 'Metro de Lisboa', estado: 'nenhuma', dias: '' }];
const r0 = G.respostaGreves(nada, 'en', '09:30', true);
ok('[greves] sem greves: diz que não há, em inglês, com a hora', /no public transport strike/.test(r0) && /09:30/.test(r0), r0);
const r1 = G.respostaGreves([{ nome: 'CP', estado: 'ativa', dias: 'until 18/12' }, { nome: 'Metro de Lisboa', estado: 'anunciada', dias: '20/12' }, { nome: 'STCP', estado: 'noticias', dias: '' }], 'pt', '09:30', true);
ok('[greves] greve a decorrer vem primeiro, com as datas', r1.startsWith('Sim: há greve a decorrer hoje em CP (until 18/12)'), r1);
ok('[greves] anunciadas e notícias separadas (notícias não são dadas como certas)', /Greves anunciadas: Metro de Lisboa \(20\/12\)/.test(r1) && /ainda sem aviso do operador\): STCP/.test(r1), r1);
ok('[greves] sem confirmação: não responde (não inventa)', G.respostaGreves([{ nome: 'CP', estado: 'incerta', dias: '' }], 'en', '09:30', false) === '');

// ---------- 4) lugares (puro) ----------
const LG = await imp('src/seo/lugares.ts');
const todos = [...LG.HOSPITAIS.map((x) => ['hospital', x]), ...LG.UNIVERSIDADES.map((x) => ['universidade', x])];
ok('[lugares] no máximo umas dezenas', todos.length >= 20 && todos.length <= 40, String(todos.length));
ok('[lugares] slugs únicos por tipo', new Set(LG.HOSPITAIS.map((x) => x.slug)).size === LG.HOSPITAIS.length && new Set(LG.UNIVERSIDADES.map((x) => x.slug)).size === LG.UNIVERSIDADES.length);
ok('[lugares] coordenadas em Portugal e raio razoável', todos.every(([, x]) => x.lat > 32 && x.lat < 42.2 && x.lon > -17.5 && x.lon < -6 && x.raio >= 200 && x.raio <= 600));
ok('[lugares] expressão de confirmação válida', todos.every(([, x]) => { try { new RegExp(x.procura, 'i'); return true; } catch { return false; } }));
ok('[lugares] Santa Maria confirma com «Hosp. Sta. Maria» e não com «Campo Grande»', LG.paragemConfirmaLugar(['Hosp. Sta. Maria'], LG.HOSPITAIS[0]) && !LG.paragemConfirmaLugar(['Campo Grande'], LG.HOSPITAIS[0]));

// ---------- servidor ----------
if (BASE) {
  const H = { headers: { Host: 'parou.pt' } };
  const pedir = async (u, manual = false) => { const r = await fetch(BASE + u, { ...H, redirect: manual ? 'manual' : 'follow' }); return { estado: r.status, h: await r.text(), destino: r.headers.get('location') || '' }; };
  const robots = (t) => (/<meta name="robots" content="([^"]*)"/.exec(t) || [])[1] || '';
  // 1) famílias
  const opCp = (await pedir('/linhas/cp')).h;
  const ligCascais = [...new Set([...opCp.matchAll(/href="(\/linhas\/cp\/linha-de-cascais[^"]*)"/g)].map((m) => m[1]))];
  ok('[cp] a página da CP liga uma só página da Linha de Cascais', ligCascais.length === 1, ligCascais.join(' '));
  const sm = await (await fetch(`${BASE}/sitemap-linhas.xml`, H)).text();
  const smCascais = [...sm.matchAll(/<loc>[^<]*(\/linhas\/cp\/linha-de-cascais[^<]*)<\/loc>/g)].map((m) => m[1]);
  ok('[cp] sitemap: uma página da Linha de Cascais (antes 3)', smCascais.length === 1 && smCascais[0] === ligCascais[0], smCascais.join(' '));
  const variantes = ['linha-de-cascais-cais-do-sodre-cascais', 'linha-de-cascais-cascais-cais-do-sodre', 'linha-de-cascais-cais-do-sodre-caxias', 'linha-de-cascais-caxias-cais-do-sodre', 'linha-de-cascais-cais-do-sodre-sao-pedro-do-estoril', 'linha-de-cascais-sao-pedro-do-estoril-cais-do-sodre'];
  let principais = 0;
  for (const v of variantes) {
    const r = await pedir(`/linhas/cp/${v}`, true);
    if (r.estado === 200) principais++;
    ok(`[cp] /linhas/cp/${v}: 200 (principal) ou 301 para a principal`, r.estado === 200 ? `/linhas/cp/${v}` === ligCascais[0] : r.estado === 301 && r.destino.endsWith(ligCascais[0]), `${r.estado} ${r.destino}`);
  }
  ok('[cp] exatamente uma variante responde 200', principais === 1, String(principais));
  const en = await pedir(`/en/linhas/cp/${variantes.find((v) => `/linhas/cp/${v}` !== ligCascais[0])}`, true);
  ok('[cp] em inglês o 301 mantém /en', en.estado === 301 && en.destino.includes(`/en${ligCascais[0]}`), `${en.estado} ${en.destino}`);
  const pg = (await pedir(ligCascais[0])).h;
  ok('[cp] página da linha indexa', /^index/.test(robots(pg)), robots(pg));
  ok('[cp] mostra os dois sentidos (Cais do Sodré → Cascais e Cascais → Cais do Sodré)', /Cais do Sodr[ée] → Cascais/.test(pg) && /Cascais → Cais do Sodr[ée]/.test(pg));
  ok('[cp] mostra os percursos curtos (Caxias, São Pedro do Estoril)', /Caxias/.test(pg) && /S(ão|\.) Pedro do Estoril/.test(pg));
  ok('[cp] lista os percursos no topo', /class="nota percursos"/.test(pg));
  // 2) próximas
  const hoje = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Lisbon' }).format(new Date());
  ok('[próximas] bloco de próximas partidas com o dia de hoje', pg.includes(`data-proximas data-dia="${hoje}"`));
  ok('[próximas] vem logo a seguir à resposta direta', /<p class="sub resposta">[\s\S]*?<\/p>\s*<div class="proximas"/.test(pg));
  ok('[próximas] cada sentido tem horas ou «sem mais partidas»', (pg.match(/data-prox>([^<]+)</g) || []).every((x) => /\d\d:\d\d|sem mais partidas/.test(x)));
  // 3) greves
  const gEn = (await pedir('/en/greves')).h;
  const resp = (/<h1>[\s\S]*?<\/h1>\s*<p class="sub resposta"><b>([^<]+)<\/b>/.exec(gEn) || [])[1] || '';
  if (!resp && !/<p class="sub resposta">/.test(gEn)) {
    // Sem os avisos dos operadores a tempo (rede do CI), a página não responde de propósito: não inventa
    console.log('NOTA    [greves] /en/greves sem resposta: avisos dos operadores não chegaram a tempo (correto, não inventa)');
  } else {
    ok('[greves] /en/greves responde à pergunta logo a seguir ao título', /strike/i.test(resp) && /Checked at \d\d:\d\d/.test(resp), resp);
    // Uma greve de um operador não pode aparecer em todos (16/12/2026: «greve geral no Metro do Porto» foi para todos)
    const datas = [...resp.matchAll(/\((\d\d\/\d\d to \d\d\/\d\d)\)/g)].map((x) => x[1]);
    const maisRepetida = Math.max(0, ...Object.values(datas.reduce((m, d) => ({ ...m, [d]: (m[d] || 0) + 1 }), {})));
    ok('[greves] as mesmas datas não aparecem em 5 ou mais operadores (greve de um só a ir para todos)', maisRepetida < 5, resp);
  }
  ok('[greves] título em inglês fala de Portugal', /<title>(Strikes? in Portugal today|Next strikes?[^<]*Portugal)/.test(gEn));
  // 4) lugares
  const smP = await (await fetch(`${BASE}/sitemap-paginas.xml`, H)).text();
  let indexados = 0;
  for (const [tipo, x] of todos) {
    const r = await pedir(`/${tipo}/${x.slug}`);
    const n = (r.h.match(/href="\/linhas\/[^"/]+\/[^"]+"/g) || []).length;
    const idx = /^index/.test(robots(r.h));
    if (idx) indexados++;
    ok(`[${tipo}] ${x.slug}: 200, ${n} linhas, ${idx ? 'indexa' : 'noindex'}`, r.estado === 200 && (!idx || n > 0));
    const noSitemap = smP.includes(`/${tipo}/${x.slug}<`);
    if (noSitemap) ok(`[${tipo}] ${x.slug} no sitemap só se indexa`, idx);
  }
  ok('[lugares] a maioria indexa (dados reais)', indexados >= todos.length * 0.7, `${indexados}/${todos.length}`);
  ok('[lugares] hospital que não existe dá 404', (await pedir('/hospital/nao-existe')).estado === 404);
  ok('[lugares] /hospitais e /universidades respondem', (await pedir('/hospitais')).estado === 200 && (await pedir('/universidades')).estado === 200);
}

console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo certo');
process.exit(falhas ? 1 : 0);
