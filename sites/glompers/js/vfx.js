// Effects: what a power-up, a dash, an aura or a bite looks like, around the ball, on the ground and on the edges of the screen.
import * as THREE from 'three';
import {uni} from './fx.js';import {height} from './world.js';import {AURAS,BITES} from './items.js';
const SS='float ss(float a,float b,float x){float t=clamp((x-a)/(b-a),0.,1.);return t*t*(3.-2.*t);}vec3 L3(vec3 c){return pow(max(c,vec3(0.)),vec3(2.2));}\n',OUT='\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n';
const N3=`float h3(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
float vn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z);}`;
const BL={transparent:true,depthWrite:false,blending:THREE.CustomBlending,blendSrc:THREE.OneFactor,blendDst:THREE.OneMinusSrcAlphaFactor,blendSrcAlpha:THREE.OneFactor,blendDstAlpha:THREE.OneMinusSrcAlphaFactor};
export const PCOL={magnet:['#ff3f63','#ffd0da'],rocket:['#ff7a1a','#ffe27a'],giant:['#19c98f','#c6ffe6'],shield:['#2f9bff','#c8ecff'],freeze:['#4fd4ff','#ffffff'],double:['#9a4dff','#f0c8ff']};
const PN={magnet:1,rocket:2,giant:3,shield:4,freeze:5,double:6};
const col=h=>new THREE.Color(h).convertLinearToSRGB(),C={};export const cs=h=>C[h]||(C[h]=col(h));
// ---------- a shell around the ball. uP picks the look
const AV=N3+`uniform float uT,uS;uniform int uP;uniform vec3 uD;varying vec3 vN,vP,vL;varying float vK;
void main(){vec3 p=position;vL=p;vK=0.;float k=max(0.,dot(p,-uD));
 if(uP==2||uP==7){float n=vn(p*2.6+uD*uT*9.);float t=pow(k,1.5);p*=1.05;vec3 ax=-uD*dot(p,-uD);p=mix(p,ax,.62*t);p+=-uD*t*uS*(.72+.6*n);vK=k;}
 else if(uP==11){float u=max(0.,p.y+.25);float n=vn(vec3(p.x*3.4,p.y*2.2-uT*4.2,p.z*3.4));p*=1.03+.05*n;p.y+=u*u*(.35+.9*n);p.xz*=1.-.38*u*u;vK=u;}
 else if(uP==6){p*=1.03+.12*vn(p*3.+vec3(0.,-uT*1.6,uT))+.03*sin(uT*9.);}
 else if(uP==3){p*=1.07+.03*sin(uT*7.);}
 else if(uP==13){p*=1.05+.10*vn(p*2.+uT*3.);}
 else p*=uP==4?1.17:1.09;
 vec4 w=modelViewMatrix*vec4(p,1.);vP=w.xyz;vN=normalMatrix*normalize(position);gl_Position=projectionMatrix*w;}`;
