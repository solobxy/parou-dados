// Painel de estatísticas (administração) num browser simulado, com números grandes de exemplo: a tabela não sai do cartão, cada coluna
// alinha à direita com o seu título e nenhum número toca no do lado (queixa do Dinis, 22/12/2026). Larguras 320 a 1280 e cinco temas.
import { chromium } from 'playwright'; import fs from 'fs';
const dir=process.env.SAIDA||'res'; fs.mkdirSync(dir,{recursive:true});
const BASE=process.env.BASE||'http://127.0.0.1:3000';
const dia=i=>new Date(Date.UTC(2026,11,22-i,12)).toISOString().slice(0,10);
const per=(p,n,a,desde)=>({desde,pessoas:p,novas:n,queJaConheciamos:p-n,aberturas:a,novasViaPaginas:9000});
const jan=(p,n)=>({de:dia(7),ate:dia(1),dias:7,pessoas:p,novas:n,novasViaPaginas:0,mediaPessoasPorDia:1795,completa:true});
const ev=(a,b,c,d)=>({dias:7,comparavel:true,atual:jan(a,b),anterior:jan(c,d),variacaoPessoas:189,variacaoNovas:210});
const ret={amostra:39000,voltaram:1200,percentagem:3};
const D={geradoEm:new Date().toISOString(),ultimosMinutos30:10,ultimas24Horas:2700,hoje:{dia:dia(0),pessoas:42,novas:34,aberturas:53},ontem:{dia:dia(1),pessoas:2806,novas:2604,aberturas:3408},
ultimos7Dias:per(11217,10713,14631,dia(6)),ultimos30Dias:per(26661,25997,45241,dia(29)),ultimos365Dias:per(41607,41607,71964,'2025-12-23'),desdeSempre:{pessoas:41607,aberturas:71964,desde:'2026-10-10'},
evolucao:{semana:ev(12560,11336,4500,3600),mes:{...ev(1,1,1,1),comparavel:false},usoRegular:{mediaPessoasPorDia7Dias:1795,pessoasDoMes:26661,percentagem:7}},
fidelidade:{noDiaSeguinte:ret,naPrimeiraSemana:ret,pessoasQueUsaramEm3OuMaisDiasNosUltimos30:512,percentagemDoMes:2},flyer:{hoje:0,ultimos7Dias:0,ultimos30Dias:0,total:0,porLocal:{}},
comoChegamUltimos30Dias:{novasPelaApp:3000,novasPorPaginasPublicas:22997,pessoasQueUsaramPaginasPublicas:23500},integridade:{verificadoEm:new Date().toISOString(),diasVerificados:45,ok:true,reparado:false,diferencas:[]},
porOrigemUltimos30Dias:{site:26000,instalada:500,android:161},porIdiomaUltimos30Dias:{pt:16000,en:9000,de:900,fr:761},serieDiaria30Dias:Array.from({length:30},(_,i)=>({dia:dia(29-i),pessoas:400+i*70,novas:300,aberturas:900})),
robosFiltradosHoje:{webdriver:3,cookieless_burst:2},outrosNumeros:{contasCriadas:216,ocorrenciasGuardadas:9263,reclamacoesGuardadas:4,telemoveisComCopiaDeFavoritos:120,subscricoesDeNotificacoes:88},
contas:{total:216,primeiraConta:'2026-10-11',novasHoje:0,novasUltimos7Dias:13,novasUltimos30Dias:115,novasUltimos365Dias:216,comSessaoNasUltimas24Horas:14,comSessaoNosUltimos7Dias:60,serieDiaria30Dias:Array.from({length:30},(_,i)=>({dia:dia(29-i),novas:i%6})),comunidade:{publicacoes:300,publicacoesUltimos7Dias:12,respostas:80,respostasUltimos7Dias:4,pessoasQueEscreveramNosUltimos30Dias:20,votos:140}}};
const EU={uid:'u1',userId:'u1',displayName:'Teste',nome:'Teste',email:'teste@exemplo.pt',admin:true,pontos:10};
const b=await chromium.launch({executablePath:process.env.CHROME||undefined,args:['--no-sandbox']});
let mau=0;
for(const [w,tema] of [[412,'natal'],[412,'porto'],[320,'claro'],[360,'escuro'],[390,'ambar'],[1280,'claro']]){
 const c=await b.newContext({viewport:{width:w,height:915},deviceScaleFactor:w<1000?2:1,hasTouch:w<1000});
 await c.addInitScript(t=>{localStorage.setItem('parou_admin','x'.repeat(20));for(const k of ['parou_tema','tema'])localStorage.setItem(k,t)},tema);
 const p=await c.newPage(); p.on('pageerror',e=>console.log('ERRO',e.message.slice(0,200)));p.on('requestfailed',r=>console.log('RF',r.url().slice(0,100)));
 await p.route(u=>u.pathname.startsWith('/api/')||u.pathname.startsWith('/_e'),r=>r.request().url().includes('admin/estatisticas')?r.fulfill({json:D}):r.request().url().includes('/api/conta/eu')?r.fulfill({json:{utilizador:EU,emailAtivo:true}}):r.fulfill({status:503,json:{}}));
 await p.goto(BASE+'/');await p.waitForTimeout(1500);await p.locator('[data-teste=botao-conta]:visible').first().click();await p.locator('[data-teste=abrir-estatisticas]').click(); await p.waitForSelector('[data-teste=tabela-periodos]',{timeout:25000}); await p.evaluate(t=>{document.documentElement.setAttribute('data-tema',t)},tema); await p.waitForTimeout(900);
 const m=await p.evaluate(()=>{const t=document.querySelector('[data-teste=tabela-periodos]');const s=t.closest('section');const cs=getComputedStyle(s);const lim=s.getBoundingClientRect().right-parseFloat(cs.paddingRight);
  const txt=e=>{const r=document.createRange();r.selectNodeContents(e);return r.getBoundingClientRect()};
  const linhas=[...t.rows].map(r=>[...r.cells].slice(1).map(c=>txt(c)));const col=[0,1,2,3].map(i=>[...new Set(linhas.map(l=>l[i]&&Math.round(l[i].right)))]);
  let choque=0;for(const r of t.rows){const x=[...r.cells].map(txt);for(let i=1;i<x.length;i++)if(x[i].width&&x[i-1].width>2&&x[i].left<x[i-1].right+3)choque++}
  return {sai:Math.round(t.getBoundingClientRect().right-lim),maxTxt:Math.round(Math.max(...linhas.flat().map(r=>r.right))-lim),col,choque,larg:Math.round(lim-t.getBoundingClientRect().left)}});
 if(m.sai>0||m.maxTxt>0||m.choque||m.col.some(x=>x.length>1))mau++;
 console.log(m.sai>0||m.maxTxt>0||m.choque||m.col.some(x=>x.length>1)?'FALHOU ':'OK     ',w,tema,JSON.stringify(m)); await p.screenshot({path:`${dir}/painel-estatisticas-${w}-${tema}.png`}); await c.close();
}
await b.close(); console.log(mau?`${mau} FALHOU`:'tudo certo'); process.exit(mau?1:0);
