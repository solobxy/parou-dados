// Peça comum aos testes das imagens (cartaz-aviso-ecra.mjs e festas-ecra.mjs): desenha-as num Chromium a sério com as letras da
// marca e mede o que é TEXTO (o que muda em relação ao motivo sozinho): nada passa as margens, nada entra no motivo, há um
// título grande e o contraste do texto com o fundo é bom.
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';

export async function paginaDeCartazes(browser, APP) {
  const esbuild = createRequire(path.join(APP, 'package.json'))('esbuild');
  const pasta = fs.mkdtempSync('/tmp/cartaz-');
  const j = (x) => JSON.stringify(path.join(APP, x));
  fs.writeFileSync(path.join(pasta, 'entrada.ts'), `export * from ${j('src/utils/cartazAviso.ts')};\nexport * from ${j('src/utils/festas.ts')};\nexport { traduzirCartaz } from ${j('src/utils/traduzirPost.ts')};\nexport { paletaDaCena } from ${j('src/utils/cenas/cenas.ts')};\nexport { cartazDaNovidade } from ${j('src/config/novidadesCenas.ts')};\nexport { NOVIDADES } from ${j('src/config/novidades.ts')};\n`
    + ['en', 'es', 'fr', 'de', 'it', 'nl', 'pl'].map((l) => `import { COMUNIDADE as ${l}C } from ${j(`src/i18n/comunidade/${l}.ts`)}; import { ${l.toUpperCase()} as ${l}A } from ${j(`src/i18n/${l}.ts`)};`).join('\n')
    + `\nexport const DIC: Record<string, Record<string, string>> = { ${['en', 'es', 'fr', 'de', 'it', 'nl', 'pl'].map((l) => `${l}: { ...${l}C, ...${l}A }`).join(', ')} };\n`);
  await esbuild.build({ entryPoints: [path.join(pasta, 'entrada.ts')], bundle: true, format: 'iife', globalName: 'Cartaz', outfile: path.join(pasta, 'cartaz.js'), logLevel: 'error' });
  const letras = [600, 700, 800].map((w) => { fs.copyFileSync(path.join(APP, `public/fontes/plusjakarta-${w}.woff2`), path.join(pasta, `${w}.woff2`)); return `@font-face{font-family:"Plus Jakarta Sans";font-weight:${w};src:url(${w}.woff2)}`; }).join('');
  fs.writeFileSync(path.join(pasta, 'p.html'), `<!doctype html><meta charset="utf-8"><style>${letras}</style><script src="cartaz.js"></script>`);
  const p = await browser.newPage();
  const erros = [];
  p.on('pageerror', (e) => erros.push(String(e)));
  await p.goto('file://' + path.join(pasta, 'p.html'));
  await p.evaluate(async () => {
    await Promise.all([600, 700, 800].map((w) => document.fonts.load(`${w} 40px "Plus Jakarta Sans"`)));
    const LOC = { en: 'en-GB', es: 'es-ES', fr: 'fr-FR', de: 'de-DE', it: 'it-IT', nl: 'nl-NL', pl: 'pl-PL' };
    window.medir = async (d, lingua = 'pt', comImagem = false) => {
      const novo = () => { const c = document.createElement('canvas'); c.width = 1080; c.height = 1080; return c; };
      const motivo = await Cartaz.carregarMotivo(d);
      const so = novo().getContext('2d', { willReadFrequently: true }); so.drawImage(motivo, 0, 0, 1080, 1080);
      const c = novo(); const ctx = c.getContext('2d', { willReadFrequently: true });
      let textos = Cartaz.textosDoCartaz(d);
      if (lingua !== 'pt') { const D = Cartaz.DIC[lingua]; textos = Cartaz.traduzirCartaz(textos, { t: (k, v) => (D[k] ?? k).replace(/\{(\w+)\}/g, (_, n) => String(v?.[n] ?? '')), tem: (k) => k in D, locale: LOC[lingua] }, undefined, Cartaz.linhaDeNomes(d)); }
      Cartaz.desenharCartaz(ctx, d, motivo, textos);
      const a = so.getImageData(0, 0, 1080, 1080).data, b = ctx.getImageData(0, 0, 1080, 1080).data;
      let x0 = 1080, x1 = 0, y1 = 0, titulo = 0;
      for (let y = 0; y < 1080; y += 2) for (let x = 0; x < 1080; x += 2) { const i = (y * 1080 + x) * 4; if (Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]) > 60) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y1 = Math.max(y1, y); if (y > 130 && y < 400) titulo++; } }
      const k = Cartaz.paletaDaCena(Cartaz.cenaDoCartaz(d));
      const lum = (h) => { const f = (n) => { const v = parseInt(h.slice(n, n + 2), 16) / 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(1) + 0.7152 * f(3) + 0.0722 * f(5); };
      const [l1, l2] = [lum(k.fundo), lum(k.texto)].sort((m, n) => n - m);
      return { cena: Cartaz.cenaDoCartaz(d), textos, x0, x1, y1, titulo, contraste: Math.round(((l1 + 0.05) / (l2 + 0.05)) * 10) / 10, png: comImagem ? c.toDataURL('image/png') : '' };
    };
  });
  return { p, erros };
}
/** Texto dentro das margens (56 a 1024), acima do motivo (536) e com título a sério */
export const bem = (r) => r.x0 >= 50 && r.x1 <= 1024 && r.y1 <= 540 && r.titulo > 1500 && r.contraste >= 4.4;
export const resumo = (r) => `${r.cena} «${r.textos.grande}» x ${r.x0}–${r.x1}, até y ${r.y1}, título ${r.titulo}, contraste ${r.contraste}`;
export const LINGUAS = ['pt', 'en', 'es', 'fr', 'de', 'it', 'nl', 'pl'];
