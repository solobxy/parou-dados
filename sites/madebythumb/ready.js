// the download starts by itself when you arrive, never on a reload or when you come back
(function(){var a=document.getElementById('dl'),n=(performance.getEntriesByType&&performance.getEntriesByType('navigation')[0]||{}).type;if(!a||n==='reload'||n==='back_forward')return;
function go(){var w=document.querySelector('#got .tv');if(w&&w.tv){w.tv.zap();w.tv.bump(1);w.tv.mood('happy')}var x=document.createElement('a');x.href=a.href;x.download='made-by-thumb-free-kit.zip';document.body.appendChild(x);x.click();x.remove();if(window.estat)estat('kit','descarga')}
if(document.readyState==='complete')setTimeout(go,500);else addEventListener('load',function(){setTimeout(go,500)})})();
