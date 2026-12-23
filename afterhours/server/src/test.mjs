import {spawn} from 'node:child_process';import WebSocket from 'ws';import fs from 'node:fs';
const PORT=3311,DIR='/tmp/ahs_test';fs.rmSync(DIR,{recursive:true,force:true});let srv;const start=()=>new Promise(r=>{srv=spawn('node',[process.env.F||'server.mjs'],{env:{...process.env,PORT,STATE_DIRECTORY:DIR}});srv.stdout.on('data',()=>r());srv.stderr.on('data',d=>console.log('SRV',String(d)))});
const wait=ms=>new Promise(r=>setTimeout(r,ms));let ok=0,bad=[];const T=(n,v)=>{v?ok++:bad.push(n)};
class C{constructor(n,key){this.n=n;this.key=key;this.log=[];this.bin=[]}
 open(){return new Promise(r=>{this.w=new WebSocket('ws://127.0.0.1:'+PORT);this.w.on('open',()=>this.s({t:'hello',v:1,key:this.key,name:this.n,look:'lua',lv:7,acc:{hat:'cap'}}));this.w.on('message',(d,b)=>{if(b){this.bin.push(d);return}const m=JSON.parse(d);this.log.push(m);if(m.t==='hi'){this.key=m.key;this.me=m.me;r()}if(m.t==='lobby')this.l=m.l;if(m.t==='friends')this.f=m;if(m.t==='public')this.p=m.list;if(m.t==='go')this.go=m});this.w.on('close',(k)=>this.closed=k);this.w.on('error',()=>{})})}
 s(o){this.w.send(JSON.stringify(o))} last(t){return this.log.filter(m=>m.t===t).at(-1)}}