const AF=`precision highp float;uniform int uP;uniform vec3 uA,uB,uD;uniform float uT,uK,uS;varying vec3 vN,vP,vL;varying float vK;`+SS+N3+`
float hex(vec2 p){p*=vec2(1.1547,1.);p.x+=mod(floor(p.y),2.)*.5;vec2 f=abs(fract(p)-.5);return max(f.x*1.5+f.y,f.y*2.)-1.;}
void main(){vec3 L=normalize(vL);float nv=abs(dot(normalize(vN),normalize(-vP))),f=1.-nv,a=0.,op=0.;vec3 c=uA;
 if(uP==1){float q=acos(clamp(L.y,-1.,1.)),b=ss(.72,.95,.5+.5*sin(q*17.+uT*14.));float m=ss(.55,.9,.5+.5*sin(atan(L.z,L.x)*6.));a=b*(.22+.7*f)*(.5+.5*m)+pow(f,3.)*.5;c=mix(uA,uB,b*.7);op=.25;}
 else if(uP==2||uP==7){float n=vn(L*3.2+uD*uT*8.)*.6+vn(L*7.+uD*uT*13.)*.4;float t=vK+(n-.5)*.55;a=ss(.06,.34,vK)*(1.-ss(.62,1.02,t))*(.45+.55*nv);c=t<.45?mix(vec3(1.,.98,.86),uB,ss(.12,.45,t)):mix(uB,uA,ss(.45,.8,t));if(uP==7)a*=.55;a+=pow(f,4.)*.25*(1.-vK);op=.35;}
 else if(uP==3){float w=fract(L.y*1.35-uT*1.15),b=ss(.0,.10,w)*ss(.42,.12,w);a=b*(.20+.55*f)+pow(f,2.)*.55;c=mix(uA,uB,b);op=.2;}
 else if(uP==4){vec3 q=abs(L);vec2 u=q.y>max(q.x,q.z)?L.xz:q.x>q.z?L.zy:L.xy;float h=hex(u*5.2);float e=ss(-.22,-.02,h);float sw=ss(.35,.0,abs(fract(L.y*.5+.5-uT*.45)-.5));a=e*(.16+.5*f+.45*sw)+pow(f,2.2)*.85+.05;c=mix(uA,uB,e*.6+pow(f,4.));op=.35;}
 else if(uP==5){float n=vn(L*5.),m=vn(L*13.);float cr=ss(.10,.0,abs(n-.5))*.8+ss(.07,.0,abs(m-.5))*.4;a=pow(f,1.6)*.8+cr*(.18+.5*f)+.08;c=mix(uA,uB,cr+f*.4);op=.5;}
 else if(uP==6){float n=vn(L*4.+vec3(0.,uT*1.4,0.));a=.30+.5*f;c=mix(uA,uB,ss(.55,.8,n)*.7+pow(f,3.)*.6);op=.75;}
 else if(uP==11){float n=vn(vec3(L.x*3.6,L.y*2.-uT*3.4,L.z*3.6))*.62+vn(vec3(L.x*8.,L.y*4.-uT*6.,L.z*8.))*.38;float t=vK*.72+(1.-n)*.62;a=(1.-ss(.55,.92,t))*ss(-.9,-.1,L.y)*(.30+.6*f);c=t<.42?mix(vec3(1.,.97,.75),uB,ss(.15,.42,t)):mix(uB,uA,ss(.42,.7,t));op=.25;}
 else if(uP==12){float n=vn(L*6.)*.6+vn(L*15.)*.4;float fr=ss(.47,.62,n+.22*f-.12*L.y);a=fr*(.18+.55*f)+pow(f,2.5)*.55;c=mix(uA,vec3(1.),fr*.8);op=.6;}
 else if(uP==13){float z=floor(uT*14.);float n=vn(L*2.6+z*3.7)*.65+vn(L*6.5+z)*.35;float b=exp(-abs(n-.5)*70.)+.35*exp(-abs(n-.5)*16.);a=b*step(.25,h3(vec3(z,2.,5.)))+pow(f,3.)*.4;c=mix(uA,uB,clamp(b,0.,1.));op=.0;}
 else if(uP==15){float w=ss(.5,1.,.5+.5*sin(L.y*9.-uT*2.2));a=pow(f,2.)*.75+w*.10*(.3+f);c=mix(uA,uB,w*.6+f*.3);op=.15;}
 else if(uP==20){float an=atan(L.z,L.x)+L.y*3.-uT*5.;float s=.5+.5*sin(an*3.);a=1.;c=mix(vec3(.01,.0,.03),uA,s*pow(f,1.2)*.9);c=mix(c,uB,pow(f,5.)*1.4);op=1.;}
 a*=uK;a=clamp(a,0.,1.);vec3 o=L3(c)*(op<.3?1.5:1.1);gl_FragColor=vec4(o*a,a*op);`+OUT.replace('gl_FragColor','gl_FragColor')+'}';
