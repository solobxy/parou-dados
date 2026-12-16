// Teste: «greve geral no Metro do Porto» (greve total num só operador) não é greve de todos os transportes.
// A 16/12/2026 uma notícia assim pôs a greve do Metro do Porto em Carris, STCP, CP, Fertagus... na página /greves.
// Uso: APP=<pasta da app> tsx auditoria/greves-geral-falsa.mjs
import path from 'node:path';
const APP = process.env.APP || '/home/claude/parou';
process.env.PAROU_DATA_DIR ||= (await import('node:fs')).mkdtempSync('/tmp/ggf-');
const m = await import(path.join(APP, 'src/server/alertasEngine.ts'));
let falhas = 0;
const ok = (c, msg) => { console.log(`${c ? 'OK     ' : 'FALHOU '} ${msg}`); if (!c) falhas++; };
const desc = 'O SMAQ convocou uma greve geral no Metro do Porto para o período da passagem de ano, entre 31 de dezembro e 2 de janeiro.';
ok(m.eGreveGeral(`Maquinistas convocam greve total no Metro do Porto ${desc}`, ['metro-porto']) === false, 'aviso do Metro do Porto (operador nomeado) não é geral');
ok(m.eGreveGeral(desc, []) === false, '«greve geral no Metro do Porto» sem operador apurado não é geral');
ok(m.eGreveGeral('Greve geral na CP a 18 de dezembro', []) === false, '«greve geral na CP» não é geral');
ok(m.eGreveGeral('CGTP marca greve geral para 12 de março', []) === true, 'greve geral nacional continua a ser geral');
ok(m.eGreveGeral('Greve Geral: o que vai funcionar nos transportes', []) === true, 'título de greve geral sem operador é geral');
ok(m.operadoresNoTexto('Metro do Porto').length === 1, 'o aviso do Metro do Porto liga só a um operador');
console.log(falhas ? `${falhas} FALHA(S)` : 'Tudo certo');
process.exit(falhas ? 1 : 0);
