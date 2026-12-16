// Teste: o aviso da CP de 17/12/2026 separa os dias por serviço (auditoria de 16/12/2026: a app marcava todos os comboios
// de 17/12 a 1/1 como «pode não se realizar»). Cada comboio só fica com greve nos dias do seu serviço e no dia de todos (18/12).
// Uso: APP=<pasta da app> tsx auditoria/greves-cp-por-servico.mjs
import path from 'node:path';
const APP = process.env.APP || '/home/claude/parou';
process.env.PAROU_DATA_DIR ||= (await import('node:fs')).mkdtempSync('/tmp/gcp-');
const m = await import(path.join(APP, 'src/server/grevesPlaneador.ts'));
let falhas = 0;
const ok = (c, msg, extra = '') => { console.log(`${c ? 'OK     ' : 'FALHOU '} ${msg} ${extra}`); if (!c) falhas++; };
const desc = 'De 17 de dezembro a 1 de janeiro — Informamos que por motivo de greve convocada pelo SMAQ – Sindicato dos Maquinistas, preveem-se perturbações na circulação de comboios na segunda quinzena deste mês. Para 18 de dezembro, dia de maior impacto, apenas foram decretados serviços mínimos para os comboios Urbanos de Lisboa , Porto e Coimbra . Neste dia, não é expectável a realização de comboios nos restantes serviços da CP. Prevê-se, ainda, impactos relevantes na circulação de comboios nos seguintes dias/serviços: - Alfa Pendular e Intercidades: 17, 19, 31 de dezembro e 1 de janeiro; - Regional e InterRegional: 19 e 31 de dezembro; - Urbanos de Lisboa: de 19 a 23 de dezembro; - Urbanos do Porto: 19 e 31 de dezembro; - Urbanos de Coimbra: 19 e 31 de dezembro. Aos clientes que já tenham bilhetes…';
const alerta = { tipo: 'greve', status: 'Ativo', operador: 'CP', título: 'Greve - Perturbações na circulação e serviços mínimos', descrição: desc, source_url: 'https://www.cp.pt/x', start_datetime: '2026-12-17T00:00:00.000Z', end_datetime: '2027-01-01T23:59:00.000Z' };
const [g] = m.grevesDosAvisos([alerta], Date.parse('2026-12-16T12:00:00Z'));
ok(!!g?.diasPorServico, 'o aviso traz os dias por serviço');
ok(JSON.stringify(g.diasPorServico['urb-lisboa']) === JSON.stringify(['2026-12-19', '2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23']), 'Urbanos de Lisboa: 19 a 23/12', JSON.stringify(g.diasPorServico['urb-lisboa']));
ok(JSON.stringify(g.diasPorServico.longo) === JSON.stringify(['2026-12-17', '2026-12-19', '2026-12-31', '2027-01-01']), 'AP/IC: 17, 19, 31/12 e 1/1 (ano seguinte)');
ok(JSON.stringify(g.diasTodos) === JSON.stringify(['2026-12-18']), 'dia de todos: 18/12');
const as = (dia, hora, linha) => m.greveDoTroco('cp', Date.parse(`${dia}T${hora}:00Z`), [g], { linha });
ok(!as('2026-12-27', '09:00', 'Linha de Braga'), 'Linha de Braga a 27/12: sem greve');
ok(!!as('2026-12-31', '09:00', 'Linha de Braga'), 'Linha de Braga a 31/12: com greve');
ok(!as('2026-12-17', '09:00', 'Linha de Sintra'), 'Linha de Sintra a 17/12: sem greve (só AP/IC)');
ok(!!as('2026-12-17', '09:00', 'IC'), 'Intercidades a 17/12: com greve');
ok(!!as('2026-12-22', '09:00', 'Linha de Cascais'), 'Linha de Cascais a 22/12: com greve');
ok(!as('2026-12-24', '09:00', 'Linha de Cascais'), 'Linha de Cascais a 24/12: sem greve');
ok(!!as('2026-12-18', '09:00', 'R'), 'Regional a 18/12 (dia de todos): com greve');
ok(!as('2026-12-20', '09:00', 'Linha de Aveiro'), 'Linha de Aveiro (urbanos do Porto) a 20/12: sem greve');
console.log(falhas ? `${falhas} FALHA(S)` : 'Tudo certo');
process.exit(falhas ? 1 : 0);
