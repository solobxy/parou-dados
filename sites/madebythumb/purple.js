(function(){
var $=function(s,r){return (r||document).querySelector(s)},$$=function(s,r){return [].slice.call((r||document).querySelectorAll(s))};
var cap=['We asked: "Make my coffee shop page beautiful." It is clean, and you have seen it a thousand times.','We asked for a bus ticket, and stopped at the first answer. It has an idea, but the purple one still looks cleaner.','Then one honest note: "The purple one looks cleaner. This needs more design and more detail." Now there is a photo, one coffee to want, and a stub you could tear off.','Same steps, with a cereal box. Loud on purpose, and the menu became the nutrition facts.','Same steps, with an old game manual. The menu is the controls page, and the opening time is a hint.'];
var P=$$('.pg'),S=$$('.seg button'),now=0;
function show(i){if(i===now)return;P.forEach(function(p){p.classList.remove('was')});P[now].classList.add('was');P[now].classList.remove('on');P[i].classList.remove('was');void P[i].offsetWidth;P[i].classList.add('on');now=i;S.forEach(function(b,k){b.setAttribute('aria-pressed',k===i)});$('.cap3').textContent=cap[i];P.forEach(function(p,k){p.setAttribute('aria-hidden',k!==i)})}
S.forEach(function(b,i){b.addEventListener('click',function(){touched=1;show(i);if(window.estat)estat('design',b.textContent)})});
var touched=0;if('IntersectionObserver' in window&&!matchMedia('(prefers-reduced-motion:reduce)').matches){var io=new IntersectionObserver(function(e){if(e[0].isIntersecting){io.disconnect();setTimeout(function(){if(!touched)show(2)},1100)}},{threshold:.6});io.observe($('.phone'))}
var biz=$('#biz'),obj='a bus ticket',tx=$$('.tx');
function clean(s){return s.replace(/\s+/g,' ').trim().slice(0,60)}
function text(){var b=clean(biz.value)||'coffee shop';return ['Design my ',b,' page. Before you start, write down the 5 most common choices for this kind of page, and don\'t use any of them. Take the colors, type and layout from one real object: ',obj,'.']}
function paint(){var t=text();tx.forEach(function(e){e.textContent='';t.forEach(function(s,i){if(i%2){var m=document.createElement('mark');m.textContent=s;e.appendChild(m)}else e.appendChild(document.createTextNode(s))})})}
biz.addEventListener('input',paint);
$$('.chips button').forEach(function(b){b.addEventListener('click',function(){$$('.chips button').forEach(function(x){x.setAttribute('aria-pressed',x===b)});obj=b.dataset.o;paint()})});
function copy(s,b){var k=b.dataset.t||(b.dataset.t=b.textContent);function ok(){b.textContent='Copied';if(window.estat)estat('copiar',k);setTimeout(function(){b.textContent=k},1600)}
 function old(){var a=document.createElement('textarea');a.value=s;a.style.cssText='position:fixed;top:0;opacity:0';document.body.appendChild(a);a.select();try{document.execCommand('copy');ok()}catch(e){b.textContent='Press and hold the text to copy'}a.remove()}
 if(navigator.clipboard&&window.isSecureContext)navigator.clipboard.writeText(s).then(ok,old);else old()}
$$('.cp').forEach(function(b){b.addEventListener('click',function(){copy(text().join(''),b)})});
$('.cp2').addEventListener('click',function(){copy($('#second').textContent,this)});
paint();
})();
