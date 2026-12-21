// A PAROU sem rede (funções puras e configuração): o service worker (public/sw-offline.js) guarda as últimas respostas e,
// sem rede, ajusta-as à hora de agora (partidas que já passaram saem, minutos contados outra vez pelo horário, tempo real
// da cópia deixa de contar, veículos em direto saem), escolhe a cópia certa (igual, «perto de mim» até 3 km, a paragem com
// mais partidas por vir), e o aviso diz «Sem rede · horários guardados de …».
// Uso: APP=<pasta da app> node --import tsx sem-rede.mjs   (BASE=http://127.0.0.1:3000 junta os testes com a app a correr)
import fs from 'fs';
import path from 'path';
import vm from 'vm';
import { pathToFileURL } from 'url';

const APP = process.env.APP || '../app';
const BASE = process.env.BASE || '';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };

// --------------------------------------------------------------- o service worker (corre em Node, sem «self»)
const ficheiroSw = path.join(APP, 'public', 'sw-offline.js');
ok('[sw] existe public/sw-offline.js', fs.existsSync(ficheiroSw));
let S = null;
if (fs.existsSync(ficheiroSw)) {
  const caixa = { URL, console, Math, JSON, Object, Array, Number, String, Boolean, isFinite, Infinity, Date };
  caixa.globalThis = caixa;
  vm.createContext(caixa);
  vm.runInContext(fs.readFileSync(ficheiroSw, 'utf8'), caixa);
  S = caixa.parouSemRede;
  ok('[sw] as funções puras ficam disponíveis fora do service worker', Boolean(S && S.ajustar && S.escolherCopia && S.chaveDe));
}

