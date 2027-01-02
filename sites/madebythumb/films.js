// "Watch it" opens the film on top of the page. Without this script the link just opens the file
(function(){var d=document,A=[].slice.call(d.querySelectorAll('a[data-film]'));if(!A.length||!window.HTMLDialogElement)return;
var g=d.createElement('dialog');g.className='film';g.innerHTML='<video controls playsinline preload="none"></video><div class="fb"><b></b><button type="button">Close</button></div>';d.body.appendChild(g);
var v=g.querySelector('video'),t=g.querySelector('b'),from=null,seen=0;
function shut(){v.pause();v.removeAttribute('src');v.load();d.documentElement.style.overflow='';if(from)from.focus({preventScroll:true})}
A.forEach(function(a){a.addEventListener('click',function(e){if(e.metaKey||e.ctrlKey||e.button)return;e.preventDefault();from=a;seen=0;t.textContent=a.dataset.film;v.setAttribute('aria-label',a.dataset.film);v.src=a.getAttribute('href');v.poster=a.dataset.poster||'';g.showModal();d.documentElement.style.overflow='hidden';var p=v.play();if(p&&p.catch)p.catch(function(){});if(window.estat)estat('film',a.dataset.id)})});
v.addEventListener('ended',function(){if(!seen&&window.estat)estat('film-end',from&&from.dataset.id);seen=1});
g.querySelector('button').addEventListener('click',function(){g.close()});g.addEventListener('click',function(e){if(e.target===g)g.close()});g.addEventListener('close',shut)})();
