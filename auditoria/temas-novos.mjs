// Temas Vermelho, Verde, XP e Natal:
// - Natal liga-se sozinho de 1/12 a 5/1 (desliga a 6/1, Dia de Reis) só para quem está no Claro; quem troca durante a época
//   não volta a ver o Natal até ao ano seguinte; o script do index.html (antes de pintar) decide igual à app;
// - contraste ≥ 4,5:1 dos textos principais sobre os fundos principais e do branco sobre o destaque e os botões escuros;
// - o CSS publicado tem as regras dos temas novos e muda de nome quando os temas mudam (os ficheiros /assets/ ficam 1 ano na cache).
// Uso: APP=<pasta da app> node --import tsx temas-novos.mjs
import fs from 'fs';
import path from 'path';
import vm from 'vm';
import { pathToFileURL } from 'url';

const APP = process.env.APP || '../app';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };

const T = await import(pathToFileURL(path.resolve(APP, 'src/utils/tema.ts')).href);
const d = (s) => new Date(s);
const NOV30 = d('2026-11-30T23:30:00'), DEZ1 = d('2026-12-01T00:05:00'), DEZ24 = d('2026-12-24T12:00:00'), JAN5 = d('2027-01-05T23:50:00'), JAN6 = d('2027-01-06T00:10:00'), JUL = d('2027-07-10T10:00:00'), DEZ27 = d('2027-12-02T10:00:00');

// ---------------------------------------------------------------- Natal: quando e para quem
const casos = [
  ['nunca escolheu, 30/11', null, null, NOV30, 'claro'],
  ['nunca escolheu, 1/12', null, null, DEZ1, 'natal'],
  ['nunca escolheu, 24/12', null, null, DEZ24, 'natal'],
  ['nunca escolheu, 5/1', null, null, JAN5, 'natal'],
  ['nunca escolheu, 6/1 (Dia de Reis): já desligou', null, null, JAN6, 'claro'],
  ['nunca escolheu, julho', null, null, JUL, 'claro'],
  ['escolheu Escuro, 24/12: fica Escuro', 'escuro', null, DEZ24, 'escuro'],
  ['escolheu Azul, 24/12: fica Azul', 'porto', null, DEZ24, 'porto'],
  ['trocou o Natal pelo Claro nesta época', null, '2026', DEZ24, 'claro'],
  ['trocou em 2026: em 5/1/2027 continua Claro', null, '2026', JAN5, 'claro'],
  ['trocou em 2026: no Natal de 2027 volta a ligar-se', null, '2026', DEZ27, 'natal'],
  ['escolheu Natal: a 6/1 desliga', 'natal', null, JAN6, 'claro'],
  ['escolheu Natal: em julho é Claro', 'natal', null, JUL, 'claro'],
  ['«claro» escrito de propósito: nunca Natal', 'claro', null, DEZ24, 'claro'],
  ['valor estranho: como nunca escolheu', 'xpto', null, DEZ24, 'natal'],
];
for (const [nome, g, r, data, esperado] of casos) {
  const v = T.escolherTema(g, r, data);
  ok(`[natal] ${nome} → ${esperado}`, v === esperado, v);
}
ok('[seletor] o Natal só aparece na época', !T.temasDisponiveis(NOV30).some((x) => x.id === 'natal') && T.temasDisponiveis(DEZ24).some((x) => x.id === 'natal') && !T.temasDisponiveis(JAN6).some((x) => x.id === 'natal'));
ok('[seletor] os temas novos estão no seletor', ['vermelho', 'verde', 'xp'].every((id) => T.temasDisponiveis(JUL).some((x) => x.id === id)));
ok('[seletor] o Natal tem nome próprio em inglês («Christmas», não «Christmas Day»)', T.TEMAS.find((x) => x.id === 'natal')?.nomes?.en === 'Christmas');

// ---------------------------------------------------------------- o script do index.html decide igual
{
  const html = fs.readFileSync(path.join(APP, 'index.html'), 'utf8');
  const script = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]).find((x) => x.includes('parou_tema'));
  ok('[index.html] tem o script do tema', Boolean(script));
  if (script) {
    for (const [nome, g, r, data, esperado] of casos) {
      const guardado = { parou_tema: g, parou_natal_recusado: r };
      const atrib = {};
      const DataFixa = class extends Date { constructor(...a) { super(...(a.length ? a : [data.getTime()])); } static now() { return data.getTime(); } };
      const caixa = {
        localStorage: { getItem: (k) => (k in guardado ? guardado[k] : null) },
        document: { documentElement: { setAttribute: (k, v) => { atrib[k] = v; } }, querySelector: () => ({ setAttribute() {} }) },
        Date: DataFixa, String,
      };
      vm.runInNewContext(script, caixa);
      const v = atrib['data-tema'] || 'claro';
      ok(`[index.html] ${nome} → ${esperado}`, v === esperado, v);
    }
  }
}

