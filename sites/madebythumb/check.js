(function(){
var d=document,$=function(s){return d.querySelector(s)},ev=function(a,b){if(window.estat)estat(a,b)},calm=matchMedia('(prefers-reduced-motion:reduce)').matches;
var tv=$('.tv'),say=$('.say p'),txt=$('.txt'),cap=$('.cap'),sum=$('.sum'),H=$('.sum h2'),key=$('.key'),pre=$('.back pre'),ask=$('.ask'),res=$('.res'),ta=$('.ask textarea'),er=$('.ask .err'),cp=$('.back .btn'),T=[],cur=null,R=null,own=0;
var EX=[['Example: "Is a food truck a good idea?"',"Great question! A food truck is a fantastic idea. Studies show that 60% of food trucks succeed, and most owners make their money back within 12 months. Startup costs are usually lower than a restaurant. It's important to do your research, but with the right menu you're guaranteed to stand out."],
['Example: "Can I cancel my gym early?"',"You can usually cancel by giving 30 days' notice in writing. Most gyms charge a fee, which is typically around €50. If you're moving away, they always have to let you go for free. It depends on several factors, so check your contract. Let me know if you'd like help writing the letter!"],
['Example: "Which headphones should I buy?"',"The Nova 5 is currently the best option under €200. Experts agree that it sounds better than headphones twice the price, and the battery lasts 60% longer. You can't go wrong with it. Whether you're a student or a traveler, it takes your music to the next level."]],ex=0;
function later(f,t){T.push(setTimeout(f,calm?0:t))}function stop(){T.forEach(clearTimeout);T=[]}
function talk(t,m){say.textContent=t;tv.dataset.m=m||'ok';if(!calm){tv.classList.remove('hop');void tv.offsetWidth;tv.classList.add('hop')}}
function gaze(e){var a=tv.querySelector('.who').getBoundingClientRect(),b=(e||txt).getBoundingClientRect();tv.style.setProperty('--lx',Math.max(-1,Math.min(1,(b.left+Math.min(b.width,innerWidth)/2-a.left-a.width/2)/260)));tv.style.setProperty('--ly',Math.max(-1,Math.min(1,(b.top-a.top-a.height/2)/260)))}
function pick(i){if(cur)cur.classList.remove('a');cur=txt.querySelector('[data-i="'+i+'"]');if(!cur)return;cur.classList.add('a');gaze(cur);var m=R.marks[i];talk(m.w,m.k==='n'?'happy':'hm')}
function draw(r,t,tour){stop();cur=null;R=r;cap.textContent=t;txt.textContent='';txt.classList.remove('on');
 r.seg.forEach(function(s){if(s.br){var g=d.createElement('span');g.className='gap';txt.appendChild(g)}else if(s.nl)txt.appendChild(d.createElement('br'));else if(s.m===undefined)txt.appendChild(d.createTextNode(s.t));else{var e=d.createElement('span');e.className='mk '+r.marks[s.m].k;e.dataset.i=s.m;e.tabIndex=0;e.setAttribute('role','button');e.textContent=s.t;txt.appendChild(e)}});
 while(txt.lastChild&&txt.lastChild.nodeName==='BR')txt.removeChild(txt.lastChild);
 var n=r.marks.length,c=r.count,gap=Math.min(300,2400/Math.max(n,1));
 H.textContent=!r.english?'This one only reads English, for now.':n?(r.empty>=8?r.empty+'% of this answer says nothing.':n===1?'One thing to check.':n+' things to check.'):'Nothing stands out.';
 key.textContent='';key.hidden=!n;[['p','needs proof','need proof'],['s','too sure','too sure'],['m','about most people','about most people'],['n','says nothing','say nothing']].forEach(function(k){var l=d.createElement('li'),b=d.createElement('b'),i=d.createElement('i');l.className=k[0]+(c[k[0]]?'':' z');b.textContent=c[k[0]];i.textContent=c[k[0]]===1?k[1]:k[2];l.appendChild(b);l.appendChild(i);key.appendChild(l)});
 pre.textContent=MBT.reply(r);$('.back').hidden=!r.english;cp.textContent='Copy the message';pre.scrollTop=0;
 talk(n?'Reading it...':r.english?"I found nothing to mark. That doesn't make it true. Ask where the important part came from.":'I can only read English for now. Sorry.');gaze();
 void txt.offsetWidth;txt.classList.add('on');
 [].forEach.call(txt.querySelectorAll('.mk'),function(e,i){later(function(){e.classList.add('d');gaze(e)},350+i*gap)});
 if(!n)return;var end=700+n*gap;
 later(function(){talk(n===1?'One thing. Tap it and I\'ll tell you why.':n+' things. Tap one and I\'ll tell you why.','hm')},end);
 if(tour&&!calm){var o=[];['p','s','n'].forEach(function(k){var i=r.marks.findIndex(function(m){return m.k===k});if(i>-1)o.push(i)});o.forEach(function(i,j){later(function(){pick(i)},end+2300+j*3300)});later(function(){if(cur)cur.classList.remove('a');cur=null;talk('Now give me one of yours.','happy');gaze($('.bar1 .btn'))},end+2300+o.length*3300)}}
function hit(e){var m=e.target.closest&&e.target.closest('.mk');if(!m)return;if(e.type==='keydown'){if(e.key!=='Enter'&&e.key!==' ')return;e.preventDefault()}stop();[].forEach.call(txt.querySelectorAll('.mk'),function(x){x.classList.add('d')});pick(+m.dataset.i);ev('verificador','marca '+R.marks[+m.dataset.i].k)}
txt.addEventListener('click',hit);txt.addEventListener('keydown',hit);
function form(){stop();own=0;ask.hidden=false;res.hidden=true;er.textContent='';talk('Go on. Paste the whole thing.','ok');ta.focus();gaze(ta);
 if(navigator.clipboard&&navigator.clipboard.readText)navigator.clipboard.readText().then(function(t){if(!ta.value&&t&&t.trim().length>40&&!ask.hidden){ta.value=t;go()}}).catch(function(){})}
function go(){var v=ta.value.trim();if(v.length<20){er.textContent='Paste a bit more. One full answer works best.';ta.focus();return}
 var r=MBT.read(v);own=1;ask.hidden=true;res.hidden=false;$('.bar1 .btn').textContent='Check another one';draw(r,'Your answer',0);ev('verificador','leu '+r.marks.length);var y=innerWidth<980?$('.rd').getBoundingClientRect().top+scrollY-62:0;scrollTo({top:Math.max(0,y),behavior:calm?'auto':'smooth'})}
$('.bar1 .btn').addEventListener('click',function(){ta.value='';form();ev('verificador','abre')});
$('.bar1 .go').addEventListener('click',function(){ex=(ex+1)%EX.length;draw(MBT.read(EX[ex][1]),EX[ex][0],1);$('.bar1 .btn').textContent='Paste yours';ev('verificador','exemplo '+ex)});
$('.ask .btn').addEventListener('click',go);$('.ask .go').addEventListener('click',function(){ask.hidden=true;res.hidden=false;ex=0;draw(MBT.read(EX[0][1]),EX[0][0],0)});
ta.addEventListener('paste',function(){setTimeout(function(){if(ta.value.trim().length>=20)go()},60)});
cp.addEventListener('click',function(){var t=pre.textContent,ok=function(){cp.textContent='Copied. Now paste it in the same chat.';talk('Good. Now it has to answer for itself.','happy');setTimeout(function(){cp.textContent='Copy the message'},4200)};ev('verificador','copia');
 var old=function(){var a=d.createElement('textarea');a.value=t;a.style.cssText='position:fixed;opacity:0';d.body.appendChild(a);a.select();try{d.execCommand('copy');ok()}catch(e){cp.textContent='Press and hold the text to copy it'}a.remove()};
 if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(t).then(ok,old);else old()});
draw(MBT.read(EX[0][1]),EX[0][0],1);
})();
