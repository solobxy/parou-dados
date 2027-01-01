(function(){
var $=function(s){return document.querySelector(s)},toy=$('.toy'),b=toy.querySelector('button'),h=$('.home h1 span'),a=$('.adds'),d=[].slice.call(document.querySelectorAll('.dots i')),n=0,still=matchMedia('(prefers-reduced-motion:reduce)').matches;
var S=[['It answers your finger.','It shrinks a little the moment you touch it.'],['It looks like something you can press.','Bigger, darker, one clear word.'],['It is made of rubber.','It squashes, then springs back too far.'],['It has weight.','There is a floor under it, and you push it down.'],['It makes a mess.','Small pieces fly out from where you pressed.'],['You can hear it.','A short, low pop. A bit higher each time.']];
var c=toy.querySelector('canvas'),x=c.getContext('2d'),P=[],on=0,AC,k=0;
function size(){var r=Math.min(2,window.devicePixelRatio||1);c.width=c.offsetWidth*r;c.height=c.offsetHeight*r;x.setTransform(r,0,0,r,0,0)}size();addEventListener('resize',size);
function burst(){if(still)return;var C=['#0e0f12','#fff','#ff402e'];for(var i=0;i<26;i++){var q=Math.random()*6.28,v=5+Math.random()*9;P.push({x:c.offsetWidth/2+Math.cos(q)*90,y:c.offsetHeight/2+Math.sin(q)*26,u:Math.cos(q)*v,v:Math.sin(q)*v-5,r:Math.random()*6,w:(Math.random()-.5)*.5,l:1,s:8+Math.random()*12,c:C[i%3]})}if(!on){on=1;requestAnimationFrame(step)}}
function step(){x.clearRect(0,0,c.offsetWidth,c.offsetHeight);P=P.filter(function(p){p.x+=p.u;p.y+=p.v;p.v+=.55;p.u*=.985;p.r+=p.w;p.l-=.017;if(p.l<=0)return 0;x.save();x.translate(p.x,p.y);x.rotate(p.r);x.fillStyle=p.c;x.globalAlpha=Math.min(1,p.l*3);x.fillRect(-p.s/2,-p.s/3,p.s,p.s*.66);x.restore();return 1});if(P.length)requestAnimationFrame(step);else on=0}
function pop(){try{AC=AC||new (window.AudioContext||window.webkitAudioContext)();AC.resume();var t=AC.currentTime,o=AC.createOscillator(),g=AC.createGain(),f=190*Math.pow(1.0595,[0,2,4,7,9,12][k++%6]);o.frequency.setValueAtTime(f*2.2,t);o.frequency.exponentialRampToValueAtTime(f,t+.06);g.gain.setValueAtTime(.0001,t);g.gain.exponentialRampToValueAtTime(.35,t+.008);g.gain.exponentialRampToValueAtTime(.0001,t+.2);o.connect(g).connect(AC.destination);o.start(t);o.stop(t+.22)}catch(e){}}
function dn(){b.classList.add('dn')}function up(){b.classList.remove('dn')}
b.addEventListener('pointerdown',dn);['pointerup','pointerleave','pointercancel'].forEach(function(e){b.addEventListener(e,function(){setTimeout(up,60)})});
b.addEventListener('click',function(){
 if(n<6){n++;for(var i=1;i<=n;i++)toy.classList.add('s'+i);d[n-1].classList.add('on');a.textContent='';var t=document.createElement('b');t.textContent=S[n-1][0];a.appendChild(t);a.appendChild(document.createTextNode(S[n-1][1]));a.classList.remove('pop');void a.offsetWidth;a.classList.add('pop');b.textContent=['Again','Again','Again','Again','One more','Nice'][n-1];if(n===6){h.textContent="Now it isn't.";h.classList.add('pop')}if(window.estat)estat('botao',n)}
 if(n>=5)burst();if(n>=6){pop();if(navigator.vibrate)try{navigator.vibrate(12)}catch(e){}}
});
})();
