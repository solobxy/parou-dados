// The toy town: ground height, where every object stands, ramps, jump pads and the people walking around.
import {TYPES} from './types.js';
import {TOWN} from './town.js';
export const TI={};TYPES.forEach((t,i)=>{TI[t.id]=i;t.i=i});
export const LAND=104,CELL=6,GN=46,GO=-GN*CELL/2; // land half size, lookup grid
export function rng(seed){let a=seed>>>0;return()=>{a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
const sm=(a,b,x)=>{x=Math.min(1,Math.max(0,(x-a)/(b-a)));return x*x*(3-2*x)};
// distance to the coast: negative on land
export function coast(x,z){const r=30,qx=Math.abs(x)-(LAND-r),qz=Math.abs(z)-(LAND-r);return Math.hypot(Math.max(qx,0),Math.max(qz,0))+Math.min(Math.max(qx,qz),0)-r}
const bump=(x,z,cx,cz,r,h)=>{const d=Math.hypot(x-cx,z-cz)/r;return d<1?h*(.5+.5*Math.cos(Math.PI*d)):0};
function raw(x,z){
  let h=-3.4*sm(-7,7,coast(x,z));
  h+=bump(x,z,4,-62,19,6.5)+bump(x,z,-15,-70,11,2.4);               // park hills
  h+=bump(x,z,60,-62,13,1.8)+bump(x,z,72,-72,9,2.2)+bump(x,z,50,-74,8,1.5); // camp
  h+=bump(x,z,-62,-58,15,1.1);                                       // farm
  h-=bump(x,z,-14,64,11,2.3);                                        // skate bowl
  h+=bump(x,z,17,68,8,2);
  return h}
export const HN=104,HS=2.6,HO=-HN*HS/2; // height grid, same triangles as the ground mesh
export const H=new Float32Array((HN+1)*(HN+1));
for(let j=0;j<=HN;j++)for(let i=0;i<=HN;i++)H[j*(HN+1)+i]=raw(HO+i*HS,HO+j*HS);
export function height(x,z){
  let u=(x-HO)/HS,v=(z-HO)/HS;u=Math.min(HN-.001,Math.max(0,u));v=Math.min(HN-.001,Math.max(0,v));
  const i=u|0,j=v|0,f=u-i,g=v-j,k=j*(HN+1)+i,a=H[k],b=H[k+1],c=H[k+HN+1],d=H[k+HN+2];
  return f+g<1?a+(b-a)*f+(c-a)*g:d+(c-d)*(1-f)+(b-d)*(1-g)}
// what is underfoot, for the rolling sound and the ground colours
export function ground(x,z){const ax=Math.abs(x),az=Math.abs(z);if(coast(x,z)>-9)return'sand';
  if(Math.abs(ax-36)<4.5||Math.abs(az-36)<4.5||Math.abs(Math.max(ax,az)-87)<4)return'road';
  const bx=ax<36?0:Math.sign(x),bz=az<36?0:Math.sign(z);
  if(bx<0&&bz>0)return'sand';if(!bx&&!bz||bx>0&&bz>=0||!bx&&bz>0)return'stone';return'grass'}

export function makeWorld(){
  const items=[],movers=[],grid=Array.from({length:GN*GN},()=>[]);
  for(const a of TOWN.I){const t=TYPES[a[0]],it={i:items.length,t:a[0],x:a[1],y:a[2],z:a[3],yaw:a[4],s:t.s,hx:t.d[0]/2,hy:t.d[1]/2,hz:t.d[2]/2,alive:true,back:0,born:-9,wob:0,kids:null,mv:null};if(a.length>5&&a[5]>=0)it.par=a[5];
    const m=a[6];if(m)it.mv=m[0]===0?{kind:'car',L:TOWN.L[m[1]],n:m[2],sp:m[3],ph:0,pan:0,hx:it.x,hz:it.z}:{kind:m[0]===1?'walk':'hop',x0:m[1],x1:m[2],z0:m[3],z1:m[4],tx:it.x,tz:it.z,w:m[5],ph:m[6],sp:m[7],pan:0,hx:it.x,hz:it.z};items.push(it)}
  for(const it of items)if(it.par!=null){const p=items[it.par];(p.kids||(p.kids=[])).push(it.i)}
  for(const i of TOWN.M)movers.push(items[i]);
  for(const it of items){if(it.mv)continue;const e=Math.hypot(it.hx,it.hz),x0=cl(it.x-e),x1=cl(it.x+e),z0=cl(it.z-e),z1=cl(it.z+e);for(let j=z0;j<=z1;j++)for(let i=x0;i<=x1;i++)grid[j*GN+i].push(it.i)}
  return{items,movers,grid,pads:TOWN.P.map(([x,z,p])=>({x,z,y:height(x,z),p})),boxes:TOWN.B.map(([x,z])=>({x,z,y:height(x,z),on:true,back:0}))}}
export const cl=v=>Math.min(GN-1,Math.max(0,Math.floor((v-GO)/CELL)));

// grass blades only stand on real grass, never on paths, soil, roads or sand
export function grassy(x,z){const ax=Math.abs(x),az=Math.abs(z),m=Math.max(ax,az);if(coast(x,z)>-12.5)return 0;const rd=Math.min(Math.abs(ax-36),Math.abs(az-36)),ro=Math.min(m>91?99:rd,Math.abs(m-87)+.5);if(ro<6.9&&m<92)return 0;
  const bx=ax<36?0:Math.sign(x),bz=az<36?0:Math.sign(z);if(!bx&&!bz||!bx&&bz>0||bx>0&&!bz||bx>0&&bz>0||bx<0&&bz>0)return 0;
  if(!bx&&bz<0){const p=Math.min(Math.abs(Math.hypot(x-4,z+62)-16.5)-1.1,Math.max(Math.abs(x-4)-1.1,-z-46),Math.max(Math.abs(x-4)-1.1,z+77));return p>.25?1:0}
  if(bx<0&&!bz)return Math.min(Math.abs(Math.abs(z)-12)-1.5,Math.abs(x+62)-1.3)>.2?1:0;
  if(bx<0&&bz<0)return Math.max(Math.abs(x+72)-7,Math.abs(z+51)-5.2)>.2?.8:0;return .9}