// ---------- rings that lie on the ground and follow the hills
const GV='attribute vec2 aU;varying vec2 u;void main(){u=aU;gl_Position=projectionMatrix*viewMatrix*vec4(position,1.);}';
const GF=`precision highp float;uniform int uP;uniform vec3 uA,uB;uniform float uT,uK,uS;varying vec2 u;`+SS+N3+`void main(){float r=u.x,an=u.y,a=0.,op=0.;vec3 c=uA;
 if(uP==1){float w=fract(r*3.+uT*1.5);a=ss(.0,.25,w)*ss(1.,.55,w)*(.10+.34*r)*ss(1.,.9,r);c=mix(uA,uB,w*.5);op=.2;}
 else if(uP==5){float n=vn(vec3(cos(an)*r*9.,sin(an)*r*9.,3.)),m=vn(vec3(cos(an)*r*24.,sin(an)*r*24.,9.));float e=ss(1.,.55,r+(n-.5)*.45);a=e*(.16+.30*ss(.52,.64,m));c=mix(uA,uB,ss(.5,.7,m)*.8);op=.75;a*=ss(.0,.12,r);}
 else if(uP==9){float w=ss(uK*1.02,uK*.96,r)*ss(uK*.72,uK*.97,r);a=w*(1.-uK);c=mix(uB,uA,uK);gl_FragColor=vec4(L3(c)*a*1.8,a*.2);`+OUT+`return;}
 else if(uP==15){float s=ss(.55,.9,.5+.5*sin(an*10.+uT*.7));a=ss(1.,.1,r)*(.16+.34*s)*ss(.0,.2,r);c=mix(uA,uB,s);op=.05;}
 a*=uK;gl_FragColor=vec4(L3(c)*a*1.25,a*op);`+OUT+'}';
// ---------- the edges of the screen: speed lines, frost, glow. Only the edges are drawn, so it costs almost nothing
const EV='attribute float aE;varying vec2 u;varying float e;void main(){u=position.xy;e=aE;gl_Position=vec4(position.xy,-1.,1.);}';
const EF=`precision highp float;uniform int uP;uniform vec3 uA,uB;uniform float uT,uK,uW;varying vec2 u;varying float e;`+SS+N3+`void main(){vec2 p=u*vec2(uW,1.);float an=atan(p.y,p.x),d=length(u*vec2(.92,1.)),a=0.,op=0.;vec3 c=uA;
 if(uP==2||uP==7){float z=floor(uT*22.);float k=floor(an*26.);float h=h3(vec3(k,z,1.)),w=abs(fract(an*26.)-.5);float s=step(.62,h)*ss(.5*(.25+.75*ss(.7,1.35,d)),.0,w)*ss(.72+.35*h3(vec3(k,z,7.)),1.35,d);a=s*.75+(uP==2?ss(.85,1.5,d)*.35:0.);c=mix(uB,uA,uP==2?ss(.9,1.4,d):0.);op=.15;}
 else if(uP==1){float w=fract(d*3.2+uT*1.3);a=ss(.75,1.35,d)*(.28+.4*ss(.2,.7,w)*ss(1.,.7,w));op=.1;}
 else if(uP==3){float w=.5+.5*sin(an*9.+sin(uT*3.)*2.);a=ss(.80+.10*w,1.35,d)*(.42+.14*sin(uT*7.));op=.15;}
 else if(uP==4){vec2 q=p*7.;q.x+=mod(floor(q.y),2.)*.5;vec2 f=abs(fract(q)-.5);float h=ss(.34,.47,max(f.x*1.15+f.y*.25,f.y));a=ss(.86,1.5,d)*(.40+.28*h*(.5+.5*sin(uT*3.+q.x+q.y*2.)));c=mix(uA,uB,h*.35);op=.3;}
 else if(uP==5){float n=vn(vec3(p*3.2,1.))*.55+vn(vec3(p*8.,4.))*.3+vn(vec3(p*19.,7.))*.15;float fr=ss(.80,1.30,d*.82+n*.55-.12);a=fr*(.35+.4*ss(.45,.7,vn(vec3(p*14.,2.))));c=mix(uA,uB,fr*.55);op=.8;}
 else if(uP==6){float n=vn(vec3(p*2.6+vec2(0.,uT*.5),uT*.3));a=ss(.72,1.3,d+n*.28-.12)*.62;c=mix(uA,uB,ss(.6,.8,n));op=.35;}
 else if(uP==8){a=ss(.70,1.4,d)*(.42+.22*sin(uT*9.));op=.45;}
 a*=uK*e*.62;gl_FragColor=vec4(L3(c)*a,a*op);`+OUT+'}';
