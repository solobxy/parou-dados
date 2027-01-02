(function(){
var $=function(s){return document.querySelector(s)},$$=function(s){return [].slice.call(document.querySelectorAll(s))},ev=function(a,b){if(window.estat)estat(a,b)};
var C={line:"Under each answer, copy the exact line it came from and say where it is. If it isn't in there, write \"not found\".",link:"Link the page behind every fact and tell me its date. If you can't find one, write \"not found\".",math:"Show every step of the math and the number you started from. Tell me which number you're least sure about.",two:"Give me two options. For each one, tell me what it costs me and what could go wrong."};
var EX=[['my gym contract','leave by March without paying extra','line'],['the email I got from my landlord','answer it politely and not agree to anything new','line'],['my costs and my last ten jobs','set a price for a small bathroom job','math'],['these two phone pages','pick the one that will last four years','two']];
var a=$('#g'),b=$('#w'),out=$('.tx'),ck='line';
function cl(s){return s.replace(/\s+/g,' ').trim().replace(/[.!?]+$/,'').slice(0,200)}
function parts(){var x=cl(a.value),y=cl(b.value).replace(/^(i want to|i want|to)\s+/i,''),P=[];
 if(/^(nothing|nothing yet|none|no)$/i.test(x))P.push(["I don't have anything to show you yet. Before you answer, tell me what you would need to see and where I can find it."]);
 else P.push(["I'm giving you ",x||'my gym contract',". Read all of it before you answer."]);
 P.push(["I want to ",y||'leave by March without paying extra',"."]);P.push([C[ck]]);P.push(["If something important is missing, tell me what it is instead of guessing. If one or two questions would change your answer, ask me those first."]);return P}
function paint(){out.textContent='';parts().forEach(function(p){var e=document.createElement('p');p.forEach(function(s,i){if(i===1){var m=document.createElement('mark');m.textContent=s;e.appendChild(m)}else e.appendChild(document.createTextNode(s))});out.appendChild(e)})}
function setck(k){ck=k;$$('.ck button').forEach(function(q){q.setAttribute('aria-pressed',q.dataset.k===k)})}
[a,b].forEach(function(i){i.addEventListener('input',function(){$$('.pre button').forEach(function(q){q.setAttribute('aria-pressed','false')});paint()})});
$$('.ck button').forEach(function(q){q.addEventListener('click',function(){setck(q.dataset.k);paint()})});
$$('.pre button').forEach(function(q,i){q.addEventListener('click',function(){a.value=EX[i][0];b.value=EX[i][1];setck(EX[i][2]);$$('.pre button').forEach(function(z){z.setAttribute('aria-pressed',z===q)});paint();ev('exemplo',q.textContent)})});
$('.cp').addEventListener('click',function(){var s=parts().map(function(p){return p.join('')}).join('\n\n'),t=this;function ok(){t.textContent='Copied. Now attach it and paste.';ev('copiar','costume');setTimeout(function(){t.textContent='Copy it'},2200)}
function old(){var x=document.createElement('textarea');x.value=s;x.style.cssText='position:fixed;top:0;opacity:0';document.body.appendChild(x);x.select();try{document.execCommand('copy');ok()}catch(e){t.textContent='Press and hold the text to copy'}x.remove()}
if(navigator.clipboard&&window.isSecureContext)navigator.clipboard.writeText(s).then(ok,old);else old()});
paint();
})();
