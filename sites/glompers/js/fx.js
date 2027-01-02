// Materials, reflections, water, sky, glass, grass and the final colour pass.
// Every surface gets a real material: how rough it is, how much it mirrors the town around it, and its own fine relief.
import * as THREE from 'three';
export const uni={uHole:{value:new THREE.Vector4(0,0,-1,0)},uT:{value:0},uEnv:{value:null},uBall:{value:new THREE.Vector4(0,-99,0,1)}};
const SS='float ss(float a,float b,float x){float t=clamp((x-a)/(b-a),0.,1.);return t*t*(3.-2.*t);}\n';
const NOISE=SS+`float h1(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float n2(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
vec3 relief(vec3 n,float h){vec3 p=-vViewPosition,sx=dFdx(p),sy=dFdy(p),r1=cross(sy,n),r2=cross(n,sx);float d=dot(sx,r1);vec3 g=sign(d)*(dFdx(h)*r1+dFdy(h)*r2);vec3 o=abs(d)*n-g*.9;float l=dot(o,o);return l>1e-20&&l<1e20?o*inversesqrt(l):n;}`;
// light that bounces off a surface: the sun as a highlight and the town as a reflection
const SPEC=`vec3 shine(vec3 N,vec3 V,float R,float F0,float metal,vec3 base,float occ,vec3 L,vec3 sun){float nv=clamp(dot(N,V),0.,1.);float fr=F0+(1.-F0)*(1.-R*.85)*pow(1.-nv,5.);vec3 tint=mix(vec3(1.),base*1.4,metal);vec3 o=vec3(0.);
 vec3 H=normalize(L+V);float a=max(R*R,.012),nh=clamp(dot(N,H),0.,1.),nl=clamp(dot(N,L),0.,1.),d=nh*nh*(a*a-1.)+1.;o+=sun*tint*min(a*a/(d*d),42.)*nl*mix(F0,1.,.02)*.095;
 #if FX>0
 vec3 W=inverseTransformDirection(reflect(-V,N),viewMatrix);o+=textureLod(uEnv,W,R*6.5).rgb*fr*tint*occ;
 #endif
 return clamp(o,0.,9.);}`;
const LIMB=`uniform float uT;attribute vec4 aL;attribute vec4 aFx;varying vec2 vFx;varying vec3 vO,vON;varying float vAo;flat varying float vC;
vec3 rx(vec3 p,vec3 o,float a){p-=o;float c=cos(a),s=sin(a);return vec3(p.x,c*p.y-s*p.z,s*p.y+c*p.z)+o;}
vec3 rz(vec3 p,vec3 o,float a){p-=o;float c=cos(a),s=sin(a);return vec3(c*p.x-s*p.y,s*p.x+c*p.y,p.z)+o;}
vec3 limb(vec3 p){float m=aFx.z,ph=aFx.y,l=aL.w;if(m<.5)return p;float s=sin(ph);
 if(l>1.5&&l<3.5){float d=l<2.5?1.:-1.;return rx(p,aL.xyz,m<2.5?s*d*.8:m<3.5?sin(ph*1.7+l)*.75:0.);}
 if(l>3.5&&l<5.5){float d=l<4.5?1.:-1.;if(m<1.5)return rx(rz(p,aL.xyz,-d*1.15),aL.xyz,-s*d*.8);if(m<3.5)return rz(p,aL.xyz,d*(1.15+sin(ph*2.+l)*.4));if(m<4.5||d>0.)return rz(p,aL.xyz,-d*(1.15+sin(ph*.5)*.05));return rz(p,aL.xyz,-(1.25+sin(ph*2.)*.45));}
 if(l>5.5)return rz(p,aL.xyz,sin(ph*.5)*.07);return p;}`;