const un=()=>({uP:{value:0},uA:{value:new THREE.Color()},uB:{value:new THREE.Color()},uD:{value:new THREE.Vector3(0,0,1)},uT:uni.uT,uK:{value:0},uS:{value:1},uW:{value:1.8}});
const sph=new THREE.SphereGeometry(1,36,26),RN=7,AN=36;
class Shell{constructor(sc){const m=this.m=new THREE.Mesh(sph,new THREE.ShaderMaterial({...BL,uniforms:un(),vertexShader:AV,fragmentShader:AF}));m.frustumCulled=false;m.renderOrder=6;m.visible=false;sc.add(m);this.u=m.material.uniforms}
  put(p,x,y,z,r,a,b,k,d,s){const u=this.u,m=this.m;m.visible=true;m.position.set(x,y,z);m.scale.setScalar(r);u.uP.value=p;u.uA.value.copy(a);u.uB.value.copy(b);u.uK.value=k;if(d)u.uD.value.copy(d);u.uS.value=s||1}}
class Floor{constructor(sc){const g=new THREE.BufferGeometry(),n=(RN+1)*(AN+1),U=new Float32Array(n*2),I=[];this.P=new Float32Array(n*3);for(let i=0;i<=RN;i++)for(let j=0;j<=AN;j++){const o=i*(AN+1)+j;U[o*2]=i/RN;U[o*2+1]=j/AN*6.28319;if(i<RN&&j<AN)I.push(o,o+1,o+AN+1,o+1,o+AN+2,o+AN+1)}g.setAttribute('position',new THREE.BufferAttribute(this.P,3).setUsage(35048));g.setAttribute('aU',new THREE.BufferAttribute(U,2));g.setIndex(I);
    const m=this.m=new THREE.Mesh(g,new THREE.ShaderMaterial({...BL,uniforms:un(),vertexShader:GV,fragmentShader:GF,side:THREE.DoubleSide,polygonOffset:true,polygonOffsetFactor:-4,polygonOffsetUnits:-8}));m.frustumCulled=false;m.renderOrder=2;m.visible=false;sc.add(m);this.u=m.material.uniforms}
  put(p,x,z,r,a,b,k,lift=.03,y0=null){const P=this.P,u=this.u;this.m.visible=true;let o=0;for(let i=0;i<=RN;i++)for(let j=0;j<=AN;j++){const q=i/RN*r,t=j/AN*6.28319,X=x+Math.cos(t)*q,Z=z+Math.sin(t)*q;P[o++]=X;P[o++]=(y0==null?height(X,Z):y0)+lift;P[o++]=Z}this.m.geometry.attributes.position.needsUpdate=true;u.uP.value=p;u.uA.value.copy(a);u.uB.value.copy(b);u.uK.value=k}}
