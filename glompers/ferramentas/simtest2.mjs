import {Sim,setSeed} from '/home/claude/game/js/sim.js';
const mins=+process.argv[2]||10,runs=+process.argv[3]||6;const A=[];
for(let r=0;r<runs;r++){setSeed(100+r);const s=new Sim(7);s.start({player:{name:'ME'},bots:11,minutes:mins});const m=s.me;m.ai={t:0,tx:0,tz:0,tar:null,mode:'loot',skill:.8,nerve:.3,stuck:0,av:0,turn:0};let ev={},tl=[],n=0;
 while(s.phase!=='over'){if(m.alive)s.think(m,1/60);s.step(1/60);n++;for(const e of s.ev)ev[e.k]=(ev[e.k]||0)+1;s.ev.length=0;if(!m.alive&&!m._w)m._w=1;if(m._w&&++m._w>120){m._w=0;s.respawn(m)}if(n%1800===190)tl.push(m.alive?m.D.toFixed(1):'x')}
 const R=s.balls.slice().sort((a,b)=>b.score-a.score);console.log(`me: place ${R.indexOf(m)+1} score ${m.score} deaths ${m.deaths} ate ${m.eats} max ${m.maxD.toFixed(1)} | ${tl.join(' ')}`);console.log('   all: '+R.map(b=>b.score+'('+b.deaths+')').join(' ')+' eat'+ev.eat+' steal'+(ev.steal||0)+' burst'+(ev.burst||0))}