export function objMat(fx){const m=new THREE.MeshLambertMaterial({vertexColors:true});m.defines={FX:fx};m.onBeforeCompile=s=>{Object.assign(s.uniforms,uni);
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\n'+LIMB).replace('#include <begin_vertex>','vec3 transformed=limb(position);{float cl_=floor(floor(color.a*255.+.5)/16.);if(cl_>4.5&&cl_<5.5&&(aFx.w<.5)){vec3 q_=instanceMatrix[3].xyz;float h_=position.y,w_=uT*1.5+q_.x*.31+q_.z*.23;transformed.x+=(sin(w_+h_*.5)*.030+sin(w_*2.7+position.z*2.1+h_)*.014)*h_;transformed.z+=(cos(w_*.83+h_*.4)*.022+sin(w_*3.1+position.x*2.3)*.012)*h_;}}vFx=aFx.xw;vO=position;vON=normal;').replace('#include <color_vertex>','float k_=floor(color.a*255.+.5);vC=floor(k_/16.);vAo=(k_-vC*16.)/15.;vAo=vC>3.5&&vC<4.5?mix(.66,1.,vAo):mix(.30,1.,vAo);vColor=vec4(pow(color.rgb,vec3(2.2)),1.);');
  s.fragmentShader=s.fragmentShader.replace('#include <common>',`#include <common>
varying vec2 vFx;varying vec3 vO,vON;varying float vAo;flat varying float vC;uniform vec4 uHole;uniform float uT;uniform samplerCube uEnv;`)
  .replace('void main() {',NOISE+SPEC+`
void main() {`).replace('#include <clipping_planes_fragment>',`
vec3 vp=-vViewPosition;if(uHole.w>0.&&vp.z>uHole.z+uHole.w*.1){vec2 q=vp.xy*(uHole.z/vp.z)-uHole.xy;float d=length(q)/uHole.w,nr=vp.z/uHole.z,lim=vFx.y>1.5?.74:vFx.y>.5?-1.:1.5;
 if(d<lim||vFx.y<.5&&nr<.58){float a=min(d<lim?ss(lim*.55,lim,d):1.,vFx.y<.5?ss(.44,.58,nr):1.);float n=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));if(n>=a)discard;}}
float mR=.42,mF=.045,mM=0.,hB=0.;`)
  .replace('#include <color_fragment>',`#include <color_fragment>
{vec3 a=abs(vON);vec2 u=a.y>max(a.x,a.z)?vO.zx:a.x>a.z?vO.zy:vO.xy;float w=length(fwidth(u))+1e-5;
 #define FADE(f) clamp(1.3-w*(f)*1.1,0.,1.)
 vec3 b=diffuseColor.rgb;
 if(vC<.5){mR=.36;mF=.05;}
 else if(vC<1.5){mR=.62;mF=.04;
  #if FX>1
  float q=n2(vec2(u.x*6.,u.y*1.1)+3.)*6.;float g=n2(vec2(u.x*55.+q,u.y*3.5)),r=.5+.5*sin(u.x*38.+q*2.2);g=mix(.5,g*.65+r*.35,FADE(26.));b*=.86+.28*g;hB=g*.0035;
  #endif
 }
 else if(vC<2.5){mR=.14;mF=.085;}
 else if(vC<3.5){mR=.045;mF=.22;b*=.62;}
 else if(vC<4.5){mR=.84;mF=.03;b=pow(mix(b,vec3(dot(b,vec3(.3,.5,.2))),.10),vec3(.80));
  #if FX>1
  float g=n2(u*16.)*.6+n2(u*41.)*.4;b*=.965+.07*n2(u*.9);hB=g*.006*FADE(28.);
  #endif
 }
 else if(vC<5.5){mR=.58;mF=.035;
  #if FX>1
  float g=n2(u*7.)*.55+n2(u*17.)*.45;g=mix(.5,g,FADE(12.));b*=.91+.18*g;hB=g*.030;
  #endif
 }
 else if(vC<6.5){mR=.78;mF=.035;
  #if FX>1
  float g=n2(u*70.);b*=1.+(g-.5)*.12*FADE(60.);hB=g*.0016*FADE(60.);
  #endif
 }
 else if(vC<7.5){mR=.66;mF=.04;}
 else if(vC<8.5){mR=.27;mF=.42;mM=.75;
  #if FX>1
  float g=n2(vec2(u.x*3.,u.y*120.));mR+=.14*(g-.5)*FADE(90.);b*=1.+(g-.5)*.07*FADE(90.);
  #endif
 }
 else{mR=.56;mF=.036;}
 diffuseColor.rgb=b;}`)
  .replace('#include <normal_fragment_maps>',`#include <normal_fragment_maps>
 #if FX>1
 if(hB>0.)normal=relief(normal,hB);
 #endif`)
  .replace('#include <fog_fragment>','if(vFx.y<.5||vFx.y>1.5){\n#include <fog_fragment>\n}')
  .replace('#include <emissivemap_fragment>',`float rim=1.-abs(dot(normal,normalize(vViewPosition)));totalEmissiveRadiance+=diffuseColor.rgb*(vFx.y>.5&&vFx.y<1.5?.22:.0)+vFx.x*(vec3(1.,.93,.70)*pow(rim,2.5)*(.42+.3*sin(uT*5.))+diffuseColor.rgb*.10);`)
  .replace('#include <aomap_fragment>',`float ao=vAo;reflectedLight.indirectDiffuse*=ao*(1.-.5*mM);reflectedLight.directDiffuse*=mix(.45,1.,ao)*(1.-.5*mM);
 if(vC>4.5&&vC<5.5)reflectedLight.directDiffuse+=diffuseColor.rgb*pow(clamp(dot(-normalize(vViewPosition),directLight.direction),0.,1.),3.)*directLight.color*.10; // sunlight through leaves
 totalEmissiveRadiance+=shine(normal,normalize(vViewPosition),mR,mF,mM,diffuseColor.rgb,ao,directLight.direction,directLight.color);`)};return m}

