// Todos os textos da app que passam por t('…') têm tradução em inglês, alemão e francês (a 01/12/2026 as fontes no fundo
// dos Alertas apareciam em português com a app noutra língua). Lê o código, não precisa de browser.
// Uso: APP=<pasta da app> node auditoria/traducoes-completas.mjs
import fs from 'node:fs';
import path from 'node:path';
const APP = process.env.APP || '../parou';
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const ficheiros = [];
(function andar(d) { for (const f of fs.readdirSync(d, { withFileTypes: true })) { const p = path.join(d, f.name); if (f.isDirectory()) { if (!/i18n|server|node_modules/.test(f.name)) andar(p); } else if (/\.(tsx?|jsx?)$/.test(f.name)) ficheiros.push(p); } })(path.join(APP, 'src'));
const usados = new Map();
for (const f of ficheiros) {
  const s = fs.readFileSync(f, 'utf8');
  for (const m of s.matchAll(/\bt\(\s*'((?:[^'\\]|\\.)+)'\s*[,)]/g)) { const k = m[1].replace(/\\'/g, "'"); if (/[A-Za-zÀ-ÿ]{3}/.test(k) && !usados.has(k)) usados.set(k, path.relative(APP, f)); }
}
ok('encontra os textos da app', usados.size > 300, `${usados.size} textos`);
for (const lang of ['en', 'de', 'fr', 'es', 'it', 'nl', 'pl']) {
  // as frases da Comunidade e das festas estão num dicionário à parte
  const s = [`src/i18n/${lang}.ts`, `src/i18n/comunidade/${lang}.ts`].map((f) => path.join(APP, f)).filter((f) => fs.existsSync(f)).map((f) => fs.readFileSync(f, 'utf8')).join('\n');
  const chaves = new Set([...s.matchAll(/^\s*'((?:[^'\\]|\\.)+)'\s*:/gm)].map((m) => m[1].replace(/\\'/g, "'")).concat([...s.matchAll(/^\s*"((?:[^"\\]|\\.)+)"\s*:/gm)].map((m) => m[1])));
  const falta = [...usados].filter(([k]) => !chaves.has(k));
  ok(`[${lang}] todos os textos têm tradução`, falta.length === 0, falta.slice(0, 5).map(([k, f]) => `«${k.slice(0, 50)}» (${f})`).join(' | '));
}
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
