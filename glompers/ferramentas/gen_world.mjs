// Builds the toy town once and writes js/town.js. Run again after the models change.
import fs from 'fs';import {TYPES} from '../game/js/types.js';import {TI,rng,coast,height,cl,GN} from '../game/js/world.js';
function makeWorld(seed){
  const R=rng(seed),items=[],movers=[],pads=[],boxes=[],occ=new Map();
  const r=(a,b)=>a+(b-a)*R(),pick=a=>a[R()*a.length|0],ok=(k)=>occ.get(k);
  const okey=(x,z)=>(Math.floor(x/4)+60)*200+Math.floor(z/4)+60;
  const free=(x,z,rad)=>{for(let i=-2;i<=2;i++)for(let j=-2;j<=2;j++){const l=ok(okey(x+i*4,z+j*4));if(l)for(const o of l)if(Math.hypot(o[0]-x,o[1]-z)<o[2]+rad)return false}return true};
  const mark=(x,z,rad)=>{const k=okey(x,z);if(!occ.has(k))occ.set(k,[]);occ.get(k).push([x,z,rad])};
  function add(id,x,z,yaw=r(0,6.283),o={}){const t=TYPES[TI[id]];if(!t)throw Error('no '+id);
    const it={i:items.length,t:t.i,x,z,y:(o.y||0)+height(x,z),yaw,s:t.s,hx:t.d[0]/2,hy:t.d[1]/2,hz:t.d[2]/2,alive:true,back:0,born:-9,wob:0,kids:null,mv:null};
    if(t.d[0]>3&&t.col!='t'){const c=Math.cos(yaw),s=Math.sin(yaw);let m=1e9;for(const a of[-1,1])for(const b of[-1,1])m=Math.min(m,height(x+a*it.hx*c+b*it.hz*s,z-a*it.hx*s+b*it.hz*c));it.y=Math.min(it.y,m+(o.y||0))}
    items.push(it);if(!o.y)mark(x,z,Math.min(it.hx,it.hz)*.9+.1);return it}
  const tryAdd=(id,x,z,o)=>{const t=TYPES[TI[id]];return free(x,z,Math.max(t.d[0],t.d[2])*.5)?add(id,x,z,o&&o.yaw,o):null};
  const scatter=(ids,n,x0,x1,z0,z1,o)=>{for(let i=0;i<n;i++)for(let k=0;k<6;k++)if(tryAdd(pick(ids),r(x0,x1),r(z0,z1),o))break};
  const ring=(ids,n,cx,cz,rad,face)=>{for(let i=0;i<n;i++){const a=i/n*6.283;add(ids[i%ids.length],cx+Math.cos(a)*rad,cz+Math.sin(a)*rad,face?-a-Math.PI/2:undefined)}};
  const trail=(id,n,x,z,a,turn=0,gap=.9)=>{for(let i=0;i<n;i++){if(free(x,z,.1)&&coast(x,z)<-4)add(id,x,z);x+=Math.cos(a)*gap;z+=Math.sin(a)*gap;a+=turn}};
  const pile=(id,n,x,z,rad)=>{for(let i=0;i<n;i++){const a=i*2.4,q=rad*Math.sqrt(i/n);add(id,x+Math.cos(a)*q,z+Math.sin(a)*q)}};
  const on=(p,ids)=>{const t=TYPES[p.t],c=Math.cos(p.yaw),s=Math.sin(p.yaw);p.kids=ids.map((id,i)=>{const a=i/ids.length*6.283+.5,q=ids.length<2?0:Math.min(t.d[0],t.d[2])*.24,lx=Math.cos(a)*q,lz=Math.sin(a)*q;const k=add(id,p.x+lx*c+lz*s,p.z-lx*s+lz*c,r(0,6.28),{y:p.y-height(p.x,p.z)+t.d[1]});k.y=p.y+t.d[1];k.par=p.i;return k.i})};
  const walk=(id,x,z,x0,x1,z0,z1,kind='walk')=>{const it=add(id,x,z);it.mv={kind,x0,x1,z0,z1,tx:x,tz:z,w:r(0,3),ph:r(0,6),sp:kind=='walk'?r(1.1,1.7):r(.5,1),pan:0,hx:x,hz:z};movers.push(it);return it};
  const FOOD=['ketchup','apple','banana','orange','donut','cupcake','burger','hotdog','fries','coffee','lolly'],LIT=['can','crushed','bottle','coffee','burger','milk','fries','can'],PPL=['p1','p3','p4','p5','p7','p8','p9','p12'];
  const pad=(x,z,p)=>{pads.push({x,z,y:height(x,z),p});mark(x,z,1.3)};

  // ---- centre: the plaza
  add('fountain',0,0,0);ring(['flowerp','flowerr','flowery'],30,0,0,4.6);ring(['bench'],8,0,0,8.2,true);ring(['coin'],14,0,0,6.4);
  for(const[cx,cz]of[[-18,-7],[18,-7],[-18,9],[18,9]])for(let k=0;k<3;k++){const x=cx+[-4,1.4,-1][k],z=cz+[-1.5,-2.6,2.7][k];const t=add(k==1?'rtable':'umbrella'+(k?'2':''),x,z);if(k==1)on(t,[pick(FOOD),'coffee',pick(FOOD)]);ring(['chair'],3,x,z,1.75);ring([pick(FOOD),pick(FOOD)],5,x,z,2.6)}
  for(let i=0;i<5;i++)for(const s of[-1,1]){const x=-20+i*10,z=s*23;add(i%2?'stallr':'stallg',x,z,s>0?Math.PI:0);const f=['apple','orange','tomato','pumpkin','carrot','pineapple','watermelon','banana','egg','mushroom'][(i*2+(s+1)/2)%10];add('crate',x-2.6,z-s*1.2,.2);pile(f,TYPES[TI[f]].s>.25?9:16,x-.4,z-s*2.9,1.5);add('bucket',x+2.3,z-s*1)}
  for(const[x,z]of[[-27,-15],[27,-15],[-27,16],[27,16]]){add('gumball',x,z);add('vending',x,z+2.2,x<0?Math.PI/2:-Math.PI/2);add('trash',x,z-1.7)}
  ring(['treer','garden'],8,0,0,29.5);add('fruitstand',-9,-12);add('flowerstand',9,-12);add('fruitstand',9,13);add('flowerstand',-9,13);ring(['plant'],16,0,0,13.4);
  for(let i=0;i<8;i++)trail(pick(FOOD),12,r(-24,20),r(-18,18),r(0,6.28),r(-.16,.16));
  for(let i=0;i<20;i++)walk(pick(PPL),r(-26,26),r(-26,26),-28,28,-28,28);
  for(let i=0;i<5;i++)walk(pick(['cat','pug']),r(-24,24),r(-24,24),-28,28,-28,28,'hop');
  scatter(['gift','giftg','books','backpack'],16,-27,27,-27,27);pad(-9,18,1);pad(11,-17,1);

  // ---- north: park
  add('treeo',4,-62,0);for(let i=0;i<22;i++){const a=i/22*6.283;const x=4+Math.cos(a)*r(20,23),z=-61+Math.sin(a)*r(15,19);if(Math.abs(x)<31&&z<-42&&z>-82)add(pick(['treer','treeg','treeo','garden']),x,z)}
  for(let i=0;i<7;i++)for(let j=0;j<5;j++)add(['flowerp','flowerr','flowery'][(i+j)%3],-28+i*1.05,-50+j*1.05);
  for(let i=0;i<6;i++)for(let j=0;j<5;j++)add(['flowery','flowerr','flowerp'][j%3],22+i*1.05,-80+j*1.05);
  for(const[x,z]of[[-18,-58],[20,-50],[-6,-45],[24,-68],[-24,-78]]){pile(pick(FOOD),6,x,z,1);ring([pick(FOOD),'bottle',pick(FOOD),'milk'],8,x,z,1.7);add('backpack',x+2.3,z);add('radio',x-2.2,z+.4);add('pillow',x,z+2.3);add('cake',x+1.4,z-2)}
  add('minimill',-26,-64);add('snowman',-12,-79);add('minicastle',-22,-44.5,.3);for(let i=0;i<10;i++)add('pylon',-16+i*1.5,-41.8+Math.sin(i)*.5);
  ring(['bench'],6,4,-62,14,true);for(let i=0;i<6;i++)add('bike',-4+i*1.1,-80.5,0);
  for(let i=0;i<9;i++)walk(pick(PPL),r(-26,26),r(-80,-44),-29,29,-81,-42);for(let i=0;i<7;i++)walk(pick(['dog','pug','cat','dog']),r(-26,26),r(-80,-44),-29,29,-81,-42,'hop');
  scatter(['bush','rock','stump'],16,-30,30,-81,-42);scatter(FOOD.concat(LIT),46,-30,30,-81,-42);scatter(['mushroom'],22,-30,30,-81,-42);pad(-9,-54,1.3);
  for(let i=0;i<4;i++)trail('donut',10,r(-20,20),r(-76,-46),r(0,6.28),.12);

  // ---- south: skate park and arcade
  for(const[k,x,z,a]of[['ramp',-27,50,0],['rampb',-3,77,Math.PI],['ramp',6,55,Math.PI/2],['ramp',27,57,Math.PI],['rampb',-26,73,Math.PI*.5]])add(k,x,z,a);
  for(let i=0;i<6;i++){add('arcade',10+i*2,80.3,Math.PI);add(i%2?'pinball':'claw',10+i*2.1,46,0)}
  for(let i=0;i<3;i++){add('airhockey',12+i*4,50.5,0);add('eventtent',13+i*5.4,77,0)}
  scatter(['skateboard'],14,-30,8,42,81);scatter(['scooter'],8,-30,30,42,81);scatter(['speaker'],10,-30,30,42,81);scatter(['tire','cone','pylon'],22,-30,30,42,81);scatter(LIT.concat(['pizza','pizza','fries']),78,-31,31,41,82);
  for(let i=0;i<9;i++)add('cone',-20+i*2.1,44+(i%2)*1.4);for(let i=0;i<12;i++)walk(pick(['p10','p11','p10','p11','p5']),r(-28,28),r(44,80),-30,30,42,81);
  pad(-14,64,1.5);pad(20,62,1.2);for(let i=0;i<5;i++)trail(pick(['can','pizza','coin','fries']),10,r(-26,20),r(46,76),r(0,6.28),.1);

  // ---- west: homes and garage sales
  const HO2=['housea','houseb','housec','housed','housee','housef'];
  [[-50,-24],[-72,-22],[-50,0],[-72,2],[-50,24],[-72,25]].forEach(([x,z],i)=>{const e=i%2;add(HO2[i],x-(e?2:-1),z,e?-Math.PI/2:Math.PI/2);});
  const SALE=['sofa','armchair','couch','tv','lamp','books','pillow','chair','stool','fridge','washer','washer','bath','toilet','table','box','box','suitcase','radio','laptop','pot','pan','toycar','toytruck','gift','skull','trophy','succulent','speaker'];
  for(const[x0,x1,z0,z1]of[[-62,-43,-15.5,-8.5],[-81,-63,-14,-6],[-62,-43,9,15.5],[-81,-63,10,17],[-81,-43,-32,-31]])scatter(SALE,24,x0,x1,z0,z1);
  for(let i=0;i<15;i++){add('fence',-42.2,-30+i*4.2,Math.PI/2);if(i%2)add('garden',-80.8,-29+i*4.1)}
  for(const z of[-12,12])for(let i=0;i<6;i++)add('bush',-60+i*-3.6,z*1.5);
  add('hatch',-44.5,-17,0);add('wagoncar',-44.5,17.5,0);add('compact',-64,-8,1.2);
  scatter(['toycar','toytruck','lolly','cupcake','gift','giftg','egg'],50,-81,-43,-31,31);scatter(LIT,26,-81,-43,-31,31);
  for(let i=0;i<8;i++)walk(pick(PPL),r(-80,-44),pick([-12,12]),-81,-43,-15,15);for(let i=0;i<6;i++)walk(pick(['cat','pug','dog']),r(-80,-44),r(-15,15),-81,-43,-16,16,'hop');

  // ---- east: downtown
  add('shopb',48,-23,-Math.PI/2);add('officea',62,-23,Math.PI);add('shopa',50,-1,-Math.PI/2);add('towera',68,0,0);add('towerb',77,-26,0);add('shopd',50,22,-Math.PI/2);add('officeb',71,24,0);add('shopc',60,-9,0);
  for(let i=0;i<7;i++){add('mannequin',58.6+i*1.5,11.6,0);add('suitcase',58+i*1.4,-31);add('bag',60+i*.9,13.3)}
  add('dumpster',60,32,0);add('dumpster',80,-10,1.57);scatter(['box','bag','wheelie','trash'],34,57,82,-31,31);scatter(['laptop','books','coffee','milk','donut','backpack','suitcase'],62,42,82,-31,31);scatter(LIT,46,41,82,-31,31);
  add('billboard',80,13,-1.57);for(let i=0;i<5;i++){add('vending',56.5,-16+i*1.9,1.57);add('bike',43+i*1.1,11,0)}
  for(let i=0;i<14;i++)walk(pick(['p3','p7','p1','p6','p5','p9']),r(57,80),r(-12,14),41,82,-14,14);

  // ---- north-west: farm
  add('mill',-71,-70,.6);add('housec',-50,-74,0);for(let i=0;i<8;i++)for(let j=0;j<6;j++)add(j<2?'pumpkin':j<4?'carrot':'watermelon',-78+i*1.7,-47-j*1.6);
  for(let i=0;i<14;i++)add('hay',-46-(i%5)*1.7,-44-(i/5|0)*1.6,1.57);for(let i=0;i<3;i++)add('wagon',-62+i*5,-43.5);
  for(let i=0;i<22;i++)add('fence',-80+i*1.75,-41.6,0);for(const[k,n]of[['cow',5],['sheep',9],['pig',7],['horse',3]])for(let i=0;i<n;i++)walk(k,r(-62,-43),r(-68,-50),-66,-42,-69,-50,'hop');
  for(let i=0;i<4;i++)walk('p13',r(-78,-44),r(-66,-44),-80,-42,-68,-42);scatter(['barrel','crate','bucket','stump'],26,-81,-42,-81,-42);scatter(['egg','apple','carrot','tomato','mushroom'],56,-81,-42,-81,-42);scatter(['treer','treeo','treeg'],8,-81,-42,-81,-70);

  // ---- north-east: camp in the woods
  for(let i=0;i<34;i++)tryAdd('treep',r(42,82),r(-82,-42));scatter(['rock','stump','bush','logs'],26,42,82,-82,-42);
  for(const[x,z]of[[52,-52],[68,-52],[60,-66],[74,-64],[49,-69]]){ring(['tent','tentb'],3,x,z,3.6,true);ring(['backpack','pan','lamp','chair','bottle','pot'],6,x,z,1.9);pile('mushroom',5,x,z,.5)}
  scatter(['mushroom','apple','can','egg','skull'],80,42,82,-82,-42);scatter(['chest'],5,42,82,-82,-42);add('canoe',79,-45);add('canoe',80,-50,.3);
  for(let i=0;i<7;i++)walk(pick(PPL),r(44,80),r(-80,-44),42,82,-82,-42);for(let i=0;i<4;i++)trail('mushroom',9,r(46,78),r(-78,-46),r(0,6.28),.15);

  // ---- south-west: beach
  for(let i=0;i<14;i++){const x=-46-(i%5)*7.6+r(-1,1),z=47+(i/5|0)*11+r(-1,1);add(i%2?'umbrella':'umbrella2',x,z);add('pillow',x+1.3,z+.5);add('bucket',x-1.2,z+1);ring(['pineapple','bottle','watermelon','lolly','can'],5,x,z,1.9)}
  scatter(['palm'],16,-82,-42,42,82);for(const[k,x,z,a]of[['rowboat',-79,70,.4],['rowboat',-76,76,.8],['canoe',-70,79,1.3],['sailboat',-80,54,.1],['yacht',-50,79,1.5],['rowboat',-63,80,1.2]])add(k,x,z,a);
  scatter(['pineapple','coin','bottle','can','donut','hotdog','lolly','watermelon'],84,-82,-42,42,82);for(let i=0;i<14;i++)walk(pick(PPL.concat(['p10','p11'])),r(-80,-44),r(44,80),-82,-42,42,82);scatter(['chest','radio','speaker','cart'],12,-82,-42,42,82);

  // ---- south-east: harbour yard
  for(let i=0;i<12;i++){const x=48+(i%4)*9.4,z=56+(i/4|0)*9.5;const c=add(['container','containerb','containerg'][i%3],x,z,i%2?0:Math.PI/2);if(i%5==1)on(c,['cone','cat'])}
  add('crane',44,48);add('crane',80,48,2);add('watertower',78,79);add('garbage',60,46,1.57);add('firetruck',72,46,1.57);add('pickup',45,80,1.57);add('van',55,81,1.57);add('monster',66,81,1.57);
  for(let i=0;i<5;i++)for(let j=0;j<3;j++)add('barrel',44+i*1.25,68+j*1.25);for(let i=0;i<4;i++)for(let j=0;j<4;j++)add('box',72+i*.95,70+j*.95);scatter(['crate','tire','cone','barrel','box','tire'],70,41,82,42,82);scatter(['can','crushed','bottle','burger','coffee'],46,41,82,42,82);scatter(['dumpster'],3,41,82,42,82);
  for(let i=0;i<10;i++)walk('p2',r(44,80),r(44,80),41,82,42,82);

  add('ramp',-6,41.5,Math.PI/2);add('rampb',88,-40,0);add('rampb',-88,44,Math.PI);add('ramp',60,-41.5,-Math.PI/2);
  // ---- streets
  const CARS=['sedan','taxi','police','hatch','wagoncar','compact','carp','carg','van','ambulance','pickup','sedan','taxi','carp'];
  for(const s of[-1,1])for(const v of[0,1]){let n=0;for(let p=-76;p<=76;p+=8.6){if(Math.abs(Math.abs(p)-36)<8)continue;const a=v?[p,s*36+2.9*s]:[s*36+2.9*s,p];
      if(R()<.42)tryAdd(n%7==3?pick(['bus','schoolbus']):pick(CARS),a[0],a[1],{yaw:v?Math.PI/2:0});n++}
    for(let p=-78;p<=78;p+=14){if(Math.abs(Math.abs(p)-36)<7)continue;const a=v?[p,s*36-5.3*s]:[s*36-5.3*s,p];tryAdd('lamppost',a[0],a[1],{yaw:v?(s>0?0:Math.PI):(s>0?Math.PI/2:-Math.PI/2)});const b=v?[p+4,s*36+5.4*s]:[s*36+5.4*s,p+4];tryAdd(pick(['hydrant','wheelie','trash','stopsign','bench','treeg','bag']),b[0],b[1]);const c=v?[p+7,s*36-5.5*s]:[s*36-5.5*s,p+7];tryAdd(pick(['wheelie','trash','hydrant','plant','bag','garden']),c[0],c[1])}}
  for(const a of[-36,36])for(const b of[-36,36])for(const c of[-1,1])add('traffic',a+c*5.3,b+c*5.3*(a*b>0?1:-1),c>0?0:Math.PI);
  for(let i=0;i<26;i++){const v=R()<.5,s=pick([-36,36]),p=r(-74,66);trail(pick(['coin','can','cone','donut','burger']),6,v?p:s+r(-1,1),v?s+r(-1,1):p,v?0:Math.PI/2,0,1.3)}
  scatter(LIT,120,-82,82,-38,-34);scatter(LIT,60,-82,82,34,38);scatter(LIT,60,-38,-34,-82,82);scatter(LIT,60,34,38,-82,82);
  // ---- plenty of small things everywhere, so a tiny ball always has something close by
  for(const[a,b]of[[0,0],[0,-62],[0,62],[-62,0],[62,0],[-62,-62],[62,-62],[-62,62],[62,62]]){const e=a||b?20:28;scatter(FOOD.concat(LIT,['mushroom','egg','toycar','toytruck','coin']),62,a-e,a+e,b-e,b+e);for(let i=0;i<7;i++){const x=a+r(-e,e),z=b+r(-e,e);trail(pick(FOOD.concat(['can','coin','egg','milk'])),9,x,z,r(0,6.28),r(-.14,.14),.85)}}
  // ---- the coast road and shore
  for(let i=0;i<64;i++){const a=i/64*6.283,q=1/Math.max(Math.abs(Math.cos(a)),Math.abs(Math.sin(a)));let x=Math.cos(a)*q*93,z=Math.sin(a)*q*93;const d=coast(x,z);if(d>-6){const l=Math.hypot(x,z);x-=x/l*(d+7);z-=z/l*(d+7)}tryAdd(i%4==0?'palm':i%4==1?'bench':i%4==2?pick(['rock','bush','billboard','tent']):pick(['treeg','lamppost','umbrella']),x,z)}
  scatter(['coin','pineapple','can','bottle','bucket','skull','watermelon'],130,-98,98,-98,-90);scatter(['coin','pineapple','can','bottle','bucket','skull'],90,-98,98,90,98);scatter(['coin','can','bottle','lolly','donut'],80,-98,-90,-90,90);scatter(['coin','can','bottle','donut','egg'],80,90,98,-90,90);
  // nothing may stand inside something bigger: move it out of the way by leaving it out
  const big=items.filter(o=>o.s>.5&&TYPES[o.t].col==='b'&&!o.mv),gone=new Set();
  for(const it of items){if(it.par!=null)continue;const e=Math.min(it.hx,it.hz);for(const o of big){if(o===it||o.s<it.s||o.s===it.s&&o.i<it.i||gone.has(o.i))continue;const dx=it.x-o.x,dz=it.z-o.z;if(it.hz>1.5&&o.hz>1.5&&o.hz<5&&Math.abs(Math.sin(it.yaw-o.yaw))<.2&&Math.hypot(dx,dz)<(it.hz+o.hz)*.98&&Math.abs(dx*Math.cos(o.yaw)-dz*Math.sin(o.yaw))<1.6){gone.add(it.i);break}if(Math.abs(dx)>20||Math.abs(dz)>20)continue;const c=Math.cos(o.yaw),q=Math.sin(o.yaw);if(Math.abs(dx*c-dz*q)<o.hx+e*.7&&Math.abs(dx*q+dz*c)<o.hz+e*.7){gone.add(it.i);if(it.kids)it.kids.forEach(k=>gone.add(k));break}}
    if(coast(it.x,it.z)>-3)gone.add(it.i)}
  {const map=new Map(),keep=items.filter(o=>!gone.has(o.i));keep.forEach((o,n)=>map.set(o.i,n));for(const o of keep){o.i=map.get(o.i);if(o.kids)o.kids=o.kids.map(k=>map.get(k));if(o.par!=null)o.par=map.get(o.par)}items.length=0;items.push(...keep);for(let i=movers.length-1;i>=0;i--)if(gone.has(movers[i].i)&&!keep.includes(movers[i]))movers.splice(i,1)}
  // moving traffic: two loops
  const L1=[[-34,-34],[34,-34],[34,34],[-34,34]],L2=[[85,-85],[-85,-85],[-85,85],[85,85]].reverse();
  [['taxi',L1,0],['bus',L1,1.6],['police',L1,2.7],['carg',L1,3.5],['firetruck',L2,.4],['carp',L2,1.5],['schoolbus',L2,2.4],['sedan',L2,3.3]].forEach(([k,L,o])=>{const a=o|0,f=o-a,A=L[a],B=L[(a+1)%4];const it=add(k,A[0]+(B[0]-A[0])*f,A[1]+(B[1]-A[1])*f,0);it.mv={kind:'car',L,n:(a+1)%4,sp:5.5,ph:0,pan:0,hx:it.x,hz:it.z};movers.push(it)});
  // power-up boxes
  for(const[x,z]of[[0,13],[0,-13],[-20,0],[20,0],[4,-62],[-26,-48],[-14,58],[22,72],[-60,-12],[-60,12],[62,10],[62,-16],[-60,-56],[62,-58],[-62,62],[62,66],[36,0],[-36,0],[0,36],[0,-36],[36,62],[-36,62],[36,-62],[-36,-62],[88,0],[-88,0],[0,88],[0,-88]])boxes.push({x,z,y:height(x,z),on:true,back:0});
  return{items,movers,pads,boxes}}