await start();const a=new C('Dinis'),b=new C('Lua'),c=new C('Max'),d=new C('fuck you');await a.open();await b.open();await c.open();await d.open();
T('ids',/^AH-[2-9A-HJKMNP-Z]{6}$/.test(a.me.id)&&a.me.id!==b.me.id);T('bad name replaced',d.me.name.startsWith('Guest'));
a.s({t:'add',id:b.me.id.toLowerCase().replace('-','')});await wait(60);T('request arrives',b.f.req.length===1&&a.f.sent.length===1);b.s({t:'accept',id:a.me.id});await wait(60);T('friends both',a.f.list[0]?.id===b.me.id&&b.f.list[0]?.on);
a.s({t:'add',id:'AH-ZZZZZZ'});a.s({t:'add',id:a.me.id});await wait(40);T('nobody / self refused',a.log.filter(m=>m.t==='no').length===2);
a.s({t:'host',kind:'private',mode:'night'});await wait(40);const code=a.l.code;T('lobby',a.l.members.length===1&&code.length===5);
a.s({t:'invite',id:b.me.id});await wait(40);T('invite',b.last('invite')?.code===code);b.s({t:'join',code:code.toLowerCase()});c.s({t:'join',code});await wait(60);T('three in',a.l.members.length===3&&new Set(a.l.members.map(m=>m.seat)).size===3);
c.s({t:'kick',id:a.me.id});c.s({t:'mode',mode:'line'});await wait(40);T('only the owner decides',a.l.members.length===3&&a.l.mode==='night');
a.s({t:'kick',id:c.me.id});await wait(40);T('kicked',c.l===null&&a.l.members.length===2);c.s({t:'join',code});await wait(40);T('stays out',c.last('no')?.e==='code'&&a.l.members.length===2);
c.s({t:'find'});await wait(30);T('private hidden',c.p.length===0);a.s({t:'kind',kind:'public'});await wait(30);d.s({t:'find'});await wait(30);T('public seen',d.p.length===1);d.s({t:'quick',mode:'night'});await wait(40);T('quick joins',d.l?.code===code);
a.s({t:'ready',on:true});b.s({t:'ready',on:true});await wait(40);T('not all ready',a.l.phase==='hall');d.s({t:'ready',on:true});await wait(40);T('count',a.l.phase==='count');d.s({t:'ready',on:false});await wait(40);T('count stopped',a.l.phase==='hall');d.s({t:'ready',on:true});await wait(3200);T('go',a.go&&a.go.seed===b.go.seed&&a.go.host===a.me.id&&a.l.phase==='trip');
b.s({t:'r',c:3,d:{x:1}});a.w.send(Buffer.from([7,255,1,2,3]));await wait(40);T('relay json',a.last('r')?.d.x===1&&d.last('r')?.d.x===1&&!b.last('r'));T('relay binary',b.bin[0]?.[1]===a.l.members.find(m=>m.id===a.me.id).seat&&b.bin[0].length===5&&a.bin.length===0);
b.w.terminate();await wait(60);T('place kept',a.l.members.length===3&&!a.l.members.find(m=>m.id===b.me.id).on);const b2=new C('Lua',b.key);await b2.open();await wait(60);T('same person back in',b2.me.id===b.me.id&&b2.l?.code===code&&a.last('back')?.id===b.me.id);
a.s({t:'leave'});await wait(50);T('owner passes on',b2.l.owner!==a.me.id&&b2.l.members.length===2&&b2.last('gone')?.id===a.me.id);b2.s({t:'back'});d.s({t:'back'});await wait(40);T('back in the hall',b2.l.phase==='hall');
b2.s({t:'block',id:d.me.id});await wait(50);T('blocked is gone',!(b2.l?.members||[]).some(m=>m.id===d.me.id));d.s({t:'add',id:b2.me.id});await wait(40);T('blocked cannot ask',b2.f.req.length===0);
b2.s({t:'remove',id:a.me.id});await wait(40);T('friend removed',a.f.list.length===0);
a.s({t:'me',name:'Dinis S',look:'dinis',lv:12});await wait(30);T('rename',a.last('me').me.name==='Dinis S');a.w.send('x'.repeat(100));a.w.send('{"t":"constructor"}');a.w.send('{"t":"__proto__"}');a.w.send('null');await wait(40);T('rubbish survives',!a.closed);
{ // words and hosts
 const p=new C('Pia'),q=new C('Quim'),z=new C('Zed');await p.open();await q.open();await z.open();p.s({t:'host',kind:'private',mode:'night'});await wait(40);q.s({t:'join',code:p.l.code});await wait(40);
 p.s({t:'chat',text:'  olá\n pessoal   \u202e tudo bem? '});await wait(40);T('chat arrives',q.last('chat')?.text==='olá pessoal tudo bem?'&&q.last('chat').name==='Pia'&&p.last('chat')!==undefined);
 p.s({t:'chat',text:'fuck off'});await wait(30);T('bad words are stars',/^\*+ off$/.test(q.last('chat').text));p.s({t:'chat',text:'x'.repeat(500)});await wait(30);T('120 letters',q.last('chat').text.length===120);p.s({t:'chat',text:'   '});await wait(30);T('empty is nothing',q.last('chat').text.length===120);
 z.s({t:'join',code:p.l.code});await wait(50);T('the talk so far',z.last('chats')?.list.length===3);z.s({t:'chat',text:'oi'});await wait(30);T('third is heard',q.last('chat').text==='oi');
 z.s({t:'dm',id:p.me.id,text:'hey'});await wait(30);T('only friends write',z.last('no')?.e==='friend'&&!p.last('dm'));
 p.s({t:'add',id:q.me.id});await wait(30);q.s({t:'accept',id:p.me.id});await wait(30);p.s({t:'dm',id:q.me.id,text:'secret'});await wait(30);T('dm',q.last('dm')?.text==='secret'&&p.last('dm')?.to===q.me.id&&!z.last('dm'));
 for(const x of [p,q,z])x.s({t:'ready',on:true});await wait(3150);T('trip of three',p.l.phase==='trip'&&z.last('go').host===p.me.id);
 z.w.terminate();await wait(30);const zz=new C('Zed',z.key);await zz.open();await wait(30);T('go is said again',zz.last('go')?.again===true&&zz.last('go').seats.length===3);Object.assign(z,zz);z.last=t=>zz.last(t);z.s=o=>zz.s(o);p.w.terminate();await wait(60);T('host is cut: next one',q.last('host')?.id===q.me.id&&z.last('host')?.id===q.me.id);const p2=new C('Pia',p.key);await p2.open();await wait(40);T('back as a guest',p2.last('host')?.id===q.me.id&&p2.l?.phase==='trip');
 q.s({t:'back'});await wait(40);T('host went home: next one',z.last('host')?.id===p2.me.id);
 q.w.terminate();await wait(40);p2.s({t:'dm',id:q.me.id,text:'while you slept'});await wait(40);const q2=new C('Quim',q.key);await q2.open();await wait(50);T('mail waits',q2.last('mail')?.list[0]?.text==='while you slept');q2.w.terminate();await wait(30);const q3=new C('Quim',q.key);await q3.open();await wait(40);T('mail only once',!q3.last('mail'));
 for(let i=0;i<12;i++)p2.s({t:'chat',text:'spam '+i});await wait(50);T('slowly',p2.last('no')?.e==='calm');for(const x of [p2,q3,z])x.s({t:'forget'});await wait(60)}
{ // the lobby never gets stuck
 const p=new C('Pia'),q=new C('Quim'),z=new C('Zed');await p.open();await q.open();await z.open();T('no lobby is said',p.last('lobby')?.l===null);
 p.s({t:'host',kind:'private',mode:'hide'});await wait(40);for(const x of [q,z])x.s({t:'join',code:p.l.code});await wait(50);
 p.s({t:'ready',on:true});q.s({t:'ready',on:true});await wait(30);q.w.terminate();await wait(40);z.s({t:'ready',on:true});await wait(40);T('one is away: no count',p.l.phase==='hall');
 const q2=new C('Quim',q.key);await q2.open();await wait(50);T('he is back: count starts',p.l.phase==='count');await wait(3100);T('trip',p.l.phase==='trip'&&q2.last('go')?.seats.length===3);
 p.s({t:'back'});q2.s({t:'back'});await wait(40);T('one still out',p.l.phase==='trip');z.s({t:'leave'});await wait(50);T('last one left: hall, nobody ready',p.l.phase==='hall'&&p.l.members.length===2&&!p.l.members.some(m=>m.ready));
 p.s({t:'ready',on:true});q2.s({t:'ready',on:true});await wait(3200);T('second trip',p.l.phase==='trip');p.s({t:'back'});await wait(30);T('waits for the other',p.l.phase==='trip');q2.w.terminate();await wait(50);T('last one lost: hall',p.l.phase==='hall');
 const q3=new C('Quim',q.key);await q3.open();await wait(40);T('and he finds the hall',q3.l?.phase==='hall'&&!q3.l.members.some(m=>m.ready));for(const x of [p,q3,z])x.s({t:'forget'});await wait(60)}
srv.kill('SIGTERM');await wait(500);await start();const a3=new C('zzz',a.key);await a3.open();T('remembered after a restart',a3.me.id===a.me.id&&a3.me.name==='Dinis S');
const h=await(await fetch('http://127.0.0.1:'+PORT+'/health')).json();T('health',h.ok&&h.people===4);
const e=new C('Weg');await e.open();a3.s({t:'add',id:e.me.id});await wait(30);e.s({t:'accept',id:a3.me.id});await wait(40);T('new friend',a3.f.list.length===1);e.s({t:'forget'});await wait(60);T('forgotten',a3.f.list.length===0&&e.closed===4004);
for(let i=0;i<900;i++)a3.w.send('{"t":"ping"}');await wait(200);T('flood closed',a3.closed===4009);
console.log('server ok',ok,'bad',bad);srv.kill();process.exit(bad.length?1:0);