if (S) {
  const guardado = Date.UTC(2026, 10, 30, 14, 0, 0); // 30/11/2026 14:00
  const agora = guardado + 30 * 60_000; // 30 min depois
  const ep = (min) => Math.round(guardado / 1000) + min * 60;

  // «Perto de mim» (/api/transit/nearby): partidas com dep_epoch_secs
  const perto = {
    stops: [{
      id: 'stcp:CMP1', name: 'Campanhã', distanceMeters: 80,
      nextDepartures: [
        { lineCode: '400', dep_epoch_secs: ep(10), etaMinutes: 10, departureMinutes: 10, departureTime: 'chega em 10 min', displayText: 'chega em 10 min', scheduledTime: '14:10', isRealtime: true, state: 'TEMPO REAL', realtime_epoch_secs: ep(12), statusDescription: '+2 min de atraso', vehicleId: 'v1' },
        { lineCode: '401', dep_epoch_secs: ep(45), etaMinutes: 45, departureMinutes: 45, departureTime: '14:45 · Programado · daqui a ~45 min', displayText: '14:45 · Programado · daqui a ~45 min', scheduledTime: '14:45', isRealtime: false, state: 'PROGRAMADO' },
        { lineCode: '402', dep_epoch_secs: ep(95), etaMinutes: 95, departureMinutes: 95, departureTime: '15:35 · Programado', displayText: '15:35 · Programado', scheduledTime: '15:35', isRealtime: false, state: 'PROGRAMADO' },
      ],
    }],
    vehicles: [{ id: 'v1', lat: 41.1, lon: -8.5 }],
    timestamp: new Date(guardado).toISOString(),
  };
  const p = S.ajustar(perto, guardado, agora, { cortar: true });
  const deps = p.stops[0].nextDepartures;
  ok('[ajustar] a partida que já passou sai (14:10, agora 14:30)', deps.length === 2 && deps[0].lineCode === '401', JSON.stringify(deps.map((d) => d.lineCode)));
  ok('[ajustar] minutos contados outra vez pela hora do horário (14:45 → 15 min)', deps[0].etaMinutes === 15 && deps[0].departureMinutes === 15, `${deps[0].etaMinutes}`);
  ok('[ajustar] o texto acompanha («daqui a ~15 min»)', deps[0].displayText === '14:45 · Programado · daqui a ~15 min' && deps[0].departureTime === deps[0].displayText, deps[0].displayText);
  ok('[ajustar] mais de 1 h: só a hora', deps[1].etaMinutes === 65 && deps[1].displayText === '15:35 · Programado', `${deps[1].etaMinutes} ${deps[1].displayText}`);
  ok('[ajustar] veículos em direto da cópia saem', Array.isArray(p.vehicles) && p.vehicles.length === 0);
  ok('[ajustar] a cópia original não é mexida', perto.stops[0].nextDepartures.length === 3 && perto.vehicles.length === 1);

  // Tempo real na cópia: passa a «Programado» e conta pela hora do horário
  const comReal = { stops: [{ nextDepartures: [{ lineCode: '500', dep_epoch_secs: ep(50), realtime_epoch_secs: ep(58), etaMinutes: 58, isRealtime: true, state: 'TEMPO REAL', statusDescription: '+8 min', displayText: 'chega em 58 min', scheduledTime: '14:50', vehicleId: 'x', delaySeconds: 480 }] }] };
  const r = S.ajustar(comReal, guardado, agora, { cortar: true }).stops[0].nextDepartures[0];
  ok('[ajustar] tempo real guardado deixa de contar (fica Programado, sem veículo nem previsão)', r.isRealtime === false && r.state === 'PROGRAMADO' && r.realtime_epoch_secs === undefined && r.vehicleId === undefined && r.etaMinutes === 20, JSON.stringify(r));

  // Partidas de uma paragem (/api/stops/:id/departures): sem epoch, só minutos
  const paragem = {
    stop_id: 'cp:94-2006', stop_name: 'Porto Campanhã',
    departures: [
      { line_code: 'U', scheduled_time: '14:20', countdown_minutes: 20, state: 'Programado', displayText: '14:20 · Programado · daqui a ~20 min' },
      { line_code: 'A', scheduled_time: '14:35', actual_time: '14:41', countdown_minutes: 41, delay_minutes: 6, state: 'Tempo Real', displayText: 'chega em 41 min' },
      { line_code: 'B', scheduled_time: '14:40', countdown_minutes: 40, state: 'Suprimido', displayText: '14:40 · Suprimido' },
      { line_code: 'F', scheduled_time: '16:00', countdown_minutes: 120, state: 'Programado', displayText: '16:00 · Programado' },
    ],
  };
  const q = S.ajustar(paragem, guardado, agora, { cortar: true }).departures;
  ok('[ajustar] paragem: a das 14:20 sai', !q.some((d) => d.line_code === 'U'), JSON.stringify(q.map((d) => d.line_code)));
  const a = q.find((d) => d.line_code === 'A');
  ok('[ajustar] paragem: tempo real conta pelo horário (14:35 → 5 min, Programado)', a && a.countdown_minutes === 5 && a.state === 'Programado' && a.actual_time === undefined && a.displayText === '14:35 · Programado · daqui a ~5 min', JSON.stringify(a));
  const b = q.find((d) => d.line_code === 'B');
  ok('[ajustar] paragem: «Suprimido» fica como está', b && b.displayText === '14:40 · Suprimido' && b.state === 'Suprimido', JSON.stringify(b));
  ok('[ajustar] paragem: 16:00 → 90 min', q.find((d) => d.line_code === 'F')?.countdown_minutes === 90);

  // Linhas perto (/api/lines?near=): «daqui a N min» sem hora
  const linhas = { lines: [{ id: 'l1', departures: [{ time: 'x', countdown_minutes: 7, displayText: 'daqui a 7 min', state: 'Programado' }, { time: 'x', countdown_minutes: 31, displayText: 'daqui a 31 min', state: 'Programado' }] }] };
  const l = S.ajustar(linhas, guardado, agora, { cortar: true }).lines[0].departures;
  ok('[ajustar] linhas: «daqui a 31 min» → «daqui a 1 min» ao fim de 30 min; a de 7 min sai', l.length === 1 && l[0].countdown_minutes === 1 && l[0].displayText === 'daqui a 1 min', JSON.stringify(l));
  const fixo = S.ajustar(paragem, guardado, agora, { cortar: false }).departures;
  ok('[ajustar] sem cortar (horário de um dia, últimas partidas): nada sai', fixo.length === 4);

  // Chaves e escolha da cópia
  ok('[chave] o «_t» anti-cache e a ordem dos parâmetros não contam',
    S.chaveDe('https://parou.pt/api/transit/nearby?lat=1&lon=2&radius=500&_t=123') === S.chaveDe('https://parou.pt/api/transit/nearby?radius=500&_t=999&lon=2&lat=1'));
  const regraPerto = S.regraDe('/api/transit/nearby');
  const copiaPerto = (lat, lon, g = guardado) => ({ url: `https://parou.pt/api/transit/nearby?lat=${lat}&lon=${lon}&radius=500`, guardado: g, dados: { stops: [{ id: `${lat}` }] } });
  const copias = [copiaPerto(41.1487, -8.5848), copiaPerto(38.7139, -9.1394)];
  const e1 = S.escolherCopia('https://parou.pt/api/transit/nearby?lat=41.1500&lon=-8.5900&radius=500&_t=1', copias, regraPerto);
  ok('[escolher] «perto de mim» a ~500 m de onde se guardou: usa essa cópia', e1 && e1.dados.stops[0].id === '41.1487', JSON.stringify(e1 && e1.dados));
  const e2 = S.escolherCopia('https://parou.pt/api/transit/nearby?lat=40.2&lon=-8.4&radius=500', copias, regraPerto);
  ok('[escolher] «perto de mim» a mais de 3 km de qualquer cópia: nenhuma (não mostra paragens de outra cidade)', e2 === null);
  const regraLinhas = S.regraDe('/api/lines');
  const e3 = S.escolherCopia('https://parou.pt/api/lines?near=41.15,-8.59&r=800', [{ url: 'https://parou.pt/api/lines?ids=a,b', guardado, dados: { lines: [] } }, { url: 'https://parou.pt/api/lines?near=41.149,-8.585&r=800', guardado, dados: { lines: [{ id: 'perto' }] } }], regraLinhas);
  ok('[escolher] linhas perto: usa a cópia «near» mais perto, não a de outra pesquisa', e3 && e3.dados.lines[0]?.id === 'perto');
  const regraPartidas = S.regraDe('/api/stops/x/departures');
  const pp = (n, lista) => ({ url: `https://parou.pt/api/stops/stcp%3ACMP1/departures?n=${n}`, guardado, dados: { stop_id: 'stcp:CMP1', departures: lista } });
  const dep = (m) => ({ line_code: 'x', countdown_minutes: m, state: 'Programado', displayText: `daqui a ${m} min` });
  const e4 = S.escolherCopia('https://parou.pt/api/stops/stcp%3ACMP1/departures?n=5', [pp(5, [dep(1)]), pp(40, Array.from({ length: 30 }, (_, i) => dep(i + 2)))], regraPartidas);
  ok('[escolher] paragem: usa a cópia com mais partidas por vir (a das 40 guardadas para sem rede) e corta às 5 pedidas', e4 && e4.dados.departures.length === 5 && e4.url.includes('n=40'), e4 && `${e4.url} ${e4.dados.departures.length}`);
  ok('[escolher] pedido que nunca foi guardado: nenhuma', S.escolherCopia('https://parou.pt/api/lines/abc', [], S.regraDe('/api/lines/abc')) === null);
  ok('[regras] o que nunca vem de uma cópia: veículos em direto, planeador, conta', !S.regraDe('/api/transit/veiculos') && !S.regraDe('/api/transit/plan-route') && !S.regraDe('/api/conta/eu') && !S.regraDe('/api/transit/a-bordo'));
  ok('[regras] guarda partidas, paragem, linha, horário do dia, paragens do mapa e desenhos', ['/api/transit/nearby', '/api/stops/a/departures', '/api/transit/stop/a', '/api/lines/a', '/api/lines/a/dia', '/api/transit/stops-cell', '/api/transit/desenhos-linha'].every((x) => S.regraDe(x)));
  ok('[regras] o horário de um dia não perde as partidas que já passaram', S.regraDe('/api/lines/a/dia').cortar === false);
}