// ---------- ground: calculated patterns with their own relief, roughness and puddles
const GP=`varying vec3 vW;uniform float uT;uniform samplerCube uEnv;float gR,gF,gH;
float cst(vec2 p){vec2 q=abs(p)-74.;return length(max(q,0.))+min(max(q.x,q.y),0.)-30.;}
float joint(vec2 t,float e){vec2 d=.5-abs(t-.5);return ss(0.,e,min(d.x,d.y));}
vec3 ground(vec2 p){vec2 a=abs(p);float w=fwidth(p.x)+fwidth(p.y)+1e-4,nr=clamp(1.-w*9.,0.,1.),md=clamp(1.-w*1.6,0.,1.);float m=max(a.x,a.y),cd=cst(p);
 #define E(x) ss(w,-w,x)
 gR=.9;gF=.03;gH=0.;
 float n1=n2(p*.35),nb=n2(p*1.7),n3=n2(p*9.),n4=n2(p*31.);
 float bx=a.x<36.?0.:sign(p.x),bz=a.y<36.?0.:sign(p.y);
 vec3 gr=mix(vec3(.36,.66,.24),vec3(.50,.77,.30),n1);gr*=1.+.06*(step(.5,fract(p.x/5.2))-.5);gr*=1.+(n3-.5)*.16*nr+(nb-.5)*.10*md+(n4-.5)*.14*nr;float hg=(n3*.05+n4*.03)*nr;
 float rp=sin(p.x*2.+sin(p.y*.7)*3.)*.5+.5;vec3 sd=vec3(.98,.84,.60)*(1.+(nb-.5)*.06+(n4-.5)*.12*nr)*(.965+.05*rp);
 vec3 c=gr;gH=hg;
 if(bx==0.&&bz==0.){vec2 t=p/1.5,f=fract(t);float ck=mod(floor(t.x)+floor(t.y),2.),v=h1(floor(t));c=mix(vec3(.98,.90,.79),vec3(.93,.80,.68),ck)*(.95+.09*v);float j=joint(f,.022+w*.4);c*=mix(.74,1.,j);gH=j*.012*md;gR=.30+.16*v+.12*nb;gF=.075;float r=length(p);float rg=E(abs(r-10.8)-.5);c=mix(c,vec3(.93,.42,.35)*(.92+.1*v),rg);c=mix(c,vec3(.93,.42,.35),E(abs(r-26.)-.35));c=mix(c,vec3(.18,.62,.68)*(.92+.1*v),E(abs(r-12.1)-.28));}
 else if(bx==0.&&bz>0.){c=vec3(.71,.69,.83)*(1.+(nb-.5)*.07+(n4-.5)*.06*nr);gR=.42+.2*n1;gF=.055;vec2 q=p-vec2(-14.,64.);float r=length(q);c=mix(c,vec3(.94,.38,.47),E(abs(r-11.3)-.45));c=mix(c,vec3(.38,.60,.80)*(.90+.14*nb+.08*n1),E(r-10.8)*.85);vec2 k=p-vec2(17.,68.);c=mix(c,vec3(.98,.73,.22),E(length(k)-8.)*.9);vec2 s=fract(p/6.);float j=joint(s,.006+w*.1);c*=mix(.8,1.,j);gH=j*.01*md+n3*.002*nr;}
 else if(bx>0.&&bz==0.){vec2 t=p/vec2(2.4,1.2)+vec2(.5*mod(floor(p.y/1.2),2.),0.),f=fract(t);float v=h1(floor(t));c=mix(vec3(.76,.76,.83),vec3(.87,.85,.88),v);float j=joint(f,.02+w*.3);c*=mix(.72,1.,j);gH=j*.01*md;gR=.34+.25*v;gF=.065;}
 else if(bx>0.&&bz>0.){c=vec3(.66,.69,.74)*(1.+(n1-.5)*.16+(nb-.5)*.08+(n4-.5)*.10*nr);gR=.6;gF=.045;gH=n3*.004*nr;vec2 s=fract(p/9.5+.5)-.5;c=mix(c,vec3(.98,.74,.14),E(abs(s.x*9.5)-.13)*.85*step(52.,p.y));float hz=step(.5,fract((p.x+p.y)*.5));c=mix(c,mix(vec3(.16,.16,.20),vec3(.98,.72,.12),hz),E(abs(m-80.)-.6));}
 else if(bx<0.&&bz>0.){c=sd;gR=.8;gH=rp*.03*md+n4*.01*nr;}
 else if(bx<0.&&bz<0.){c=mix(gr,vec3(.72,.70,.28)*(1.+(n4-.5)*.2*nr),.42);float f=E(max(abs(p.x+72.)-7.,abs(p.y+51.)-5.2));float fu=ss(-.3,.3,sin(p.y*3.927));vec3 so=mix(vec3(.50,.32,.20),vec3(.38,.23,.14),fu)*(1.+(n3-.5)*.25*nr);c=mix(c,so,f);gH=mix(gH,fu*-.08*md+n3*.04*nr,f);}
 else if(bx>0.&&bz<0.){float k=ss(.5,.78,n1);c=mix(gr*.84,vec3(.50,.43,.26)*(1.+(n3-.5)*.3*nr),k*.8);}
 else if(bx<0.&&bz==0.){float path=E(min(abs(abs(p.y)-12.)-1.5,abs(p.x+62.)-1.3));vec2 t=p/.8;float j=joint(fract(t),.05+w),v=h1(floor(t));vec3 pc=vec3(.86,.77,.66)*(.9+.16*v)*mix(.72,1.,j);c=mix(c,pc,path);gH=mix(gH,j*.02*md,path);gR=mix(gR,.6,path);}
 else if(bx==0.&&bz<0.){float path=min(abs(length(p-vec2(4.,-62.))-16.5)-1.1,max(abs(p.x-4.)-1.1,-p.y-46.));path=min(path,max(abs(p.x-4.)-1.1,p.y+77.));float e=E(path);c=mix(c,vec3(.88,.75,.56)*(1.+(n4-.5)*.18*nr+(n3-.5)*.1*nr),e);gH=mix(gH,n4*.012*nr,e);}
 float rd=min(abs(a.x-36.),abs(a.y-36.));rd=m>91.?99.:rd;float rg=abs(m-87.);float ro=min(rd,rg+.5);float on=step(m,92.);
 float sw=E(ro-6.6)*on;vec2 st=p/1.1;float sj=joint(fract(st),.03+w*.5),sv=h1(floor(st));vec3 pv=vec3(.86,.82,.77)*(.93+.11*sv)*mix(.75,1.,sj);c=mix(c,pv,sw);gH=mix(gH,sj*.01*md,sw);gR=mix(gR,.58,sw);gF=mix(gF,.045,sw);
 float cu=E(abs(ro-4.65)-.17)*on;c=mix(c,vec3(.96,.93,.88),cu);
 float rr=E(ro-4.5)*on;vec3 as=vec3(.39,.39,.44)*(1.+(nb-.5)*.10+(n4-.5)*.28*nr+(n1-.5)*.14);c=mix(c,as,rr);gH=mix(gH,n4*.006*nr,rr);gR=mix(gR,.72,rr);gF=mix(gF,.045,rr);
 float inter=max(abs(a.x-36.),abs(a.y-36.));float al=abs(a.x-36.)<abs(a.y-36.)?p.y:p.x;float ln=0.;
 if(m<82.&&inter>6.5)ln=E(rd-.11)*step(.45,fract(al/3.));
 if(m<82.){float cw=E(abs(inter-7.6)-1.)*E(rd-4.1);float cr=abs(a.x-36.)<abs(a.y-36.)?p.x:p.y;ln=max(ln,cw*step(.5,fract(cr/1.1)));}
 if(m>82.)ln=max(ln,E(rg-.12)*step(.45,fract((a.x>a.y?p.y:p.x)/3.))*on);
 c=mix(c,vec3(.97,.93,.80),ln*(.82+.18*n3));gR=mix(gR,.5,ln);
 // puddles and damp patches after the rain
 float pu=n2(p*.13+7.)*.65+n2(p*.45)*.28+nb*.07;float dry=max(rr,max(step(.5,float(bx>0.&&bz>0.)),step(.5,float(bx==0.&&bz>0.))*.0)*(1.-sw));float damp=ss(.66,.74,pu)*dry,pud=ss(.725,.742,pu)*dry;c*=1.-.26*damp;gR=mix(gR,.28,damp*.7);gR=mix(gR,.03,pud);gF=mix(gF,.13,pud);gH*=1.-pud;
 float s1=ss(-11.5,-10.8,cd+sin(p.x*.3)*.6+sin(p.y*.37)*.6);c=mix(c,sd,s1);gH=mix(gH,rp*.03*md+n4*.01*nr,s1);gR=mix(gR,.82,s1);gF=mix(gF,.03,s1);float wet=ss(-2.6,-.2,cd+sin(p.x*.5+p.y*.4+uT*.7)*.5);c*=1.-.38*wet;gR=mix(gR,.16,wet);gF=mix(gF,.10,wet);
 return pow(clamp(c,0.,1.),vec3(2.2));}`;
