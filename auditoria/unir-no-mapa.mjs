// Autocarros da UNIR no mapa: posições da plataforma GO da TML (53JAZ/vehicles/positions) com o feitio real
// (15/12/2026: a UNIR não aparecia no mapa, só se liam as previsões). Testa a leitura, posições velhas, o filtro por
// caixa e por linha, e que as partidas da UNIR se ligam aos autocarros (chave "unir:<linha>").
// Uso: APP=<pasta da app> tsx auditoria/unir-no-mapa.mjs
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
const APP = process.env.APP || '../parou';
process.env.PAROU_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'unir-mapa-'));
console.warn = () => {}; console.log = ((l) => (...a) => { if (!String(a[0] ?? '').startsWith('[')) l(...a); })(console.log);
let falhas = 0;
const ok = (n, c, e = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, e); };
const agora = Date.now();
const unir = (o) => ({ _id: o.id, agency_id: 'KJTOU', bearing: 154, latitude: o.lat, longitude: o.lon, created_at: o.ms ?? agora - 20_000,
  received_at: agora - 18_000, route_short_name: o.linha, route_id: `[KJTOU]ln:${o.linha}:0`, speed: 26,
  trip_id: `[6SZUY][KJTOU]A-U:${o.linha}:0:2:2410`, vehicle_id: `[KJTOU]${o.id}`, stop_id: 'prg:vlg:423' });
globalThis.fetch = async (url) => {
  const u = String(url);
  if (u.includes('go.tmlmobilidade.pt/hub/api/v1/53JAZ/vehicles/positions')) {
    return new Response(JSON.stringify({ data: [
      unir({ id: '1-400', linha: '5104', lat: 41.1874, lon: -8.494875 }),            // Valongo
      unir({ id: '1-401', linha: '7005', lat: 41.2333, lon: -8.6200 }),             // Maia
      unir({ id: '1-402', linha: '5104', lat: 41.19, lon: -8.49, ms: agora - 30 * 60_000 }), // posição velha (30 min)
      unir({ id: '1-403', linha: '', lat: 41.19, lon: -8.49 }),                     // sem linha
    ] }), { status: 200, headers: { 'content-type': 'application/json' } });
  }
  return new Response('sem rede no teste', { status: 503 });
};
const R = (await import(path.join(APP, 'src/server/realtimeEngine.ts'))).RealtimeEngine;
const V = await import(path.join(APP, 'src/server/veiculos.ts'));
const C = await import(path.join(APP, 'src/utils/chaveLinha.ts'));
const todos = await R.getLiveVehicles();
const daUnir = todos.filter((v) => v.operator === 'UNIR');
ok('lê os autocarros da UNIR (2 válidos: o velho e o sem linha ficam de fora)', daUnir.length === 2, daUnir.map((v) => v.id).join(' '));
const v = daUnir.find((x) => x.id === 'unir:1-400') || {};
ok('linha, posição, rumo e hora certos', v.line_id === '5104' && Math.abs(v.lat - 41.1874) < 1e-6 && v.bearing === 154 && Math.abs(v.timestamp - (agora - 20_000) / 1000) < 2, JSON.stringify(v));
const leve = V.paraVeiculoLeve(v);
ok('no mapa: operador «unir» e linha 5104', leve && leve.op === 'unir' && leve.linha === '5104', JSON.stringify(leve));
const caixa = V.lerCaixa('41.10,-8.70,41.30,-8.40');
const naCaixa = V.filtrarVeiculos(todos, { linhas: new Set(), caixa });
ok('o mapa do Grande Porto mostra os 2 da UNIR', naCaixa.filter((x) => x.op === 'unir').length === 2, naCaixa.map((x) => `${x.op}:${x.linha}`).join(' '));
const porLinha = V.filtrarVeiculos(todos, { linhas: V.lerLinhas('unir:5104'), caixa: null });
ok('pedir só a linha unir:5104 dá esse autocarro', porLinha.length === 1 && porLinha[0].linha === '5104', JSON.stringify(porLinha.map((x) => x.id)));
ok('partida da UNIR liga-se aos autocarros dessa linha', C.chaveDaPartida({ routeId: 'unir:5104', lineCode: '5104' }) === 'unir:5104', C.chaveDaPartida({ routeId: 'unir:5104', lineCode: '5104' }));
ok('… também pelo nome do operador', C.chaveDaPartida({ operatorName: 'UNIR (Área Metropolitana do Porto)', lineCode: '7005' }) === 'unir:7005');
ok('a TUBA de Barcelos e a STCP não mudaram', C.chaveDaPartida({ operatorName: 'TUBA Barcelos', lineCode: '1' }) === null && C.chaveDaPartida({ routeId: 'stcp:803', lineCode: '803' }) === 'stcp:803');
console.log(falhas ? `\n${falhas} falha(s)` : '\nTudo OK');
process.exit(falhas ? 1 : 0);
