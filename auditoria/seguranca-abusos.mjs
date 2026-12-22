// Abusos encontrados na revisão de segurança de 22/12/2026, contra um servidor local com base própria:
//   BASE=http://127.0.0.1:3000 PAROU_ADMIN_EMAILS=... (o mesmo do servidor) node seguranca-abusos.mjs
const B = process.env.BASE || 'http://127.0.0.1:3000'; let falhas = 0;
const ok = (n, c, x = '') => { if (!c) falhas++; console.log(c ? 'OK     ' : 'FALHOU ', n, x); };
const R = Math.floor(Math.random() * 200) + 20; let k = 0; const ipNovo = () => `10.${R}.${Math.floor(++k / 250)}.${k % 250 + 1}`;
const p = async (m, u, corpo, { ip = ipNovo(), cookie, ua = 'Mozilla/5.0 (Linux; Android 14) Chrome/141 Mobile' } = {}) => {
  const r = await fetch(B + u, { method: m, redirect: 'manual', headers: { 'content-type': 'application/json', 'x-forwarded-for': ip, 'user-agent': ua, origin: B, ...(cookie ? { cookie } : {}) }, body: corpo ? JSON.stringify(corpo) : undefined });
  const t = await r.text(); let j = null; try { j = JSON.parse(t); } catch {} return { s: r.status, j, c: r.headers.getSetCookie().map((x) => x.split(';')[0]).join('; ') };
};
const S = Date.now().toString(36), pass = 'Palavra-Passe-Longa-77x';
const conta = async (n) => { const r = await p('POST', '/api/conta/registar', { email: `${n}-${S}@exemplo.pt`, palavraPasse: pass, nome: n }); return { cookie: r.c, id: r.j?.utilizador?.userId, email: `${n}-${S}@exemplo.pt` }; };
// 1. Ninguém se regista com um email de administração
const adm = String(process.env.PAROU_ADMIN_EMAILS || '').split(',').filter(Boolean);
for (const e of [...adm, 'ainda-sem-conta@teste.pt'].filter((x) => adm.includes(x))) { const r = await p('POST', '/api/conta/registar', { email: e, palavraPasse: pass, nome: 'x' }); ok('[admin] registo com email de administração recusado', r.s === 409, String(r.s)); }
// 2. Votos e denúncias sem conta
const autor = await conta('autor'); const oc = (await p('POST', '/api/comunidade/ocorrencias', { title: `Teste ${S}`, type: 'ATRASOS', severity: 'Moderada', district: 'Porto', description: 'x' }, { cookie: autor.cookie })).j?.id;
ok('[preparar] ocorrência criada', !!oc);
const antes = (await p('GET', '/api/conta/eu', null, { cookie: autor.cookie })).j?.utilizador; const mesmo = ipNovo(); let aceites = 0;
for (let i = 0; i < 30; i++) if ((await p('POST', `/api/comunidade/ocorrencias/${oc}/voto`, { acao: 'confirm', votante: `inventado-${S}-${i}` }, { ip: mesmo })).j?.success) aceites++;
ok('[votos] a mesma ligação sem conta não passa de 3 votos', aceites <= 3, String(aceites));
const pts = (u) => u?.points ?? u?.pontos ?? u?.reputationPoints ?? 0; const depois = (await p('GET', '/api/conta/eu', null, { cookie: autor.cookie })).j?.utilizador;
ok('[votos] votos sem conta não dão pontos ao autor', pts(depois) === pts(antes), `${pts(antes)} -> ${pts(depois)}`);
for (let i = 0; i < 12; i++) await p('POST', `/api/comunidade/ocorrencias/${oc}/denunciar`, { denunciante: `falso-${S}-${i}` });
ok('[denúncias] 12 denúncias sem conta não escondem', (await p('GET', `/api/comunidade/ocorrencias/${oc}`)).s === 200);
const cs = []; for (const n of ['a', 'b', 'c']) cs.push(await conta(n)); for (const c of cs) await p('POST', `/api/comunidade/ocorrencias/${oc}/denunciar`, {}, { cookie: c.cookie });
ok('[denúncias] com 3 contas já esconde', (await p('GET', `/api/comunidade/ocorrencias/${oc}`)).s === 404);
if (autor.id) ok('[votos] não se vota em nome de uma conta', (await p('POST', `/api/comunidade/ocorrencias/${oc}/voto`, { acao: 'confirm', votante: autor.id })).s === 400);
// 3. Entrar: tentativas de outros não trancam a pessoa
for (let i = 0; i < 15; i++) await p('POST', '/api/conta/entrar', { email: autor.email, palavraPasse: 'errada-errada' });
ok('[entrar] 15 erros de outras ligações não trancam a conta', (await p('POST', '/api/conta/entrar', { email: autor.email, palavraPasse: pass })).s === 200);
const atac = ipNovo(); let r429 = 0; for (let i = 0; i < 14; i++) if ((await p('POST', '/api/conta/entrar', { email: autor.email, palavraPasse: 'errada-errada' }, { ip: atac })).s === 429) r429++;
ok('[entrar] a mesma ligação é travada às 10', r429 >= 3, String(r429));
// 4. Pesquisas: rápidas e com limite
const lig = ipNovo(); let t0 = performance.now(); for (let i = 0; i < 20; i++) await p('GET', `/api/transit/stops?q=${encodeURIComponent('zzqx rua que não existe ' + i)}`, null, { ip: lig }); const ms = (performance.now() - t0) / 20;
ok('[pesquisa] uma pesquisa de paragens sem resultados demora menos de 80 ms', ms < 80, `${ms.toFixed(0)} ms`);
t0 = performance.now(); for (let i = 0; i < 10; i++) await p('GET', `/pesquisa?q=zzqx${i}`, null, { ip: lig }); const m2 = (performance.now() - t0) / 10; ok('[pesquisa] a página de pesquisa demora menos de 80 ms', m2 < 80, `${m2.toFixed(0)} ms`);
let trav = 0; const mau = ipNovo(); for (let i = 0; i < 150; i++) if ((await p('GET', `/pesquisa?q=a${i}`, null, { ip: mau })).s === 429) trav++; ok('[pesquisa] a mesma ligação é travada depois de 120 por minuto', trav >= 25, String(trav));
ok('[avisos] o estado público não diz quantos subscritores há', (await p('GET', '/api/push/estado')).j?.subscricoes === undefined);
console.log(falhas ? `${falhas} FALHOU` : 'tudo certo'); process.exit(falhas ? 1 : 0);