// --------------------------------------------------------------- texto do aviso e paragens a guardar (TypeScript da app)
try {
  const sr = await import(pathToFileURL(path.resolve(APP, 'src/utils/semRede.ts')).href);
  const g = Date.UTC(2026, 10, 30, 14, 5); // 14:05 em Lisboa (inverno)
  ok('[aviso] hoje', sr.quandoGuardado(g, g + 3600_000, 'hoje', 'ontem', 'Europe/Lisbon') === 'hoje, 14:05');
  ok('[aviso] ontem', sr.quandoGuardado(g, g + 20 * 3600_000, 'hoje', 'ontem', 'Europe/Lisbon') === 'ontem, 14:05');
  ok('[aviso] mais antigo: dia/mês', sr.quandoGuardado(g, g + 3 * 86400_000, 'hoje', 'ontem', 'Europe/Lisbon') === '30/11, 14:05');
  const t1 = sr.textoAviso('sem-rede', 'hoje, 14:05');
  ok('[aviso] «Sem rede · horários guardados de hoje, 14:05»', t1.chave.replace('{quando}', t1.vars.quando) === 'Sem rede · horários guardados de hoje, 14:05');
  ok('[aviso] sem nada guardado diz que ainda não há', sr.textoAviso('sem-rede', null).chave === 'Sem rede · ainda sem horários guardados');
  ok('[aviso] com rede: nada', sr.textoAviso('ok', 'x') === null);
  for (const l of ['en', 'de', 'fr']) {
    const dic = fs.readFileSync(path.join(APP, 'src/i18n', `${l}.ts`), 'utf8');
    const faltam = ['Sem rede · horários guardados de {quando}', 'Sem rede · ainda sem horários guardados', 'Rede fraca · horários guardados de {quando}', 'Rede fraca · a mostrar a última informação', 'hoje', 'Guardado']
      .filter((k) => !dic.includes(`'${k}':`) || (k.includes('{quando}') && !new RegExp(`'${k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}': '[^']*\\{quando\\}`).test(dic)));
    ok(`[aviso] traduções em ${l} (com {quando})`, faltam.length === 0, faltam.join(' | '));
  }
} catch (e) { ok('[aviso] src/utils/semRede.ts', false, String(e).slice(0, 200)); }
try {
  const gs = await import(pathToFileURL(path.resolve(APP, 'src/services/guardarSemRede.ts')).href);
  const ag = Date.UTC(2026, 10, 30, 14);
  const ids = Array.from({ length: 12 }, (_, i) => `p${i}`);
  ok('[favoritas] guarda no máximo 8 paragens de cada vez', gs.paragensAGuardar(ids, 0, ag, false).length === 8);
  ok('[favoritas] no máximo de 3 em 3 horas', gs.paragensAGuardar(ids, ag - 3600_000, ag, false).length === 0 && gs.paragensAGuardar(ids, ag - 4 * 3600_000, ag, false).length === 8);
  ok('[favoritas] nunca com poupança de dados ligada', gs.paragensAGuardar(ids, 0, ag, true).length === 0);
  ok('[favoritas] pede 40 partidas', /departures\?n=40$/.test(gs.urlPartidasGuardar('stcp:CMP1')) && gs.urlPartidasGuardar('a b').includes('a%20b'));
} catch (e) { ok('[favoritas] src/services/guardarSemRede.ts', false, String(e).slice(0, 200)); }

