// O que a auditoria de 21/12/2026 encontrou e não pode voltar: aviso de horário só nos dias preenchidos, aviso da quadra na
// hora de Portugal, texto das linhas legível nos cartões tingidos e robôs fora das estatísticas.
// Uso: APP=caminho-da-app node --import tsx auditoria/auditoria-dezembro.mjs
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';
const app = path.resolve(process.env.APP || '../app');
const aqui = path.dirname(fileURLToPath(import.meta.url));
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };

const { horarioPreenchido } = await import(path.join(app, 'src/server/avisoHorario.ts'));
const alguns = 'O operador não atualizou as datas do calendário para alguns dias (2026-12-26, 2026-12-27): usado o dia parecido.';
ok('dia publicado: sem aviso', !horarioPreenchido(alguns, '20261221'));
ok('dia preenchido: com aviso', horarioPreenchido(alguns, '20261226'));
ok('calendário acabado: aviso todos os dias', horarioPreenchido('O operador não atualizou as datas do calendário (terminam em 2026-11-30).', '20261221'));
ok('sem mensagem ou outra mensagem: sem aviso', !horarioPreenchido(null, '20261221') && !horarioPreenchido('Fonte de reserva', '20261221'));

const { quadraAgora } = await import(path.join(app, 'src/utils/quadra.ts'));
for (const [q, d] of [[null, '2026-12-24T11:59:00Z'], ['natal', '2026-12-24T12:00:00Z'], ['natal', '2026-12-25T09:59:00Z'], [null, '2026-12-25T10:00:00Z'],
  ['ano-novo', '2026-12-31T12:00:00Z'], ['ano-novo', '2027-01-01T09:59:00Z'], [null, '2027-01-01T10:00:00Z'], [null, '2026-12-28T15:00:00Z']]) ok(`quadra ${d}`, quadraAgora(new Date(d)) === q);

