import {Sim,setSeed} from '../game/js/sim.js';import {height} from '../game/js/world.js';

let traps=0,win=0,under=0,nan=0,pops=0,jitter=0,far=0;const where=[];
for(let run=0;run<6;run++){const s=new Sim(7+run);s.start({player:{name:'You'},bots:11,minutes:10});const m=s.me;let dir=0,t=0,hist=[];const D0=[.6,1,2,3.5,6,10][run];
 let R=run*77+1;const rnd=()=>(R=(R*16807)%2147483647)/2147483647;
 for(let f=0;f<60*240;f++){if(s.phase==='play'){if(f%(60*40)===0||!m.alive){if(!m.alive)s.respawn(m);s.setD(m,D0)}if(f%75===0){dir=rnd()*6.283}m.ix=Math.sin(dir);m.iz=Math.cos(dir);if(rnd()<.004)s.jump(m);if(rnd()<.003)s.dash(m)}
  const px=m.x,pz=m.z,py=m.y;s.step(1/60);for(const e of s.ev)if(e.k==='pop'&&e.b===m)pops++;s.ev.length=0;
  if(!(m.x===m.x&&m.y===m.y))nan++;if(m.alive&&m.y<height(m.x,m.z)+m.R*.6)under++;if(m.alive&&Math.hypot(m.x-px,m.z-pz)>m.R*.9+.6)far++;
  hist.push([m.x,m.z]);if(hist.length>300)hist.shift();if(f%60===0&&hist.length===300&&m.alive&&s.phase==='play'){win++;let a=1e9,b=-1e9,c=1e9,d=-1e9;for(const[x,z]of hist){a=Math.min(a,x);b=Math.max(b,x);c=Math.min(c,z);d=Math.max(d,z)}if(Math.max(b-a,d-c)<m.R*.8+.2){traps++;where.push([m.x.toFixed(1),m.z.toFixed(1),m.D.toFixed(1)].join(' '))}}}}
console.log({win,traps,under,nan,pops,far});console.log(where.slice(0,20));
