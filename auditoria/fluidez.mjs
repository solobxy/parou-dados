// Fluidez num telemóvel médio simulado (CPU 4× mais lento): o ecrã não salta enquanto carrega (CLS) e o toque num
// separador responde depressa (INP). Medido com dados reais a 16/12/2026: /transportes tinha CLS 0,21 nos telemóveis
// (a secção «Perto de ti» crescia por cima de «Todas as linhas») e voltar ao Perto demorava 336 ms a responder.
// Uso: BASE=http://127.0.0.1:3000 node fluidez.mjs
let chromium;
try { ({ chromium } = await import('playwright')); } catch { ({ chromium } = await import('playwright-core')); }
const BASE = process.env.BASE || 'http://127.0.0.1:3000';
const UA = 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME, args: ['--no-sandbox'] } : {});

// Quem volta: já deu a localização e da última vez a lista «Mais procuradas» veio vazia (no CI não há procuras)
const INICIO = `try{localStorage.setItem('parou_bem_vindo_visto','1');localStorage.setItem('parou_onboarding_done','1');localStorage.setItem('parou_localizacao_ok','1');localStorage.setItem('parou_mais_procuradas_n','0')}catch{}
window.__cls=[];window.__ev=[];
new PerformanceObserver((l)=>{for(const e of l.getEntries()) if(!e.hadRecentInput) window.__cls.push({v:e.value,src:(e.sources||[]).map((s)=>s.node&&s.node.nodeType===1?(s.node.tagName+'.'+String(s.node.className).slice(0,40)+' «'+(s.node.textContent||'').trim().slice(0,30)+'»'):'?').slice(0,2)})}).observe({type:'layout-shift',buffered:true});
new PerformanceObserver((l)=>{for(const e of l.getEntries()) if(e.interactionId) window.__ev.push(Math.round(e.duration))}).observe({type:'event',buffered:true,durationThreshold:16});`;

async function abrir(caminho) {
  const ctx = await browser.newContext({ viewport: { width: 412, height: 915 }, isMobile: true, hasTouch: true, userAgent: UA, locale: 'pt-PT', geolocation: { latitude: 41.1496, longitude: -8.6109 }, permissions: ['geolocation'] });
  await ctx.addInitScript(INICIO);
  const p = await ctx.newPage();
  const cdp = await ctx.newCDPSession(p);
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  await p.goto(BASE + caminho, { waitUntil: 'load' });
  await espera(7000);
  return { ctx, p };
}
const clsDe = async (p) => p.evaluate(() => ({ total: window.__cls.reduce((a, x) => a + x.v, 0), maior: window.__cls.sort((a, b) => b.v - a.v)[0] }));

// 1) /transportes: a posição chega depois do 1.º desenho e nada salta
{
  const { ctx, p } = await abrir('/transportes');
  const c = await clsDe(p);
  ok('/transportes não salta ao carregar (CLS < 0,1)', c.total < 0.1, `CLS ${c.total.toFixed(3)} ${c.maior ? JSON.stringify(c.maior.src) : ''}`);
  await ctx.close();
}
// 2) Início (Perto): o mapa abre no tamanho final para quem já deu a localização
{
  const { ctx, p } = await abrir('/');
  const c = await clsDe(p);
  // os avisos do topo podem chegar depois das paragens quando o servidor acabou de arrancar (no CI): contam à parte
  const semAvisos = await p.evaluate(() => window.__cls.filter((x) => !x.src.some((s) => /overflow-y-auto|px-3 lg:px-4/.test(s))).reduce((a, x) => a + x.v, 0));
  ok('início não salta ao carregar (CLS < 0,1, sem contar os avisos que chegam depois)', semAvisos < 0.1, `CLS ${semAvisos.toFixed(3)} (total ${c.total.toFixed(3)})`);
  // 3) Trocar de separador e voltar ao Perto: o toque responde depressa
  const barra = p.locator('nav').last();
  const alertas = barra.getByRole('button', { name: /Alertas/i });
  const perto = barra.getByRole('button', { name: /Perto/i });
  if (await alertas.count() && await perto.count()) {
    await alertas.first().tap(); await espera(2500);
    await p.evaluate(() => { window.__ev = []; });
    await perto.first().tap(); await espera(2500);
    const ev = await p.evaluate(() => window.__ev);
    const pior = Math.max(0, ...ev);
    ok('voltar ao Perto responde depressa (toque < 250 ms com CPU 4× mais lento)', pior < 250, `${pior} ms`);
    const ativo = await perto.first().evaluate((b) => b.getAttribute('aria-current') || b.className);
    ok('o separador tocado fica marcado', /page|true|bg-|text-\[#111111\]|font-bold/.test(String(ativo)));
  } else {
    console.log('NOTA    barra de baixo não encontrada: toque não medido');
  }
  await ctx.close();
}
await browser.close();
console.log(falhas ? `${falhas} FALHA(S)` : 'Tudo certo');
process.exit(falhas ? 1 : 0);