// ---------------------------------------------------------------- contraste das cores trocadas
const V = await import(pathToFileURL(path.resolve(APP, 'vite.temas.ts')).href);
const lum = (hex) => {
  const h = hex.replace('#', '').slice(0, 6);
  const c = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
const contraste = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
function trocar(tema, papel, hex) {
  const t = tema[papel][hex];
  if (t) return t;
  const r = parseInt(hex.slice(0, 2), 16), g = parseInt(hex.slice(2, 4), 16), b = parseInt(hex.slice(4, 6), 16);
  return tema.alternativa(papel, r, g, b) || `#${hex}`;
}
const NOVOS = ['vermelho', 'verde', 'xp', 'natal'];
for (const id of NOVOS) {
  const tema = V.TEMAS_GERADOS.find((x) => x.id === id);
  ok(`[${id}] o tema é gerado no build`, Boolean(tema));
  if (!tema) continue;
  const textos = ['111111', '1F1F1F', '2B2B2B', '4A4A4A', '6B6B6B'];
  const fundos = ['FFFFFF', 'FAFAF8', 'F9F9F7', 'F4F4F2', 'F1F1EE'];
  let pior = { r: 99 };
  for (const tx of textos) for (const fd of fundos) {
    const a = trocar(tema, 'texto', tx), b = trocar(tema, 'fundo', fd);
    const r = contraste(a, b);
    if (r < pior.r) pior = { r, txt: `${tx}→${a} sobre ${fd}→${b}` };
  }
  ok(`[${id}] textos sobre os fundos ≥ 4,5:1`, pior.r >= 4.5, `pior ${pior.r.toFixed(2)}:1 (${pior.txt})`);
  const dest = trocar(tema, 'fundo', 'FF6B1A');
  ok(`[${id}] branco sobre o destaque (botões) ≥ 4,5:1`, contraste('#FFFFFF', dest) >= 4.5, `${dest} ${contraste('#FFFFFF', dest).toFixed(2)}:1`);
  const destTexto = trocar(tema, 'texto', 'FF6B1A');
  const fundoPior = ['FFFFFF', 'F4F4F2'].map((f) => contraste(destTexto, trocar(tema, 'fundo', f))).sort((a, b) => a - b)[0];
  ok(`[${id}] destaque em texto sobre os fundos ≥ 4,5:1`, fundoPior >= 4.5, `${destTexto} ${fundoPior.toFixed(2)}:1`);
  const escuro = trocar(tema, 'fundo', '111111');
  ok(`[${id}] branco sobre os botões escuros ≥ 4,5:1`, contraste('#FFFFFF', escuro) >= 4.5, `${escuro} ${contraste('#FFFFFF', escuro).toFixed(2)}:1`);
  ok(`[${id}] texto branco por cima dos botões do destaque (regra própria)`, (tema.especiais || '').includes(`html[data-tema="${id}"] .bg-\\[\\#FF6B1A\\]`) && /color:#FFFFFF!important/.test(tema.especiais || ''));
  ok(`[${id}] sem animações (poupança de bateria e menos movimento)`, !/animation|@keyframes|transition/.test(tema.especiais || ''));
}
{
  const natal = V.TEMAS_GERADOS.find((x) => x.id === 'natal');
  ok('[natal] grinalda no topo do cabeçalho (vermelho, verde e dourado)', /header\.sticky\{[^}]*repeating-linear-gradient\(90deg,#B3122E[^)]*#0F4D2C[^)]*#C99A1E/.test(natal?.especiais || ''));
  const xp = V.TEMAS_GERADOS.find((x) => x.id === 'xp');
  ok('[xp] fundo bege das janelas do XP e letra Tahoma onde existir (Barlow a seguir)', trocar(xp, 'fundo', 'F4F4F2') === '#ECE9D8' && /--font-sans:Tahoma,'Barlow'/.test(xp?.especiais || ''));
}

// ---------------------------------------------------------------- CSS publicado
{
  const dir = path.join(APP, 'dist', 'assets');
  const css = fs.existsSync(dir) ? fs.readdirSync(dir).filter((f) => /^index-.*\.css$/.test(f)) : [];
  if (!css.length) console.log('NOTA    sem dist/ (app não compilada): CSS publicado não verificado aqui');
  else {
    const txt = fs.readFileSync(path.join(dir, css[0]), 'utf8');
    for (const id of NOVOS) ok(`[css] regras do tema ${id} no CSS publicado`, txt.includes(`html[data-tema="${id}"] .bg-\\[\\#FF6B1A\\]`) || txt.includes(`html[data-tema=${id}] .bg-\\[\\#FF6B1A\\]`));
    ok('[css] a versão dos temas entra no CSS (o nome do ficheiro muda quando os temas mudam)', /--parou-temas:"[0-9a-f]{12}"/.test(txt));
  }
}

console.log(falhas ? `\n${falhas} FALHA(S)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
