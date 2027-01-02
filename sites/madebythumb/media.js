// films only load and play while you can see them, and stop when you ask
(function(){var V=[].slice.call(document.querySelectorAll('video[data-src]')),calm=matchMedia('(prefers-reduced-motion:reduce)').matches;
V.forEach(function(v){var w=document.createElement('div');w.className='vid';v.parentNode.insertBefore(w,v);w.appendChild(v);var b=document.createElement('button');b.type='button';b.className='pp';w.appendChild(b);var held=calm;function lab(){b.textContent=v.paused?'Play':'Pause'}lab();v.addEventListener('play',lab);v.addEventListener('pause',lab);
function go(){if(v.dataset.src){v.src=v.dataset.src;v.removeAttribute('data-src')}var p=v.play();if(p&&p.catch)p.catch(function(){})}
b.addEventListener('click',function(){if(v.paused){held=false;go()}else{held=true;v.pause()}});
if('IntersectionObserver' in window)new IntersectionObserver(function(e){if(e[0].isIntersecting){if(!held)go()}else v.pause()},{threshold:.35}).observe(v)})})();