const w=makeWorld(+process.argv[2]||7),r=(x,k=1000)=>Math.round(x*k)/k;
const I=w.items.map(o=>{const a=[o.t,r(o.x),r(o.y),r(o.z),r(o.yaw)];if(o.par!=null||o.mv)a.push(o.par!=null?o.par:-1);if(o.mv){const m=o.mv;a.push(m.kind==='car'?[0,m.L[0][0]===85||m.L[0][0]===-85&&Math.abs(m.L[0][0])>80?1:0,m.n,m.sp]:[m.kind==='walk'?1:2,r(m.x0),r(m.x1),r(m.z0),r(m.z1),r(m.w),r(m.ph),r(m.sp)])}return a});
const L=w.items.filter(o=>o.mv&&o.mv.kind==='car').map(o=>o.mv.L),loops=[...new Set(L)];for(const o of w.items)if(o.mv&&o.mv.kind==='car')I[o.i][6][1]=loops.indexOf(o.mv.L);
const s=JSON.stringify({I,M:w.movers.map(m=>m.i),L:loops,P:w.pads.map(p=>[r(p.x),r(p.z),p.p]),B:w.boxes.map(b=>[b.x,b.z])});fs.writeFileSync(new URL('../game/js/town.js',import.meta.url),'// every object of the town and where it stands. Made by build/gen_world.mjs.\nexport const TOWN='+s+';\n');console.log('items',I.length,'movers',w.movers.length,'boxes',w.boxes.length,'kB',s.length/1000|0);
