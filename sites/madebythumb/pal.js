(function(){
// A small computer in the corner. On a phone it only whispers, and talks when it is tapped. Rules: never on arrival, one line per part of the page, at most four per visit,
// nine quiet seconds between lines, gone for good when sent away, and never while somebody is typing.
var d=document,S=sessionStorage,L=localStorage,g=function(s,k){try{return s.getItem(k)}catch(e){return null}},p=function(s,k,v){try{s.setItem(k,v)}catch(e){}};
if(+g(L,'pal')>Date.now())return;
var ev=function(a,b){if(window.estat)estat(a,b)},calm=matchMedia('(prefers-reduced-motion:reduce)').matches,$=function(s){return d.querySelector(s)},go=function(s){return function(){var e=$(s);if(e)e.scrollIntoView({behavior:calm?'auto':'smooth',block:'center'})}},open=function(u){return function(){location.href=u}};
function slide(){var r=$('.cmp input');if(!r)return;var a=+r.value,t0=performance.now();(function f(t){var k=Math.min(1,(t-t0)/900),v=a+(0-a)*(1-Math.pow(1-k,3));r.value=v;r.dispatchEvent(new Event('input'));if(k<1)requestAnimationFrame(f)})(t0)}
var path=location.pathname,A;
if(path==='/')A=[
 ['#drag .cmp','I made both of these. One of them got more than "make it beautiful".','There. That one got a photo, real prices and somebody who said "try again".',slide],
 ['.sts','I know some of the computers in that first picture.','It was a lovely wedding. This way.',open('/stories/')],
 ['.k3','You can read all three files before you download them. I would.','This way.',open('/kit/')]];
else if(path.indexOf('/stories')===0)A=[['#cafe .tt','In my defense, you never know when you\'ll need a glove.','Three thousand was a lot. I see that now.'],['#pause .tt','Technically, it is still not losing.','Since 2013. Undefeated.'],['#shop .tt','The blazer suited me.','The tie was a bit much.']];
else if(path.indexOf('/packs')===0)A=[['.pks','These two aren\'t finished, so there is nothing to pay yet.','Leave your email here and I\'ll tell you once.',go('#list')]];
else if(path.indexOf('/purple')===0)A=[['.stage','Nobody stopped me, so I made the purple one.','The cereal box is my favorite. Look.',function(){var b=d.querySelectorAll('.seg button')[3];if(b)b.click()}],['.mkr','Pick something you have at home. It works better when you can look at it.','Seriously. Go and get the matchbox.']];
else if(path.indexOf('/kit')===0)A=[['.ans','This one ruins my day, and you should use it.','Ask: "Copy the exact sentence you got that from." No sentence, no deal.'],['#brief-first .ba','Yes, these work on me too.','I ask more questions now. You\'ll get used to it.'],['.how','Stuck? Paste the text at the top of a chat. That is enough.','Then ask the way you always do.']];
else if(path.indexOf('/projects')===0)A=[['.pj','Under each one: what I was given, and how I was checked.','The checking is the important part.'],['.side','That is me, with a wig.','It didn\'t make me a lawyer.']];
else if(path.indexOf('/tricks')===0)A=[['#t3','Try it, then open any app you use every day.','You\'ll see this one everywhere now. Sorry.']];
else return;
var w=d.createElement('div');w.className='pal';w.style.cssText='--r:1186/1136;--fx:47.1%;--fy:48.2%';
w.innerHTML='<div class="sb"><p></p><button class="x" aria-label="Send the little computer away">&times;</button></div><button class="bod" aria-label="A little computer with something to tell you"><img src="/m/pal.webp" width="340" height="326" alt=""><svg viewBox="0 0 280 200" aria-hidden="true"><g class="look"><g class="nm1"><path class="ey" d="M70 46v50"/><path class="ey" d="M210 46v50"/></g><g class="hp"><path d="M40 84q30-50 60 0M180 84q30-50 60 0"/></g><path class="cl" d="M100 146q40 30 80 0"/><ellipse class="op" cx="140" cy="154" rx="34" ry="30"/></g></svg></button>';
var t1,t2,ty,sb,cur=null,used=JSON.parse(g(S,'palu')||'[]'),last=-99999,up=0,idle;
function put(){if(up)return;up=1;d.body.appendChild(w);sb=w.querySelector('p');w.querySelector('.bod').addEventListener('click',tap);w.querySelector('.x').addEventListener('click',bye)}
function cls(a,b){a.split(' ').forEach(function(x){if(x)w.classList.remove(x)});(b||'').split(' ').forEach(function(x){if(x)w.classList.add(x)})}
function say(t){clearInterval(ty);clearTimeout(t1);clearTimeout(t2);sb.textContent='';var n=0,a=d.createElement('span'),b=d.createElement('i');a.textContent='';b.textContent=t;sb.appendChild(a);sb.appendChild(b);cls('','open');
 if(calm){a.textContent=t;b.textContent=''}else{cls('','say');ty=setInterval(function(){n+=2;a.textContent=t.slice(0,n);b.textContent=t.slice(n);if(n>=t.length){clearInterval(ty);cls('say')}},34)}
 t1=setTimeout(rest,5200+t.length*58)}
function rest(){clearInterval(ty);cls('say open glad');t2=setTimeout(function(){if(!w.querySelector(':focus-visible'))leave()},2600)}
function leave(){cls('in open say peek tiny','bye');cur=null;last=performance.now()}
function hop(){cls('hop');void w.offsetWidth;cls('','hop');setTimeout(function(){cls('hop')},520)}
function show(i){put();cur=i;used.push(path+i);p(S,'palu',JSON.stringify(used));last=performance.now();cls('bye');void w.offsetWidth;cls('','in');setTimeout(function(){if(cur===i){hop();if(innerWidth<700){w.classList.add('tiny');say('Psst.')}else say(A[i][1])}},calm?0:420);ev('amigo','aparece '+i)}
function tap(){if(cur===null)return;var a=A[cur];hop();cls('','glad');last=performance.now();if(w.classList.contains('tiny')){w.classList.remove('tiny');say(a[1]);ev('amigo','abre '+cur);return}if(a[2]){say(a[2]);ev('amigo','toque '+cur);if(a[3])setTimeout(a[3],calm?0:900);a[2]='';}else{clearTimeout(t1);t1=setTimeout(rest,900)}}
function bye(){clearTimeout(t1);clearTimeout(t2);p(L,'pal',Date.now()+12096e5);say('Fair enough. Bye.');ev('amigo','fora');clearTimeout(t1);setTimeout(function(){leave();setTimeout(function(){w.remove()},500)},1300);A=[]}
function mid(e){var r=e.getBoundingClientRect(),h=innerHeight;return r.top<h*.62&&r.bottom>h*.38}
function check(){if(!A.length||cur!==null||used.length>=4||performance.now()-last<9000)return;var f=d.activeElement;if(f&&/INPUT|TEXTAREA/.test(f.tagName)&&f.type!=='range')return;var q=$('#list');if(q){var r=q.getBoundingClientRect();if(r.top<innerHeight*.85&&r.bottom>0)return}
 for(var i=0;i<A.length;i++){if(used.indexOf(path+i)>-1)continue;var e=$(A[i][0]);if(e&&mid(e)){show(i);return}}}
var sc=0;setInterval(function(){if(performance.now()-sc>1100&&!d.hidden)check()},1500);
var y0=scrollY;addEventListener('scroll',function(){sc=performance.now();clearTimeout(idle);var y=scrollY,v=y-y0;y0=y;if(up){w.style.setProperty('--ly',v>2?1:v<-2?-1:0);if(!calm)cls('lean-d lean-u',Math.abs(v)>26?(v>0?'lean-d':'lean-u'):'')}
 idle=setTimeout(function(){if(up){w.style.setProperty('--ly',0);cls('lean-d lean-u')}check()},1100);
 if(cur!==null){var e=$(A[cur]&&A[cur][0]||'x-x');if(e){var r=e.getBoundingClientRect();if(r.bottom<-innerHeight*.35||r.top>innerHeight*1.35){clearTimeout(t1);clearTimeout(t2);clearInterval(ty);leave()}}}},{passive:true});
addEventListener('pointermove',function(e){if(!up||cur===null)return;var r=w.querySelector('.bod').getBoundingClientRect();w.style.setProperty('--lx',Math.max(-1,Math.min(1,(e.clientX-r.left-r.width/2)/320)));w.style.setProperty('--ly',Math.max(-1,Math.min(1,(e.clientY-r.top-r.height/2)/320)))},{passive:true});
d.addEventListener('focusin',function(e){if(cur!==null&&/INPUT|TEXTAREA/.test(e.target.tagName)&&e.target.type!=='range'){clearTimeout(t1);clearTimeout(t2);leave()}});
})();
