(function(){document.querySelectorAll('.ins .btn').forEach(function(b){b.addEventListener('click',function(){var s=b.parentNode.querySelector('.tx').textContent,t;
function ok(){b.textContent='Copied';clearTimeout(t);t=setTimeout(function(){b.textContent='Copy it'},1800);if(window.estat)estat('copiar','learn-'+b.getAttribute('data-n'))}
function old(){var a=document.createElement('textarea');a.value=s;a.style.position='fixed';a.style.opacity='0';document.body.appendChild(a);a.select();try{document.execCommand('copy');ok()}catch(e){}a.remove();b.focus()}
if(navigator.clipboard&&window.isSecureContext)navigator.clipboard.writeText(s).then(ok,old);else old()})})})();
