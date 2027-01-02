// The old computer. It wears things, makes faces, looks where you go, and takes cartridges from above.
(function(){
var d=document,calm=matchMedia('(prefers-reduced-motion:reduce)').matches,$=function(s,r){return (r||d).querySelector(s)},$$=function(s,r){return [].slice.call((r||d).querySelectorAll(s))},ev=function(a,b){if(window.estat)estat(a,b)},wait=function(t){return new Promise(function(r){setTimeout(r,t)})};
d.documentElement.classList.add('js');
function run(e,k,o){if(!e||!e.animate)return Promise.resolve();var a=e.animate(k,o);return a.finished?a.finished.catch(function(){}):wait(o.duration||o)}
function TV(e){this.e=e;this.n=0;this.ct=$('.ct',e)}
TV.prototype={
 mood:function(m){this.e.dataset.m=m},
 scene:function(s){if(s)this.e.dataset.s=s;else this.e.removeAttribute('data-s')},
 load:function(){$$('img[data-src]',this.e).forEach(function(i){i.src=i.dataset.src;i.removeAttribute('data-src')})},
 zap:function(){var e=this.e;e.classList.remove('zap');void e.offsetWidth;e.classList.add('zap')},
 bump:function(k){if(!calm)run(this.e,[{transform:'none'},{transform:'scale('+(1+.05*k)+','+(1-.11*k)+')',offset:.18},{transform:'scale('+(1-.02*k)+','+(1+.045*k)+')',offset:.5},{transform:'none'}],{duration:420,easing:'ease-out'})},
 wear:function(c){this.load();$$('img[data-c]',this.e).forEach(function(i){i.classList.toggle('on',i.dataset.c===c)})},
 look:function(x,y){this.e.style.setProperty('--lx',x.toFixed(2));this.e.style.setProperty('--ly',y.toFixed(2))},
 // from: the cartridge that was tapped. Anything newer wins, so quick taps never pile up.
 plug:function(from,src,c,half){var t=this,n=++t.n,ct=t.ct;t.load();
  if(calm||!from||!from.animate){t.wear(c);if(half)half();return Promise.resolve(true)}
  ct.getAnimations&&ct.getAnimations().forEach(function(a){a.cancel()});ct.style.opacity=0;ct.src=src;t.wear('base');t.mood('wow');t.scene('');t.look(0,-1);
  var a=from.getBoundingClientRect(),b=ct.getBoundingClientRect(),f=from.cloneNode();f.className='fly';f.removeAttribute('loading');f.width=a.width;f.style.width=a.width+'px';f.alt='';d.body.appendChild(f);var k=b.width/a.width,at=function(x,y,r,s){return 'translate('+x+'px,'+y+'px) rotate('+r+'deg) scale('+s+')'},top=Math.max(4,Math.min(a.top,b.top)-46);
  return run(f,[{transform:at(a.left,a.top,0,1),easing:'cubic-bezier(.3,0,.4,1)'},{transform:at((a.left+b.left)/2,top+(a.top-top)*.35,-9,(1+k)/2),offset:.5,easing:'cubic-bezier(.3,0,.3,1)'},{transform:at(b.left,b.top,0,k)}],{duration:470}).then(function(){
   f.remove();if(n!==t.n)return false;ct.style.opacity=1;
   return run(ct,[{transform:'none'},{transform:'translateY(-7%)',offset:.34,easing:'cubic-bezier(.6,0,.9,.4)'},{transform:'translateY(88%)'}],{duration:330,fill:'forwards'})}).then(function(){
   if(n!==t.n)return false;ct.style.opacity=0;t.look(0,0);t.zap();t.bump(1);t.wear(c);if(half)half();return true})}};
$$('.tv').forEach(function(e){e.tv=new TV(e)});
// it looks where the pointer is, or the way you scroll
var tvs=$$('.tv'),y0=scrollY,idle,px=null,tick=0;
function gaze(){tick=0;if(!px)return;tvs.forEach(function(e){var r=e.getBoundingClientRect();if(r.bottom<0||r.top>innerHeight)return;e.tv.look(Math.max(-1,Math.min(1,(px[0]-r.left-r.width*.45)/innerWidth*2.4)),Math.max(-1,Math.min(1,(px[1]-r.top-r.height*.58)/innerHeight*2.4)))})}
if(!calm){if(matchMedia('(hover:hover)').matches)addEventListener('pointermove',function(e){px=[e.clientX,e.clientY];if(!tick){tick=1;requestAnimationFrame(gaze)}},{passive:true});
addEventListener('scroll',function(){var y=scrollY,v=y-y0;y0=y;if(px)return;tvs.forEach(function(e){e.tv.look(0,v>2?1:v<-2?-1:0)});clearTimeout(idle);idle=setTimeout(function(){tvs.forEach(function(e){e.tv.look(0,0)})},260)},{passive:true})}
// first screen: pick a cartridge
var H=$('.h2o');if(H){var D=JSON.parse($('#say').textContent),T=$('.tv',H).tv,q=$('.q',H),an=$('.an',H),ry=$('.ry',H),B=$$('.shelf button',H),cur='',ang=0,tp,seen=0;
 var type=function(el,t){clearInterval(tp);if(calm){el.textContent=t;return}el.textContent='';var a=d.createElement('span'),b=d.createElement('span');b.style.opacity=0;b.textContent=t;el.appendChild(a);el.appendChild(b);var n=0;tp=setInterval(function(){n+=2;a.textContent=t.slice(0,n);b.textContent=t.slice(n);if(n>=t.length){clearInterval(tp);el.textContent=t}},20)};
 var pick=function(k,auto){if(cur===k)return;cur=k;var v=D[k],b=B.filter(function(x){return x.dataset.k===k})[0],s=$('s',an),p=$('p',an);B.forEach(function(x){x.setAttribute('aria-pressed',x===b)});clearInterval(tp);q.textContent=v.q;an.classList.remove('ok');p.textContent=v.no;if(!calm){run(q,[{transform:'translateY(10px)',opacity:0},{transform:'none',opacity:1}],{duration:200,easing:'ease-out'});run(an,[{transform:'translateY(8px)',opacity:.2},{transform:'none',opacity:1}],{duration:200,easing:'ease-out'})}
  if(!auto&&b.scrollIntoView&&innerWidth<900){var w=b.parentNode;w.scrollTo({left:b.offsetLeft-w.clientWidth/2+b.offsetWidth/2,behavior:calm?'auto':'smooth'})}
  T.plug($('img',b),$('img',b).src,k,function(){H.dataset.k=k;ang+=24;ry.style.transform='rotate('+ang+'deg)'}).then(function(ok){if(!ok||cur!==k)return;s.textContent=v.no;an.classList.add('ok');T.mood(v.m);type(p,v.yes);if(!auto)ev('cartucho',k)})};
 B.forEach(function(b){b.addEventListener('click',function(){seen=1;pick(b.dataset.k)});['pointerenter','touchstart'].forEach(function(n){b.addEventListener(n,function(){T.load()},{passive:true,once:true})})});
 // shows how it works once by itself, if nobody has touched anything
 var demo=function(){T.load();setTimeout(function(){if(!seen&&!cur&&scrollY<innerHeight*.5&&!d.hidden)pick('smart',1)},calm?0:1500)};if(d.readyState==='complete')demo();else addEventListener('load',demo)}
// the five lessons
var L=$('.les');if(L&&'IntersectionObserver' in window){var X=$('.tv',L).tv,I=$$('.ll li',L),on=null;var set=function(li){if(on===li)return;on=li;I.forEach(function(x){x.classList.toggle('on',x===li)});X.load();var c=li.dataset.c||'base',ch=!$('img[data-c="'+c+'"]',X.e).classList.contains('on');X.zap();X.bump(.7);X.wear(c);X.mood(li.dataset.m);X.scene(li.dataset.s||'');clearTimeout(X.t);if(li.dataset.then)X.t=setTimeout(function(){if(on===li){X.zap();X.scene('');X.mood(li.dataset.then);X.bump(.6)}},2600)};
 var O=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting)set(e.target)})},{rootMargin:innerWidth<900?'-46% 0px -50% 0px':'-49% 0px -49% 0px'});I.forEach(function(x){O.observe(x)})}
