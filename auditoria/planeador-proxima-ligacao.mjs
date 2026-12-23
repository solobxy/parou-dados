// Planeador sem respostas em branco (30 viagens ao acaso pelo país contra o Google Maps, 16/12/2026: em 17 a PAROU não dava
// nada; o Google dava a ligação seguinte, de amanhã ou de segunda, ou uma viagem com 5 transbordos ou mais a pé).
//   1. sem nada nesse dia: procura o dia seguinte todo (antes só até à hora do pedido menos 8 h) e o outro a seguir;
//   2. viagem longa sem resposta: até 6 viagens (5 transbordos);
//   3. paragem a mais de 1,5 km: até ~3 km a pé;
//   4. um transporte que chega depois de quem fosse a pé desde já não aparece (fica «A pé»).
// Os pares são os dos testes (sítios reais ao acaso); a data é o próximo dia da semana igual ao do teste.
// Uso: BASE=http://127.0.0.1:3000 node planeador-proxima-ligacao.mjs
const BASE = process.env.BASE || 'http://127.0.0.1:3000';
let falhas = 0;
const ok = (nome, cond, extra = '') => { if (!cond) falhas++; console.log(cond ? 'OK     ' : 'FALHOU ', nome, extra); };

/** Próxima data (a partir de amanhã) com este dia da semana (1 = segunda … 7 = domingo), em AAAA-MM-DD */
function proximo(diaSemana) {
  const d = new Date(Date.now() + 86400e3);
  for (let i = 0; i < 13; i++) {
    const x = new Date(d.getTime() + i * 86400e3);
    const ds = ((x.getUTCDay() + 6) % 7) + 1;
    // feriados e véspera de Natal têm horários de domingo ou nenhum: a semana a seguir
    if (ds === diaSemana && !/-(12-2[456]|12-31|01-01|04-25|05-01|06-10|08-15|10-05|11-01|12-01|12-08)$/.test(x.toISOString().slice(0, 10))) return x.toISOString().slice(0, 10);
  }
  return null; // Natal e Ano Novo no mesmo dia da semana: a base só tem 14 dias, não há dia normal para experimentar
}
async function plano(o, d, dia, hora) {
  const q = new URLSearchParams({ originLat: o[0], originLon: o[1], destLat: d[0], destLon: d[1], destName: 'destino', quando: `${dia}T${hora}` });
  const t0 = Date.now();
  const r = await fetch(`${BASE}/api/transit/plan-route?${q}`, { signal: AbortSignal.timeout(60000) });
  const j = await r.json();
  return { ms: Date.now() - t0, rotas: (j.routes || []), transporte: (j.routes || []).filter((x) => x.id !== 'a-pe') };
}
const desc = (x) => (x ? `${x.departureDayOffset ? `+${x.departureDayOffset}d ` : ''}${x.departureTime}–${x.arrivalTime} (${x.transfersCount} transb., ${x.walkingMinutes} min a pé)` : '-');

const casos = [
  // [nome, origem, destino, dia da semana, hora, espera]
  ['Alcáçovas → Santa Eulália (Elvas), quinta 09:15 (só há comboio no dia seguinte)', [38.40798, -8.09315], [39.00778, -7.25326], 4, '09:15'],
  ['Zimbral (Loulé) → Ribeirinha (Tavira), quinta 13:20', [37.23098, -8.14512], [37.20164, -7.68431], 4, '13:20'],
  ['Pico: Ribeirinha → Mirateca (São Mateus), sábado 15:00 (há no domingo)', [38.44593, -28.09763], [38.44761, -28.50252], 6, '15:00'],
  ['Póvoa de Cima (Viseu) → Cumeada (Silves), quarta 07:00 (5 transbordos)', [40.52143, -7.78132], [37.22118, -8.36842], 3, '07:00'],
];
for (const [nome, o, d, ds, hora] of casos) {
  const dia = proximo(ds);
  if (!dia) { console.log(`NOTA    ${nome}: nas próximas duas semanas só há dias de festa nesse dia da semana`); continue; }
  try {
    const r = await plano(o, d, dia, hora);
    ok(`${nome}: dá uma ligação (hoje ou nos dias seguintes)`, r.transporte.length > 0, `${dia} · ${desc(r.transporte[0])} · ${r.ms} ms`);
    ok(`${nome}: responde em menos de 12 s`, r.ms < 12000, `${r.ms} ms`);
  } catch (e) {
    ok(`${nome}: responde`, false, String(e));
  }
}

// 4. Requeixo → Azenhas (Aveiro), sábado 15:00: nada de «2,6 km a pé + comboio + 1,7 km a pé» que chega depois de ir a pé
{
  const dia = proximo(6);
  const r = await plano([40.585871, -8.539944], [40.626315, -8.534454], dia, '15:00');
  const aPe = r.rotas.find((x) => x.id === 'a-pe');
  const inuteis = r.transporte.filter((x) => x.walkingMinutes >= 25 && aPe && x.totalDurationMinutes >= aPe.totalDurationMinutes);
  ok('Requeixo → Azenhas: nenhum transporte mais lento do que ir a pé com 25+ min a pé', inuteis.length === 0, r.rotas.map(desc).join(' | '));
}

// Viagens normais continuam rápidas (as procuras extra só correm quando não há nada)
{
  const dia = proximo(4) || proximo(3) || proximo(2);
  const r = await plano([41.1456, -8.6110], [41.1781, -8.5980], dia, '09:00'); // Aliados → Hospital São João
  ok('Aliados → Hospital São João: viagem normal com opções e rápida (< 3 s)', r.transporte.length > 0 && r.ms < 3000, `${desc(r.transporte[0])} · ${r.ms} ms`);
}

console.log(falhas ? `${falhas} FALHA(S)` : 'Tudo certo');
process.exit(falhas ? 1 : 0);
