/* PSWB theme: a seeded palette in the page. Python (pysaiyanweboo.random_theme) is the reference: the same Mersenne Twister as random.Random(seed) and the same steps, so a seed gives the same tokens. */
const N=624;
function mersenne(seed){if(!Number.isSafeInteger(seed))throw new RangeError("seed must be a safe integer");const s=new Uint32Array(N),key=[];let n=Math.abs(seed),i,j,k;
 do{key.push(n%4294967296);n=Math.floor(n/4294967296)}while(n>0);
 s[0]=19650218;for(i=1;i<N;i++)s[i]=Math.imul(1812433253,s[i-1]^s[i-1]>>>30)+i;
 i=1;j=0;for(k=Math.max(N,key.length);k;k--){s[i]=(s[i]^Math.imul(s[i-1]^s[i-1]>>>30,1664525))+key[j]+j;i++;j++;if(i>=N){s[0]=s[N-1];i=1}if(j>=key.length)j=0}
 for(k=N-1;k;k--){s[i]=(s[i]^Math.imul(s[i-1]^s[i-1]>>>30,1566083941))-i;i++;if(i>=N){s[0]=s[N-1];i=1}}
 s[0]=0x80000000;let pos=N;
 const word=()=>{if(pos>=N){for(let a=0;a<N;a++){const y=s[a]&0x80000000|s[(a+1)%N]&0x7fffffff;s[a]=s[(a+397)%N]^y>>>1^(y&1?0x9908b0df:0)}pos=0}
  let y=s[pos++];y^=y>>>11;y^=y<<7&0x9d2c5680;y^=y<<15&0xefc60000;y^=y>>>18;return y>>>0};
 return()=>{const a=word()>>>5,b=word()>>>6;return(a*67108864+b)/9007199254740992}}
const roundEven=x=>{const f=Math.floor(x),d=x-f;return d<0.5?f:d>0.5?f+1:f%2?f+1:f};
const mod1=x=>{x%=1;return x<0?x+1:x};
const wave=(m1,m2,h)=>{h=mod1(h);return h<1/6?m1+(m2-m1)*h*6:h<0.5?m2:h<2/3?m1+(m2-m1)*(2/3-h)*6:m1};
function hsl(hue,sat,light){const h=mod1(hue),l=Math.min(Math.max(light,0),1),s=Math.min(Math.max(sat,0),1);let rgb;
 if(s===0)rgb=[l,l,l];else{const m2=l<=0.5?l*(1+s):l+s-l*s,m1=2*l-m2;rgb=[wave(m1,m2,h+1/3),wave(m1,m2,h),wave(m1,m2,h-1/3)]}
 return"#"+rgb.map(c=>roundEven(c*255).toString(16).padStart(2,"0")).join("")}
export function luminance(color){const lin=[1,3,5].map(i=>{const c=parseInt(color.slice(i,i+2),16)/255;return c<=0.04045?c/12.92:((c+0.055)/1.055)**2.4});return 0.2126*lin[0]+0.7152*lin[1]+0.0722*lin[2]}
export function contrast(a,b){const x=luminance(a),y=luminance(b);return(Math.max(x,y)+0.05)/(Math.min(x,y)+0.05)}
function readable(hue,sat,grounds,minimum){const step=grounds.reduce((t,g)=>t+luminance(g),0)/grounds.length>0.18?-0.02:0.02;let light=0.5;
 for(let i=0;i<50;i++){const c=hsl(hue,sat,light);if(grounds.every(g=>contrast(c,g)>=minimum))return c;light+=step}return step<0?"#000000":"#ffffff"}
/** The --ui-* tokens of a seed: the same object, in the same order, as pysaiyanweboo.random_theme(seed). Every text pair meets WCAG AA by construction. */
export function randomTheme(seed){const r=mersenne(seed),hue=r(),dark=r()<0.5,sat=0.15+r()*0.35,bgL=dark?0.07+r()*0.07:0.92+r()*0.06;
 const bg=hsl(hue,sat,bgL),panel=hsl(hue,sat,Math.min(1,bgL+(dark?0.05:0.04))),grounds=[bg,panel];
 const fg=readable(hue+(r()-0.5)*0.1,0.25,grounds,7),muted=readable(hue,0.12,grounds,4.5),border=hsl(hue,0.2,bgL+(dark?0.16:-0.16));
 const accent=readable(hue+0.15+r()*0.5,0.55+r()*0.3,grounds,4.5),danger=readable(r()*0.03,0.7,grounds,4.5),radius=["0",".25rem",".5rem","1rem"][Math.floor(r()*4)];
 return{"--ui-bg":bg,"--ui-panel":panel,"--ui-fg":fg,"--ui-muted":muted,"--ui-border":border,"--ui-accent":accent,"--ui-danger":danger,"--ui-radius":radius}}
/** Put a seed's tokens on an element (the <body> by default) as inline custom properties; clearSeed() takes them off again. */
export function applySeed(seed,target=document.body){const tokens=randomTheme(seed);for(const[name,value]of Object.entries(tokens))target.style.setProperty(name,value);
 target.style.colorScheme=luminance(tokens["--ui-bg"])<0.18?"dark":"light";target.dataset.uiSeeded=String(seed);return tokens}
export function clearSeed(target=document.body){for(const name of Object.keys(randomTheme(0)))target.style.removeProperty(name);target.style.removeProperty("color-scheme");delete target.dataset.uiSeeded}
/** The seed dial: [data-ui-seed] inputs (range or number), [data-ui-seed-roll], [data-ui-seed-off], [data-ui-seed-out], and any [data-seed] element to pick by tap.
    A named theme (bindTheme's controls) takes over again. The seed is remembered in this browser (keeper). Returns the seed in effect or null. */
export function bindSeed(root=document,{key="pswb-seed",target=document.body}={}){
 const dials=[...root.querySelectorAll("[data-ui-seed]")],outs=[...root.querySelectorAll("[data-ui-seed-out]")],picks=[...root.querySelectorAll("[data-seed]")];
 const top=Math.max(1,...dials.map(d=>Number(d.max)||0)),show=seed=>{for(const d of dials)d.value=seed===null?d.min||"0":String(seed);for(const o of outs)o.textContent=seed===null?"–":String(seed);
  for(const p of picks)p.toggleAttribute("data-picked",seed!==null&&Number(p.dataset.seed)===seed)};
 const[read,write]=keeper(key);
 const use=seed=>{applySeed(seed,target);show(seed);write(seed);return seed};
 const off=()=>{clearSeed(target);show(null);write(null);return null};
 const valid=text=>/^\d{1,10}$/.test(text)&&Number(text)<=2147483647;
 for(const d of dials)d.addEventListener("input",()=>valid(d.value)&&use(Number(d.value)));
 for(const b of root.querySelectorAll("[data-ui-seed-roll]"))b.addEventListener("click",()=>use(Math.floor(Math.random()*(top+1))));
 for(const b of root.querySelectorAll("[data-ui-seed-off]"))b.addEventListener("click",off);
 for(const p of picks)p.addEventListener("click",()=>use(Number(p.dataset.seed)));
 for(const c of root.querySelectorAll("[data-ui-theme-switch],input[name=ui-theme]"))c.addEventListener("change",off);
 const saved=read();
 return valid(saved)?use(Number(saved)):off()}