// copy a line
$$('[data-copy]').forEach(function(b){b.addEventListener('click',function(){var s=b.parentNode.querySelector('.t').textContent.replace(/^["\u201c]|["\u201d]$/g,''),k=b.textContent,li=b.closest('li');function ok(){b.textContent='Copied';if(li&&L){X.mood('happy');X.scene('');X.bump(.8)}ev('copiar',b.dataset.copy);setTimeout(function(){b.textContent=k},1600)}
 function old(){var x=d.createElement('textarea');x.value=s;x.style.cssText='position:fixed;top:0;opacity:0';d.body.appendChild(x);x.select();try{d.execCommand('copy');ok()}catch(e){b.textContent='Press and hold the text'}x.remove()}
 if(navigator.clipboard&&isSecureContext)navigator.clipboard.writeText(s).then(ok,old);else old()})});
// cartridges lean towards the pointer
if(!calm&&matchMedia('(hover:hover)').matches)$$('.sh3 a').forEach(function(a){var i=$('img',a);a.addEventListener('pointermove',function(e){var r=i.getBoundingClientRect();i.style.setProperty('--ry',((e.clientX-r.left)/r.width-.5)*18+'deg');i.style.setProperty('--rx',(.5-(e.clientY-r.top)/r.height)*14+'deg')});a.addEventListener('pointerleave',function(){i.style.setProperty('--ry','0deg');i.style.setProperty('--rx','0deg')})});
// one pack: the tabs
$$('.tb').forEach(function(w){var t=$('.tl',w),b=$$('[role=tab]',w),m=$('.mk2',w),p=b.map(function(x){return d.getElementById(x.getAttribute('aria-controls'))}),c=0;
 function mark(i){var r=b[i];m.style.transform='translate('+r.offsetLeft+'px,'+r.offsetTop+'px) scale('+r.offsetWidth/100+','+r.offsetHeight/48+')'}
 function go(i,f){if(i===c){mark(i);return}var dir=i>c?1:-1,o=p[c],n=p[i];b.forEach(function(x,j){x.setAttribute('aria-selected',j===i);x.tabIndex=j===i?0:-1});c=i;mark(i);if(f)b[i].focus({preventScroll:true});o.hidden=true;n.hidden=false;if(t.scrollWidth>t.clientWidth)t.scrollTo({left:b[i].offsetLeft-t.clientWidth/2+b[i].offsetWidth/2,behavior:calm?'auto':'smooth'});
  if(!calm){$$('.wn,h3,.duo p,li',n).forEach(function(x,j){run(x,[{transform:'translateX('+26*dir+'px)',opacity:0},{transform:'none',opacity:1}],{duration:240,delay:Math.min(j,5)*34,easing:'cubic-bezier(.2,.8,.2,1)',fill:'backwards'})})}ev('separador',b[i].textContent)}
 b.forEach(function(x,i){x.addEventListener('click',function(){go(i)})});t.addEventListener('keydown',function(e){var k={ArrowRight:1,ArrowDown:1,ArrowLeft:-1,ArrowUp:-1}[e.key];if(k){e.preventDefault();go((c+k+b.length)%b.length,1)}});mark(0);addEventListener('resize',function(){mark(c)});if(d.fonts&&d.fonts.ready)d.fonts.ready.then(function(){mark(c)})});
// a pack page: its own cartridge goes in once
var Z=$('.pcs');if(Z){var V=$('.tv',Z).tv,im=$('.pcs>img');V.load();$('.tv',Z).addEventListener('click',function(){V.zap();V.bump(1);V.mood(V.e.dataset.m==='happy'?'smug':'happy')})}
})();
