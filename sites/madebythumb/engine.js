// Reads an answer and says which parts deserve a second look. It runs on the visitor's own device and sends nothing.
// It can't tell what is false. It can tell what was said without showing where it came from.
(function(root){
var KEEP='\u0001',ABB=/\b(e\.g|i\.e|etc|vs|v|Mr|Mrs|Ms|Dr|Prof|Inc|Ltd|No|St|approx|Jr|Sr|U\.S|U\.K|E\.U|al|cf|Fig|p|pp|a\.m|p\.m)\.(?=[\s,])/g;
function clean(t){return t.replace(/\r/g,'').replace(/```[\s\S]*?```/g,'').replace(/^\s*\|?[\s:|-]{6,}\|?\s*$/gm,'').replace(/^#{1,6}\s*/gm,'').replace(/\*\*(.+?)\*\*/g,'$1').replace(/__(.+?)__/g,'$1').replace(/(^|[\s(])\*([^*\n]+)\*(?=[\s).,;:!?]|$)/gm,'$1$2').replace(/`([^`\n]+)`/g,'$1').replace(/^\s*[*•–-]\s+/gm,'• ').replace(/^\s*>\s?/gm,'').replace(/\[([^\]\n]+)\]\((https?:[^)\s]+)\)/g,'$1 ($2)').replace(/^\s*([-*_]\s*){3,}$/gm,'').replace(/\n{3,}/g,'\n\n').replace(/[ \t]+/g,' ').trim()}
function split(l){var s=l.replace(ABB,function(m){return m.slice(0,-1)+KEEP}).replace(/(\d)\.(\d)/g,'$1'+KEEP+'$2').replace(/^(\d{1,2})\.\s/,'$1'+KEEP+' ').replace(/https?:\S+/g,function(m){return m.replace(/\./g,KEEP)});
 var o=s.match(/[^.!?]+(?:[.!?]+["”’)\]]*|$)\s*/g)||[s];return o.map(function(x){return x.split(KEEP).join('.')})}
// proof that is already there: a link, a numbered reference, a named source
var SRC=/https?:\/\/|www\.|\[\d+\]|\(\s*(?:source|see)\b|\bsource:|\baccording to (?:the )?(?!(?:recent |several |many |some |various |most |multiple |numerous )?(?:studies|research|experts|data|statistics|reports|surveys|sources)\b)[A-Z]|\b(?:[Cc]lause|[Ss]ection|[Aa]rticle|[Pp]age|[Pp]aragraph) \d/;
var NOTYOU=/\b(typically|usually|generally|normally|commonly|on average|in most cases|in many cases|as a general rule|as a rule of thumb|tends? to|most (?:people|companies|gyms|landlords|employers|owners|businesses|contracts|banks|users|places|customers|countries|models|phones|laptops|airlines|insurers|policies|shops|stores|clients|teams|experts|airports|doctors))\b/i;
var R=[
 // says nothing: it gets crossed out
 {k:'n',w:'It says this to everyone.',re:/^(?:•\s*)?(?:(?:wow|oh|ah|yes|absolutely|certainly|sure|of course|definitely)[,!. ]+)?(?:what (?:a|an) |that(?:'|’)?s (?:a|an) (?:really |very |truly |absolutely )?|this is (?:a|an) (?:really |very |truly |absolutely )?)?(?:great|good|excellent|fantastic|wonderful|brilliant|amazing|awesome|smart|interesting|thoughtful|insightful|important) (?:question|idea|point|plan|thinking|choice|instinct|observation|start|insight|goal|call)\b[^.!?]*[.!?]*\s*$/i,all:1},
 {k:'n',w:'It says this to everyone.',re:/^(?:absolutely|certainly|of course|definitely|sure(?: thing)?|totally|exactly|100%)[!.,]*\s*$/i,all:1},
 {k:'n',w:'It says this to everyone.',re:/\b(?:you(?:'|’)re (?:absolutely |totally |completely |so )?(?:right|spot on)|i (?:completely |totally |fully )?(?:understand|hear you|love (?:this|that|your))|you(?:'|’)re (?:already )?(?:ahead of|thinking like|asking the right)|you should be (?:very |really )?proud|(?:is|sounds like|that(?:'|’)?s) (?:a|an) (?:really |very |truly |absolutely )?(?:great|fantastic|brilliant|amazing|excellent|wonderful|incredible|smart) (?:idea|plan|choice|concept|goal|instinct|business idea|way to))\b/i},
 {k:'n',w:'Take it out and nothing is missing.',re:/\b(?:it(?:'|’)?s (?:also )?(?:important|worth|crucial|essential|vital) to (?:note|remember|consider|keep in mind|mention|understand|do your|research)|it(?:'|’)?s worth (?:noting|remembering|mentioning)|keep in mind that|remember that every|(?:it |this |that )?(?:really |all |ultimately )?depends on (?:a (?:number|variety|range|few) of|several|various|many|your specific|your individual|your personal|different) (?:factors|things|needs|circumstances|situation|goals|preferences)|there are (?:many|several|a number of|various|a few|lots of) (?:factors|ways|things|options|reasons|aspects)|do your (?:own )?research|(?:consult|speak|talk|check|seek)(?: with| to| advice from)? (?:a|an) (?:qualified |licensed |local |financial |legal )*(?:professional|expert|specialist|advisor|adviser|attorney|lawyer)|i hope (?:this|that) helps|let me know if (?:you|there)|feel free to (?:ask|reach|let)|would you like me to|happy to help|in today(?:'|’)?s (?:[a-z-]+ )*(?:world|age|era|landscape|market|economy)|at the end of the day|when it comes to|in (?:conclusion|summary)|whether you(?:'|’)re an? [^,.]+ or)\b/i},
 {k:'n',w:'It sounds like something. It tells you nothing.',re:/\b(?:game[- ]changer|next level|unlock(?:s|ing)? (?:the|your|new|a)|unleash|supercharge|seamless(?:ly)?|cutting[- ]edge|delve|tapestry|testament to|harness(?:ing)? the power|elevate your|navigate the (?:complexities|world|landscape)|holistic|synerg\w+|transformative|revolutioni[sz]\w+|(?:sky|possibilities) (?:is|are) (?:the limit|endless)|isn(?:'|’)t just [^.]+ it(?:'|’)?s)\b/i},
 // ask for proof
 {k:'p',w:'Somebody said it. It doesn\'t say who.',q:'Which one exactly? Give me the name and a link.',re:/\b(?:(?:recent |many |several |some |numerous |multiple |various |countless )?(?:studies|research|surveys|statistics|data|reports|evidence|science) (?:has |have |clearly |consistently |also |often )*(?:shows?|shown|suggests?|suggested|indicates?|indicated|proves?|proven|found|finds?|confirms?|confirmed|reveals?|points? to|demonstrates?|demonstrated)|(?:many |most |some |leading |industry )?(?:experts|scientists|researchers|analysts|economists|nutritionists|psychologists|professionals|specialists) (?:say|agree|recommend|believe|suggest|warn|argue|advise|estimate|consider)|according to (?:recent |several |many |some |various |most |multiple |numerous )?(?:studies|research|experts|data|statistics|reports|surveys|sources)|it is (?:widely |well |generally |commonly )(?:known|accepted|believed|agreed)|(?:is|are) (?:widely|generally|commonly) (?:considered|regarded|recognized|seen as))\b/i},
 {k:'p',w:'Looks like a real reference. They are sometimes made up, so open it before you use it.',q:'Does this exist? Give me a link I can open.',re:/\bet al\b|\(\s*[A-Z][A-Za-z’'-]+(?:\s(?:and|&)\s[A-Z][A-Za-z’'-]+)?,?\s(?:19|20)\d\d\s*\)|\b[A-Z][A-Za-z’'-]+ v\.? [A-Z][A-Za-z’'-]+|\b(?:Journal of [A-Z]|doi:)|\b(?:Law|Act|Directive|Regulation|Decree(?:-Law)?) (?:No\.? ?)?\d/,src:1},
 {k:'p',w:'This one goes out of date. AI doesn\'t always know it.',q:'What date is this from? Check it today and give me the link.',re:/\b(?:as of (?:my|the|now|early|late|mid|january|february|march|april|may|june|july|august|september|october|november|december|20\d\d)|currently|right now|at the moment|these days|the (?:latest|newest|current) (?:version|model|price|rate|law|rules?|ceo|president|minister|iphone|generation|data|figures?)|(?:costs?|priced|starts?|retails?)(?: at| from| around| about| for)+ (?:just |only |around |about )?[$€£]\s?\d)\b/i},
 {k:'p',w:'A number, and nothing behind it.',q:'Where does this number come from?',num:1},
 // too sure
 {k:'s',w:'Nobody can promise that.',q:'What would have to be true for this to be wrong?',re:/\b(?:guarantee[ds]?|guaranteed|(?:no|zero|without (?:any )?) ?risks?|risk[- ]free|100 ?%|foolproof|can(?:'|’)?t go wrong|cannot fail|never fails?|(?:definitely|certainly|undoubtedly|without (?:a )?doubt|no doubt)|will (?:definitely|always|never|certainly)|always works?|the only way|the (?:single )?(?:very )?best (?:way|option|choice|time|one|place|thing)|(?:the )?perfect (?:choice|option|time|solution|fit|way)|everyone (?:loves|wants|needs|knows|will)|nobody (?:wants|likes|will)|impossible to|proven (?:to|way|method|strategy|formula)|there(?:'|’)s no (?:better|downside|reason)|a must[- ]have|you (?:can |will )(?:always|never))\b/i},
 // about most people
 {k:'m',w:'That is about most people. Yours could be the other kind.',q:'That sounds like the usual case. What do you need to know about mine?',re:NOTYOU}
];
var NUM=/(?:[$€£]\s?\d[\d,.]*(?:\s?(?:k|m|bn|million|billion|thousand))?|\b\d[\d,.]*\s?(?:%|percent|per cent|million|billion|thousand|euros?|dollars?|pounds?|times (?:more|less|as|higher|faster|lower|better|cheaper)|x (?:more|faster|better|higher)|out of \d+|in \d+ (?:people|adults|users|businesses|companies|women|men|children))|\b\d{1,3}(?:,\d{3})+\b|\b(?:half|a third|two[- ]thirds|a quarter|three[- ]quarters|one in (?:two|three|four|five|ten)|nine out of ten) of (?:all|the|people|users|businesses|companies|adults|restaurants)\b|\b\d+(?:\s?(?:-|–|to)\s?\d+)?[ -](?:days?|weeks?|months?|years?)\b)/i;
var ORDER=/^(?:•\s*)?(?:\d{1,2}[.)]\s*)?(?:first|then|next|finally|now|once|after)?,?\s*(?:bake|cook|mix|add|stir|heat|boil|simmer|let|leave|set|wait|rest|put|take|use|try|start|give|write|keep|make|save|spend|aim|plan|ask|send|pick|choose|do|go|walk|run|drink|read|click|open|press|type|count|repeat|hold|review|practice|schedule)\b/i;
function clause(s,i,n,tight){ // the part of the sentence between its own commas that holds the words found
 var a=i,b=i+n,c;while(a>0&&!/[,;:—–(]/.test(s[a-1])&&!(s[a-1]==='•'))a--;while(b<s.length&&!/[;:—–)]/.test(s[b])&&!(s[b]===','&&!/\d/.test(s[b+1]||'')))b++;
 var t=s.slice(a,b),h=t.match(/^\s*(?:(?:and|but|so|because|which|that|while)\s+)?/i)[0].length;a+=h;while(b>a&&/[\s.!?"”]/.test(s[b-1]))b--;
 if(tight?s.slice(a,b).split(/\s+/).length<3:(s.slice(a,b).split(/\s+/).length<4||s.length<70)){a=s.match(/^(?:\s*•)?(?:\s*\d{1,2}[.)])?\s*/)[0].length;b=s.replace(/\s+$/,'').length}
 return[a,b]}
function look(s,next){
 var src=SRC.test(s)||/^\s*\(?(?:source|https?:)/i.test(next||''),f=[];
 R.forEach(function(r,ri){var m;
  if(r.num){m=s.match(NUM);if(!m||src)return;if(/^\d+[ -–to]*\d*[ -](?:day|week|month|year)/i.test(m[0])&&(ORDER.test(s)||/\byou(?:'|’)re \d|years? old\b/i.test(s)))return;if(ORDER.test(s)&&!/[%$€£]/.test(m[0]))return;if(NOTYOU.test(s)&&!/%|percent|million|billion|times| x |out of/i.test(m[0]))return}
  else{m=s.match(r.re);if(!m)return;if(r.k==='p'&&src&&!r.src)return;if(r.src&&/https?:\/\//.test(s))return}
  f.push({r:r,i:m.index,n:m[0].length,o:ri})});
 if(!f.length)return[];
 var W={p:0,s:1,m:2,n:3};f.sort(function(a,b){return W[a.r.k]-W[b.r.k]||a.o-b.o});
 var out=[],full=s.replace(/\s+$/,'').length,st=s.match(/^(?:\s*•)?\s*/)[0].length;
 f.forEach(function(x){var c=x.r.all?[st,full]:clause(s,x.i,x.n,x.r.k==='n');if(out.some(function(o){return c[0]<o.b&&c[1]>o.a}))return;out.push({a:c[0],b:c[1],k:x.r.k,w:x.r.w,q:x.r.q||'',t:s.slice(c[0],c[1])})});
 return out.sort(function(a,b){return a.a-b.a})}
function words(t){return(t.match(/[A-Za-zÀ-ÿ0-9%€$£'’-]+/g)||[]).length}
function read(raw){
 var t=clean(String(raw||'').slice(0,20000)),L=t.split('\n'),seg=[],marks=[],W=0,E=0;
 L.forEach(function(l,li){if(!l.trim()){seg.push({br:1});return}
  var S=split(l);S.forEach(function(s,si){W+=words(s);var nx=S[si+1]||L[li+1]||'',m=look(s,nx),p=0;
   m.forEach(function(x){if(x.a>p)seg.push({t:s.slice(p,x.a)});x.id=marks.length;marks.push(x);seg.push({t:s.slice(x.a,x.b),m:x.id});p=x.b;if(x.k==='n')E+=words(x.t)});
   if(p<s.length)seg.push({t:s.slice(p)})});
  seg.push({nl:1})});
 var c={p:0,s:0,m:0,n:0};marks.forEach(function(m){c[m.k]++});
 var en=(t.toLowerCase().match(/\b(the|and|is|to|of|you|your|it|in|for|with|are|that)\b/g)||[]).length;
 return{text:t,seg:seg,marks:marks,count:c,words:W,empty:W?Math.round(E/W*100):0,english:W<8||en/W>.08}}
function short(s){s=s.replace(/\s+/g,' ').trim();if(s.length<=150)return s;s=s.slice(0,150);return s.slice(0,s.lastIndexOf(' '))+'…'}
function reply(r){
 var ask=r.marks.filter(function(m){return m.q}),W={p:0,s:1,m:2};ask=ask.map(function(m,i){return[m,i]}).sort(function(a,b){return W[a[0].k]-W[b[0].k]||a[1]-b[1]}).slice(0,5).sort(function(a,b){return a[1]-b[1]}).map(function(x){return x[0]});
 if(!ask.length)return r.count.n?'Say that again without the parts that would fit any question. Only what applies to me. If something is missing, ask me first.':'Which part of your last answer are you least sure about? Show me where the rest came from.';
 return'Before I use your last answer, go through '+(ask.length>1?'these':'this')+':\n\n'+ask.map(function(m,i){return(ask.length>1?(i+1)+'. ':'')+'"'+short(m.t)+'"\n'+m.q}).join('\n\n')+'\n\nIf you can\'t back something up, say so and take it out. If you can, keep it. Don\'t change your mind just because I asked.'}
var api={read:read,reply:reply};if(typeof module!=='undefined')module.exports=api;else root.MBT=api;
})(this);
