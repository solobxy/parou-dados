// Mede a pesquisa contra as metas do PLANO.md. CONJUNTOS=<pasta com ine.json, google.json e cp.json (não vão para o repositório)>
import fs from 'node:fs';
const {procurarMoradas}=await import((process.env.APP||'../../parou')+'/src/server/moradas.ts');
const B=process.env.CONJUNTOS+'/'; const j=(f:string)=>JSON.parse(fs.readFileSync(B+f,'utf8'));
const d=(a:number,b:number,c:number,e:number)=>Math.hypot((a-c)*111195,(b-e)*111195*Math.cos(a*Math.PI/180));
const I=j('ine.json'),G=j('google.json'),C=j('cp.json'); const N=Number(process.env.N||8);
const medir=(nome:string,L:any[],q:(o:any)=>any[],raio:number)=>{let t3=0,t1=0;const ts:number[]=[],mal:any[]=[];
 for(const o of L){const a=performance.now();const r=procurarMoradas(q(o)[0],q(o)[1],q(o)[2],8).itens;ts.push(performance.now()-a);
  const ok=(x:any)=>d(o.lat,o.lon,x.lat,x.lon)<raio;if(r[0]&&ok(r[0]))t1++;if(r.slice(0,3).some(ok))t3++;else mal.push([q(o)[0],o.cru||'',o.cp||'',...r.slice(0,3).map((x:any)=>x.titulo+' | '+x.sitio+' '+x.pontos.toFixed(2)+' '+Math.round(d(o.lat,o.lon,x.lat,x.lon))+'m')])}
 ts.sort((a,b)=>a-b);console.log(`${nome}: 1.º ${(t1/L.length*100).toFixed(1)}%  3 primeiros ${(t3/L.length*100).toFixed(1)}%  p50 ${ts[ts.length>>1].toFixed(1)} ms p95 ${ts[Math.floor(ts.length*.95)].toFixed(1)} max ${ts.at(-1)!.toFixed(0)}`);
 for(const m of mal.slice(0,N))console.log('   ',m.join('\n        '))};
procurarMoradas('rua da igreja 5, lisboa');
medir('INE com localidade',I,o=>[o.com],150);
medir('INE sem localidade, no concelho',I,o=>[o.sem,o.ulat,o.ulon],150);
medir('Google',G,o=>[o.morada],300);
let cp=0;for(const c of C)if(procurarMoradas(c).itens[0]?.titulo===c)cp++;console.log('CP7',cp,'/',C.length);