const { textoSobreTinta } = await import(path.join(app, 'src/utils/contraste.ts'));
const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const lum = (c) => { const f = c.map((x) => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
for (const [tema, cartao, tinta] of [['claro', '#FFFFFF', .12], ['escuro', '#171C2B', .2]]) for (const cor of ['#FFCB05', '#0067B1', '#F68B1F', '#C4261D', '#7AC142', '#000000', '#FFFFFF']) {
  const t = textoSobreTinta(cor, cartao, tinta), c = rgb(cor), k = rgb(cartao).map((x, i) => x * (1 - tinta) + c[i] * tinta);
  const m = t && /^#[0-9a-f]{6}$/i.test(t) ? rgb(t) : (t?.match(/\d+/g) || []).slice(0, 3).map(Number);
  const [a, b] = [lum(m), lum(k)].sort((x, y) => y - x);
  ok(`texto ${cor} legível no ${tema}`, (a + .05) / (b + .05) >= 4.5, ((a + .05) / (b + .05)).toFixed(2));
}

// --- robôs: o script das páginas públicas e o das estatísticas de todos os sites
const { scriptVisita } = await import(path.join(app, 'src/server/seo/scriptVisita.ts'));
const PC = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/143.0 Safari/537.36';
const TLM = 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/143.0 Mobile Safari/537.36';
function navegador(codigo, { ua, fuso, toque = 0 }) {
  const ouve = {}, envios = [];
  const reg = (ev, f) => { (ouve[ev] ||= new Set()).add(f); };
  const tira = (ev, f) => ouve[ev]?.delete(f);
  const no = new Proxy(function () {}, { get: (_, k) => (k === Symbol.toPrimitive ? () => '' : k === 'then' ? undefined : no), apply: () => no });
  const enviar = (u, b) => { envios.push(String(u)); return true; };
  const doc = { visibilityState: 'visible', referrer: '', title: 't', cookie: '', readyState: 'complete', documentElement: { scrollHeight: 3000, clientHeight: 900, clientWidth: 1200, lang: 'pt' }, body: { scrollHeight: 3000 },
    addEventListener: reg, removeEventListener: tira, querySelector: () => null, querySelectorAll: () => [], currentScript: { getAttribute: () => 'parou', dataset: { site: 'parou' }, src: 'https://parou.pt/_e.js' }, getElementsByTagName: () => [], createElement: () => no };
  const temporizadores = [];
  let relogio = Date.UTC(2026, 11, 21, 12); // o relógio anda com os temporizadores: a página só conta ao fim de uns segundos à vista
  class Data extends Date { constructor(...a) { super(...(a.length ? a : [relogio])); } static now() { return relogio; } }
  const w = { document: doc, navigator: { userAgent: ua, maxTouchPoints: toque, language: 'pt-PT', languages: ['pt-PT'], sendBeacon: enviar, webdriver: false },
    location: { pathname: '/', hostname: 'parou.pt', search: '', href: 'https://parou.pt/', protocol: 'https:', host: 'parou.pt', origin: 'https://parou.pt' },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} }, sessionStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    history: { pushState() {}, replaceState() {} }, performance: { now: () => 1, getEntriesByType: () => [], timing: {} }, screen: { width: 1920, height: 1080 }, innerWidth: 1200, innerHeight: 900, scrollY: 0, pageYOffset: 0, devicePixelRatio: 1,
    addEventListener: reg, removeEventListener: tira, setTimeout: (f) => { temporizadores.push(f); return temporizadores.length; }, clearTimeout() {}, setInterval: () => 1, clearInterval() {}, requestAnimationFrame: (f) => f(),
    fetch: (u) => { enviar(u); return Promise.resolve({ ok: true, json: async () => ({}) }); }, matchMedia: () => ({ matches: false, addEventListener() {} }), crypto: globalThis.crypto, Blob, URL, URLSearchParams, Date: Data, Math, JSON, console,
    XMLHttpRequest: function () { return { open: (_, u) => { this.u = u; }, setRequestHeader() {}, send: () => enviar('xhr') }; },
    Intl: { DateTimeFormat: () => ({ resolvedOptions: () => ({ timeZone: fuso }) }) } };
  w.window = w; w.self = w; w.globalThis = w;
  vm.runInNewContext(codigo, w);
  const correr = () => { for (let i = 0; i < 5; i++) { relogio += 4000; temporizadores.splice(0).forEach((f) => { try { f(); } catch { /* o resto não interessa aqui */ } }); } };
  const gesto = (ev, isTrusted) => { [...(ouve[ev] || [])].forEach((f) => f({ type: ev, isTrusted, target: no, clientX: 1, clientY: 1 })); correr(); };
  correr();
  return { envios, gesto };
}
for (const [nome, codigo, gestoBom] of [['páginas públicas', scriptVisita('pt'), 'keydown'], ['estatísticas dos sites', fs.readFileSync(path.join(aqui, '../servidor/estatisticas/e.js'), 'utf8'), 'keydown']]) {
  const robo = navegador(codigo, { ua: PC, fuso: 'America/New_York' });
  robo.gesto('scroll', true); robo.gesto('keydown', false);
  ok(`${nome}: robô em Nova Iorque a deslizar não conta`, robo.envios.length === 0, robo.envios.join(' '));
  robo.gesto(gestoBom, true); robo.gesto(gestoBom, true); // as páginas públicas pedem dois gestos desde 30/12/2026
  ok(`${nome}: pessoa em Nova Iorque conta quando mexe`, robo.envios.length > 0);
  ok(`${nome}: computador em Portugal conta logo`, navegador(codigo, { ua: PC, fuso: 'Europe/Lisbon' }).envios.length > 0);
  ok(`${nome}: Açores contam logo`, navegador(codigo, { ua: PC, fuso: 'Atlantic/Azores' }).envios.length > 0);
  const turista = navegador(codigo, { ua: TLM, fuso: 'Europe/Paris', toque: 5 });
  turista.gesto('touchstart', true); turista.gesto('pointerdown', true); turista.gesto('keydown', true);
  ok(`${nome}: telemóvel de turista conta quando toca`, turista.envios.length > 0);
}
console.log(falhas ? `\n${falhas} FALHA(S)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