// Saturn rings: a flat tilted band with gaps
const ringG=new THREE.RingGeometry(1.28,2.05,64,1).rotateX(-Math.PI/2),ringF=`precision highp float;uniform vec3 uA,uB;uniform float uK,uT;varying vec3 l;`+SS+`float h(float x){return fract(sin(x*91.7)*437.5);}void main(){float r=(length(l.xz)-1.28)/.77;float b=.55+.45*h(floor(r*15.));b*=ss(.0,.05,r)*ss(1.,.93,r)*(1.-.9*ss(.035,.0,abs(r-.58)));float an=atan(l.z,l.x);float s=step(.965,h(floor(r*15.)+floor(an*40.+uT*3.)*7.3))*.9;vec3 c=mix(uA,uB,r)+s;gl_FragColor=vec4(L3(c)*b*uK*.95,b*uK*.62);`+OUT+'}';
export class Fx{
  constructor(view){this.v=view;const S=this.S=view.scene;this.sh=[];this.fl=[];this.rg=[];this.sk=[];this.gh=[];this.n=this.m=this.q=0;
    // frame of triangles around the picture, hollow in the middle
    const P=[],E=[],I=[],n=48;for(let i=0;i<=n;i++){const a=i/n*6.28319,c=Math.cos(a),s=Math.sin(a),o=1/Math.max(Math.abs(c),Math.abs(s));P.push(c*.56,s*.56,0,c*.78,s*.78,0,c*o,s*o,0);E.push(0,1,1);if(i<n){const k=i*3;I.push(k,k+1,k+3,k+1,k+4,k+3,k+1,k+2,k+4,k+2,k+5,k+4)}}
    const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(new Float32Array(P),3));g.setAttribute('aE',new THREE.BufferAttribute(new Float32Array(E),1));g.setIndex(I);this.ed=new THREE.Mesh(g,new THREE.ShaderMaterial({...BL,uniforms:un(),vertexShader:EV,fragmentShader:EF,depthTest:false,side:THREE.DoubleSide}));this.ed.frustumCulled=false;this.ed.renderOrder=30;this.ed.visible=false;S.add(this.ed);this.ep=0;
    // one bolt of lightning
    const bg=new THREE.PlaneGeometry(1,1,1,1).translate(0,.5,0);this.bo=new THREE.Mesh(bg,new THREE.ShaderMaterial({...BL,uniforms:un(),side:THREE.DoubleSide,vertexShader:'varying vec2 u;void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:`precision highp float;uniform vec3 uA,uB;uniform float uK,uT;varying vec2 u;`+SS+N3+`void main(){float z=floor(uT*26.);float x=(u.x-.5)*2.;float o=(vn(vec3(u.y*6.,z,1.))-.5)*.9+(vn(vec3(u.y*19.,z,5.))-.5)*.35;o*=1.-ss(.25,.0,u.y);float d=abs(x-o);float a=exp(-d*26.)*1.6+exp(-d*6.)*.5;float o2=o+(vn(vec3(u.y*9.,z,9.))-.5)*1.2*ss(.1,.6,u.y);a+=exp(-abs(x-o2)*34.)*.8*step(.3,u.y);a*=uK*ss(1.,.9,abs(x));gl_FragColor=vec4(L3(mix(uA,uB,clamp(a,0.,1.)))*a*2.,0.);`+OUT+'}'}));this.bo.frustumCulled=false;this.bo.renderOrder=7;this.bo.visible=false;S.add(this.bo);this.bt=0}
  shell(){const n=this.n++;return this.sh[n]||(this.sh[n]=new Shell(this.S))}
  floor(){const n=this.m++;return this.fl[n]||(this.fl[n]=new Floor(this.S))}
  ring(x,y,z,r,a,b,k,T){const n=this.q++;let m=this.rg[n];if(!m){m=this.rg[n]=new THREE.Mesh(ringG,new THREE.ShaderMaterial({...BL,uniforms:un(),side:THREE.DoubleSide,vertexShader:'varying vec3 l;void main(){l=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:ringF}));m.frustumCulled=false;m.renderOrder=6;this.S.add(m)}m.visible=true;m.position.set(x,y,z);m.scale.setScalar(r);m.rotation.set(.32+.06*Math.sin(T*.9),T*.5,.22*Math.cos(T*.7),'ZXY');const u=m.material.uniforms;u.uA.value.copy(a);u.uB.value.copy(b);u.uK.value=k}
  // an expanding ring on the ground
  shock(x,z,r,a,b,t=.5,y=null){if(this.sk.length>7)this.sk.shift();this.sk.push({x,z,r,a:cs(a),b:cs(b),t:0,T:t,y})}
  start(){this.n=this.m=this.q=0}
  // effects of one ball, called while it is drawn
  ball(b,x,y,z,R,d,mine,dt,T){const V=this.v;if(R/d<.012)return;const sp=Math.hypot(b.vx,b.vz);if(!b.fd)b.fd=new THREE.Vector3(0,0,1);if(sp>.5){b.fd.x+=(b.vx/sp-b.fd.x)*Math.min(1,dt*10);b.fd.z+=(b.vz/sp-b.fd.z)*Math.min(1,dt*10);b.fd.y=0;b.fd.normalize()}
    const p=b.pow,c=p&&PCOL[p];b.pk=(b.pk||0)+((p?1:0)-(b.pk||0))*Math.min(1,dt*9);if(p)b.pl=p;
    if(b.pk>.03&&b.pl){const q=PCOL[b.pl],A=cs(q[0]),B=cs(q[1]),n=PN[b.pl];this.shell().put(n,x,y,z,R,A,B,b.pk*(b.powT&&b.powT<1.5?.6+.4*Math.sin(T*22):1),b.fd,2.1);
      if(b.pl==='magnet')this.floor().put(1,x,z,R+b.D*1.5+2.2,A,B,b.pk*.8);if(b.pl==='freeze')this.floor().put(5,x,z,Math.min(38,b.D*4+12),A,B,b.pk*.75);
      if(b.pl==='rocket'&&Math.random()<dt*40)V.part(x-b.fd.x*R*1.2,y-R*.3,z-b.fd.z*R*1.2,-b.fd.x*3,1.2,-b.fd.z*3,R*.5,.55,Math.random()<.5?'#ffb35a':'#e8e2ee',0,-.05);
      if(b.pl==='double'&&Math.random()<dt*14)V.part(x+(Math.random()-.5)*R*1.6,y+R*.9,z+(Math.random()-.5)*R*1.6,0,1,0,R*.24,.7,'#c98bff',8,-.1);
      if(b.pl==='freeze'&&Math.random()<dt*18)V.part(x+(Math.random()-.5)*R*6,y+R*(1+Math.random()),z+(Math.random()-.5)*R*6,0,-.6,0,R*.20,1,'#ffffff',7,.02)}
    if(b.dashT>0&&p!=='rocket'){const t=b.trail;b.dk=1;this.shell().put(7,x,y,z,R,cs(t&&t.ca||'#ffffff'),cs(t&&t.cb||'#ffffff'),1,b.fd,1.7)}
    else if(b.dk>.05){b.dk-=dt*5;this.shell().put(7,x,y,z,R,cs(b.trail&&b.trail.ca||'#ffffff'),cs(b.trail&&b.trail.cb||'#ffffff'),b.dk,b.fd,1.2)}
    if(b.mega>0)this.shell().put(15,x,y,z,R*1.02,cs('#ffc928'),cs('#fff6c8'),1);
    // the aura you wear
    const u=b.aura;if(u&&u.id!=='none'){const A=cs(u.ca),B=cs(u.cb||u.ca);if(u.a===14)this.ring(x,y,z,R,A,B,1,T);else if(u.a)this.shell().put(u.a,x,y,z,R,A,B,.9,b.fd,1);if(u.a===15)this.floor().put(15,x,z,R*2.3,A,B,.8);
      if(R/d>.03&&Math.random()<dt*u.n){const a=Math.random()*6.283,h=Math.random()*1.5-.5,q=R*(1.05+Math.random()*.3),c=Math.sqrt(Math.max(.1,1-h*h*.6));V.part(x+Math.cos(a)*q*c,y+h*R,z+Math.sin(a)*q*c,Math.cos(a)*.3+b.vx*.35,u.up?R*.9+.4:u.pt===7||u.pt===4?-.2:.1,Math.sin(a)*.3+b.vz*.35,R*(u.pt===1?.22:.28),u.pt===7?1.2:.95,Math.random()<.35&&u.cb?u.cb:u.ca,u.pt+Math.random()*.9,u.pt===7||u.pt===4?.03:0)}}
    // what flies off the trail
    const t=b.trail;if(t&&t.pt&&b.ground&&sp>1.5&&R/d>.025&&Math.random()<dt*(6+22*Math.min(1,(b.flow||0)+(b.dashT>0?1:0))))V.part(x-b.fd.x*R*.9+(Math.random()-.5)*R*.8,y-R*.7,z-b.fd.z*R*.9+(Math.random()-.5)*R*.8,(Math.random()-.5)*R,R*(.5+Math.random()),(Math.random()-.5)*R,R*(t.pt===11?.34:.26),.7,Math.random()<.5?t.ca:t.cb,t.pt+Math.random()*.9,t.pt===5?-.06:.10)}
  // somebody is eaten: they shrink into the winner, with the winner's own effect
  bite(a,o,f){const V=this.v,x=o.x+(o.ex||0),y=o.y+(o.ey||0),z=o.z+(o.ez||0),D=o.D,c=f.ca,e=f.cb||'#ffffff',R=D/2;if(this.gh.length>5)this.gh.shift();
    this.gh.push({i:90,gh:true,t:0,T:f.f===6?.55:.26,x0:x,y0:y,z0:z,to:a,R0:R,hole:f.f===6,x,y,z,D,R,vx:o.vx,vy:0,vz:o.vz,qx:o.qx,qy:o.qy,qz:o.qz,qw:o.qw,ix:0,iz:0,ground:false,stuck:o.stuck.slice(-14),alive:true,spd:0,face:o.face,squash:0,flow:0,prot:0,slow:0,dashT:0,trail:null,char:o.char,cap:o.cap});
    this.shock(x,z,2.2+D*2.6,c,e,.5);V.part(x,y,z,0,0,0,D*3,.4,'#ffffff',2,0);const k=f.f,B=(n,sp,s,cols,life,kind,g)=>V.burst(x,y,z,n,sp,s,cols,life,kind,g);
    if(k===0)B(24,4+D*1.4,.14*D+.1,[o.cap.a,o.cap.b,'#ffffff'],.8,0,.8);
    else if(k===1)B(60,6+D*1.9,.13*D+.10,['#ffc928','#ff5f6d','#2fe0b0','#4f8bff','#c05bff'],1.3,10,.6);
    else if(k===2)B(34,3+D*1.1,.22*D+.12,[c,e,'#ff8fb5'],1.3,3,-.08);
    else if(k===3){for(let i=0;i<3;i++)setTimeout(()=>{const a_=i*2.1,q=D*1.2,X=x+Math.cos(a_)*q,Z=z+Math.sin(a_)*q,Y=y+D*(1.1+.5*i);for(let j=0;j<34;j++){const t=j*2.39996,h=1-2*(j+.5)/34,r=Math.sqrt(1-h*h),s=4+D*1.5;V.part(X,Y,Z,Math.cos(t)*r*s,h*s,Math.sin(t)*r*s,.12*D+.09,.95,[c,e,'#ff5f9d'][i],1,.25)}V.part(X,Y,Z,0,0,0,D*1.6,.3,'#ffffff',0,0)},i*130)}
    else if(k===4){const m=this.bo;this.bt=.42;m.position.set(x,y-R,z);m.scale.set(D*2.2+2,D*9+12,1);m.material.uniforms.uA.value.copy(cs(c));m.material.uniforms.uB.value.copy(cs(e));B(30,7+D*1.6,.14*D+.1,['#ffffff',c,'#ffe94a'],.6,6,.8);this.shock(x,z,4+D*4,c,'#ffffff',.55)}
    else if(k===5)B(46,6+D*1.5,.16*D+.12,['#ffc928','#ffe27a','#f0a800'],1.5,12,1);
    else if(k===6){for(let i=0;i<40;i++){const t=Math.random()*6.283,q=D*(1.2+Math.random()*1.4);V.part(x+Math.cos(t)*q,y+(Math.random()-.5)*D,z+Math.sin(t)*q,-Math.cos(t)*q*2.4-Math.sin(t)*q,0,-Math.sin(t)*q*2.4+Math.cos(t)*q,.12*D+.08,.5,i%2?c:e,0,0)}setTimeout(()=>{V.burst(a.x,a.y,a.z,30,8+D,.14*D+.1,[c,e,'#ffffff'],.6,1,.2)},520)}
    else if(k===7)B(26,7+D*1.5,.26*D+.12,[c,e,'#ffffff'],.75,1,.5)}
  // after all balls: shock rings, ghosts, lightning, screen edges
  end(dt,me,st){const V=this.v;for(let i=this.sk.length-1;i>=0;i--){const s=this.sk[i];s.t+=dt;const u=s.t/s.T;if(u>=1){this.sk.splice(i,1);continue}this.floor().put(9,s.x,s.z,s.r,s.a,s.b,1-Math.pow(1-u,2.2),.06,s.y)}
    for(let i=this.n;i<this.sh.length;i++)this.sh[i].m.visible=false;for(let i=this.m;i<this.fl.length;i++)this.fl[i].m.visible=false;for(let i=this.q;i<this.rg.length;i++)this.rg[i].visible=false;
    if(this.bt>0){this.bt-=dt;const m=this.bo;m.visible=true;m.rotation.y=Math.atan2(V.cam.position.x-m.position.x,V.cam.position.z-m.position.z);m.material.uniforms.uK.value=Math.min(1,this.bt*4)}else this.bo.visible=false;
    // edges
    const u=this.ed.material.uniforms,w=!me||!me.alive?0:me.pow?PN[me.pow]:me.dashT>0?7:me.slow>0?5:0;let k=w?(w===7?.8:1):0;if(me&&!w&&st&&!V.calm){const s=(me.spd||0)/(5.6*Math.pow(me.D,.42));if(s>1.18){k=Math.min(.5,(s-1.18)*1.6);this.ep=7}}if(w&&w!==this.ep){this.ep=w;this.ek=.2}this.ek=(this.ek||0)+(k-(this.ek||0))*Math.min(1,dt*(k?10:5));
    if(this.ek>.02&&this.ep){const q=this.ep===7?[me&&me.trail&&me.trail.cb||'#ffffff','#ffffff']:Object.values(PCOL)[this.ep-1];this.ed.visible=true;u.uP.value=this.ep;u.uA.value.copy(cs(q[0]));u.uB.value.copy(cs(q[1]));u.uK.value=this.ek*(V.calm?.6:1);u.uW.value=V.cam.aspect}else this.ed.visible=false}
  ghosts(dt){for(let i=this.gh.length-1;i>=0;i--){const g=this.gh[i];g.t+=dt;const u=g.t/g.T;if(u>=1){this.gh.splice(i,1);if(g.to)g.to.gulp=1;continue}const e=g.hole?Math.pow(u,2.5):u*u,t=g.to,an=g.hole?u*u*7:0,dx=g.x0-t.x,dz=g.z0-t.z,c=Math.cos(an),s=Math.sin(an),q=1-e;g.x=t.x+(dx*c-dz*s)*q;g.z=t.z+(dx*s+dz*c)*q;g.y=g.y0+(t.y-g.y0)*e+Math.sin(u*3.14)*g.R0*.4;g.R=g.vr=Math.max(.02,g.R0*(1-.92*Math.pow(u,1.6)));g.vv=0;g.D=g.R*2;const a=dt*9*(1+u*2);g.qx=g.qx*Math.cos(a/2)+g.qw*Math.sin(a/2);const l=1/Math.hypot(g.qx,g.qy,g.qz,g.qw);g.qx*=l;g.qy*=l;g.qz*=l;g.qw*=l;if(g.hole)this.shell().put(20,t.x,t.y,t.z,(t.vr||t.R)*(.55+.35*Math.sin(u*3.14)),cs('#7a2bff'),cs('#ff8a3d'),Math.min(1,u*5,(1-u)*5+.2))}return this.gh}
}
export {AURAS,BITES};