export function groundMat(fx){const m=new THREE.MeshLambertMaterial();m.defines={FX:fx};m.onBeforeCompile=s=>{s.uniforms.uT=uni.uT;s.uniforms.uEnv=uni.uEnv;s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nvarying vec3 vW;').replace('#include <begin_vertex>','#include <begin_vertex>\nvW=position;');
  s.fragmentShader=s.fragmentShader.replace('void main() {',NOISE+GP+SPEC+'\nvoid main() {').replace('#include <color_fragment>','diffuseColor.rgb=ground(vW.xz);').replace('#include <normal_fragment_maps>','#include <normal_fragment_maps>\n #if FX>1\n normal=relief(normal,gH);\n #endif')
  .replace('#include <aomap_fragment>','totalEmissiveRadiance+=shine(normal,normalize(vViewPosition),gR,gF,0.,diffuseColor.rgb,1.,directLight.direction,directLight.color);')};return m}

// ---------- shared output for the hand-written shaders
const OUT=`\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n`,lin=SS+'vec3 L3(vec3 c){return pow(max(c,vec3(0.)),vec3(2.2));}';
export const skyMat=()=>new THREE.ShaderMaterial({uniforms:{uT:uni.uT},side:THREE.BackSide,depthWrite:false,fog:false,vertexShader:'varying vec3 v;void main(){v=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:lin+`varying vec3 v;uniform float uT;float h1(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}float n2(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
float fb(vec2 p){return n2(p)*.5+n2(p*2.1+3.)*.27+n2(p*4.3+9.)*.15+n2(p*8.9)*.08;}
void main(){vec3 d=normalize(v);float y=d.y;vec3 c=mix(vec3(.74,.90,.98),vec3(.36,.69,.97),ss(0.,.35,y));c=mix(c,vec3(.17,.47,.90),ss(.25,1.,y));c=mix(c,vec3(1.,.93,.80),exp(-abs(y)*13.)*.62);float s=max(dot(d,normalize(vec3(-.5,.88,.44))),0.);if(y>.015){vec2 q=d.xz/(y+.16)*1.25+uT*.006;float f=fb(q),f2=fb(q+vec2(-.14,.12));float k=ss(.50,.68,f)*ss(.015,.13,y);vec3 cl=mix(vec3(1.,.99,.97),vec3(.78,.86,.95),clamp((f2-.44)*2.6,0.,1.)*.8);c=mix(c,cl,k*.93);}c=L3(c);c+=vec3(1.,.86,.6)*pow(s,1400.)*14.+vec3(1.,.82,.55)*pow(s,26.)*.22+vec3(1.,.8,.5)*pow(s,5.)*.05;gl_FragColor=vec4(c,1.);`+OUT+'}'});
export const waterMat=()=>new THREE.ShaderMaterial({uniforms:{uT:uni.uT,uEnv:uni.uEnv},vertexShader:'varying vec3 w;varying float d;void main(){vec4 q=modelMatrix*vec4(position,1.);w=q.xyz;q=viewMatrix*q;d=-q.z;gl_Position=projectionMatrix*q;}',fragmentShader:lin+`varying vec3 w;varying float d;uniform float uT;uniform samplerCube uEnv;float cst(vec2 p){vec2 q=abs(p)-74.;return length(max(q,0.))+min(max(q.x,q.y),0.)-30.;}
vec2 wv(vec2 p,vec2 k,float s,float a){float f=dot(p,k)+uT*s;return k*cos(f)*a;}
void main(){vec2 p=w.xz;float c=cst(p);if(c<-7.)discard;float fa=clamp(1.-d/160.,0.,1.);vec2 g=wv(p,vec2(.5,.3),1.1,.05)+wv(p,vec2(-.34,.62),.9,.05)+wv(p,vec2(1.3,-.8),1.9,.022)*fa+wv(p,vec2(-1.9,-1.5),2.3,.014)*fa+wv(p,vec2(3.1,2.2),3.1,.007)*fa;g*=.12+.88*fa*fa;vec3 N=normalize(vec3(-g.x,1.,-g.y)),V=normalize(cameraPosition-w);float nv=max(dot(N,V),0.),fr=.03+.97*pow(1.-nv,5.);
 vec3 k=mix(vec3(.33,.84,.80),vec3(.05,.45,.72),ss(0.,20.,c));k=mix(k,vec3(.03,.30,.58),ss(20.,90.,c));k=L3(k)*(.85+.35*(g.x+g.y)*6.);vec3 R=reflect(-V,N);R.y=abs(R.y);vec3 sky=textureLod(uEnv,R,1.5).rgb;vec3 o=mix(k,sky,fr*.85);vec3 S=normalize(vec3(-.5,.88,.44));o+=vec3(1.,.9,.7)*pow(max(dot(reflect(-V,N),S),0.),260.)*3.;
 float q=sin(p.x*.5+uT*1.1+sin(p.y*.33+uT*.6)*1.6)*sin(p.y*.45-uT*.8);float f=ss(.55,.95,sin(c*1.15-uT*1.5+q*.9))*ss(9.,0.,c);f=max(f,ss(1.6,.5,c+q*.45));o=mix(o,vec3(.95),f*.8);o=mix(o,L3(vec3(.78,.91,.98)),ss(120.,340.,d)*.92);gl_FragColor=vec4(o,1.);`+OUT+'}'});
// ---------- the capsule: clear plastic that mirrors the town
const CV=`varying vec3 vN,vP,vL;void main(){vL=position;vec4 w=modelViewMatrix*vec4(position,1.);vP=w.xyz;vN=normalMatrix*normal;gl_Position=projectionMatrix*w;}`;
const CF=`precision highp float;varying vec3 vN,vP,vL;uniform vec3 uA,uB;uniform float uP,uT,uBack,uPr,uFr;uniform samplerCube uEnv;`+lin+`
float h(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
float vn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y),mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z);}
void main(){vec3 N=normalize(vN),W=normalize(-vP);if(uBack>.5)N=-N;float nv=abs(dot(N,W)),f=1.-nv;vec3 L=normalize(vL);float y=L.y,ang=atan(L.z,L.x);
 float lower=ss(.015,-.015,y);vec3 c=mix(uB,uA,lower);float a=mix(.04,.22,lower),rough=.02,mt=0.;
 if(uP>.5&&uP<1.5){float r=ss(.03,.0,abs(fract(y*3.)-.5)-.18);c=mix(c,uA,r);a=max(a,r*.4);}
 else if(uP<2.5&&uP>1.5){float s=ss(-.15,.15,sin(ang*9.+sin(y*14.)*.5));c=lower>.5?mix(uA*.55,uA*1.25,s):uB;a=lower>.5?.5:.18;}
 else if(uP<3.5&&uP>2.5){float s=ss(-.08,.08,sin(y*15.));c=mix(uA,uB,s);a=mix(.16,.58,s*lower)+.04;}
 else if(uP<4.5&&uP>3.5){float w=vn(L*5.+vec3(0,-uT*.7,uT*.3));c=mix(uA,uB,ss(.55,.75,w));a=.16+.3*ss(.5,.8,w);}
 else if(uP<5.5&&uP>4.5){vec2 g=vec2(ang*12./3.1416,asin(y)*9.);vec2 id=floor(g);float k=h(vec3(id,1.));float e=ss(.08,.16,min(fract(g.x),fract(g.y)));c=mix(uA,uB,k);float on=step(.62,fract(k*7.+uT*.25));a=(.12+.55*on)*e+.08;mt=on*e;rough=.05;}
 else if(uP<6.5&&uP>5.5){float w=vn(L*4.2+vec3(uT*.25))*.65+vn(L*9.-vec3(uT*.4))*.35;float k=ss(.5,.62,w);c=mix(vec3(.16,.03,.04),mix(uA,uB,ss(.6,.75,w))*1.3,k);a=mix(.30,.72,k);}
 else if(uP<7.5&&uP>6.5){c=mix(uA,uB,.35);a=mix(.18,.72,lower);mt=lower;rough=.14;}
 else if(uP>7.5){float w=vn(L*3.+vec3(uT*.12,0,uT*.08));c=mix(vec3(.07,.03,.30),mix(uA,uB,w),w*1.1);float st=step(.985,h(floor(L*26.)+7.));c+=st*(.6+.4*sin(uT*6.+L.x*40.));a=.30+.3*w+st*.5;}
 float seam=ss(.055,.04,abs(y));c=mix(c,mix(uA,vec3(1.),.35),seam);a=mix(a,.82,seam);float groove=ss(.014,.0,abs(y));c*=1.-.45*groove;float lip=ss(.02,.0,abs(abs(y)-.05));c+=lip*.10;
 c=L3(clamp(c,0.,1.6));vec3 R=reflect(-W,N);vec3 Rw=normalize((vec4(R,0.)*viewMatrix).xyz);
 vec3 env=textureLod(uEnv,Rw,rough*8.).rgb;float fr=.045+.955*pow(f,4.2);fr=mix(fr,.75,mt);vec3 ec=env*mix(vec3(1.),c*1.5,mt);
 vec3 S=normalize((viewMatrix*vec4(-.5,.88,.44,0.)).xyz);float sp=pow(max(dot(R,S),0.),420.)*7.+pow(max(dot(R,S),0.),40.)*.25;
 float shade=.62+.38*clamp(dot(N,S)*.5+.6,0.,1.);c*=shade;
 if(uBack>.5){a*=.7;fr*=.35;sp*=.35;}
 float A=clamp(a+fr*(1.-a)+min(sp,1.)*.8,0.,1.);vec3 o=(c*a*(1.-fr)+ec*fr+vec3(1.,.95,.85)*sp)/max(A,.001);
 o=mix(o,L3(vec3(.55,.9,1.)),uFr*.6);A=min(1.,A+uFr*.25);if(uPr>0.)A*=.6+.35*sin(uT*16.);
 gl_FragColor=vec4(o,A);`+OUT+'}';
export const capMat=back=>new THREE.ShaderMaterial({uniforms:{uA:{value:new THREE.Color()},uB:{value:new THREE.Color()},uP:{value:0},uT:uni.uT,uEnv:uni.uEnv,uBack:{value:back},uPr:{value:0},uFr:{value:0}},vertexShader:CV,fragmentShader:CF,transparent:true,depthWrite:false,side:back?THREE.BackSide:THREE.FrontSide});
export const blobMat=()=>new THREE.ShaderMaterial({transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-4,vertexShader:'attribute float aA;varying vec2 u;varying float a;void main(){u=uv*2.-1.;a=aA;gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);}',fragmentShader:SS+'varying vec2 u;varying float a;void main(){float d=dot(u,u);float k=ss(1.,.1,d);gl_FragColor=vec4(.012,.010,.035,k*k*a);'+OUT+'}'});
export const partMat=()=>new THREE.ShaderMaterial({transparent:true,depthWrite:false,uniforms:{uH:{value:800}},vertexShader:'attribute vec4 aC;attribute vec2 aS;varying vec4 c;varying float k;uniform float uH;void main(){c=aC;k=aS.y;vec4 w=modelViewMatrix*vec4(position,1.);gl_PointSize=min(aS.x*uH/-w.z,190.);gl_Position=projectionMatrix*w;}',fragmentShader:lin+'varying vec4 c;varying float k;void main(){vec2 u=gl_PointCoord*2.-1.;float a;if(k<.5)a=ss(1.,.25,length(u));else if(k<1.5){vec2 q=abs(u);a=ss(.95,.75,pow(q.x,.55)+pow(q.y,.55));}else a=ss(.0,.05,1.-length(u))*ss(.74,.9,length(u))*.6;gl_FragColor=vec4(L3(c.rgb)*(k>.5&&k<1.5?1.8:1.),c.a*a);'+OUT+'}'});
export const trailMat=()=>new THREE.ShaderMaterial({transparent:true,depthWrite:false,side:THREE.DoubleSide,polygonOffset:true,polygonOffsetFactor:-3,polygonOffsetUnits:-6,vertexShader:'attribute vec4 aC;attribute float aE;varying vec4 c;varying float e;void main(){c=aC;e=aE;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:lin+'varying vec4 c;varying float e;void main(){float k=1.-abs(e);gl_FragColor=vec4(L3(c.rgb)*1.15,c.a*ss(0.,.5,k));'+OUT+'}'});

// ---------- grass blades around the ball: they sway in the wind and bend away when you roll through
export class Grass{constructor(scene,n){const P=[],C=[],I=[];for(let b=0;b<6;b++){const a=b*2.4,r=.10+.13*((b*37%10)/10),x=Math.cos(a)*r,z=Math.sin(a)*r,t=b*1.9,w=.032,h=.62+.38*((b*53%10)/10),lx=Math.cos(a+.6)*.16,lz=Math.sin(a+.6)*.16,o=P.length/3;const dx=Math.cos(t)*w,dz=Math.sin(t)*w;P.push(x-dx,0,z-dz,x+dx,0,z+dz,x-dx*.6+lx*.35,h*.55,z-dz*.6+lz*.35,x+dx*.6+lx*.35,h*.55,z+dz*.6+lz*.35,x+lx,h,z+lz);I.push(o,o+1,o+2,o+1,o+3,o+2,o+2,o+3,o+4)}
    const g=new THREE.InstancedBufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(new Float32Array(P),3));g.setIndex(I);this.n=n;this.a=new THREE.InstancedBufferAttribute(new Float32Array(n*4),4);this.a.setUsage(35048);g.setAttribute('aG',this.a);g.instanceCount=n;
    const m=new THREE.ShaderMaterial({side:THREE.DoubleSide,uniforms:{...THREE.UniformsUtils.clone(THREE.UniformsLib.fog),uT:uni.uT,uBall:uni.uBall,uC:{value:new THREE.Vector4()}},fog:true,vertexShader:SS+`attribute vec4 aG;uniform float uT;uniform vec4 uBall,uC;varying float y;varying float v;
#include <fog_pars_vertex>
void main(){float s=aG.w;vec3 p=position;float an=aG.x*7.3+aG.z*3.1;float c=cos(an),q=sin(an);p.xz=mat2(c,q,-q,c)*p.xz;y=p.y;float d0=length(aG.xz-uC.xz);s*=ss(uC.w,uC.w*.72,d0);p*=vec3(s*1.15,s,s*1.15);vec3 w=aG.xyz+p;float k=y*y*s;w.x+=sin(uT*1.9+aG.x*.55+aG.z*.35)*.16*k+sin(uT*4.3+aG.z*1.7)*.05*k;w.z+=cos(uT*1.6+aG.z*.5)*.10*k;vec3 e=w-uBall.xyz;float l=length(e.xz)/(uBall.w*1.25);if(l<1.){vec2 o=normalize(e.xz+1e-4);w.xz+=o*(1.-l)*.9*s*y;w.y-=(1.-l)*.75*s*y;}v=fract(an*3.7);vec4 mvPosition=viewMatrix*vec4(w,1.);gl_Position=projectionMatrix*mvPosition;
#include <fog_vertex>
}`,fragmentShader:lin+`varying float y;varying float v;
#include <fog_pars_fragment>
void main(){vec3 c=mix(vec3(.22,.47,.15),vec3(.60,.86,.34),y);c=mix(c,c*vec3(1.12,1.02,.72),v*.6);gl_FragColor=vec4(L3(c)*1.25,1.);
#include <fog_fragment>
`+OUT+'}'});this.m=new THREE.Mesh(g,m);this.m.frustumCulled=false;scene.add(this.m);this.span=0;this.u=m.uniforms}
  update(f,height,grassy,on){this.m.visible=on&&f.D<5.5;if(!this.m.visible)return;const sp=f.D<1.1?11:f.D<2.4?20:34,A=this.a.array,n=this.n,cx=f.x,cz=f.z;let ch=false;const sz=sp<12?.17:sp<22?.26:.40;
    if(sp!==this.span){this.span=sp;for(let i=0;i<n;i++){A[i*4]=cx+(hash(i)-.5)*sp;A[i*4+2]=cz+(hash(i+.5)-.5)*sp;this.fix(i,A,height,grassy,sz)}ch=true}
    else for(let i=0;i<n;i++){const o=i*4;let x=A[o],z=A[o+2],m=false;if(x-cx>sp/2){x-=sp;m=true}else if(cx-x>sp/2){x+=sp;m=true}if(z-cz>sp/2){z-=sp;m=true}else if(cz-z>sp/2){z+=sp;m=true}if(m){A[o]=x;A[o+2]=z;this.fix(i,A,height,grassy,sz);ch=true}}
    this.u.uC.value.set(cx,0,cz,sp/2);if(ch)this.a.needsUpdate=true}
  fix(i,A,h,g,sz){const o=i*4,k=g(A[o],A[o+2]);A[o+3]=k?sz*(.65+.7*hash(i*1.7))*k:0;A[o+1]=k?h(A[o],A[o+2]):-50}}
const hash=i=>{const s=Math.sin(i*127.1+311.7)*43758.5453;return s-Math.floor(s)};

// ---------- final pass for strong devices: glow on bright highlights, a soft vignette and the colour curve
export class Post{constructor(r){this.r=r;const q=new THREE.BufferGeometry();q.setAttribute('position',new THREE.BufferAttribute(new Float32Array([-1,-1,0,3,-1,0,-1,3,0]),3));this.q=new THREE.Mesh(q);this.q.frustumCulled=false;this.s=new THREE.Scene();this.s.add(this.q);this.c=new THREE.Camera();const o={type:THREE.HalfFloatType,depthBuffer:false};this.A=new THREE.WebGLRenderTarget(4,4,{type:THREE.HalfFloatType,samples:4});this.B=[0,1,2,3].map(()=>new THREE.WebGLRenderTarget(4,4,o));
    const V='varying vec2 u;void main(){u=position.xy*.5+.5;gl_Position=vec4(position.xy,0.,1.);}';const mk=(f,un)=>new THREE.ShaderMaterial({vertexShader:V,fragmentShader:f,uniforms:un,depthTest:false,depthWrite:false});
    this.down=mk('varying vec2 u;uniform sampler2D t;uniform vec2 p;uniform float k;void main(){vec3 c=texture2D(t,u+p*vec2(-1.,-1.)).rgb+texture2D(t,u+p*vec2(1.,-1.)).rgb+texture2D(t,u+p*vec2(-1.,1.)).rgb+texture2D(t,u+p).rgb;c*=.25;if(k>0.){float l=max(c.r,max(c.g,c.b));c*=clamp((l-1.)/.9,0.,1.);c=min(c,vec3(6.));}gl_FragColor=vec4(c,1.);}',{t:{value:null},p:{value:new THREE.Vector2()},k:{value:0}});
    this.blur=mk('varying vec2 u;uniform sampler2D t;uniform vec2 p;void main(){vec3 c=texture2D(t,u).rgb*.227;for(int i=1;i<5;i++){float f=float(i);float w=i==1?.1946:i==2?.1216:i==3?.0541:.0162;c+=(texture2D(t,u+p*f).rgb+texture2D(t,u-p*f).rgb)*w;}gl_FragColor=vec4(c,1.);}',{t:{value:null},p:{value:new THREE.Vector2()}});
    this.fin=mk('varying vec2 u;uniform sampler2D t,b1,b2;void main(){vec3 c=texture2D(t,u).rgb+texture2D(b1,u).rgb*.32+texture2D(b2,u).rgb*.38;vec2 v=u-.5;c*=1.-dot(v,v)*.42;float l=dot(c,vec3(.2126,.7152,.0722));c=mix(vec3(l),c,1.06);gl_FragColor=vec4(max(c,0.),1.);'+OUT+'}',{t:{value:null},b1:{value:null},b2:{value:null}})}
  size(w,h){this.A.setSize(w,h);const d=[4,4,10,10];this.B.forEach((b,i)=>b.setSize(Math.max(2,w/d[i]|0),Math.max(2,h/d[i]|0)))}
  pass(m,t){this.q.material=m;this.r.setRenderTarget(t);this.r.render(this.s,this.c)}
  render(scene,cam){const r=this.r,[a,b,c,d]=this.B;r.setRenderTarget(this.A);r.render(scene,cam);const au=r.shadowMap.autoUpdate;r.shadowMap.autoUpdate=false;const D=this.down.uniforms,L=this.blur.uniforms;
    D.t.value=this.A.texture;D.p.value.set(1/this.A.width,1/this.A.height);D.k.value=1;this.pass(this.down,a);L.t.value=a.texture;L.p.value.set(1.2/a.width,0);this.pass(this.blur,b);L.t.value=b.texture;L.p.value.set(0,1.2/a.height);this.pass(this.blur,a);
    D.t.value=a.texture;D.p.value.set(1/a.width,1/a.height);D.k.value=0;this.pass(this.down,c);L.t.value=c.texture;L.p.value.set(1.4/c.width,0);this.pass(this.blur,d);L.t.value=d.texture;L.p.value.set(0,1.4/c.height);this.pass(this.blur,c);
    const F=this.fin.uniforms;F.t.value=this.A.texture;F.b1.value=a.texture;F.b2.value=c.texture;this.pass(this.fin,null);r.shadowMap.autoUpdate=au}}

// a soft column of light over every power-up box, so you can find them from far away
export const beam=()=>{const g=new THREE.CylinderGeometry(.62,.95,1,20,1,true).translate(0,.5,0);const m=new THREE.InstancedMesh(g,new THREE.ShaderMaterial({transparent:true,depthWrite:false,side:THREE.DoubleSide,blending:THREE.AdditiveBlending,uniforms:{uT:uni.uT},vertexShader:'varying vec3 n,p;varying float y;void main(){y=position.y;vec4 w=modelViewMatrix*instanceMatrix*vec4(position,1.);p=w.xyz;n=normalize((modelViewMatrix*instanceMatrix*vec4(normal,0.)).xyz);gl_Position=projectionMatrix*w;}',fragmentShader:SS+'varying vec3 n,p;varying float y;uniform float uT;void main(){float f=abs(dot(normalize(n),normalize(-p)));float a=pow(1.-y,2.)*ss(0.,.55,f)*(.34+.08*sin(uT*3.+y*9.));gl_FragColor=vec4(vec3(.72,.40,1.)*a,1.);'+OUT+'}'}),40);m.frustumCulled=false;m.renderOrder=6;m.count=0;return m};

export const stageMat=()=>new THREE.ShaderMaterial({depthTest:false,depthWrite:false,uniforms:{uT:uni.uT,uA:{value:new THREE.Color('#2f9bff')},uB:{value:new THREE.Color('#0b2a5e')},uK:{value:0},uW:{value:1.8},uY:{value:0}},vertexShader:'varying vec2 u;void main(){u=position.xy;gl_Position=vec4(position.xy,.9999,1.);}',fragmentShader:SS+`varying vec2 u;uniform vec3 uA,uB;uniform float uT,uK,uW,uY;void main(){vec2 p=(u-vec2(0.,uY))*vec2(uW,1.);float d=length(p),a=atan(p.y,p.x);float r=.5+.5*sin(a*14.+uT*.55);r=ss(.35,.65,r);float r2=.5+.5*sin(a*9.-uT*.32+1.);r2=ss(.55,.75,r2);vec3 c=mix(uA*1.05,uB,ss(.05,1.75,d));c+=uA*(r*.16+r2*.10)*(1.+uK*1.3)*ss(1.9,.25,d);c+=(uA*.55+.45)*exp(-d*d*(5.-uK*2.5))*(.28+.75*uK);
 vec2 g=fract((p+vec2(uT*.02,uT*.035))*9.)-.5;float dots=ss(.16,.10,length(g))*ss(.55,1.7,d);c+=uA*dots*.10;c*=1.-.28*ss(.9,2.1,d);gl_FragColor=vec4(c,1.);`+OUT+'}'});