// --------------------------------------------------------------- configuração
{
  const vite = fs.readFileSync(path.join(APP, 'vite.config.ts'), 'utf8');
  ok('[config] o service worker importa o sw-offline.js', /importScripts:\s*\[[^\]]*'\/sw-offline\.js'/.test(vite));
  ok('[config] as letras ficam guardadas (a app abre igual sem rede)', /includeAssets:[^\]]*fontes\/plusjakarta-\*\.woff2/.test(vite));
  const srv = fs.readFileSync(path.join(APP, 'server.main.ts'), 'utf8');
  ok('[servidor] número de partidas pedido com mínimo e máximo', /Math\.min\(40, Math\.max\(1,[^\n]*req\.query\.n/.test(srv));
}

// --------------------------------------------------------------- com a app a correr
if (BASE) {
  try {
    const r = await fetch(BASE + '/sw-offline.js');
    ok('[servidor] /sw-offline.js responde', r.ok, String(r.status));
    ok('[servidor] /sw-offline.js sem guardar 1 dia na cache do browser (versão nova chega logo)', /no-cache/.test(r.headers.get('cache-control') || ''), r.headers.get('cache-control'));
    const sw = await (await fetch(BASE + '/sw.js')).text();
    ok('[servidor] o sw.js publicado importa o sw-offline.js', /importScripts\([^)]*sw-offline\.js/.test(sw));
    const muitas = await (await fetch(BASE + '/api/stops/stcp%3ACMP1/departures?n=100000')).json();
    ok('[servidor] n=100000 não passa de 40 partidas', Array.isArray(muitas.departures) && muitas.departures.length <= 40, String(muitas.departures?.length));
    const neg = await fetch(BASE + '/api/stops/stcp%3ACMP1/departures?n=-3');
    ok('[servidor] n=-3 responde sem erro', neg.ok, String(neg.status));
  } catch (e) { ok('[servidor] pedidos', false, String(e).slice(0, 200)); }
}

console.log(falhas ? `\n${falhas} FALHA(S)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
