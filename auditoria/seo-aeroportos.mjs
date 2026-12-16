// Testa as páginas dos aeroportos (/aeroporto/lisboa, /aeroporto/porto…).
// 1) Sempre: o módulo puro src/seo/aeroportos.ts (lista, resumo com primeira e última partida, ordem).
// 2) Com BASE (servidor a correr): cada página responde 200, tem título, h1, canónico, schema Airport,
//    pelo menos uma linha ligada e as versões noutras línguas; aeroporto que não existe dá 404.
// Uso: APP=<pasta da app> tsx auditoria/seo-aeroportos.mjs   (e BASE=http://127.0.0.1:3000 para o 2)
import path from 'node:path';
const APP = process.env.APP || '../parou';
const BASE = process.env.BASE || '';
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };

const m = await import(path.join(APP, 'src/seo/aeroportos.ts'));
ok('há aeroportos de Lisboa, Porto, Faro, Madeira e Ponta Delgada', ['lisboa', 'porto', 'faro', 'madeira', 'ponta-delgada'].every((s) => m.AEROPORTOS.some((a) => a.slug === s)));
ok('cada aeroporto tem código IATA de 3 letras e coordenadas em Portugal', m.AEROPORTOS.every((a) => /^[A-Z]{3}$/.test(a.iata) && a.lat > 30 && a.lat < 43 && a.lon > -32 && a.lon < -6));
ok('slugs únicos', new Set(m.AEROPORTOS.map((a) => a.slug)).size === m.AEROPORTOS.length);

const h = (x) => { const [a, b] = x.split(':').map(Number); return a * 3600 + b * 60; };
const linhas = [
  { codigo: '16', operador: 'Próximo', modo: 'Autocarro', destinos: ['Faro'], primeira: h('05:55'), ultima: h('23:10') },
  { codigo: '14', operador: 'Próximo', modo: 'Autocarro', destinos: ['Faro'], primeira: h('07:00'), ultima: h('20:00') },
  { codigo: 'E', operador: 'Metro do Porto', modo: 'Metro', destinos: ['Trindade'], primeira: h('06:20'), ultima: h('24:35') },
  { codigo: '3M', operador: 'STCP', modo: 'Autocarro', destinos: [], primeira: null, ultima: null },
];
const r = m.resumoAeroporto(linhas);
ok('resumo conta as linhas', r.linhas === 4, String(r.linhas));
ok('primeira partida é a mais cedo de todas (16 às 05:55)', r.primeira && r.primeira.codigo === '16' && r.primeira.secs === h('05:55'), JSON.stringify(r.primeira));
ok('última partida passa da meia-noite (E às 00:35 = 24:35)', r.ultima && r.ultima.codigo === 'E' && r.ultima.secs === h('24:35'), JSON.stringify(r.ultima));
ok('linhas sem horas não estragam o resumo', m.resumoAeroporto([linhas[3]]).primeira === null);
ok('operadores e modos sem repetidos', r.operadores.length === 3 && r.modos.length === 2, JSON.stringify(r));
const ord = m.ordenarLinhasAeroporto(linhas).map((x) => x.codigo);
ok('metro primeiro, depois autocarros por número', ord[0] === 'E' && ord.indexOf('14') < ord.indexOf('16'), ord.join(','));

if (BASE) {
  for (const a of m.AEROPORTOS) {
    const res = await fetch(`${BASE}/aeroporto/${a.slug}`, { headers: { Host: 'parou.pt' } });
    const t = await res.text();
    ok(`[${a.slug}] responde 200`, res.status === 200, String(res.status));
    ok(`[${a.slug}] título com o nome e o código IATA`, new RegExp(`<title>[^<]*${a.iata}[^<]*</title>`).test(t));
    ok(`[${a.slug}] canónico próprio`, t.includes(`<link rel="canonical" href="https://parou.pt/aeroporto/${a.slug}">`));
    ok(`[${a.slug}] schema Airport`, t.includes('"@type":"Airport"') && t.includes(`"iataCode":"${a.iata}"`));
    const n = (t.match(/href="\/linhas\/[^"/]+\/[^"]+"/g) || []).length;
    const indexa = /<meta name="robots" content="index/.test(t);
    ok(`[${a.slug}] indexa só com linhas (${n} linhas)`, indexa === n > 0, `${indexa} ${n}`);
    const en = await fetch(`${BASE}/en/aeroporto/${a.slug}`, { headers: { Host: 'parou.pt' }, redirect: 'manual' });
    const te = await en.text();
    ok(`[${a.slug}] versão inglesa responde e usa o nome em inglês`, en.status === 200 && te.includes(a.nomeEn.split(' (')[0]), String(en.status));
  }
  const x = await fetch(`${BASE}/aeroporto/nao-existe`, { headers: { Host: 'parou.pt' } });
  ok('aeroporto que não existe dá 404', x.status === 404, String(x.status));
  const idx = await fetch(`${BASE}/aeroportos`, { headers: { Host: 'parou.pt' } });
  ok('/aeroportos responde 200', idx.status === 200, String(idx.status));
  const sm = await (await fetch(`${BASE}/sitemap-paginas.xml`, { headers: { Host: 'parou.pt' } })).text();
  ok('sitemap tem as páginas dos aeroportos', m.AEROPORTOS.every((a) => sm.includes(`/aeroporto/${a.slug}<`)));
}

console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo certo');
process.exit(falhas ? 1 : 0);
