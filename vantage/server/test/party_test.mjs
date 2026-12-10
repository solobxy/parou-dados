// Grupos por código: criar, entrar com o código, cheio, sair (o líder passa ao seguinte), grupo vazio desaparece,
// a fila leva grupos inteiros e põe cada grupo todo na mesma equipa.
import { Parties, takeGroups, assignTeams } from '../parties.mjs';
let fails = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FALHA') + ' ' + m); if (!c) fails++; };
const conn = name => ({ profile: { name, card: 'turf', title: '', level: 3 }, closed: false, match: null, got: [], json(m) { this.got.push(m); } });
const last = c => c.got[c.got.length - 1];

let changes = 0;
const P = new Parties(5, () => changes++);
const a = conn('Dinis'), b = conn('Rui'), c = conn('Ana');
const p = P.create(a);
ok(/^[A-HJ-NP-Z2-9]{5}$/.test(p.code), 'código de 5 letras sem 0/O/1/I: ' + p.code);
ok(last(a).t === 'party' && last(a).members.length === 1 && last(a).me === 0, 'o líder recebe o grupo');
ok(P.create(a) === p, 'criar outra vez devolve o mesmo grupo');
ok(!P.join(b, 'ZZZZZ').ok, 'código errado não entra');
ok(P.join(b, p.code.toLowerCase()).ok, 'entra com o código (minúsculas servem)');
ok(last(a).members.length === 2 && last(b).me === 1 && last(b).members[0].name === 'Dinis', 'os dois veem o grupo, o líder primeiro');
ok(changes === 1, 'mudança avisada (o servidor tira o grupo da fila)');
ok(P.isLeader(a) && !P.isLeader(b), 'só o primeiro é líder');
const full = new Parties(2);
const f = full.create(conn('x')); full.join(conn('y'), f.code);
ok(full.join(conn('z'), f.code).why === 'That party is full.', 'grupo cheio recusa');
const inMatch = conn('m'); inMatch.match = {};
ok(!P.join(inMatch, p.code).ok, 'quem está numa partida não entra');
P.join(c, p.code);
P.leave(a);
ok(last(a).code === null, 'quem sai recebe «sem grupo»');
ok(P.isLeader(b) && last(c).members[0].name === 'Rui', 'o líder sai: o seguinte passa a líder');
P.leave(b); P.leave(c);
ok(!P.byCode.has(p.code), 'grupo vazio desaparece');

// fila e equipas
const e = (g, i) => ({ group: g, i });
const solo = i => ({ i });
const q = [solo(1), e('AAAAA', 2), e('AAAAA', 3), e('AAAAA', 4), solo(5), e('BBBBB', 6), e('BBBBB', 7), solo(8), solo(9), solo(10), solo(11)];
const take = takeGroups(q, 10);
ok(take.length === 10 && take.filter(x => x.group === 'AAAAA').length === 3 && take.filter(x => x.group === 'BBBBB').length === 2, 'a fila leva grupos inteiros até 10 (' + take.length + ')');
const big = [e('C', 1), e('C', 2), e('C', 3), e('C', 4), solo(5), e('D', 6), e('D', 7), e('D', 8)];
const t2 = takeGroups(big, 7);
ok(t2.length === 5 && !t2.some(x => x.group === 'D'), 'um grupo que não cabe fica para a próxima (não se parte)');
const teams = assignTeams(take, 5);
const same = g => new Set(take.filter(x => x.group === g).map(x => teams.get(x))).size === 1;
ok(same('AAAAA') && same('BBBBB'), 'cada grupo fica todo na mesma equipa');
const n0 = take.filter(x => teams.get(x) === 0).length;
ok(n0 === 5, 'equipas de 5 e 5 (' + n0 + ')');
const five = [1, 2, 3, 4, 5].map(i => e('E', i)).concat([solo(6), solo(7)]);
const t5 = assignTeams(five, 5);
ok(new Set(five.slice(0, 5).map(x => t5.get(x))).size === 1 && t5.get(five[5]) !== t5.get(five[0]), 'grupo de 5 numa equipa, os outros na outra');

console.log(fails ? 'FALHA ' + fails : 'TUDO OK');
process.exit(fails ? 1 : 0);
