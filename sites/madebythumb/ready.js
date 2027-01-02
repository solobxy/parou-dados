// the download starts by itself, once per visit, and the page stays here
(function(){var a=document.getElementById('dl'),k='kitdl';if(!a)return;try{if(sessionStorage.getItem(k))return;sessionStorage.setItem(k,1)}catch(e){}
function go(){var w=document.querySelector('#got .tv');if(w&&w.tv){w.tv.zap();w.tv.bump(1);w.tv.mood('happy')}var x=document.createElement('a');x.href=a.href;x.download='made-by-thumb-free-kit.zip';document.body.appendChild(x);x.click();x.remove();if(window.estat)estat('kit','descarga')}
if(document.readyState==='complete')setTimeout(go,500);else addEventListener('load',function(){setTimeout(go,500)})})();
