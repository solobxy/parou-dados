// Real recorded sounds only (CC0). Every clip fades in and out, and loops are cross-faded.
import {SND} from './soundlist.js';
import {TYPES} from './types.js';
import {bytes} from './render.js';
import {ENV} from './env.js';
let C=null,raw=null,buf={},out,mus,sfx,last={},voices=0,tracks={},cur=null,roll=null,wind=null;
export const opt={music:true,sound:true};
const ready=new Set();
export async function init(){if(C)return C.resume&&C.resume();const A=self.AudioContext||self.webkitAudioContext;if(!A)return;C=new A();out=C.createDynamicsCompressor();out.threshold.value=-14;out.ratio.value=5;out.connect(C.destination);sfx=C.createGain();mus=C.createGain();sfx.connect(out);mus.connect(out);levels();
  try{raw=ENV.bin?await(await fetch('data/sounds.bin')).arrayBuffer():bytes(await(await fetch('data/sounds.json')).text());await Promise.all(Object.keys(SND).map(async k=>{const[a,n]=SND[k];try{buf[k]=await dec(raw.slice(a,a+n))}catch(e){}}));ready.add('sfx');loops();if(cur)music(cur,true)}catch(e){console.warn('sound',e.message)}}
const dec=b=>new Promise((y,n)=>{const p=C.decodeAudioData(b,y,n);if(p&&p.then)p.then(y,n)});
export function levels(){if(!C)return;const t=C.currentTime;sfx.gain.setTargetAtTime(opt.sound?.9:0,t,.05);mus.gain.setTargetAtTime(opt.music?.42:0,t,.15)}
export function play(k,{v=1,r=1,gap=.03,at=0}={}){if(!C||C.state!=='running'||!opt.sound)return;const b=buf[k];if(!b||voices>22)return;const t=C.currentTime+at;if(t-(last[k]||-9)<gap)return;last[k]=t;const s=C.createBufferSource(),g=C.createGain();s.buffer=b;s.playbackRate.value=r;g.gain.value=v;s.connect(g);g.connect(sfx);voices++;s.onended=()=>{voices--;g.disconnect()};s.start(t)}
const rnd=n=>Math.random()*n|0,vary=(a=.08)=>1-a+Math.random()*a*2;
function loop(k){const s=C.createBufferSource(),g=C.createGain(),f=C.createBiquadFilter();f.type='lowpass';f.frequency.value=900;s.buffer=buf[k];s.loop=true;s.loopStart=.05;s.loopEnd=Math.max(.2,s.buffer.duration-.05);g.gain.value=0;s.connect(f);f.connect(g);g.connect(sfx);s.start();return{s,g,f}}
function loops(){if(buf.roll&&!roll)roll=loop('roll');if(buf.wind&&!wind)wind=loop('wind')}
export function rolling(sp,D,gnd,on,rocket){if(!roll)return;const t=C.currentTime,k=on?Math.min(1,sp/(5*Math.pow(D,.42))):0;roll.g.gain.setTargetAtTime(k*k*.55,t,.08);roll.s.playbackRate.setTargetAtTime(Math.max(.35,(.75+k*.7)/Math.pow(D,.22)),t,.1);roll.f.frequency.setTargetAtTime({grass:520,sand:380,road:1500,stone:2100}[gnd]||900,t,.12);if(wind){wind.g.gain.setTargetAtTime(Math.max(0,k-.75)*.35+(rocket?.4:0),t,.15);wind.f.frequency.setTargetAtTime(rocket?2600:1200,t,.2)}}
// music
export async function music(k,force){if(cur===k&&!force)return;cur=k;if(!C||!ready.has('sfx'))return;const t=C.currentTime;for(const o in tracks)if(o!==k&&tracks[o].g){tracks[o].g.gain.cancelScheduledValues(t);tracks[o].g.gain.setTargetAtTime(0,t,.5);const q=tracks[o];tracks[o]={b:q.b};setTimeout(()=>{try{q.s.stop()}catch(e){}},2600)}
  if(!k)return;const T=tracks[k]||(tracks[k]={});if(!T.b){try{T.b=await dec(await(await fetch('sfx/music_'+k+'.mp3')).arrayBuffer())}catch(e){return}if(cur!==k)return}if(T.s)return;const s=C.createBufferSource(),g=C.createGain();s.buffer=T.b;s.loop=k!=='win';g.gain.value=0;g.gain.setTargetAtTime(1,C.currentTime,k==='win'?.02:.6);s.connect(g);g.connect(mus);s.start();T.s=s;T.g=g;if(k==='win')s.onended=()=>{T.s=null;if(cur==='win')music('menu')}}
export function preload(k){if(!C)return;const T=tracks[k]||(tracks[k]={});if(!T.b)fetch('sfx/music_'+k+'.mp3').then(r=>r.arrayBuffer()).then(dec).then(b=>{T.b=b}).catch(()=>{})}
export function pause(p){if(C)p?C.suspend():C.resume()}
const SC=[0,2,4,7,9,12,14,16,19,21,24];
export function stick(t,s,D,combo){const T=TYPES[t],rel=s/D,n=Math.min(SC.length-1,combo/3|0),pitch=Math.pow(2,SC[n]/12)*.86*Math.pow(1+D,-.06);play(['pop1','pop2','pop3','pop4'][rnd(4)],{v:.35+.5*Math.min(1,rel*1.6),r:pitch*vary(.03),gap:.028});
  if(rel<.1)return;const v=Math.min(.75,.16+rel*.8),big=s>2.2;const m=T.mat;if(m==='human'){play('cute'+String(1+rnd(10)).padStart(2,'0'),{v:.5,r:vary(.18)*1.1,gap:.09})}else if(m==='animal'){play(/dog|pug/.test(T.id)?'bark'+(1+rnd(2)):'cute0'+(1+rnd(9)),{v:.45,r:vary(.15)*1.2,gap:.1})}
  else if(big&&(m==='wood'||m==='metal')){play(m+'h'+rnd(3),{v,r:vary()*Math.pow(s/2.2,-.18),gap:.05});if(s>5)play('bumph'+rnd(3),{v:.7,r:.75,gap:.08})}else if(m==='stone'&&big)play('bumph'+rnd(3),{v:.8,r:.7*vary(),gap:.08});else play((buf[m+'0']?m:'soft')+rnd(3),{v:v*.8,r:vary(),gap:.05})}
export {buf};
