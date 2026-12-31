globalThis.StudioCore = (() => {
const SPACE="\\t\\n\\v\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
const pyStrip=s=>s.replace(new RegExp("^["+SPACE+"]+|["+SPACE+"]+$","g"),"");
const MAX_IMAGE=32*1024*1024,IMAGE_TYPES=["image/png","image/jpeg","image/webp"];
const strip=s=>pyStrip(s.startsWith("\ufeff")?s.slice(1):s);
const B64=/^[A-Za-z0-9+/]*={0,2}$/,DATA=/^data:([a-z0-9.+-]+\/[a-z0-9.+-]+)?((?:;[a-z0-9.+-]+=[a-z0-9.+-]+)*);base64,/i;
const shelfMaxChars=n=>4*Math.floor((n+2)/3);
function sniffImageMime(b){return b.length>=8&&b[0]===0x89&&b[1]===0x50&&b[2]===0x4e&&b[3]===0x47&&b[4]===0x0d&&b[5]===0x0a&&b[6]===0x1a&&b[7]===0x0a?"image/png":b.length>=3&&b[0]===0xff&&b[1]===0xd8&&b[2]===0xff?"image/jpeg":
 b.length>=12&&b[0]===0x52&&b[1]===0x49&&b[2]===0x46&&b[3]===0x46&&b[8]===0x57&&b[9]===0x45&&b[10]===0x42&&b[11]===0x50?"image/webp":null}
function decodeImageText(input,maxBytes=MAX_IMAGE){
 const fail=category=>({ok:false,category});let text=strip(input);if(!text)return fail("empty");
 let declared=null;const m=DATA.exec(text);
 if(m){declared=(m[1]||"").toLowerCase()||null;if(declared==="image/jpg")declared="image/jpeg";text=text.slice(m[0].length)}
 else if(text.slice(0,5).toLowerCase()==="data:")return fail("bad_data_uri");
 if(declared!==null&&!IMAGE_TYPES.includes(declared))return fail("unsupported_type");
 const encoded=text.replace(/[ \t\r\n\f\v]+/g,"");if(!encoded)return fail("empty");
 if(encoded.length>shelfMaxChars(maxBytes))return fail("too_large");
 if(encoded.length%4||!B64.test(encoded))return fail("bad_base64");
 const pad=encoded.endsWith("==")?2:encoded.endsWith("=")?1:0,n=encoded.length/4*3-pad;
 if(n<=0)return fail("empty");if(n>maxBytes)return fail("too_large");
 const head=atob(encoded.slice(0,16)),mime=sniffImageMime(Uint8Array.from(head,c=>c.charCodeAt(0)));
 if(mime===null)return fail("unsupported_format");if(declared!==null&&declared!==mime)return fail("mismatch");
 return{ok:true,format:mime.slice(6),mime,bytes:n,data:encoded}}
class ClipErr extends Error{constructor(code,category=null){super(code);this.code=code;this.category=category}}
const clipError=(code,category=null)=>new ClipErr(code,category);
const fromBase64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
function toBase64(bytes){let out="";for(let i=0;i<bytes.length;i+=0x8000)out+=String.fromCharCode.apply(null,bytes.subarray(i,i+0x8000));return btoa(out)}
function clipboardTextImage(text,maxBytes=MAX_IMAGE){const value=strip(text),explicit=/^data:image(?:\/|[;,]|$)/i.test(value),prefix=value.replace(/[ \t\r\n\f\v]+/g,"").slice(0,16);
 const recognised=/^[A-Za-z0-9+/]{16}$/.test(prefix)&&sniffImageMime(fromBase64(prefix))!==null,r=decodeImageText(value,maxBytes);
 if(r.ok)return r;if(explicit||recognised)throw clipError("clipboard-invalid-image",r.category);return null}
async function clipboardPick(clip,importer,mode="import",maxBytes=MAX_IMAGE){
 const hasText=!!clip&&typeof clip.readText==="function",hasRead=!!clip&&typeof clip.read==="function";
 if(!(hasText||hasRead))return{ok:false,code:"clipboard-unsupported"};
 const failures=[],REFUSED=["NotAllowedError","SecurityError","NotSupportedError"];let text="";
 const take=async(data,mime,source)=>{try{return{ok:true,source,mime,size:data.length,imported:await importer(data,mime)}}catch(e){return{ok:false,code:"clipboard-invalid-image",category:"rejected"}}};
 if(hasText){try{text=await clip.readText()}catch(e){failures.push([e.name,null])}
  let payload;try{payload=clipboardTextImage(text,maxBytes)}catch(e){if(mode==="shelf")return{ok:true,source:"plain",text:strip(text),refused:e.category};return{ok:false,code:e.code,category:e.category}}
  if(payload)return take(fromBase64(payload.data),payload.mime,"text")}
 if(hasRead){let items=[];try{items=await clip.read()}catch(e){failures.push([e.name,null])}
  for(const item of items)for(const kind of item.types.filter(t=>IMAGE_TYPES.includes(t))){let data;
   try{const blob=await item.getType(kind);if(blob.size>maxBytes)throw clipError("clipboard-invalid-image","too_large");data=new Uint8Array(await blob.arrayBuffer())}
   catch(e){failures.push(e instanceof ClipErr?[e.code,e.category]:REFUSED.includes(e.name)?[e.name,null]:["clipboard-invalid-image","unreadable"]);continue}
   const done=await take(data,kind,"item");if(done.ok)return done;failures.push([done.code,done.category])}}
 if(mode==="shelf"&&strip(text)&&!failures.some(f=>f[0]==="clipboard-invalid-image"))return{ok:true,source:"plain",text:strip(text),refused:null};
 if(failures.some(f=>f[0]==="NotAllowedError"||f[0]==="SecurityError"))return{ok:false,code:"clipboard-denied"};
 const bad=failures.find(f=>f[0]==="clipboard-invalid-image");if(bad)return{ok:false,code:"clipboard-invalid-image",category:bad[1]};
 if(failures.length)return{ok:false,code:failures.every(f=>f[0]==="NotSupportedError")?"clipboard-unsupported":"clipboard-read-failed"};
 return{ok:false,code:"clipboard-no-image"}}
const SCHEMA="ironmate-image-studio/1",WORKSPACE_SCHEMA="ironmate-studio-workspace/1",WORKSPACE_MAX_BYTES=33554432,PALETTE=["#440154", "#3B528B", "#21918C", "#5EC962", "#FDE725"],FONTS={"sans": "Meiryo, 'Noto Sans', sans-serif, 'Noto Color Emoji'", "mono": "ui-monospace, 'Noto Sans Mono', monospace", "sans-serif": "'Noto Sans JP', 'Noto Sans CJK JP', 'Hiragino Sans', sans-serif", "serif": "'Noto Serif JP', 'Noto Serif CJK JP', 'Hiragino Mincho ProN', 'MS Mincho', serif", "Times New Roman": "'Times New Roman', Times, 'Noto Serif CJK JP', 'Hiragino Mincho ProN', 'MS Mincho', serif"};
const FILL="#18a7a1",STROKE="#183c42",BACKGROUND="#F8F7F2";
const heatmapDefaultPalette=["#440154", "#3B528B", "#21918C", "#5EC962", "#FDE725"];
function heatmapColor(v,lo,hi,levels=0,palette=heatmapDefaultPalette){
 if(!Array.isArray(palette)||palette.length<2||palette.length>256||
    [...palette].some(stop=>typeof stop!=="string"||stop.length!==7||!/^#[0-9a-f]{6}$/i.test(stop)))throw new TypeError("配色には2〜256個の #RRGGBB が必要です");
 if(v===null)return"none";
 if(![v,lo,hi].every(Number.isFinite)||lo>hi||!Number.isInteger(levels)||(levels!==0&&(levels<2||levels>256)))throw new TypeError("色の範囲または段階数が不正です");
 let t=hi===lo?0.5:Math.max(0,Math.min(1,(v-lo)/(hi-lo)));if(levels)t=Math.round(t*(levels-1))/(levels-1);
 const p=t*(palette.length-1),i=Math.min(palette.length-2,Math.floor(p)),a=palette[i].match(/\w\w/g).map(x=>parseInt(x,16)),b=palette[i+1].match(/\w\w/g).map(x=>parseInt(x,16));
 return"#"+a.map((x,j)=>Math.round(x+(b[j]-x)*(p-i)).toString(16).padStart(2,"0")).join("").toUpperCase()}
function imageEffects(l){
 const c=l.crop,b=l.blur,n=(v,lo,hi)=>typeof v==="number"&&Number.isFinite(v)&&v>=lo&&v<=hi;
 if(c!==undefined&&(c===null||typeof c!=="object"||Array.isArray(c)||!["x","y","w","h"].every(k=>n(c[k],0,1))||!(c.w>0)||!(c.h>0)||c.x+c.w>1+1e-9||c.y+c.h>1+1e-9))throw new TypeError("切り抜きの指定が不正です");
 if(b!==undefined&&!n(b,0,64))throw new TypeError("ぼかしの指定が不正です");
 return{crop:c===undefined||(c.x===0&&c.y===0&&c.w===1&&c.h===1)?null:c,blur:b===undefined?0:b}}
function imageSVG(l,href,id){
 const{crop,blur}=imageEffects(l),rendering=l.sampling==="smooth"?"auto":"pixelated";
 let body=crop?`<svg width="${l.w}" height="${l.h}" viewBox="${crop.x} ${crop.y} ${crop.w} ${crop.h}" preserveAspectRatio="none"><image href="${href}" width="1" height="1" preserveAspectRatio="none" image-rendering="${rendering}"/></svg>`
  :`<image href="${href}" width="${l.w}" height="${l.h}" preserveAspectRatio="none" image-rendering="${rendering}"/>`;
 if(blur)body=`<defs><clipPath id="box-${id}"><rect width="${l.w}" height="${l.h}"/></clipPath><filter id="blur-${id}" filterUnits="userSpaceOnUse" x="${-3*blur}" y="${-3*blur}" width="${l.w+6*blur}" height="${l.h+6*blur}" color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="${blur}"/></filter></defs><g clip-path="url(#box-${id})"><g filter="url(#blur-${id})">${body}</g></g>`;
 return body}
function imageCropRect(l,width,height){
 const{crop}=imageEffects(l);if(!crop)return[0,0,width,height];
 const x=Math.min(width-1,Math.floor(crop.x*width)),y=Math.min(height-1,Math.floor(crop.y*height));
 return[x,y,Math.max(1,Math.min(width,Math.ceil((crop.x+crop.w)*width))-x),Math.max(1,Math.min(height,Math.ceil((crop.y+crop.h)*height))-y)]}
function imageCropped(l,crop,cos=Math.cos,sin=Math.sin){
 const whole={x:0,y:0,w:1,h:1},old=imageEffects(l).crop||whole,next={...l,crop:crop===null?whole:crop},clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
 let now=imageEffects(next).crop;if(!now){delete next.crop;now=whole}
 const fw=l.w/old.w,fh=l.h/old.h,w=clamp(fw*now.w,1,8192),h=clamp(fh*now.h,1,8192),a=l.rotation*Math.PI/180,c=cos(a),s=sin(a);
 const dx=(now.x-old.x)*fw+(w-l.w)/2,dy=(now.y-old.y)*fh+(h-l.h)/2;
 return{...next,x:clamp(l.x+l.w/2+c*dx-s*dy-w/2,-8192,8192),y:clamp(l.y+l.h/2+s*dx+c*dy-h/2,-8192,8192),w,h}}
class StudioError extends Error{}
const fail=message=>{throw new StudioError(message)};
const clone=x=>JSON.parse(JSON.stringify(x));
const escape=x=>String(x).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&apos;"})[c]);
const num=(v,lo,hi)=>typeof v==="number"&&Number.isFinite(v)&&v>=lo&&v<=hi,color=c=>typeof c==="string"&&/^(#[0-9a-f]{6}|none)$/i.test(c);
function heatColor(v,lo,hi,levels=0,palette){
 try{return heatmapColor(v,lo,hi,levels,palette)}catch(error){fail(error.message)}}
const safe=v=>Number.isFinite(v)&&!(Number.isInteger(v)&&!Number.isSafeInteger(v));
function matrix(source){
 let t;
 if(Array.isArray(source))t={z:source};
 else if(Array.isArray(source?.data)){const traces=source.data.filter(t=>t.type==="heatmap");if(traces.length!==1)fail("heatmapトレースは1つにしてください");t=traces[0]}
 else t=source;
 const z=t?.z,cols=z?.[0]?.length;
 if(!Array.isArray(z)||!cols||z.length*cols>4096||z.some(r=>!Array.isArray(r)||r.length!==cols))fail("1〜4096セルの長方形の数値行列が必要です");
 const values=z.flat().filter(v=>v!==null);
 if(values.some(v=>!safe(v)))fail("有限の数値またはnullを指定してください（巨大な整数は非対応）");
 const low=t.zmin??(values.length?Math.min(...values):0),high=t.zmax??(values.length?Math.max(...values):1);
 if([low,high].some(v=>!safe(v)))fail("色の範囲には有限の安全な数値を指定してください");
 heatColor(low,low,high);
 const xlabels=t.x??Array.from({length:cols},(_,i)=>i),ylabels=t.y??Array.from({length:z.length},(_,i)=>i);
 if(!Array.isArray(xlabels)||!Array.isArray(ylabels)||xlabels.length!==cols||ylabels.length!==z.length)fail("軸ラベルの数が一致しません");
 return{z:clone(z),xlabels:clone(xlabels),ylabels:clone(ylabels),low,high,levels:0,labels:true}}
const KINDS=["rect","ellipse","triangle","text","image","heatmap","arrow","clock"];
function validate(scene){
 if(scene?.schema!==SCHEMA||!Number.isInteger(scene.width)||!Number.isInteger(scene.height)||!num(scene.width,64,4096)||!num(scene.height,64,4096)||scene.width*scene.height>4194304||!color(scene.background)||!Array.isArray(scene.layers)||scene.layers.length>100)
  fail("シーンの形式・サイズが不正です（最大100レイヤー、4MP）");
 const ids=new Set();let imageBytes=0;
 for(const l of scene.layers){
  if(!l||typeof l.id!=="string"||l.id.length>100||ids.has(l.id)||!KINDS.includes(l.kind))fail("レイヤーのIDまたは種類が不正です");
  ids.add(l.id);
  for(const f of["x","y"])if(!num(l[f],-8192,8192))fail("位置が不正です");
  for(const f of["w","h"])if(!num(l[f],1,8192))fail("サイズが不正です");
  if(!num(l.rotation,-360,360)||!num(l.opacity,0,1))fail("角度または不透明度が不正です");
  if(l.mono!==undefined&&typeof l.mono!=="boolean")fail("単色設定が不正です");
  if(l.mono&&!color(l.fill))fail("単色の色が不正です");
  if(l.kind==="text"){
   if(l.wrap!==undefined&&typeof l.wrap!=="boolean")fail("折り返しの指定が不正です");
   if(l.bold!==undefined&&typeof l.bold!=="boolean")fail("太字の指定が不正です");
   if(l.italic!==undefined&&typeof l.italic!=="boolean")fail("斜体の指定が不正です");
   if(l.font!==undefined&&!(typeof l.font==="string"&&Object.hasOwn(FONTS,l.font)))fail("フォント設定が不正です");
   if(typeof l.text!=="string"||l.text.length>2000||!num(l.fontSize,4,512)||!color(l.fill))fail("テキストが不正です")}
  else if(l.kind==="image"){
   if(typeof l.src!=="string"||l.src.length>12000000||!/^data:image\/png;base64,[A-Za-z0-9+/]+={0,2}$/.test(l.src))fail("画像は埋め込みPNGが必要です");
   imageBytes+=l.src.length;if(imageBytes>20000000)fail("シーンの画像合計は20MB以下にしてください");
   if(!Number.isInteger(l.cell)||!num(l.cell,1,512)||!Number.isInteger(l.levels)||!num(l.levels,2,256))fail("モザイク設定が不正です");
   if(l.sampling!==undefined&&!["pixelated","smooth"].includes(l.sampling))fail("補間方式が不正です");
   try{imageEffects(l)}catch(error){fail(error.message)}}
  else if(l.kind==="heatmap"){matrix({z:l.z,x:l.xlabels,y:l.ylabels,zmin:l.low,zmax:l.high});heatColor(l.low,l.low,l.high,l.levels,l.palette)}
  else if(!color(l.fill)||!color(l.stroke)||!num(l.strokeWidth,0,64))fail("図形の色または線幅が不正です");
  if(l.kind==="arrow"){arrowGeometry(l.w,l.h,l.headSize,l.headPlacement);if(l.headStyle!==undefined&&!["triangle","beginner"].includes(l.headStyle))fail("矢羽根の形が不正です")}
  if(l.kind==="clock"&&(!Number.isInteger(l.hour)||!num(l.hour,0,23)||!Number.isInteger(l.minute)||!num(l.minute,0,59)))fail("時計の時刻が不正です")}
 return clone(scene)}
function mosaicRGBA(data,width,height,cell,levels=256){
 if(!Number.isInteger(width)||!Number.isInteger(height)||width<1||height<1||width*height>4194304||data.length!==width*height*4||!Number.isInteger(cell)||cell<1||cell>512||!Number.isInteger(levels)||levels<2||levels>256)fail("モザイク入力が不正です");
 const out=new Uint8ClampedArray(data.length);
 for(let y=0;y<height;y+=cell)for(let x=0;x<width;x+=cell){
  const endX=Math.min(width,x+cell),endY=Math.min(height,y+cell),sums=[0,0,0];let alpha=0,count=0;
  for(let j=y;j<endY;j++)for(let i=x;i<endX;i++){const n=(j*width+i)*4,a=data[n+3];alpha+=a;count++;for(let c=0;c<3;c++)sums[c]+=data[n+c]*a}
  const rgba=sums.map(s=>Math.round(Math.round(((alpha?Math.round(s/alpha):0)/255)*(levels-1))/(levels-1)*255));rgba.push(Math.round(alpha/count));
  for(let j=y;j<endY;j++)for(let i=x;i<endX;i++)out.set(rgba,(j*width+i)*4)}
 return out}
function arrowGeometry(w,h,head=28,placement="tip"){
 if(!num(w,1,8192)||!num(h,1,8192)||!num(head,1,512)||!["tip","middle"].includes(placement))fail("矢印の寸法が不正です");
 const size=Math.min(head,w,h),cx=placement==="middle"?w/2:w-size/2;
 return{line:[0,h/2,w,h/2],points:[[cx+size/2,h/2],[cx-size/2,h/2+size/2],[cx-size/2,h/2-size/2]]}}
function outputSize(scene,scale=1){
 if(!num(scale,0.25,8))fail("出力倍率は0.25〜8です");
 const width=Math.round(scene.width*scale),height=Math.round(scene.height*scale);
 if(width>8192||height>8192||width*height>16777216)fail("出力は各辺8192px・合計16MP以下にしてください");
 return{width,height}}
function pngPayload(bytes){
 const a=Uint8Array.from(bytes),signature=[137,80,78,71,13,10,26,10];
 if(a.length<8||a.length>32*1024*1024||signature.some((v,i)=>a[i]!==v))fail("32MiB以下のPNGが必要です");
 let binary="";for(let i=0;i<a.length;i+=8192)binary+=String.fromCharCode(...a.subarray(i,i+8192));
 const base64=btoa(binary);return{base64,dataUri:"data:image/png;base64,"+base64,mimeType:"image/png",bytes:a.length}}
const textFont=l=>(l.font==="mono"&&l.wrap?"'MS Gothic', ":"")+FONTS[l.font??"sans"];
// Text width: the installed font's own metrics once the page asks for them (useCanvasMetrics), otherwise the fixed estimate Python uses (0.65 em printable ASCII, 1 em the rest).
let canvasContext=null;
function useCanvasMetrics(on){canvasContext=on?document.createElement("canvas").getContext("2d"):null;return canvasContext!==null}
function measureText(text,l){
 if(canvasContext){canvasContext.font=`${l.italic?"italic ":""}${l.bold?700:400} ${l.fontSize}px ${textFont(l)}`;return canvasContext.measureText(text).width}
 return Array.from(text).reduce((n,c)=>n+(/^[\x20-\x7e]$/.test(c)?0.65:1),0)*l.fontSize}
FONTS.sans="Meiryo, 'Noto Sans', 'Noto Color Emoji', sans-serif";
useCanvasMetrics(typeof document!=="undefined");
const segments=granularity=>{const cut=new Intl.Segmenter("ja",{granularity});return text=>Array.from(cut.segment(text),part=>part.segment)},words=segments("word"),graphemes=segments("grapheme");
function textLayout(l,measure=text=>measureText(text,l)){
 return l.text.replace(/\r\n?/g,"\n").split("\n").map(paragraph=>{
  if(!l.wrap||!paragraph)return[paragraph];
  const lines=[];let line="";const flush=()=>{lines.push(line.replace(/[ \t]+$/,""));line=""};
  for(const token of words(paragraph)){
   if(!line&&lines.length&&/^[ \t]+$/.test(token))continue;
   if(measure(line+token)<=l.w){line+=token;continue}
   if(line)flush();
   if(lines.length&&/^[ \t]+$/.test(token))continue;
   if(measure(token)<=l.w){line=token;continue}
   for(const glyph of graphemes(token)){if(line&&measure(line+glyph)>l.w)flush();line+=glyph}}
  if(line||!lines.length)lines.push(line);
  return lines})}
// fdlibm's sin and cos with plain arithmetic (Python: studio_sin, studio_cos), for |x| up to 8: the hands of a clock are drawn with these in every engine, so the SVG text is the same everywhere.
const F64=new DataView(new ArrayBuffer(8)),SIN=[-1.66666666666666324348e-01,8.33333333332248946124e-03,-1.98412698298579493134e-04,2.75573137070700676789e-06,-2.50507602534068634195e-08,1.58969099521155010221e-10],
 COS=[4.16666666666666019037e-02,-1.38888888888741095749e-03,2.48015872894767294178e-05,-2.75573143513906633035e-07,2.08757232129817482790e-09,-1.13596475577881948265e-11],
 PIO2=[6.36619772367581382433e-01,1.57079632673412561417e+00,6.07710050650619224932e-11,6.07710050630396597660e-11,2.02226624879595063154e-21,2.02226624871116645580e-21,8.47842766036889956997e-32],
 NPIO2_HW=[0x3FF921FB,0x400921FB,0x4012D97C,0x401921FB,0x401F6A7A,0x4022D97C,0x4025FDBB,0x402921FB];
const high=x=>{F64.setFloat64(0,x);return F64.getUint32(0)};
function ksin(x,y,iy){const z=x*x,v=z*x,s=SIN,r=s[1]+z*(s[2]+z*(s[3]+z*(s[4]+z*s[5])));return iy===0?x+v*(s[0]+z*r):x-((z*(0.5*y-v*r)-y)-v*s[0])}
function kcos(x,y){
 const ix=high(x)&0x7fffffff;if(ix<0x3e400000&&Math.trunc(x)===0)return 1;
 const c=COS,z=x*x,r=z*(c[0]+z*(c[1]+z*(c[2]+z*(c[3]+z*(c[4]+z*c[5])))));
 if(ix<0x3FD33333)return 1-(0.5*z-(z*r-x*y));
 let qx;if(ix>0x3fe90000)qx=0.28125;else{F64.setUint32(0,ix-0x00200000);F64.setUint32(4,0);qx=F64.getFloat64(0)}
 return(1-qx)-((0.5*z-qx)-(z*r-x*y))}
function reduce(x){
 const hx=high(x),ix=hx&0x7fffffff,[inv,p1,p1t,p2,p2t,p3,p3t]=PIO2;
 if(ix<0x4002d97c){
  if(hx<0x80000000){let z=x-p1;if(ix!==0x3ff921fb){const y0=z-p1t;return[1,y0,(z-y0)-p1t]}z-=p2;const y0=z-p2t;return[1,y0,(z-y0)-p2t]}
  let z=x+p1;if(ix!==0x3ff921fb){const y0=z+p1t;return[-1,y0,(z-y0)+p1t]}z+=p2;const y0=z+p2t;return[-1,y0,(z-y0)+p2t]}
 if(!(Math.abs(x)<=8))fail("角度が大きすぎます");
 let t=Math.abs(x);const n=Math.trunc(t*inv+0.5),fn=n;let r=t-fn*p1,w=fn*p1t,y0=r-w;
 if(!(n<32&&ix!==NPIO2_HW[n-1])){
  const j=ix>>>20;let i=j-((high(y0)>>>20)&0x7ff);
  if(i>16){t=r;w=fn*p2;r=t-w;w=fn*p2t-((t-r)-w);y0=r-w;i=j-((high(y0)>>>20)&0x7ff);if(i>49){t=r;w=fn*p3;r=t-w;w=fn*p3t-((t-r)-w);y0=r-w}}}
 const y1=(r-y0)-w;
 return hx>=0x80000000?[-n,-y0,-y1]:[n,y0,y1]}
function sin(x){
 if((high(x)&0x7fffffff)<=0x3fe921fb)return ksin(x,0,0);
 const[n,y0,y1]=reduce(x),k=n&3;return k===0?ksin(y0,y1,1):k===1?kcos(y0,y1):k===2?-ksin(y0,y1,1):-kcos(y0,y1)}
function cos(x){
 if((high(x)&0x7fffffff)<=0x3fe921fb)return kcos(x,0);
 const[n,y0,y1]=reduce(x),k=n&3;return k===0?kcos(y0,y1):k===1?-ksin(y0,y1,1):k===2?-kcos(y0,y1):ksin(y0,y1,1)}
const hexId=id=>Array.from(id).map(c=>c.codePointAt(0).toString(16)).join("-");
function layerSVG(l,imageSource=x=>x.src){
 let body="";
 if(["rect","ellipse","triangle"].includes(l.kind)){
  const attrs=`fill="${l.fill}" stroke="${l.stroke}" stroke-width="${l.strokeWidth}"`;
  if(l.kind==="rect")body=`<rect width="${l.w}" height="${l.h}" ${attrs}/>`;
  if(l.kind==="ellipse")body=`<ellipse cx="${l.w/2}" cy="${l.h/2}" rx="${l.w/2}" ry="${l.h/2}" ${attrs}/>`;
  if(l.kind==="triangle")body=`<polygon points="${l.w/2},0 ${l.w},${l.h} 0,${l.h}" ${attrs}/>`}
 else if(l.kind==="text"){
  body=`<text xml:space="preserve" fill="${l.fill}" font-family="${textFont(l)}" font-size="${l.fontSize}" font-weight="${l.bold?"700":"400"}"${l.italic?' font-style="italic"':""} dominant-baseline="text-before-edge">`+textLayout(l).flat().map((line,i)=>`<tspan x="0" y="${i*l.fontSize*1.3}">${escape(line)}</tspan>`).join("")+"</text>"}
 else if(l.kind==="image")body=imageSVG(l,escape(imageSource(l)),hexId(l.id));
 else if(l.kind==="arrow"){
  const g=arrowGeometry(l.w,l.h,l.headSize,l.headPlacement);
  body=`<line x1="${g.line[0]}" y1="${g.line[1]}" x2="${g.line[2]}" y2="${g.line[3]}" stroke="${l.stroke}" stroke-width="${l.strokeWidth}"/>`;
  if(l.headStyle==="beginner"){
   const size=Math.min(l.headSize??28,l.w,l.h),x=g.points[0][0]-size,y=l.h/2-size/2,id="head-"+hexId(l.id);
   body+=`<svg x="${x}" y="${y}" width="${size}" height="${size}" viewBox="0 0 100 100"><defs><mask id="${id}" mask-type="alpha" maskUnits="userSpaceOnUse" x="0" y="0" width="100" height="100"><text x="50" y="50" text-anchor="middle" dominant-baseline="central" font-family="'Noto Color Emoji', 'Segoe UI Emoji', 'Apple Color Emoji', sans-serif" font-size="90" transform="rotate(-90 50 50)">🔰</text></mask></defs><rect width="100" height="100" fill="#000000" mask="url(#${id})"/></svg>`}
  else body+=`<polygon points="${g.points.map(p=>p.join(",")).join(" ")}" fill="${l.stroke}"/>`}
 else if(l.kind==="clock"){
  const cx=l.w/2,cy=l.h/2,r=Math.max(0.1,Math.min(l.w,l.h)/2-l.strokeWidth),ink=l.stroke;
  const point=(a,k)=>[cx+sin(a)*r*k,cy-cos(a)*r*k];
  const line=(p,q,width)=>`<line x1="${p[0]}" y1="${p[1]}" x2="${q[0]}" y2="${q[1]}" stroke="${ink}" stroke-width="${width}"/>`;
  body=`<circle cx="${cx}" cy="${cy}" r="${r}" fill="${l.fill}" stroke="${ink}" stroke-width="${l.strokeWidth}"/>`;
  for(let i=0;i<12;i++)body+=line(point(i*Math.PI/6,0.85),point(i*Math.PI/6,0.96),l.strokeWidth);
  body+=line([cx,cy],point(((l.hour%12)+l.minute/60)*Math.PI/6,0.52),l.strokeWidth*1.5)+line([cx,cy],point(l.minute*Math.PI/30,0.76),l.strokeWidth)}
 else if(l.kind==="heatmap"){
  const left=90,top=28,right=24,bottom=56,cw=Math.max(1,l.w-left-right)/l.z[0].length,ch=Math.max(1,l.h-top-bottom)/l.z.length;
  // 🌡️ no xlabels or ylabels (absent or null): no label on that axis, and a cell's title names only the labels there are
  const xlabels=l.xlabels??null,ylabels=l.ylabels??null;
  for(let y=0;y<l.z.length;y++){
   for(let x=0;x<l.z[y].length;x++){
    const v=l.z[y][x],where=[...(ylabels?[String(ylabels[y])]:[]),...(xlabels?[String(xlabels[x])]:[])],title=`${where.length?where.join(" / ")+": ":""}${v===null?"欠測":v}`;
    body+=`<rect x="${left+x*cw}" y="${top+y*ch}" width="${cw}" height="${ch}" fill="${heatColor(v,l.low,l.high,l.levels,l.palette)}"><title>${escape(title)}</title></rect>`;
    if(l.labels&&cw>=35&&ch>=24&&v!==null)body+=`<text x="${left+(x+0.5)*cw}" y="${top+(y+0.5)*ch}" text-anchor="middle" dominant-baseline="central" font-family="Meiryo,sans-serif" font-size="12" fill="#111827" stroke="#FFFFFF" stroke-width="2" paint-order="stroke">${escape(v)}</text>`}
   if(ylabels)body+=`<text x="${left-10}" y="${top+(y+0.5)*ch}" text-anchor="end" dominant-baseline="central" font-family="Meiryo,sans-serif" font-size="12">${escape(ylabels[y])}</text>`}
  for(let x=0;xlabels&&x<l.z[0].length;x++)body+=`<text x="${left+(x+0.5)*cw}" y="${l.h-bottom+20}" text-anchor="middle" font-family="Meiryo,sans-serif" font-size="12">${escape(xlabels[x])}</text>`;
  body+=`<text x="${left}" y="${l.h-5}" font-family="Meiryo,sans-serif" font-size="12">${escape(l.low)} → ${escape(l.high)} ・ ${l.levels?l.levels+"段階":"連続色"} ・ 欠測は透明</text>`}
 if(l.mono&&["text","image"].includes(l.kind)){
  const id="ink-"+hexId(l.id);
  body=`<defs><mask id="${id}" mask-type="alpha" maskUnits="userSpaceOnUse" x="0" y="0" width="${l.w}" height="${l.h}">${body}</mask></defs><rect width="${l.w}" height="${l.h}" fill="${l.fill}" mask="url(#${id})"/>`}
 return`<g data-layer="${escape(l.id)}" transform="translate(${l.x} ${l.y}) rotate(${l.rotation} ${l.w/2} ${l.h/2})" opacity="${l.opacity}">${body}</g>`}
function svg(scene,imageSource,scale=1){
 validate(scene);const size=outputSize(scene,scale);
 return`<svg xmlns="http://www.w3.org/2000/svg" width="${size.width}" height="${size.height}" viewBox="0 0 ${scene.width} ${scene.height}"><rect width="${scene.width}" height="${scene.height}" fill="${scene.background}"/>${scene.layers.map(l=>layerSVG(l,imageSource)).join("")}</svg>`}
// ✂️ An image's mosaic is made inside the crop's pixels (crop → mosaic → blur): its blocks start at the crop's corner, the rest stays as it is, unseen.
function mosaicSource(img,cell,levels,crop){
 const canvas=document.createElement("canvas");canvas.width=img.naturalWidth;canvas.height=img.naturalHeight;
 const ctx=canvas.getContext("2d",{willReadFrequently:true});ctx.drawImage(img,0,0);
 const[x,y,w,h]=imageCropRect({crop:crop??undefined},canvas.width,canvas.height),data=ctx.getImageData(x,y,w,h);data.data.set(mosaicRGBA(data.data,w,h,cell,levels));ctx.putImageData(data,x,y);
 return canvas.toDataURL("image/png")}
async function scenePng(scene,imageSource,scale=1){
 const size=outputSize(scene,scale),url=URL.createObjectURL(new Blob([svg(scene,imageSource,scale)],{type:"image/svg+xml"}));
 try{const img=new Image();await new Promise((resolve,reject)=>{img.onload=resolve;img.onerror=()=>reject(new StudioError("SVGの画像化に失敗しました"));img.src=url});
  const canvas=document.createElement("canvas");canvas.width=size.width;canvas.height=size.height;canvas.getContext("2d").drawImage(img,0,0);
  return await new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(new StudioError("PNG出力に失敗しました")),"image/png"))}
 finally{URL.revokeObjectURL(url)}}
const WRONG="画像形式またはMIME宣言が実データと一致しません",SAYS={bad_data_uri:"data URIが不正です",unsupported_type:"対応していない画像MIMEです",unsupported_format:WRONG,mismatch:WRONG,unreadable:"画像を読み取れません",
 "clipboard-unsupported":"このブラウザではクリップボードの読み取りに対応していません","clipboard-no-image":"クリップボードにPNG・JPEG・WebP画像または画像Base64テキストがありません"};
const refusal=category=>SAYS[category]??"Base64形式または容量が不正です";
// 📋 The text of a PNG / JPEG / WebP (a data URI or raw Base64), as {bytes, mime}
function imageText(text){const r=decodeImageText(text.replace(/\s+/g,""));if(!r.ok)throw Error(refusal(r.category));return{bytes:fromBase64(r.data),mime:r.mime}}
// 📥 clipboardPick with what went wrong in Japanese; take(bytes, mime) brings the picture in, and its own words are kept. The error carries the code.
async function clipboardImage(take,clipboard){
 let why;const got=await clipboardPick(clipboard,async(bytes,mime)=>{try{return await take(bytes,mime)}catch(error){why??=error.message;throw error}});
 if(got.ok)return got.imported;
 throw Object.assign(Error(got.category==="rejected"?why:got.category?"クリップボードの画像が不正です: "+refusal(got.category):SAYS[got.code]??got.code),{code:got.code})}
// 🖼️ The one way a picture comes in (📥 a file, the camera, the clipboard, a drop, a rich Markdown scene): a PNG / JPEG / WebP of at most 32 MiB
// whose bytes match its declared type, as a PNG shrunk to 4 MP and to `longest` px on its long side.
async function picture(file,longest=Infinity){
 if(!file.size||file.size>MAX_IMAGE)throw Error("画像は32MiB以下にしてください");
 const type=sniffImageMime(new Uint8Array(await file.slice(0,12).arrayBuffer()));
 if(!type||(file.type&&file.type.toLowerCase()!==type))throw Error(WRONG);
 const url=URL.createObjectURL(file),img=new Image();
 try{img.src=url;await img.decode()}finally{URL.revokeObjectURL(url)}
 const w=img.naturalWidth,h=img.naturalHeight,k=Math.min(1,longest/Math.max(w,h),Math.sqrt(4194304/(w*h))),canvas=document.createElement("canvas");
 canvas.width=Math.max(1,Math.floor(w*k));canvas.height=Math.max(1,Math.floor(h*k)); // floor: rounding never takes it past 4 MP
 canvas.getContext("2d").drawImage(img,0,0,canvas.width,canvas.height);
 return{src:canvas.toDataURL("image/png"),w:canvas.width,h:canvas.height}}
return {SCHEMA,clone,validate,textLayout,arrowGeometry,imageEffects,imageCropped,mosaicSource,layerSVG,svg,scenePng,pngPayload,imageText,clipboardImage,picture};
})();

const WorkbenchPixelGrid = (() => {
/* PSWB pixel-grid: a dot-art grid checked, resized, drawn as SVG and described for a PNG; Base64 length; PNG chunks. pysaiyanweboo.py (pixel_grid_*, base64_length) is the reference; this must agree. */
const PIXEL_GRID_SCHEMA="ironmate-pixel-grid/1";
function pixelGridValidate(value){
 const g=JSON.parse(JSON.stringify(value));
 if(!g||typeof g!=="object"||Array.isArray(g)||g.schema!==PIXEL_GRID_SCHEMA||![g.width,g.height].every(n=>Number.isInteger(n)&&n>=1&&n<=256))throw new Error("グリッドは1〜256セル／辺です。");
 if(!Array.isArray(g.colors)||!g.colors.length||g.colors.length>65536||g.colors.some(c=>typeof c!=="string"||!/^#[0-9a-f]{8}$/i.test(c)))throw new Error("色表は#RRGGBBAAで指定してください。");
 if(!Array.isArray(g.pixels)||g.pixels.length!==g.height||g.pixels.some(r=>!Array.isArray(r)||r.length!==g.width||r.some(i=>!Number.isInteger(i)||i<0||i>=g.colors.length)))throw new Error("色番号または行列の寸法が不正です。");
 return g}
function pixelGridResize(value,width,height){
 const g=pixelGridValidate(value);
 if(![width,height].every(n=>Number.isInteger(n)&&n>=1&&n<=256))throw new Error("幅・高さは1〜256の整数です。");
 const pixels=Array.from({length:height},(_,y)=>Array.from({length:width},(_,x)=>g.pixels[Math.min(g.height-1,Math.floor(((y+0.5)*g.height)/height))][Math.min(g.width-1,Math.floor(((x+0.5)*g.width)/width))]));
 return{...g,width,height,pixels,resampling:"nearest"}}
function pixelGridSvg(value,scale=1){
 const g=pixelGridValidate(value);
 if(!Number.isInteger(scale)||scale<1||scale>16)throw new Error("倍率は1〜16です。");
 const cells=[];
 g.pixels.forEach((row,y)=>row.forEach((i,x)=>{const c=g.colors[i],a=parseInt(c.slice(7),16)/255;if(a)cells.push(`<rect x="${x}" y="${y}" width="1" height="1" fill="${c.slice(0,7)}" fill-opacity="${a}"/>`)}));
 return`<svg xmlns="http://www.w3.org/2000/svg" width="${g.width*scale}" height="${g.height*scale}" viewBox="0 0 ${g.width} ${g.height}" shape-rendering="crispEdges">${cells.join("")}</svg>`}
function pixelGridRGBA(value,scale=1,scanlines=false){
 const g=pixelGridValidate(value);
 if(!Number.isInteger(scale)||scale<1||scale>16)throw new Error("倍率は1〜16です。");
 if(typeof scanlines!=="boolean")throw new Error("scanlines must be boolean");
 const table=g.colors.map(c=>Uint8Array.from([1,3,5,7],i=>parseInt(c.slice(i,i+2),16)));
 const width=g.width*scale,height=g.height*scale,stride=width*4+Number(scanlines);
 const out=new Uint8Array(height*stride);
 let y=0;
 for(const indices of g.pixels){
  const row=new Uint8Array(stride);let at=Number(scanlines);
  for(const i of indices)for(let k=0;k<scale;k++,at+=4)row.set(table[i],at);
  for(let k=0;k<scale;k++,y++)out.set(row,y*stride)
 }
 return out}
function pixelGridHeader(value){
 const g=pixelGridValidate(value),always=["schema","width","height","colors"];
 return Object.fromEntries([...always,"mask","palette","effect","resampling"].filter(k=>Object.hasOwn(g,k)&&(always.includes(k)||g[k]===null||(typeof g[k]==="string"&&/^[A-Za-z0-9_./-]{1,64}$/.test(g[k])))).map(k=>[k,g[k]]))}
function base64Length(bytes,dataUri=false){
 if(!Number.isSafeInteger(bytes)||bytes<0||bytes>Number.MAX_SAFE_INTEGER/2)throw new Error("ファイルサイズが大きすぎます。");
 return 4*Math.ceil(bytes/3)+(dataUri?22:0)}
function crc32(bytes){let c=0xffffffff;for(const b of bytes){c^=b;for(let k=0;k<8;k++)c=(c>>>1)^(c&1?0xedb88320:0)}return(c^0xffffffff)>>>0}
function pngChunk(type,body){
 const out=new Uint8Array(body.length+12),view=new DataView(out.buffer);
 view.setUint32(0,body.length);out.set(new TextEncoder().encode(type),4);out.set(body,8);view.setUint32(out.length-4,crc32(out.subarray(4,out.length-4)));
 return out}
return {canonical:pixelGridValidate,resize:pixelGridResize,svg:pixelGridSvg,rgba:pixelGridRGBA,base64Length,pngHeader:pixelGridHeader,pngChunk};
})();

function bindPixelEditor({ root, catalog, gridTools: C, save, saveOriginal, readOriginal, copyOrSave, pngPayload, status }) {
  // Palette slots are object parts (pswlib.object_part_colors.grid_slot_*); #ink selects the part.
  const $ = id => root.querySelector("#" + id);
  let grid, previous = null, baselineColors = null, imported = false;
  let pendingImport = null, renderedColors = null;
  const slotIds = ["ink", "region-from", "region-to"];
  const inkColorInputValue = hex8 => hex8.slice(0, 7);
  const mergeInkColor = (hex6, existing) => `${hex6}${(existing.length === 9 ? existing.slice(7) : "ff")}`;
  const action = (id, fn) => $(id).addEventListener("click", () =>
    Promise.resolve().then(fn).catch(error => status(error.message, true))
  );
  const choose = (id, items) => {
    $(id).replaceChildren(
      ...items.map(([value, text]) => new Option(text, value)),
    );
  };
  choose(
    "mask",
    catalog.masks.map((x) => [
      x,
      {
        triangle: "三角",
        diamond: "ひし形",
        cloud: "雲",
        circle: "丸",
        rock: "岩",
      }[x],
    ]),
  );
  $("mask").value = "cloud";
  choose(
    "size",
    catalog.sizes.map((x) => [x, `${x} × ${x}`]),
  );
  $("size").value = 32;
  choose(
    "effect",
    catalog.effects.map((x) => [
      x,
      {
        normal: "通常",
        shadow: "影",
        highlight: "ハイライト",
        outline: "輪郭",
      }[x],
    ]),
  );
  choose(
    "palette",
    Object.keys(catalog.palettes).map((x) => [
      x,
      `${x} / ${catalog.labels[x]}`,
    ]),
  );
  function draw() {
    const canvas = $("grid");
    canvas.width = grid.width;
    canvas.height = grid.height;
    const ctx = canvas.getContext("2d"),
      data = ctx.createImageData(grid.width, grid.height);
    data.data.set(C.rgba(grid));
    ctx.putImageData(data, 0, 0);
    // CSS scales the canvas; the backing pixels remain the original grid.
    $("width").value = grid.width;
    $("height").value = grid.height;
    $("grid-info").textContent =
      `${grid.width} × ${grid.height} cells · ${grid.colors.length} colors`;
    if (!renderedColors || renderedColors.length !== grid.colors.length ||
        grid.colors.some((color, i) => color !== renderedColors[i])) {
      const options = grid.colors.map((color, i) => [i, `${i} / ${color}`]);
      for (const id of slotIds) {
        const selected = $(id).value;
        choose(id, options);
        const index = selected === "" ? -1 : Number(selected);
        $(id).value = Number.isInteger(index) && index >= 0 && index < grid.colors.length
          ? index : id === "ink" ? Math.min(1, grid.colors.length - 1) : 0;
      }
      renderedColors = grid.colors;
    }
    if ($("ink-color")) $("ink-color").value = inkColorInputValue(grid.colors[Number($("ink").value)]);
    for (const id of ["region-x1", "region-x2"]) $(id).max = grid.width;
    for (const id of ["region-y1", "region-y2"]) $(id).max = grid.height;
  }
  function update(value, { baseline = false, fromImport = false } = {}) {
    const next = C.canonical(value);
    pendingImport = null;
    if (grid) previous = { grid, baselineColors, imported };
    grid = next;
    if (baseline || baselineColors === null) {
      baselineColors = next.colors.slice();
      imported = fromImport; // editor provenance, not serialized interpolation metadata
    }
    draw();
  }
  function generate() {
    const mask = $("mask").value,
      effect = $("effect").value,
      size = Number($("size").value),
      palette = $("palette").value;
    const rows = catalog.grids[`${mask}/${effect}/${size}`];
    // 📐 The catalog has only what PIXEL_GRID_MASK_BOUNDS lets each shape be drawn at (a cloud needs 16 or more)
    if (!rows) return status(`⚠️ この形は ${size} × ${size} では描けません。大きさを上げてください。`);
    update({
      schema: "ironmate-pixel-grid/1",
      mask,
      effect,
      palette,
      width: size,
      height: size,
      colors: catalog.palettes[palette],
      pixels: rows.map((r) => Array.from(r, Number)),
      resampling: "procedural_mask",
    }, { baseline: true });
    status(
      "Python版のプリセットから生成しました。クリックで色番号を編集できます。",
    );
  }
  async function png() {
    const scale = Number($("scale").value),
      g = C.canonical(grid),
      width = g.width * scale,
      height = g.height * scale;
    // Direct RGBA encoding preserves hidden RGB in transparent cells, unlike Canvas exports.
    if (!globalThis.CompressionStream)
      throw Error(
        "PNG出力にはCompressionStream対応ブラウザが必要です。JSON / SVG保存を利用できます。",
      );
    const bytes = C.rgba(g, scale, true);
    const compressed = await new Response(
      new Blob([bytes]).stream().pipeThrough(new CompressionStream("deflate")),
    ).arrayBuffer();
    const ihdr = new Uint8Array(13),
      view = new DataView(ihdr.buffer);
    view.setUint32(0, width);
    view.setUint32(4, height);
    ihdr[8] = 8;
    ihdr[9] = 6;
    const metadata =
      "ironmate\0" +
      JSON.stringify(C.pngHeader(g)).replace(
        /[\u007f-\uffff]/g,
        (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"),
      );
    return new Blob(
      [
        new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]),
        C.pngChunk("IHDR", ihdr),
        C.pngChunk("tEXt", new TextEncoder().encode(metadata)),
        C.pngChunk("IDAT", new Uint8Array(compressed)),
        C.pngChunk("IEND", new Uint8Array()),
      ],
      { type: "image/png" },
    );
  }
  action("generate", generate);
  action("resize", () => {
    update(C.resize(grid, Number($("width").value), Number($("height").value)));
    status("最近傍でサイズ変更しました。縮小は不可逆です。");
  });
  action("recolor", () => {
    if (grid.colors.length > 5)
      throw Error("配色IDの置換は5役割までのグリッドに対応します。");
    update({
      ...grid,
      palette: $("palette").value,
      colors: catalog.palettes[$("palette").value],
    });
    status("色番号を保持して配色を変更しました。");
  });
  action("reset-ink-color", () => {
    if (!baselineColors) return;
    const i = Number($("ink").value);
    const colors = grid.colors.slice();
    if (i >= baselineColors.length) return status("この色番号に元の色はありません。");
    colors[i] = baselineColors[i];
    update({ ...grid, colors });
    status("選択した色番号を元の色に戻しました。");
  });
  action("reset-all-colors", () => {
    if (!baselineColors) return;
    update({ ...grid, colors: baselineColors.map(c => c) });
    status("色表を開いたとき／生成時の色に戻しました。");
  });
  const regionSlot = id => {
    const raw = $(id).value, index = Number(raw);
    if (raw === "" || !Number.isInteger(index) || index < 0 || index >= grid.colors.length)
      throw Error("色番号を選んでください。");
    return index;
  };
  action("region-nearest", () => {
    const from = regionSlot("region-from");
    const color = grid.colors[from].toLowerCase();
    const channels = value => [1, 3, 5].map(pos => parseInt(value.slice(pos, pos + 2), 16));
    const ref = channels(color);
    let best = -1, bestScore = Infinity;
    for (const [index, value] of grid.colors.entries()) {
      if (index === from || value.toLowerCase().slice(7) !== color.slice(7)) continue;
      const score = channels(value).reduce((sum, byte, n) => sum + (byte - ref[n]) ** 2, 0);
      if (score < bestScore) { bestScore = score; best = index; }
    }
    if (best === -1) return status("同じ透明度の別の色番号がありません。");
    $("region-to").value = String(best);
    status("近い色番号を候補にしました。まだ変更していません。");
  });
  action("region-recolor", () => {
    const from = regionSlot("region-from"), to = regionSlot("region-to");
    const coordinate = (id, limit) => {
      const raw = $(id).value, n = Number(raw);
      if (raw === "" || !Number.isInteger(n) || n < 1 || n > limit)
        throw Error("範囲は画像内の整数で指定してください。");
      return n - 1;
    };
    const x1 = coordinate("region-x1", grid.width), x2 = coordinate("region-x2", grid.width);
    const y1 = coordinate("region-y1", grid.height), y2 = coordinate("region-y2", grid.height);
    if (x1 > x2 || y1 > y2) throw Error("範囲は左上から右下の順で指定してください。");
    if (from === to) return status("同じ色番号のため、変更していません。");
    let next = null, changed = 0;
    for (let y = y1; y <= y2; y++) for (let x = x1; x <= x2; x++) {
      if (grid.pixels[y][x] !== from) continue;
      next ??= C.canonical(grid);
      next.pixels[y][x] = to;
      changed++;
    }
    if (!next) return status("この範囲に指定した色番号はありません。");
    next.resampling = "edited";
    update(next);
    status(`${changed}マスを変更しました。「ひとつ戻す」で元に戻せます。`);
  });
  action("undo-grid", () => {
    if (previous) {
      pendingImport = null;
      const current = { grid, baselineColors, imported };
      ({ grid, baselineColors, imported } = previous);
      previous = current;
      draw();
      status("ひとつ前の状態に戻しました。");
    }
  });
  action("grid-toon", async () => status(`${await saveOriginal("ironmate-grid", C.canonical(grid))}で保存しました。`));
  action("grid-svg", () =>
    save("ironmate-grid.svg", C.svg(grid, Number($("scale").value)), "image/svg+xml"),
  );
  action("grid-png", async () =>
    save("ironmate-grid.png", await png(), "image/png"),
  );
  action("grid-base64", async () => {
    const blob = await png(),
      bytes = new Uint8Array(await blob.arrayBuffer());
    const copied = await copyOrSave(pngPayload(bytes).dataUri, "ironmate-grid.base64.txt");
    status(
      `PNG ${blob.size.toLocaleString()} bytes / data URI ${C.base64Length(blob.size, true).toLocaleString()}文字を${copied ? "コピー" : ".txt で保存"}しました。`,
    );
  });
  $("grid").addEventListener("click", (e) => {
    const bounds = e.currentTarget.getBoundingClientRect(),
      x = Math.min(
        grid.width - 1,
        Math.floor(((e.clientX - bounds.left) * grid.width) / bounds.width),
      ),
      y = Math.min(
        grid.height - 1,
        Math.floor(((e.clientY - bounds.top) * grid.height) / bounds.height),
      ),
      ink = $("ink").value;
    const next = C.canonical(grid);
    next.pixels[y][x] = Number(ink);
    next.resampling = "edited";
    update(next);
    status("セルを編集しました。");
  });
  $("ink").addEventListener("change", () => {
    if ($("ink-color")) $("ink-color").value = inkColorInputValue(grid.colors[Number($("ink").value)]);
  });
  if ($("ink-color")) {
    $("ink-color").addEventListener("input", () => {
      const i = Number($("ink").value);
      const colors = grid.colors.slice();
      colors[i] = mergeInkColor($("ink-color").value, grid.colors[i]);
      update({ ...grid, colors, resampling: grid.resampling || "edited" });
      status("色番号の色を変更しました（ピクセル番号はそのまま）。");
    });
  }
  $("grid-file").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    const request = {};
    pendingImport = request;
    try {
      if (file.size > 4 * 1024 * 1024) throw Error("グリッドは4MiB以下です。");
      const contents = await readOriginal(await file.text());
      if (pendingImport !== request) return;
      update(contents, { baseline: true, fromImport: true });
      status("グリッドを読み込みました。");
    } catch (err) {
      if (pendingImport === request) status(err.message, true);
    } finally {
      if (pendingImport === request) pendingImport = null;
    }
  });
  generate();
  // ✏️ edited: cells painted, colours changed or a picture imported since the last preset, so 📚 asks before drawing over it
  return { get grid() { return C.canonical(grid); }, png,
    get edited() { return !!grid && (imported || grid.resampling !== "procedural_mask" || grid.colors.some((c, i) => c !== baselineColors[i])); } };
}

function buildIronmateCatalog() {
  const [rows, catalog] = JSON.parse(document.getElementById("workbench-presets").textContent);
  for (const key of Object.keys(catalog.grids)) {
    catalog.grids[key] = catalog.grids[key].map(index => rows[index]);
  }
  return catalog;
}
// 📜 ui-toon (PySaiyanWeBoo's bridge to Ironmate, chrome_html): the page asks; a host that holds Ironmate's TOON reader/writer (and,
// for 📤 PPTX, op "pptx", its deck writer page_ooxml.deck_file) claims the event (preventDefault) and answers resolve(text or value) /
// reject(error). Nobody claims it → the caller keeps JSON (a PPTX needs the host).
function toonViaHost(op, input, target = document) {
  return new Promise((resolve, reject) => {
    if (target.dispatchEvent(new CustomEvent("ui-toon", { cancelable: true, detail: { op, input, resolve, reject } })))
      reject(Error("no TOON host"));
  });
}
// 📜 A work's original: saved as TOON, or as the same JSON where no host writes TOON; opened from either. One way for the deck and the dot art.
async function saveOriginal(name, value) {
  try {
    save(name + ".toon", await toonViaHost("dump", value), "text/plain;charset=utf-8");
    return "TOON";
  } catch {
    save(name + ".json", JSON.stringify(value), "application/json");
    return "JSON";
  }
}
async function readOriginal(text) {
  return /^[{[]/.test(text.trimStart()) ? JSON.parse(text)
    : toonViaHost("parse", text).catch(() => { throw Error("TOON を読めませんでした（JSON なら開けます）。"); });
}
// 📋 Copied as text, or saved as .txt where the device refuses the clipboard. true: it is on the clipboard.
async function copyOrSave(text, name) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    save(name, text, "text/plain");
    return false;
  }
}
function save(name, data, type) {
  const url = URL.createObjectURL(data instanceof Blob ? data : new Blob([data], { type })),
    a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
/* 👾 the dot-art editor (the editor's page): browser only. */
if (typeof document !== "undefined" && document.getElementById("pixel-editor")) (function () {
"use strict";
  const $ = (id) => document.getElementById(id);
  const C = WorkbenchPixelGrid;
  const status = (text, error = false) => {
    const output = $("pixel-status");
    output.textContent = text;
    output.dataset.error = error;
  };
  const action = (id, fn) =>
    $(id).addEventListener("click", () =>
      Promise.resolve()
        .then(fn)
        .catch((e) => status(e.message, true)),
    );
  const editor = $("pixel-editor");
  editor.addEventListener("toggle", function start() {
    if (!editor.open) return;
    editor.removeEventListener("toggle", start);
    const workbench = bindPixelEditor({
      root: $("pixels"), catalog: buildIronmateCatalog(), gridTools: C, save, saveOriginal, readOriginal, copyOrSave,
      pngPayload: StudioCore.pngPayload, status,
    });
    window.IronmateWorkbench = workbench;
    action("place-grid", async () => {
      const art = new File([await workbench.png()], "ドット絵.png", { type: "image/png" });
      if (await window.IronmateSlideStudio.act("pixels", art)) editor.open = false; // 👾 → this page, crisp
    });
  });
  // 📚 a shape picked in the pull-down at the top of the deck: 👾 opens (bound on its first toggle) and draws it from the presets
  let shown = "";
  $("pixel-library")?.addEventListener("change", (event) => {
    const mask = event.target.value;
    if (!mask) return;
    if (window.IronmateWorkbench?.edited && !confirm("編集中のドット絵を、選んだ形で描き直しますか？")) { event.target.value = shown; return; }
    shown = mask;
    const draw = () => { $("mask").value = mask; $("generate").click(); };
    if (editor.open) draw();
    else { editor.addEventListener("toggle", draw, { once: true }); editor.open = true; }
  });
})();


/* ⬇️ pysaiyanweboo */
(() => {
/* A rotary dial over a range input (dial_html): drag around its centre, turn the wheel, or use the range's own keys. Value and events stay the input's. */
function dialAngle(value,min,max){const span=max-min;const t=span>0?(Number(value)-min)/span:0;return -135+270*Math.min(1,Math.max(0,t))}
function dialValue(angle,min,max,step){const t=(Math.min(135,Math.max(-135,angle))+135)/270,raw=min+t*(max-min),s=step>0?step:1;
 const v=min+Math.round((raw-min)/s)*s;return Math.min(max,Math.max(min,Number(v.toFixed(6))))}
function bindDial(root=document){
 for(const dial of root.querySelectorAll("[data-ui-dial]")){const input=dial.querySelector('input[type="range"]');if(!input||dial.dataset.uiDialBound)continue;dial.dataset.uiDialBound="";
  const num=k=>Number(input[k])||0,paint=()=>dial.style.setProperty("--ui-dial-angle",dialAngle(input.value,num("min"),num("max"))+"deg");
  const turn=(x,y)=>{const r=dial.getBoundingClientRect(),a=Math.atan2(x-(r.left+r.width/2),(r.top+r.height/2)-y)*180/Math.PI;
   const v=dialValue(a,num("min"),num("max"),Number(input.step)||0);if(String(v)===input.value)return;input.value=v;input.dispatchEvent(new Event("input",{bubbles:true}));input.dispatchEvent(new Event("change",{bubbles:true}))};
  dial.addEventListener("pointerdown",e=>{if(e.button)return;e.preventDefault();dial.setPointerCapture(e.pointerId);dial.dataset.uiDialDrag="";input.focus({preventScroll:true});turn(e.clientX,e.clientY)});
  dial.addEventListener("pointermove",e=>{if("uiDialDrag"in dial.dataset)turn(e.clientX,e.clientY)});
  for(const t of["pointerup","pointercancel","lostpointercapture"])dial.addEventListener(t,()=>{delete dial.dataset.uiDialDrag});
  dial.addEventListener("wheel",e=>{e.preventDefault();e.deltaY<0?input.stepUp():input.stepDown();input.dispatchEvent(new Event("input",{bubbles:true}));input.dispatchEvent(new Event("change",{bubbles:true}))},{passive:false});
  input.addEventListener("input",paint);paint()}}
if(typeof document!=="undefined")bindDial();
/* 🧭 Page controls (pager_html): every variant is in the markup and the stylesheet shows one, so data-ui-pager switches it with no reload.
 pagerIndex takes pager_index's steps; a change sends ui-pager {index, count}; pagerSet(el, index, count) follows a change the page made itself. */
function pagerIndex(index,count,action,wrap=false){const last=Math.max(0,count-1);
 if(typeof action==="number")return Math.min(last,Math.max(0,Math.trunc(action)));
 if(action==="first"||action==="last")return action==="first"?0:last;
 if(action!=="prev"&&action!=="next")throw Error("unknown pager action: "+action);
 const target=index+(action==="next"?1:-1);return wrap&&count>0?((target%count)+count)%count:Math.min(last,Math.max(0,target))}
function pagerSet(el,index=Number(el.dataset.uiPagerIndex)||0,count=Number(el.dataset.uiPagerCount)||1){
 count=Math.max(1,Math.trunc(count));index=pagerIndex(0,count,index);const wrap="uiPagerWrap"in el.dataset;el.dataset.uiPagerIndex=index;el.dataset.uiPagerCount=count;
 for(const b of el.querySelectorAll("[data-ui-pager-go]"))b.disabled=pagerIndex(index,count,b.dataset.uiPagerGo,wrap)===index;
 for(const o of el.querySelectorAll('output[data-ui-pager-part="page"]'))o.textContent=`${index+1}/${count}`;
 for(const dots of el.querySelectorAll('[data-ui-pager-part="dots"]')){const word=dots.dataset.uiPagerWord||"Page";
  while(dots.children.length<count)dots.append(Object.assign(document.createElement("button"),{type:"button"}));
  while(dots.children.length>count)dots.lastElementChild.remove();
  [...dots.children].forEach((d,i)=>{d.dataset.uiPagerTo=i;d.textContent=i===index?"●":"○";d.title=`${word} ${i+1}`;d.setAttribute("aria-label",d.title);
   i===index?d.setAttribute("aria-current","page"):d.removeAttribute("aria-current")})}
 for(const r of el.querySelectorAll('input[type="range"]')){r.max=Math.max(2,count);r.disabled=count<2;
  if(r.value!==String(index+1)){r.value=index+1;r.dispatchEvent(new Event("input"))}}}
function bindPager(root=document){
 for(const el of root.querySelectorAll("[data-ui-pager]")){if("uiPagerBound"in el.dataset)continue;el.dataset.uiPagerBound="";
  const go=action=>{const index=Number(el.dataset.uiPagerIndex)||0,count=Number(el.dataset.uiPagerCount)||1,next=pagerIndex(index,count,action,"uiPagerWrap"in el.dataset);
   pagerSet(el,next,count);if(next!==index)el.dispatchEvent(new CustomEvent("ui-pager",{bubbles:true,detail:{index:next,count}}))};
  el.addEventListener("pointerdown",e=>{if(e.target.closest("button"))e.preventDefault()});
  el.addEventListener("click",e=>{const b=e.target.closest("[data-ui-pager-go],[data-ui-pager-to]");if(b&&!b.disabled)go(b.dataset.uiPagerGo??Number(b.dataset.uiPagerTo))});
  el.addEventListener("input",e=>{if(e.target.type==="range")go(Number(e.target.value)-1)});
  if("uiPagerKeys"in el.dataset)document.addEventListener("keydown",e=>{const action={ArrowLeft:"prev",ArrowRight:"next",Home:"first",End:"last"}[e.key];
   if(!action||e.defaultPrevented||e.altKey||e.ctrlKey||e.metaKey||!el.isConnected||e.target.closest?.("input,textarea,select,[contenteditable]"))return;e.preventDefault();go(action)});
  pagerSet(el)}}
if(typeof document!=="undefined")bindPager();
/** Set text-only content. User-controlled values are never interpreted as HTML. */
function setText(target,value){const node=typeof target==="string"?document.querySelector(target):target;if(node)node.textContent=String(value)}
/** Serialize a value for human-readable text output. */
function prettyJson(value){return JSON.stringify(value,null,2)}
/** Copy a value as text; falls back to a hidden textarea where the async clipboard is missing (plain http, old WebViews). Once copied,
 document hears pswb-copied ({text}): a chrome's 📋 keeps it. */
async function copyText(value){const text=String(value);try{await navigator.clipboard.writeText(text)}catch(error){const box=document.createElement("textarea");box.value=text;box.setAttribute("readonly","");box.style.cssText="position:fixed;opacity:0";try{document.body.append(box);box.select();if(typeof document.execCommand!=="function"||!document.execCommand("copy"))throw error}finally{box.remove()}}document.dispatchEvent(new CustomEvent("pswb-copied",{detail:{text}}))}
/** 💾 One value this page keeps in this browser, best effort: storage that is off, full or private keeps nothing and throws nothing.
 keeper(key) is [read, write]: read() is the text kept (null when none), write(text) keeps it (null lets it go) and says whether it held. */
function keeper(key){
 const box=()=>{try{return globalThis.localStorage??null}catch{return null}};
 return[()=>{try{return box()?.getItem(key)??null}catch{return null}},
  text=>{try{const b=box();if(!b)return false;if(text==null)b.removeItem(key);else b.setItem(key,String(text));return true}catch{return false}},
  ()=>{try{return Object.keys(box()??{})}catch{return[]}}]}
/** 🔗 Whether a part binds el for the first time on this page: once("sheet", dialog). One registry per page, so every copy of a module
 (a view's inline one and the file) binds an element once. */
function once(kind,el){
 const seen=(globalThis[Symbol.for("pysaiyanweboo.once")]??={})[kind]??=new WeakSet();
 return!seen.has(el)&&!!seen.add(el)}
/** [data-ui-copy] copies the <pre> of its .ui-code box with copyText; the button shows data-ui-copied (or data-ui-copy-failed) for a moment. Returns the buttons. */
function bindCopy(root=document){
 const buttons=[...root.querySelectorAll("[data-ui-copy]")];
 const source=button=>button.closest(".ui-code")?.querySelector("pre");
 for(const button of buttons){
  if(!source(button)||!once("copy",button))continue;
  const label=button.textContent;
  button.addEventListener("click",async()=>{
   const pre=source(button);if(!pre)return;
   let ok=true;try{await copyText(pre.textContent)}catch{ok=false}
   button.textContent=(ok?button.dataset.uiCopied:button.dataset.uiCopyFailed)||label;
   setTimeout(()=>{button.textContent=label},1600);
  });
 }
 return buttons;
}
/** Float the existing controls during an owner's operation; no player, timer or copied buttons.
 *  Without manual popovers they remain inline. The owner still starts/stops its own work.
 *  Returning inline preserves focus if it was within the controls and the view is still visible. */
function bindOperationBar(element,{hiddenWhenIdle=false}={}){
 if(!element||typeof element.showPopover!=="function"||typeof element.hidePopover!=="function"){if(element&&hiddenWhenIdle)element.hidden=true;return()=>false}
 const key="__pswbOperationBar",ownerKey="__pswbOperationBarOwner";
 if(element.hasAttribute("popover")&&!hiddenWhenIdle&&!element[key])return()=>false;
 const doc=element.ownerDocument,view=doc.defaultView,pin=element.querySelector?.("[data-ui-operation-pin]");
 // A framed bar is fixed to its own viewport, which may extend beyond the host viewport.
 // Only a directly accessible host can safely supply its visible geometry; otherwise stay inline.
 const framed=!!view?.parent&&view.parent!==view;
 const frame=(()=>{try{return view?.frameElement||null}catch{return null}})(),host=frame?.ownerDocument.defaultView,viewport=host?.visualViewport;
 if(framed&&(!host||host.parent!==host)){if(hiddenWhenIdle)element.hidden=true;return()=>false}
 if(!once("operation-bar",element))return element[key]??(()=>false);
 const clearFit=()=>{if(frame){element.style.removeProperty("--ui-operation-clip-top");element.style.removeProperty("--ui-operation-clip-bottom")}};
 const fit=()=>{
  if(!frame||!host)return true;
  if(!frame.isConnected||frame.closest("[hidden],[inert],[aria-hidden=true]")||host.getComputedStyle(frame).visibility!=="visible")return false;
  const rect=frame.getBoundingClientRect(),origin=rect.top+frame.clientTop;
  let top=viewport?.offsetTop??0,bottom=top+(viewport?.height??host.innerHeight);
  let left=viewport?.offsetLeft??0,right=left+(viewport?.width??host.innerWidth);
  // CSS-pixel positioning cannot safely represent a transformed or horizontally clipped host.
  if(Math.abs(rect.width-frame.offsetWidth)>1||Math.abs(rect.height-frame.offsetHeight)>1)return false;
  for(let node=frame;node&&node!==host.document.documentElement;node=node.parentElement){
   const style=host.getComputedStyle(node);
   if(style.transform!=="none"||style.rotate&&style.rotate!=="none"||style.scale&&style.scale!=="none"||style.translate&&style.translate!=="none")return false;
   if(node===frame)continue;
   const box=node.getBoundingClientRect(),x=box.left+node.clientLeft,y=box.top+node.clientTop;
   if(style.overflowX!=="visible"){left=Math.max(left,x);right=Math.min(right,x+node.clientWidth)}
   if(style.overflowY!=="visible"){top=Math.max(top,y);bottom=Math.min(bottom,y+node.clientHeight)}
  }
  if(rect.left<left-1||rect.right>right+1)return false;
  const clipTop=Math.max(0,top-origin),clipBottom=Math.max(0,origin+view.innerHeight-bottom);
  element.style.setProperty("--ui-operation-clip-top",clipTop+"px");
  element.style.setProperty("--ui-operation-clip-bottom",clipBottom+"px");
  // The 88px inset/padding allowance plus one 48px touch control must still fit.
  return frame.isConnected&&rect.width>0&&view.innerHeight-clipTop-clipBottom>=136
 };
 const refit=()=>{if(!fit())depart()};
 if(hiddenWhenIdle)element.setAttribute("popover","manual");
 let open=false;
 const pressed=()=>pin?.setAttribute("aria-pressed",String(open));
 const visible=()=>element.isConnected&&!element.closest("[hidden],[inert],[aria-hidden=true]")&&!doc.documentElement?.hasAttribute("data-ui-view-loading");
 const restore=(focus,allowed)=>{if(allowed&&focus&&!doc.hidden&&visible()&&doc.activeElement!==focus&&!focus.disabled)focus.focus({preventScroll:true})};
 const focused=()=>element.contains(doc.activeElement)?doc.activeElement:null;
 const listen=on=>{
  const method=on?"addEventListener":"removeEventListener";
  doc[method]("ui-view-loading",depart);doc[method]("ui-view",check);doc[method]("ui-chrome-view",check);
  doc[method]("visibilitychange",check);view?.[method]("pagehide",depart);element[method]("toggle",toggled);
  host?.[method]("scroll",refit,true);host?.[method]("resize",refit);if(host)view?.[method]("resize",refit);
  viewport?.[method]("scroll",refit);viewport?.[method]("resize",refit);
  frame?.ownerDocument[method]("ui-view-loading",depart);frame?.ownerDocument[method]("ui-chrome-view",refit);
  host?.[method]("pagehide",depart);
 };
 const close=restoreFocus=>{
  if(!open)return false;
  const focus=focused();open=false;pressed();listen(false);if(doc[ownerKey]===depart)delete doc[ownerKey];
  try{element.hidePopover()}catch{}
  if(!hiddenWhenIdle)element.removeAttribute("popover");clearFit();restore(focus,restoreFocus);return false
 };
 const depart=()=>close(false),check=()=>{if(doc.hidden||!visible())depart()},toggled=event=>{if(event.newState==="closed")close(true)};
 const set=(active,onlyIfFree=false)=>{
  if(!active)return close(true);
  if(open)return true;
  if(doc.hidden||!visible()||(onlyIfFree&&doc[ownerKey]))return false;
  if(!fit()){clearFit();return false}
  const focus=focused();
  try{element.setAttribute("popover","manual");element.showPopover();open=true;doc[ownerKey]?.();doc[ownerKey]=depart;pressed();listen(true);restore(focus,true);return true}
  catch{if(!hiddenWhenIdle)element.removeAttribute("popover");clearFit();restore(focus,true);return false}
 };
 if(pin){pin.hidden=false;pressed();pin.addEventListener("click",()=>set(!open))}
 element[key]=set;return set
}
/** Buttons with data-ui-toggle flip aria-pressed on click (memory only: nothing is saved); data-label-on / data-label-off, when present, rename the button. */
function bindToggles(root=document){return[...root.querySelectorAll("[data-ui-toggle]")].map(b=>{const sync=()=>{const label=b.getAttribute("aria-pressed")==="true"?b.dataset.labelOn:b.dataset.labelOff;if(label){b.setAttribute("aria-label",label);b.title=label}};b.addEventListener("click",()=>{b.setAttribute("aria-pressed",String(b.getAttribute("aria-pressed")!=="true"));sync()});sync();return b})}
/** Switch data-ui-theme on <body> with no reload: controls are <select data-ui-theme-switch> or radios named ui-theme. The choice is remembered (keeper: this browser, best effort) and marked on <body> as data-ui-theme-chosen. An empty-valued option means "the page's own theme" (data-ui-theme-page, by default the theme at bind time; see pageTheme): choosing it forgets the choice. Returns the theme in effect. */
function bindTheme(root=document,{key="pswb-theme"}={}){const body=document.body,controls=[...root.querySelectorAll("[data-ui-theme-switch],input[name=ui-theme]")];const known=name=>controls.some(c=>c.tagName==="SELECT"?[...c.options].some(o=>o.value===name):c.value===name);if(body.dataset.uiThemePage===undefined)body.dataset.uiThemePage=body.dataset.uiTheme||"";const sync=()=>{const chosen=body.dataset.uiThemeChosen;for(const c of controls){if(c.tagName==="SELECT")c.value=chosen===undefined&&[...c.options].some(o=>o.value==="")?"":body.dataset.uiTheme;else c.checked=c.value===body.dataset.uiTheme}};const choose=name=>{if(name){body.dataset.uiThemeChosen=name;body.dataset.uiTheme=name}else{delete body.dataset.uiThemeChosen;body.dataset.uiTheme=body.dataset.uiThemePage}};const[read,write]=keeper(key),saved=read();if(saved&&known(saved))choose(saved);sync();for(const c of controls)c.addEventListener("change",()=>{if(!known(c.value))return;choose(c.value);sync();write(c.value||null)});return body.dataset.uiTheme}
/** Switch data-ui-labels on <body> with no reload: "emoji" (the default: icon faces) or "words" (as on a PC: every [data-ui-word] shows its short word instead of its face; CSS in components.css). Buttons with data-ui-labels-switch flip it (aria-pressed is true while words show), and so does a header row whose key is "labels" (the ui-chrome-action event): the header's 🔘 switch 🔤 sends "on" (words) or "off" (icons), a row with no value flips. A change is remembered (keeper) and told to the header (ui-chrome-switch), so its switch says what is in effect. Returns the labels in effect. */
function bindLabels(root=document,{key="pswb-labels"}={}){const body=document.body,buttons=[...root.querySelectorAll("[data-ui-labels-switch]")];const show=v=>{body.dataset.uiLabels=v==="words"?"words":"emoji";for(const b of buttons)b.setAttribute("aria-pressed",String(body.dataset.uiLabels==="words"));return body.dataset.uiLabels};const[read,write]=keeper(key);show(read()||body.dataset.uiLabels);const tell=()=>document.dispatchEvent(new CustomEvent("ui-chrome-switch",{detail:{key:"labels",value:body.dataset.uiLabels==="words"?"on":"off"}})),set=v=>{write(show(v));tell()},flip=()=>set(body.dataset.uiLabels==="words"?"emoji":"words");for(const b of buttons)b.addEventListener("click",flip);document.addEventListener("ui-chrome-action",e=>{if(!e.detail||e.detail.key!=="labels")return;const v=e.detail.value;if(v==="on"||v==="off")set(v==="on"?"words":"emoji");else flip()});document.addEventListener("ui-chrome-view",tell);setTimeout(tell,0);return body.dataset.uiLabels}
/** A toolbar from toolbar_html(): a click on a [data-act] control calls run(act), a button with candidates too (a mode such as 🔷 on a canvas becomes the tool as its row opens; a page with nothing to do for it ignores the name). A button with data-candidates opens its candidates in the toolbar's one candidate row ([data-ui-candidates]), right under its own row; pressing it again closes them. A candidate calls run(its data-acts entry) or, when it names no action, run(the button's act, the candidate's face), and data-close hides the row after the pick. Each candidate's words (data-words, "|"-separated) are its title, aria-label and, up to "（", its data-ui-word. Pressing a control keeps the focus where it was, so a text being typed stays open. A candidate whose act has a chooser ([data-ui-file], from a candidate with accept) opens it instead, and the chosen File runs run(act, file). Returns {offer(button), close(), choose(act)}: choose opens an act's chooser from the page (a host's key). */
function bindToolbar(root,run){const row=root.querySelector("[data-ui-candidates]"),files={};for(const f of root.querySelectorAll("[data-ui-file]")){files[f.dataset.uiFile]=f;f.addEventListener("change",()=>{const x=f.files&&f.files[0];f.value="";if(x)run(f.dataset.uiFile,x)})}const close=()=>{if(!row)return;row.hidden=true;row.dataset.tool="";row.replaceChildren()};const offer=b=>{if(!row)return;if(row.dataset.tool===b.dataset.act&&!row.hidden)return close();const faces=b.dataset.candidates.split(" "),acts=(b.dataset.acts||"").split(" "),words=(b.dataset.words||"").split("|");row.dataset.tool=b.dataset.act;b.closest(".ui-toolbar-row").after(row);row.hidden=false;row.replaceChildren(...faces.map((face,i)=>{const c=document.createElement("button");c.type="button";c.textContent=face;const said=words[i]||face;c.title=said;c.setAttribute("aria-label",said);if(words[i])c.dataset.uiWord=said.split("（")[0];c.addEventListener("click",()=>{if(files[acts[i]])files[acts[i]].click();else if(acts[i])run(acts[i]);else run(b.dataset.act,face);if("close"in b.dataset)close()});return c}))};root.addEventListener("pointerdown",e=>{if(e.target.closest("button,a"))e.preventDefault()});root.addEventListener("click",e=>{const b=e.target.closest("[data-act]");if(!b||!root.contains(b)||b.disabled)return;if(b.dataset.candidates)offer(b);run(b.dataset.act)});return{offer,close,choose:a=>files[a]&&files[a].click()}}
/** Tell bindTheme which theme is the page's own (a page whose own look changes, such as display modes): it shows unless the visitor chose one. Returns the theme in effect. */
function pageTheme(name){const body=document.body;body.dataset.uiThemePage=name;if(body.dataset.uiThemeChosen===undefined)body.dataset.uiTheme=name;return body.dataset.uiTheme}
/** Mark on-screen elements with data-lit (IntersectionObserver); CSS decides what lit looks like. Without IntersectionObserver every element counts as lit. Returns a stop function. */
function observeLit(targets,{threshold=0.4,root=null}={}){const nodes=typeof targets==="string"?[...document.querySelectorAll(targets)]:[...targets];if(typeof IntersectionObserver==="undefined"){for(const n of nodes)n.dataset.lit="";return()=>{}}const io=new IntersectionObserver(entries=>{for(const e of entries){if(e.isIntersecting)e.target.dataset.lit="";else delete e.target.dataset.lit}},{threshold,root});for(const n of nodes)io.observe(n);return()=>io.disconnect()}
/** Click-to-enlarge for <a href="full.png"><img alt="..."></a> items inside [data-ui-lightbox]: one <dialog>; Esc, the backdrop and the close button shut it, arrows, buttons and a 48px swipe step through. Returns {open, close, dialog}, or null without items or <dialog>. */
function bindLightbox(root=document){const items=[...root.querySelectorAll("[data-ui-lightbox] a[href]")];if(!items.length||typeof HTMLDialogElement==="undefined")return null;const dialog=document.createElement("dialog");dialog.className="ui-lightbox";dialog.setAttribute("closedby","any");dialog.setAttribute("aria-label","Image viewer");dialog.innerHTML='<img alt=""><p class="ui-muted"></p><div class="ui-lightbox-bar"><button class="ui-button" type="button" data-step="-1" aria-label="Previous">\u2190</button><button class="ui-button" type="button" data-step="1" aria-label="Next">\u2192</button><button class="ui-button" type="button" data-step="0" aria-label="Close">\u00d7</button></div>';const img=dialog.querySelector("img"),note=dialog.querySelector("p");let at=0,x=null;const show=i=>{at=(i+items.length)%items.length;const a=items[at],t=a.querySelector("img");img.src=a.href;img.alt=note.textContent=t?t.alt:""};const open=i=>{show(i);if(!dialog.open)dialog.showModal()};items.forEach((a,i)=>a.addEventListener("click",e=>{e.preventDefault();open(i)}));dialog.addEventListener("click",e=>{const b=e.target.closest("[data-step]");if(b){const s=Number(b.dataset.step);if(s)show(at+s);else dialog.close()}else if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close()}});dialog.addEventListener("keydown",e=>{if(e.key==="ArrowLeft")show(at-1);if(e.key==="ArrowRight")show(at+1)});dialog.addEventListener("pointerdown",e=>{x=e.clientX});dialog.addEventListener("pointerup",e=>{if(x!==null&&Math.abs(e.clientX-x)>=48)show(at+(e.clientX<x?1:-1));x=null});document.body.append(dialog);return{open,close:()=>dialog.close(),dialog}}
/** One output slot per workshop (studio_html's [data-ui-studio-output]). mount(node) replaces whatever was shown; unmount() empties it. */
function bindStudioOutput(root=document){const slot=typeof root==="string"?document.querySelector(root):root.querySelector?.("[data-ui-studio-output]")??(root.matches?.("[data-ui-studio-output]")?root:null);if(!slot)return null;return{slot,mount(node){slot.replaceChildren(node);slot.hidden=false;return slot},unmount(){slot.replaceChildren();return slot}}}
function bindArtifactTabs(root,{read,select,close,move,add,list,wrap=false}={}){
 const rail=root.querySelector("[data-ui-artifact-rail]"),addButton=root.querySelector("[data-ui-artifact-add]"),listButton=root.querySelector("[data-ui-artifact-list]");
 if(!rail||typeof read!=="function"||typeof select!=="function")throw Error("artifact tabs need a rail, read and select");
 const key="__pswbArtifactTabs";
 if(!once("artifact-tabs",root))return root[key];
 const doc=root.ownerDocument;
 let grabbed=null;
 const snapshot=()=>{
  const view=read(),items=view?.items;
  if(!Array.isArray(items)||items.some(x=>typeof x?.id!=="string"||!x.id||typeof x.label!=="string"||!x.label.trim()||
    (x.name!=null&&(typeof x.name!=="string"||!x.name.trim()))||(x.closeLabel!=null&&(typeof x.closeLabel!=="string"||!x.closeLabel.trim())))||
    new Set(items.map(x=>x.id)).size!==items.length||(items.length? !items.some(x=>x.id===view.selected):view.selected!==null))
    throw Error("artifact tabs need unique IDs, labels and a current item");
  if(move&&view.revision===undefined)throw Error("movable artifact tabs need a host revision");
  return view
 };
 const make=tag=>doc.createElement(tag),button=()=>Object.assign(make("button"),{type:"button"});
 const focus=()=>rail.querySelector("[aria-current=page]")?.focus({preventScroll:true});
 const render=()=>{
  const v=snapshot(),held=new Map([...rail.children].map(el=>[el.dataset.uiArtifactId,el]));
  v.items.forEach((item,index)=>{
   let cell=held.get(item.id);held.delete(item.id);
   if(!cell){cell=make("div");cell.className="ui-artifact-tab";cell.dataset.uiArtifactId=item.id;
    const b=button();b.dataset.uiArtifactTab=item.id;cell.append(b)}
   const b=cell.firstElementChild,current=item.id===v.selected;
   if(b.textContent!==item.label)b.textContent=item.label;
   b.setAttribute("aria-label",item.name||item.label);b.draggable=!!move&&!v.blocked&&v.movable!==false;
   b.disabled=!!v.blocked;
   if(current)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current");
   cell.toggleAttribute("data-active",current);
   let x=cell.querySelector("[data-ui-artifact-close]");
   if(close&&item.closeLabel){
    if(!x){x=button();x.dataset.uiArtifactClose=item.id;x.textContent="×";cell.append(x)}
    x.setAttribute("aria-label",item.closeLabel);x.disabled=!!v.blocked;x.hidden=!current
   }else x?.remove();
   if(rail.children[index]!==cell)rail.insertBefore(cell,rail.children[index]??null);
  });
  for(const el of held.values())el.remove();
  const current=rail.querySelector("[data-active]");
  if(current&&!root.hasAttribute("data-ui-artifact-wrap")){const rect=current.getBoundingClientRect(),bounds=rail.getBoundingClientRect();
   if(rect.left<bounds.left)rail.scrollLeft+=rect.left-bounds.left;
   else if(rect.right>bounds.right)rail.scrollLeft+=rect.right-bounds.right}
  if(addButton)addButton.disabled=!add||!v.canAdd||!!v.blocked;
  if(listButton){listButton.disabled=!list||!v.items.length||!!v.blocked;listButton.setAttribute("aria-expanded",String(!!v.listOpen))}
  root.hidden=v.items.length===0&&!add;
 };
 const act=(fn,id)=>{const v=snapshot();if(v.blocked||!v.items.some(item=>item.id===id))return false;fn(id);render();return true};
 rail.addEventListener("click",e=>{
  const b=e.target.closest("[data-ui-artifact-tab]"),x=e.target.closest("[data-ui-artifact-close]");
  if(b&&rail.contains(b)&&!b.disabled)act(select,b.dataset.uiArtifactTab);
  else if(x&&rail.contains(x)&&!x.disabled&&close){
   const v=snapshot(),id=x.dataset.uiArtifactClose,item=v.items.find(row=>row.id===id);
   if(item?.closeLabel&&id===v.selected&&act(close,id))focus()}
 });
 rail.addEventListener("keydown",e=>{
  if(e.defaultPrevented||!e.target.closest("[data-ui-artifact-tab]")||e.altKey||e.ctrlKey||e.metaKey)return;
  const action={ArrowLeft:"prev",ArrowRight:"next",Home:"first",End:"last"}[e.key];if(!action)return;
  e.preventDefault();
  const v=snapshot(),index=v.items.findIndex(x=>x.id===v.selected);
  if(index>=0&&act(select,v.items[pagerIndex(index,v.items.length,action,wrap)].id))focus()
 });
 addButton?.addEventListener("click",()=>{const v=snapshot();if(add&&v.canAdd&&!v.blocked){add();render()}});
 listButton?.addEventListener("click",()=>{const v=snapshot();if(list&&v.items.length&&!v.blocked){list();render()}});
 const clear=()=>{grabbed=null;for(const cell of rail.children)cell.removeAttribute("data-drop")};
 const moveOK=v=>!!move&&!v.blocked&&v.movable!==false;
 const dragOK=v=>!!grabbed&&grabbed.revision===v.revision&&moveOK(v)&&v.items.some(x=>x.id===grabbed.id);
 rail.addEventListener("dragstart",e=>{
  const b=e.target.closest("[data-ui-artifact-tab]"),v=snapshot();
  if(!b||!rail.contains(b)||!v.items.some(x=>x.id===b.dataset.uiArtifactTab)||!moveOK(v)||!e.dataTransfer){e.preventDefault();return}
  grabbed={id:b.dataset.uiArtifactTab,revision:v.revision};
  e.dataTransfer.setData("text/plain",b.textContent);e.dataTransfer.effectAllowed="move"
 });
 rail.addEventListener("dragover",e=>{
  const b=e.target.closest("[data-ui-artifact-tab]");
  if(!b||!rail.contains(b)||!e.dataTransfer||!dragOK(snapshot()))return;
  e.preventDefault();e.dataTransfer.dropEffect="move";
  for(const cell of rail.children)cell.toggleAttribute("data-drop",cell===b.parentElement)
 });
 rail.addEventListener("drop",e=>{
  const b=e.target.closest("[data-ui-artifact-tab]"),v=snapshot(),from=grabbed;
  if(!b||!rail.contains(b)||!dragOK(v)){clear();return}
  e.preventDefault();clear();const to=b.dataset.uiArtifactTab;
  if(from.id!==to&&v.items.some(x=>x.id===to)){move(from.id,to);render();focus()}
 });
 rail.addEventListener("dragend",clear);
 const api={render,focus};root[key]=api;return api
}
globalThis.PySaiyanWeBoo = { pagerSet, pagerIndex, bindLabels, bindToolbar, bindArtifactTabs, bindOperationBar };
})();
/* ⬆️ pysaiyanweboo */

/* Slides UI (data-page~="slides"): browser only. The slide stays pinned on top (PySaiyanWeBoo's 🖼️ stage), every control is
   an emoji (its words are in aria-label/title), PySaiyanWeBoo's pager (⬅️ 1/N ➡️) turns pages, and the deck is the same
   JSON / PPTX as Slide Studio. */
if (typeof document !== "undefined" && document.body && (document.body.dataset.page || "").split(" ").includes("slides")) (function () {
"use strict";
const C = window.StudioCore,
  D = window.IronmateSlides,
  $ = (id) => document.getElementById(id),
  stage = $("slides-stage"),
  edit = $("slides-edit"),
  pages = $("slides-pager"), // PySaiyanWeBoo's pager, as ⬅️ 1/N ➡️ (🗂️ shows every page)
  STORE = "ironmate-slides-deck",
  textSize = Number(document.body.dataset.textSize),
  scales = document.body.dataset.textScale.split(" ").map(Number),
  plain = scales.indexOf(1);
const blank = (w = 1280, h = 720) => ({ schema: C.SCHEMA, width: w, height: h, background: "#FFFFFF", layers: [] });
let deck = { schema: D.SCHEMA, title: "Ironmate", slides: [blank()] },
  active = 0,
  level = plain,
  textFactor = 1,
  selected = null,
  editing = null,
  editBefore = null,
  drag = null,
  frame = 0,
  serial = 0,
  past = [],
  future = [],
  heldState = null; // one RAM-only checkpoint, never written to storage or exports
const slide = () => deck.slides[active],
  picked = () => slide().layers.find((l) => l.id === selected),
  uid = (kind) => `${kind}-${Date.now().toString(36)}-${++serial}`,
  pct = (v, of) => `${(v / of) * 100}%`,
  state = () => JSON.stringify({ deck, active, level, textFactor });
let status = { text: "", error: false, code: "" }, saveFailed = false;
function note(text, error = false, code = "") {
  // 💬 one line under the slide: a new text replaces the last (not an error unless said so; an error keeps its code, e.g.
  // clipboard-denied), note() alone redraws it with ⚠️ 💾 when the device could not keep the deck
  if (text !== undefined) status = { text, error, code: error ? code || "" : "" };
  const s = $("slides-status");
  s.textContent = [status.text, saveFailed && "⚠️ 💾"].filter(Boolean).join(" ");
  s.dataset.error = status.error || saveFailed;
  s.dataset.code = status.code;
}
function restore(text) {
  const saved = JSON.parse(text);
  deck = D.validate(saved.deck);
  active = Math.min(Math.max(0, saved.active | 0), deck.slides.length - 1);
  level = scales[saved.level] ? saved.level : plain;
  textFactor = Number.isFinite(saved.textFactor) && saved.textFactor >= Math.min(...scales)
    && saved.textFactor <= Math.max(...scales) ? saved.textFactor : scales[level];
}
function keep() {
  try {
    localStorage.setItem(STORE, state());
    saveFailed = false;
  } catch {
    saveFailed = true; // 端末の自動保存がいっぱい（画像が大きいとき）。📤 で TOON に保存できる
  }
  saves += 1;
  note();
}
function record(before) {
  if (before === state()) return;
  past.push(before);
  if (past.length > 64) past.shift();
  future = [];
  keep();
}
function validatedEdit(fn) {
  const before = state(), previousSelection = selected;
  try {
    fn();
    D.validate(deck);
  } catch (e) {
    restore(before);
    selected = previousSelection;
    throw e;
  }
  return before;
}
function change(fn) {
  record(validatedEdit(fn));
  render();
}
function fit(l, least = 0) {
  // 📏 文字は箱の幅で折り返し、高さは行数に合わせて伸ばす（書き出しと同じ 1.3 行送り）
  if (l.kind === "text") l.h = Math.max(least, Math.ceil(C.textLayout(l).flat().length * l.fontSize * 1.3));
}
// ✂️ 🌫️ 切り抜き → モザイク → ぼかし。The deck keeps the original and the numbers (crop: 元の画像に対する割合, blur: スライド上の px); the core
// (StudioCore) checks and draws them itself (validate, layerSVG, layerPng), so every layer goes to it as it is.
const effects = (l) => (l.kind === "image" ? C.imageEffects(l) : { crop: null, blur: 0 });
const mosaics = new Map(),
  mosaicKey = (l) => l.src + ":" + l.cell + ":" + l.levels + ":" + JSON.stringify(effects(l).crop), // モザイクは切り抜いた範囲の中だけで数える
  needsMosaic = (l) => l.kind === "image" && (l.cell !== 1 || l.levels !== 256);
function mosaic(l) {
  const key = mosaicKey(l);
  if (mosaics.has(key)) return mosaics.get(key);
  const img = new Image(), { cell, levels, crop } = l;
  img.src = l.src;
  const entry = { src: l.src };
  entry.ready = img.decode().then(() => {
    entry.src = C.mosaicSource(img, cell, levels, crop);
  });
  mosaics.set(key, entry);
  if (mosaics.size > 16) mosaics.delete(mosaics.keys().next().value);
  return entry;
}
function slideImages(s) {
  const entries = new Map(), byLayer = new Map();
  for (const l of s.layers) if (needsMosaic(l)) {
    const key = mosaicKey(l);
    if (!entries.has(key)) entries.set(key, mosaic(l));
    byLayer.set(l.id, entries.get(key));
  }
  return { source: (l) => byLayer.get(l.id)?.src ?? l.src, pending: [...entries.values()] };
}
async function slideSource(s) {
  const { source, pending } = slideImages(s);
  await Promise.all(pending.map((e) => e.ready));
  return source;
}
const pagePng = async (s = slide()) => C.scenePng(s, await slideSource(s)); // 🖼️ このページ（📤 PNG・Base64）
const paintVersions = new WeakMap();
function paint(node, s, format = () => {}) {
  const token = {};
  paintVersions.set(node, token);
  const draw = (source) => {
    if (paintVersions.get(node) !== token) return;
    node.innerHTML = C.svg(s, source);
    format(node.firstElementChild);
  };
  const { source, pending } = slideImages(s);
  draw(source);
  if (pending.length) Promise.all(pending.map((e) => e.ready)).then(() => draw(source)).catch((e) => {
    if (paintVersions.get(node) === token && (node.isConnected || node.host?.isConnected)) note(e.message, true);
  });
}
function render() {
  const s = slide();
  stage.style.setProperty("--ui-stage-w", s.width); // 🖼️ PySaiyanWeBoo's stage takes the page's own shape
  stage.style.setProperty("--ui-stage-h", s.height);
  $("slides-svg").style.background = s.background === "none" ? "repeating-conic-gradient(#e4e9e2 0 25%,#f7f9f4 0 50%) 0 0/16px 16px" : "";
  paint($("slides-svg"), s); // 👀 打っている文字もそのままスライドに出る
  renderGrid();
  renderInspector();
  PySaiyanWeBoo.pagerSet(pages, active, deck.slides.length);
  const box = $("slides-pick"),
    l = picked();
  box.hidden = !l;
  if (l)
    Object.assign(box.style, { left: pct(l.x, s.width), top: pct(l.y, s.height), width: pct(l.w, s.width), height: pct(l.h, s.height),
      transform: `rotate(${l.rotation}deg)` });
  layerList(s);
  artifactTabs.render();
  pageList();
  const top = !l || s.layers.at(-1) === l, bottom = !l || s.layers[0] === l,
    off = { edit: !["text", "clock"].includes(l?.kind), look: !l, turn: !l, duplicate: !l || s.layers.length >= 100,
    forward: top, front: top, backward: bottom, back: bottom,
    delete: !l, undo: !past.length, "undo-2": past.length < 2, redo: !future.length, "redo-2": future.length < 2,
    restore: heldState === null,
    "slide-delete": deck.slides.length < 2, "slide-up": active === 0, "slide-down": active === deck.slides.length - 1, smaller: level === 0, bigger: level === scales.length - 1, reset: level === plain };
  for (const [act, disabled] of Object.entries(off)) document.querySelector(`[data-act="${act}"]`).disabled = disabled;
  for (const act of ["undo", "undo-2", "redo", "redo-2", "hold", "restore"]) {
    const button = document.querySelector(`[data-act="${act}"]`);
    if (button.dataset.chromeHistory !== act) button.dataset.chromeHistory = act;
  }
}
function selectPage(index) {
  if (busy || drag || !Number.isInteger(index) || index < 0 || index >= deck.slides.length) {
    PySaiyanWeBoo.pagerSet(pages, active, deck.slides.length);
    return;
  }
  finishEdit();
  if (index !== active) {
    active = index;
    selected = null;
    keep();
  }
  render();
}
// The deck has positional pages, not persistent page IDs. A drag is scoped to its own saves revision.
const artifactTabs = PySaiyanWeBoo.bindArtifactTabs($("slides-tabs").closest("[data-ui-artifact-tabs]"),{
  read:()=>({items:deck.slides.map((_,i)=>({id:String(i),label:String(i+1),name:`スライド ${i+1}`,
    closeLabel:deck.slides.length>1?`スライド ${i+1} を削除`:null})),
    selected:String(active),revision:saves,blocked:busy||!!drag,canAdd:deck.slides.length<20,listOpen:pagesOpen}),
  select:id=>selectPage(Number(id)),close:()=>press("slide-delete"),add:()=>press("slide-add"),list:()=>press("pages"),
  move:(from,to)=>{finishEdit();return run(()=>movePage(Number(from),Number(to)))},wrap:true
});
PySaiyanWeBoo.bindOperationBar(pages.closest("[data-ui-operation-bar]"));
let pagesOpen = false,
  saves = 0; // 🗂️ 一覧の絵は保存のたびに描き直す（ドラッグ中は描かない）
function pageList() {
  const row = $("slides-pages"),
    key = pagesOpen && `${saves} ${active} ${deck.slides.length}`;
  if (row.dataset.key === String(key)) return;
  row.dataset.key = key;
  row.hidden = !pagesOpen;
  row.replaceChildren(...(pagesOpen ? deck.slides : []).map((s, i) => {
    const b = document.createElement("button");
    b.type = "button";
    const label = document.createElement("span");
    paint(label, s, (picture) => {
      picture.setAttribute("width", 80);
      picture.setAttribute("height", Math.round((80 * s.height) / s.width));
      picture.setAttribute("aria-hidden", "true");
    });
    b.append(label);
    b.append(String(i + 1)); // 番号に今のページの下線が付く
    b.setAttribute("aria-label", `${i + 1}/${deck.slides.length}`);
    if (i === active) b.setAttribute("aria-current", "step");
    b.addEventListener("pointerdown", (e) => e.preventDefault());
    b.addEventListener("click", () => {
      pagesOpen = false;
      selectPage(i);
      artifactTabs.focus();
    });
    return b;
  }));
}
let gridOpen = false, inspectorOpen = false;
const grid = $("slides-grid"), inspector = $("slides-inspector");
stage.tabIndex = -1;
function renderGrid() {
  const first = active - active % 4, key = gridOpen ? `${saves} ${active} ${deck.slides.length}` : "";
  if (grid.dataset.key === key) return;
  grid.dataset.key = key;
  grid.hidden = !gridOpen;
  document.querySelector('[data-act="grid"]').setAttribute("aria-pressed", String(gridOpen));
  if (!gridOpen) {
    grid.before(stage);
    grid.replaceChildren();
    return;
  }
  const slots = deck.slides.slice(first, first + 4).map((s, i) => {
    const index = first + i, slot = document.createElement("div");
    if (index === active) return slot;
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("aria-label", `${index + 1} 枚目を編集`);
    const drawing = document.createElement("span").attachShadow({mode: "open"});
    paint(drawing, s, (svg) => {
      svg.setAttribute("width", "100%");
      svg.removeAttribute("height");
      svg.setAttribute("aria-hidden", "true");
    });
    button.append(drawing.host);
    button.addEventListener("click", () => {
      selectPage(index);
      stage.focus({ preventScroll: true });
    });
    slot.append(button);
    return slot;
  });
  const editorSlot = slots[active - first];
  // During a save keep the focused stage in place, including an open text editor.
  if (stage.parentElement?.parentElement === grid && grid.children[active - first] === stage.parentElement) {
    slots[active - first] = stage.parentElement;
    for (const [i, slot] of slots.entries()) if (i !== active - first) {
      if (grid.children[i]) grid.children[i].replaceWith(slot);
      else grid.append(slot);
    }
    while (grid.children.length > slots.length) grid.lastElementChild.remove();
  } else {
    editorSlot.append(stage);
    grid.replaceChildren(...slots);
  }
}
// 🎛️ a field belongs to a kind of layer (data-kinds; none: every layer) or to the page ("page": nothing is selected)
const fieldFor = (input, l) => (input.dataset.kinds ? input.dataset.kinds.split(" ").includes(l ? l.kind : "page") : !!l);
// ✂️ 🌫️ 切り抜きは % で見せる（元の画像に対する割合）。ぼかしは無ければ 0
const WHOLE = { x: 0, y: 0, w: 1, h: 1 },
  cropField = (key) => (/^crop[xywh]$/.test(key) ? key[4] : ""),
  shown = (l, key) => (cropField(key) ? Math.round((effects(l).crop ?? WHOLE)[cropField(key)] * 1e4) / 100 : key === "blur" ? effects(l).blur : l[key]);
function recrop(l, crop) {
  // 絵は動かず同じ大きさのまま、箱が切り抜いた形・場所に合う（比率を保つ）
  const next = C.imageCropped(l, crop);
  if (!("crop" in next)) delete l.crop;
  Object.assign(l, next);
}
function renderInspector() {
  const l = picked(), s = slide();
  inspector.hidden = !inspectorOpen;
  document.querySelector('[data-act="inspect"]').setAttribute("aria-expanded", String(!inspector.hidden));
  for (const input of inspector.querySelectorAll("[data-property]")) {
    const key = input.dataset.property;
    input.closest("label").hidden = !fieldFor(input, l);
    if (input.closest("label").hidden || document.activeElement === input) continue;
    if (!l) {
      if (key === "transparent") input.checked = s.background === "none";
      else input.value = key === "background" ? (s.background === "none" ? "#ffffff" : s.background.toLowerCase()) : s[key];
    } else if (input.type === "checkbox") input.checked = Boolean(l[key]);
    else if (key === "crop") input.disabled = !effects(l).crop; // ↩️ 切り抜きを戻す
    else input.value = shown(l, key) ?? (input.tagName === "SELECT" ? input.options[0].value : "");
  }
  syncLayerAppearance();
}
function setPage(key, input) {
  // 🖼️ 幅・高さはすべてのページ（PNG・PPTX もこの大きさ。置いたものはそのまま）、背景・透明はこのページ
  const s = slide();
  if (key === "width" || key === "height") for (const x of deck.slides) x[key] = input.valueAsNumber;
  else if (key === "transparent")
    s.background = input.checked ? "none" : inspector.querySelector('[data-property="background"]').value.toUpperCase();
  else s.background = input.value.toUpperCase();
}
inspector.addEventListener("change", (e) => {
  const input = e.target, key = input.dataset.property, l = picked();
  if (!key || !fieldFor(input, l)) return;
  if (input.type === "number" && (!input.value || !input.checkValidity())) {
    input.value = l ? shown(l, key) : slide()[key];
    return;
  }
  run(() => change(() => {
    if (!l) return setPage(key, input);
    if (cropField(key)) {
      const c = { ...(effects(l).crop ?? WHOLE), [cropField(key)]: input.valueAsNumber / 100 };
      return recrop(l, { ...c, w: Math.min(c.w, 1 - c.x), h: Math.min(c.h, 1 - c.y) });
    }
    l[key] = input.type === "number" ? input.valueAsNumber : input.type === "checkbox" ? input.checked : input.value;
    if (key === "mono" && l.mono && !/^#/.test(l.fill ?? "")) l.fill = "#000000"; // 単色は 🎨 の塗りで（画像はまず黒）
    if (l.kind === "text" && ["italic", "w", "fontSize"].includes(key)) fit(l);
  }));
});
inspector.addEventListener("click", (e) => {
  const l = picked();
  if (e.target.dataset?.property === "crop" && l?.kind === "image") run(() => change(() => recrop(l, null)));
});
function layerList(s) {
  // 📚 奥 → 手前。2 つ以上あるときだけ出し、重なって触れないものもここから選べる（文字は先頭 3 字、ほかは形の記号）
  const row = $("slides-layers"),
    faces = s.layers.map((l) => (l.kind === "text" && [...new Intl.Segmenter().segment(l.text.trim())].slice(0, 3).map((g) => g.segment).join(""))
      || { text: "🔤", rect: "⬜", ellipse: "⚪", triangle: "🔺", arrow: "➡️", clock: "🕒", image: "🖼️" }[l.kind] || "▫️"),
    key = JSON.stringify([faces, s.layers.map((l) => l.id), selected]);
  if (row.dataset.key === key) return;
  row.dataset.key = key;
  row.hidden = s.layers.length < 2;
  row.replaceChildren(...(row.hidden ? [] : s.layers).map((l, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = faces[i];
    b.setAttribute("aria-label", `${i + 1} ${faces[i]}`);
    if (l.id === selected) b.setAttribute("aria-current", "step");
    b.addEventListener("pointerdown", (e) => e.preventDefault());
    b.addEventListener("click", () => {
      finishEdit();
      selected = l.id;
      render();
    });
    return b;
  }));
}
function later() {
  if (!frame) frame = requestAnimationFrame(() => ((frame = 0), render()));
}
const clockText = (l) => `${String(l.hour).padStart(2, "0")}:${String(l.minute).padStart(2, "0")}`;
function clockSet(l, text) {
  // 🕒 14:30 / 9:05（時 0–23、分 0–59）。読めないうちは前の時刻のまま
  const m = /^\s*(\d{1,2})\s*[:：]\s*(\d{2})\s*$/.exec(text);
  if (m && +m[1] < 24 && +m[2] < 60) [l.hour, l.minute] = [+m[1], +m[2]];
}
const handScope = document.querySelector("[data-slide-handwriting]"),
  handOpen = handScope?.querySelector("#slides-hand-open"),
  handHost = handScope?.querySelector("#slides-hand-host"),
  handTemplate = handScope?.querySelector("#slides-hand-template");
let handTicket = 0, handBinding = null;
function closeSlideHandwriting() {
  ++handTicket;
  handBinding?.dispose();
  handBinding = null;
  handHost?.replaceChildren();
}
handOpen?.addEventListener("click", async () => {
  closeSlideHandwriting();
  const ticket = handTicket, owner = editing, scene = slide(), layer = picked();
  if (!owner || layer?.kind !== "text" || layer.id !== owner) return;
  try {
    const {bindJapaneseHandwriting} = await import(handScope.dataset.slideHandwriting);
    const current = () => ticket === handTicket && slide() === scene && editing === owner && picked() === layer && !edit.hidden;
    if (!current()) return;
    const panel = handTemplate.content.firstElementChild.cloneNode(true);
    handHost.append(panel);
    handBinding = bindJapaneseHandwriting(panel, edit, {isCurrent: current});
    panel.querySelector("[data-hand-close]").onclick = () => {edit.focus();closeSlideHandwriting()};
  } catch {
    if (ticket === handTicket) {closeSlideHandwriting();note("手書き入力を準備できませんでした", true)}
  }
});
function startEdit(before = state()) {
  const l = picked();
  if (!l || !["text", "clock"].includes(l.kind)) return;
  closeSlideHandwriting();
  editing = l.id;
  if (handOpen) handOpen.hidden = l.kind !== "text";
  editBefore = before;
  edit.value = l.kind === "clock" ? clockText(l) : l.text;
  edit.hidden = false; // ⌨️ 固定したスライドのすぐ下で打つ（16 px なのでスマホが拡大しない）
  edit.dataset.least = l.h;
  render();
  edit.focus();
}
function finishEdit() {
  if (!editing) return;
  const s = slide(),
    l = s.layers.find((x) => x.id === editing);
  editing = null;
  closeSlideHandwriting();
  if (handOpen) handOpen.hidden = true;
  edit.hidden = true;
  if (l?.kind === "clock") clockSet(l, edit.value);
  else if (l) {
    l.text = edit.value.slice(0, 2000);
    if (l.text.trim()) fit(l, Number(edit.dataset.least));
    else {
      s.layers = s.layers.filter((x) => x !== l); // 空のまま閉じた箱は残さない
      selected = null;
    }
  }
  record(editBefore);
  render();
}
edit.addEventListener("input", () => {
  const l = slide().layers.find((x) => x.id === editing);
  if (!l) return;
  if (l.kind === "clock") clockSet(l, edit.value);
  else {
    l.text = edit.value.slice(0, 2000);
    fit(l, Number(edit.dataset.least));
  }
  later();
});
edit.addEventListener("blur", event => {
  if (!handScope || (event.relatedTarget && !handScope.contains(event.relatedTarget))) finishEdit();
});
if (handScope) {
  // A Read button disables while busy, which may produce focusout with no relatedTarget.
  // Only actual outside focus/pointer or window loss finishes an opted-in text session.
  const finishOutside = event => {
    // Native toolbar/tab actions finish the edit themselves, on activation. Finishing during
    // pointerdown can reflow the button before pointerup on a narrow alternate layout.
    if (event.type === "pointerdown" && event.target.closest("#slides-toolbar button, #slides-tabs [data-ui-artifact-tab], #slides-tab-add, #slides-tab-list")) return;
    if (editing && !handScope.contains(event.target)) finishEdit();
  };
  document.addEventListener("focusin", finishOutside);
  document.addEventListener("pointerdown", finishOutside, {capture: true});
  window.addEventListener("blur", finishEdit);
  window.addEventListener("pagehide", finishEdit);
  // The opted-in same-origin host changes views by hash; closing also invalidates a delayed candidate.
  try {
    if (window.parent !== window) {
      window.parent.addEventListener("hashchange", finishEdit);
      window.addEventListener("pagehide", () => window.parent.removeEventListener("hashchange", finishEdit), {once:true});
    }
  } catch { /* a cross-origin host cannot be observed; no cross-origin access is needed */ }
}
new ResizeObserver(() => stage.style.setProperty("--k", stage.clientWidth / slide().width)).observe(stage);

/* 👆 選ぶ・動かす・↘ で大きさ。選んだ文字をもう一度タップすると編集（後からいつでも直せる） */
function point(e) {
  const r = stage.getBoundingClientRect(),
    s = slide();
  return { x: ((e.clientX - r.left) / r.width) * s.width, y: ((e.clientY - r.top) / r.height) * s.height };
}
function hit(p) {
  const layers = slide().layers;
  for (let i = layers.length - 1; i >= 0; i--) {
    const l = layers[i];
    if (p.x >= l.x && p.x <= l.x + l.w && p.y >= l.y && p.y <= l.y + l.h) return l;
  }
  return null;
}
let pageSwipe = null;
stage.addEventListener("pointerdown", (e) => {
  if (pageSwipe && e.pointerType === "touch" && !e.isPrimary) { pageSwipe = null; return; }
  if (busy || pageSwipe || drag || !e.isPrimary || e.button !== 0 || e.target === edit) return;
  const p = point(e),
    grip = !!e.target.closest("[data-grip]"),
    l = grip ? picked() : hit(p),
    before = state(),
    again = !!l && l.id === selected;
  finishEdit();
  selected = l ? l.id : null;
  if (l) {
    drag = { pointerId: e.pointerId, id: l.id, grip, again, before, start: p, x: l.x, y: l.y, w: l.w, h: l.h, moved: false };
    stage.setPointerCapture(e.pointerId);
    e.preventDefault();
  } else if (e.pointerType === "touch") {
    pageSwipe = {id: e.pointerId, x: e.clientX, y: e.clientY};
    stage.setPointerCapture(e.pointerId);
  }
  render();
});
stage.addEventListener("pointermove", (e) => {
  if (drag?.pointerId !== e.pointerId) return;
  const l = picked();
  if (l?.id !== drag.id) return;
  const p = point(e),
    dx = p.x - drag.start.x,
    dy = p.y - drag.start.y;
  if (!drag.moved && Math.hypot(dx, dy) < slide().width / 160) return; // 指のぶれ（1280 なら 8）は動かさない
  drag.moved = true;
  if (drag.grip) {
    l.w = Math.max(16, drag.w + dx);
    l.h = Math.max(16, drag.h + dy);
    fit(l, l.h);
  } else {
    l.x = drag.x + dx;
    l.y = drag.y + dy;
  }
  later();
});
stage.addEventListener("pointerup", (e) => {
  if (pageSwipe?.id === e.pointerId) {
    const dx = e.clientX - pageSwipe.x, dy = e.clientY - pageSwipe.y;
    pageSwipe = null;
    if (Math.abs(dx) >= 48 && Math.abs(dx) > 1.5 * Math.abs(dy))
      selectPage(PySaiyanWeBoo.pagerIndex(active, deck.slides.length, dx < 0 ? "next" : "prev", true));
    return;
  }
  if (drag?.pointerId !== e.pointerId) return;
  const d = drag;
  drag = null;
  if (d.moved) record(d.before);
  else if (d.again && ["text", "clock"].includes(picked()?.kind)) startEdit();
  render();
});
stage.addEventListener("lostpointercapture", e => {
  if (pageSwipe?.id === e.pointerId) pageSwipe = null;
});
stage.addEventListener("pointercancel", (e) => {
  if (pageSwipe?.id === e.pointerId) pageSwipe = null;
  if (drag?.pointerId !== e.pointerId) return;
  if (drag.moved) record(drag.before);
  drag = null;
});

/* ➕ 置くもの（白紙に足すだけ。図形・矢印・画像は Slide Studio と同じ形） */
function place(make) {
  return validatedEdit(() => {
    const s = slide();
    if (s.layers.length >= 100) throw Error("⚠️ 100");
    const l = make(s);
    s.layers.push(l);
    selected = l.id;
  });
}
function shape(kind) {
  return (s) => ({ id: uid(kind), kind, name: kind, x: s.width * 0.375, y: s.height * 0.375, w: s.width * 0.25, h: s.height * 0.25,
    rotation: 0, opacity: 1, fill: "#18A7A1", stroke: "#183C42", strokeWidth: 4 });
}
  /* 🔷 😊 (^^) 候補から置く（Image Studio と同じ候補）。🕒 はいまの時刻。選んだものは 🅱️ 太字・🎨 色・⏫ 手前へ */
function stamp(text) {
  const size = textSize * textFactor * 2;
  return place((s) => {
    const l = { id: uid("text"), kind: "text", name: "text", x: 0, y: 0, w: Math.min(s.width * 0.9, ([...text].length + 1) * size),
      h: Math.ceil(size * 1.3), rotation: 0, opacity: 1, text, fill: "#000000", fontSize: size, font: "sans", mono: false, bold: false,
      wrap: true };
    fit(l);
    l.x = (s.width - l.w) / 2;
    l.y = (s.height - l.h) / 2;
    return l;
  });
}
const COLORS = ["#000000", "#18A7A1", "#D7263D", "#1B6EF3", "#F5B700", "#FFFFFF"], // 🎨 🖌 黒・青緑・赤・青・黄・白
  nextColor = (c) => COLORS[(COLORS.indexOf(String(c).toUpperCase()) + 1) % COLORS.length];
function restyle(fn) {
  const l = picked();
  if (l) change(() => fn(l));
}
function order(to) {
  // ⬆️ ⬇️ ひとつ、⏫ ⏬ いちばん端まで: 選んだものを 📚 の to(今の位置, 手前の端) へ（奥が 0）
  const l = picked();
  if (l) change(() => {
    const s = slide(), rest = s.layers.filter((x) => x !== l), i = s.layers.indexOf(l);
    rest.splice(Math.max(0, Math.min(rest.length, to(i, rest.length))), 0, l);
    s.layers = rest;
  });
}
function travel(from, to, steps) {
  // One or exactly two steps: an insufficient history is not an enabled action.
  if (from.length < steps) return;
  for (let n = 0; n < steps; n++) {
    to.push(state());
    restore(from.pop());
  }
  selected = null;
  keep();
}
function scaleText(next) {
  // 🔽 🔄 🔼 すべてのページの文字を同じ倍率で（タイトルと本文の比は保つ）
  if (!scales[next] || next === level) return;
  change(() => {
    const layers = deck.slides.flatMap((s) => s.layers.filter((l) => l.kind === "text"));
    // Restrict the shared multiplier, not individual sizes, so reset can reverse it.
    let r = scales[next] / textFactor;
    for (const l of layers)
      r = r > 1 ? Math.min(r, 512 / l.fontSize) : Math.max(r, 4 / l.fontSize);
    for (const l of layers) {
      l.fontSize = Math.min(512, Math.max(4, l.fontSize * r)); // absorb float error at the bounds
      fit(l);
    }
    textFactor = Math.min(Math.max(...scales), Math.max(Math.min(...scales), textFactor * r));
    level = next;
  });
}
pages.addEventListener("ui-pager", e => selectPage(e.detail.index));
// Standard Markdown arrives as a .md file or a typed clipboard data URL. Do not guess from arbitrary raw Base64.
const markdownData = /^data:text\/markdown(?:;charset=utf-8)?;base64,/i;
function readMarkdownData(value) {
  const encoded = value.trim().replace(markdownData, "");
  if (!encoded || encoded.length > 350000 || !/^[A-Za-z0-9+/]+={0,2}$/.test(encoded)) throw Error("MarkdownのBase64が不正です。");
  try {
    const data = atob(encoded);
    if (btoa(data) !== encoded) throw Error();
    return new TextDecoder("utf-8", { fatal: true }).decode(Uint8Array.from(data, c => c.charCodeAt(0)));
  } catch {
    throw Error("MarkdownのBase64またはUTF-8が不正です。");
  }
}
function replaceDeck(next) {
  const before = state();
  deck = D.validate(next);
  active = 0;
  level = plain;
  textFactor = 1;
  selected = null;
  record(before);
}
function openMarkdown(text) {
  const pages = splitMarkdownSlides(text.replace(/^\uFEFF/, ""));
  if (!pages.length || pages.length > 20 || pages.some(page => page.content.length > 2000))
    throw Error("Markdownは1〜20ページ、1ページ2000文字までです。");
  const slides = pages.map(({title, body}) => {
    const scene = blank();
    let top = 48;
    for (const [headingLayer, value] of [[true, title], [false, body]]) {
      if (!value) continue;
      const layer = { id: uid("text"), kind: "text", name: headingLayer ? "md-title" : "text", x: 64, y: top,
        w: 1152, h: 1, rotation: 0, opacity: 1, text: value, fill: "#000000", fontSize: headingLayer ? 48 : 32,
        font: "sans", bold: headingLayer, wrap: true };
      fit(layer);
      while (top + layer.h > 674 && layer.fontSize > 12) { layer.fontSize--; fit(layer); }
      if (top + layer.h > 674) throw Error("1ページに収まりません。空行で囲んだ --- で分けてください。");
      scene.layers.push(layer);
      top += layer.h + 18;
    }
    return scene;
  });
  replaceDeck({ schema: D.SCHEMA, title: "Markdown", slides });
}
async function importClipboard(clipboard = navigator.clipboard) {
  let text;
  try { text = await clipboard?.readText?.(); } catch { /* keep existing image clipboard fallback */ }
  if (typeof text === "string" && markdownData.test(text.trim())) { openMarkdown(readMarkdownData(text)); return; }
  // A PNG cut off right after its first bytes is a broken picture, not a note: named as one, it is refused before an older picture comes in.
  const input = typeof text === "string" ? { readText: async () => text.replace(/^[\s\uFEFF]*(?=iVBORw0KGg)/, "data:image/png;base64,"), read: clipboard.read?.bind(clipboard) } : clipboard;
  try {
    return await C.clipboardImage((bytes, mime) => files.image(new Blob([bytes], { type: mime })), input);
  } catch (error) {
    if (typeof text === "string" && text.trim() && !["clipboard-denied", "clipboard-read-failed"].includes(error.code)) throw error;
    if (!["clipboard-denied", "clipboard-unsupported", "clipboard-read-failed", "clipboard-no-image"].includes(error.code)) throw error;
    const box = $("slides-paste-text");
    box.value = "";
    $("slides-paste-status").textContent = "";
    $("slides-paste").showModal();
    box.focus();
  }
}
const turn = (action) => change(() => { // 📄 Ironmate's page operations (at most 20 pages; the last one stays)
  const pages = deck.slides.length;
  ({ deck, active } = D.edit(deck, action, active));
  if (action !== "duplicate" && deck.slides.length !== pages) selected = null;
});
function movePage(from, to) {
  if (!Number.isInteger(from) || !Number.isInteger(to) || from < 0 || to < 0 ||
      from >= deck.slides.length || to >= deck.slides.length || from === to) return;
  change(() => {
    let result = {deck, active: from};
    const direction = from < to ? "down" : "up";
    // Ironmate owns slide order. A drop is one undoable edit even across multiple tabs.
    for (let step = 0; step < Math.abs(to - from); step++)
      result = D.edit(result.deck, direction, result.active);
    if (result.active !== to) throw Error("スライドの移動先が不正です。");
    ({deck, active} = result);
    selected = null;
  });
}
const acts = {
  text() {
    const size = textSize * textFactor,
      before = place((s) => ({ id: uid("text"), kind: "text", name: "text", x: s.width * 0.1,
        y: Math.min(s.height - size * 1.3, s.height * 0.08 + s.layers.filter((l) => l.kind === "text").length * size * 2),
        w: s.width * 0.8, h: Math.ceil(size * 1.3), rotation: 0, opacity: 1, text: "", fill: "#000000",
        fontSize: size, font: "sans", mono: false, bold: false, wrap: true }));
    startEdit(before); // ⌨️ そのまま打てる
  },
  rect: () => record(place(shape("rect"))),
  ellipse: () => record(place(shape("ellipse"))),
  triangle: () => record(place(shape("triangle"))),
  arrow: () => record(place((s) => ({ id: uid("arrow"), kind: "arrow", name: "arrow", x: s.width * 0.25, y: s.height * 0.45,
    w: s.width * 0.5, h: s.height * 0.1, rotation: 0, opacity: 1, fill: "#000000", stroke: "#000000", strokeWidth: 4,
    headSize: 28, headPlacement: "tip", headStyle: "triangle" }))),
  clock() {
    const now = new Date();
    record(place((s) => ({ id: uid("clock"), kind: "clock", name: "clock", x: s.width * 0.5 - s.height * 0.15, y: s.height * 0.35,
      w: s.height * 0.3, h: s.height * 0.3, rotation: 0, opacity: 1, hour: now.getHours(), minute: now.getMinutes(),
      fill: "#FFFFFF", stroke: "#183C42", strokeWidth: 4 })));
  },
  edit: () => startEdit(),
  fill: () => restyle((l) => {
    l.fill = nextColor(l.fill);
    if (l.kind === "arrow") l.stroke = l.fill;
  }),
  stroke: () => restyle((l) => {
    if (!("stroke" in l)) return;
    l.stroke = nextColor(l.stroke);
    if (l.kind === "arrow") l.fill = l.stroke;
  }),
  fade: () => restyle((l) => {
    const steps = [1, 0.75, 0.5, 0.25];
    l.opacity = steps[(steps.indexOf(steps.reduce((a, b) => (Math.abs(b - l.opacity) < Math.abs(a - l.opacity) ? b : a))) + 1) % steps.length];
  }),
  bold: () => restyle((l) => l.kind === "text" && ((l.bold = !l.bold), fit(l))),
  font: () => restyle((l) => l.kind === "text" && ((l.font = l.font === "mono" ? "sans" : "mono"), fit(l))),
  cw: () => restyle((l) => (l.rotation = (l.rotation + 15) % 360)),
  ccw: () => restyle((l) => (l.rotation = (l.rotation - 15) % 360)),
  upright: () => restyle((l) => (l.rotation = 0)),
  inspect() { inspectorOpen = !inspectorOpen; },
  grid() { gridOpen = !gridOpen; },
  pages() {
    pagesOpen = !pagesOpen; // 🗂️ 見るためのもの: ↩️ にも資料にも入らない
  },
  duplicate: () => record(place((s) => {
    const l = C.clone(picked()), step = s.width / 40; // 👥 少しずらして手前に（1280 なら 32）
    return Object.assign(l, { id: uid(l.kind), x: l.x + step, y: l.y + step });
  })),
  forward: () => order((i) => i + 1),
  backward: () => order((i) => i - 1),
  front: () => order((i, last) => last),
  back: () => order(() => 0),
  delete: () => change(() => {
    slide().layers = slide().layers.filter((l) => l.id !== selected);
    selected = null;
  }),
  undo: () => travel(past, future, 1),
  "undo-2": () => travel(past, future, 2),
  redo: () => travel(future, past, 1),
  "redo-2": () => travel(future, past, 2),
  hold: () => { heldState = state(); note("今の状態を一時保持しました（この画面を閉じるまで）"); },
  restore: () => {
    if (heldState === null) return;
    const before = state();
    restore(heldState);
    selected = null;
    record(before); // a normal edit; Undo restores the state before the checkpoint return
    note("一時保持した状態に戻しました");
  },
  smaller: () => scaleText(level - 1),
  reset: () => scaleText(plain),
  bigger: () => scaleText(level + 1),
  "slide-add": () => turn("add"),
  "slide-copy": () => turn("duplicate"),
  "slide-delete": () => turn("delete"),
  "slide-up": () => movePage(active, active - 1),
  "slide-down": () => movePage(active, active + 1),
  new: () => change(() => {
    deck = { schema: D.SCHEMA, title: "Ironmate", slides: [blank()] };
    active = 0;
    level = plain;
    textFactor = 1;
    selected = null;
  }),
  open: () => toolbar.choose("open"), // 📥 a host or IronmateSlideStudio.act without a file: the toolbar's chooser
  image: () => toolbar.choose("image"),
  camera: () => toolbar.choose("camera"),
  clipboard: () => importClipboard(),
  markdown: () => toolbar.choose("markdown"),
  "save-md"() {
    const text = deck.slides.map(scene => scene.layers.filter(l => l.kind === "text")
      .map(l => (l.name === "md-title" ? "# " : "") + l.text).join("\n\n")).join("\n\n---\n\n");
    save("ironmate-slides.md", text + "\n", "text/markdown;charset=utf-8");
  },
  async "save-html"() {
    const pages = [];
    for (const [i, scene] of deck.slides.entries()) {
      const svg = C.svg(scene, await slideSource(scene));
      pages.push('<section><img alt="Slide ' + (i + 1) + '" src="data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg) + '"></section>');
    }
    save("ironmate-slides.html", '<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
      + '<title>Ironmate Slides</title><style>body{margin:0;background:#ddd}main{max-width:1280px;margin:auto}section{margin:1em;break-after:page}section:last-child{break-after:auto}img{display:block;width:100%;height:auto}</style><main>'
      + pages.join("\n") + "</main></html>", "text/html;charset=utf-8");
  },
  async toon() {
    // 📜 全スライドの原本を TOON で（Ironmate の dump_toon を、ui-toon で答えるホストが動かす）。ホストがなければ同じ中身を JSON で
    if (await saveOriginal("ironmate-slides", JSON.parse(D.deckText(deck))) === "JSON") note("📤 ✅ JSON");
  },
  async svg() {
    const s = slide();
    save(`ironmate-slide-${active + 1}.svg`, C.svg(s, await slideSource(s)), "image/svg+xml");
  },
  async png() {
    save(`ironmate-slide-${active + 1}.png`, await pagePng(), "image/png");
  },
  async base64() {
    // 📋 このページの PNG を data URI で（Flutter など、📥 クリップボードにも）。コピーできない端末では .txt に保存
    const { dataUri } = C.pngPayload(new Uint8Array(await (await pagePng()).arrayBuffer()));
    note(await copyOrSave(dataUri, `ironmate-slide-${active + 1}.base64.txt`) ? "📤 ✅ 📋" : "📤 ✅ 💾");
  },
  async pptx() {
    note("📤 …");
    const sources = new Map();
    for (const s of deck.slides) {
      const source = await slideSource(s);
      for (const l of s.layers) if (needsMosaic(l)) sources.set(mosaicKey(l), source(l));
    }
    // 📽 The page measures (D.pptxRequest: lines, arrow heads, pictures); Ironmate's deck_file writes the PPTX in the host's room
    // ✂️ 🌫️ a cropped or blurred picture goes in as it looks (D.layerPng draws it): the PPTX does not hold what the crop left out
    const ask = await D.pptxRequest(deck, (l) => D.layerPng(l, () => (needsMosaic(l) ? sources.get(mosaicKey(l)) : l.src)));
    const made = await toonViaHost("pptx", ask).catch((error) => {
      throw error?.message === "no TOON host" ? Error("PPTX は 🐍 Ironmate の書き出し役がいる画面で保存できます。") : error;
    });
    save("ironmate-slides.pptx", Uint8Array.fromBase64(made.base64), made.type);
    note(`📤 ✅ ${made.slides}📄`);
  },
};
const files = {
  async image(file, destination = slide(), sampling = "smooth") {
    const p = await C.picture(file, 1920); // 🖼️ 写真は 4MP・長辺 1920 まで縮めて PNG に（画像工房と同じ取り込み）
    if (slide() !== destination) throw Error("スライドが切り替わりました。追加したいページで画像を選び直してください。");
    const before = place((s) => {
      const k = Math.min((s.width * 0.6) / p.w, (s.height * 0.6) / p.h);
      return { id: uid("image"), kind: "image", name: "image", x: (s.width - p.w * k) / 2, y: (s.height - p.h * k) / 2,
        w: p.w * k, h: p.h * k, rotation: 0, opacity: 1, src: p.src, cell: 1, levels: 256, sampling };
    });
    record(before);
  },
  pixels: (file) => files.image(file, slide(), "pixelated"), // 👾 ドット絵はくっきり拡大
  async markdown(file) {
    if (file.size > 256 * 1024) throw Error("Markdownは256 KiB以下です。");
    openMarkdown(new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer()));
  },
  async open(file) {
    // 📥 TOON・JSON: 全スライド、またはシーン 1 枚（画像工房・DRAgoWing のヒートマップ）を 1 ページの資料として。↩️ で前の資料へ
    if (file.size > 32 * 1024 * 1024) throw Error("全スライドは32MiB以下です。");
    const data = await readOriginal(await file.text());
    replaceDeck(data?.schema === C.SCHEMA ? { schema: D.SCHEMA, title: "Ironmate", slides: [data] } : data);
  },
};
let busy = false;
async function run(fn) {
  if (busy) return false;
  busy = true;
  try {
    await fn();
    if (!/^📤/.test(status.text)) note("");
    return true;
  } catch (e) {
    note(e.message, true, e.code);
    return false;
  } finally {
    busy = false;
    render();
  }
}
function press(name, value) {
  // 🧰 the one way in: a toolbar press (PySaiyanWeBoo's bindToolbar; 🔷 🎨 🔃 📥 📤 open their candidates themselves), a picked
  // 😊 (^^) (its face), a file 📥's chooser (the toolbar's) chose (its File: 画像 カメラ JSON) and IronmateSlideStudio.act — the same act
  if (name !== "edit") finishEdit();
  if (typeof value === "string") return run(() => record(stamp(value)));
  if (value !== undefined) return run(() => {
    // A native chooser or host can supply a File from another JavaScript realm.
    // Web IDL's Blob accessor checks the actual brand, not the prototype, shape or toStringTag.
    try { Object.getOwnPropertyDescriptor(Blob.prototype, "size").get.call(value); }
    catch { throw Error("ファイルまたは文字列が必要です。"); }
    const action = name === "camera" ? "image" : name; // 📷 a photo is an image
    if (!Object.hasOwn(files, action)) throw Error("このファイル操作には対応していません。");
    return files[action](value);
  });
  if (acts[name]) return run(acts[name]);
}
const toolbar = PySaiyanWeBoo.bindToolbar($("slides-toolbar"), press);
// The shared header invokes the same owner as the standalone toolbar.
const fileActions = new Set([...$("slides-toolbar").querySelectorAll('[data-act="import"],[data-act="export"]')]
  .flatMap(control => control.dataset.acts.split(" ")));
document.addEventListener("ui-chrome-action", event => {
  const key = event.detail?.key;
  if (fileActions.has(key)) press(key);
});
const pasteBox = $("slides-paste-text"), pasteDialog = $("slides-paste");
async function acceptPaste(value) {
  const ok = await run(async () => {
    if (markdownData.test(value.trim())) openMarkdown(readMarkdownData(value));
    else {
      const {bytes, mime} = C.imageText(value);
      await files.image(new Blob([bytes], {type: mime}));
    }
  });
  if (ok) { pasteBox.value = ""; pasteDialog.close(); }
  else $("slides-paste-status").textContent = $("slides-status").textContent;
}
pasteBox.addEventListener("paste", (event) => {
  const value = event.clipboardData?.getData("text/plain");
  if (!value) return;
  event.preventDefault();
  pasteBox.value = value;
  acceptPaste(value);
});
$("slides-paste-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (event.submitter?.value === "cancel") { pasteBox.value = ""; pasteDialog.close(); }
  else acceptPaste(pasteBox.value);
});
// A previous close event may be delivered after a new paste dialog is already open.
pasteDialog.addEventListener("close", () => { if (!pasteDialog.open) pasteBox.value = ""; });
// 🖱️ ファイルをスライドに落とす: TOON・JSON は 📥 TOON・JSON、ほかは 📥 画像（1 つ目だけ）
stage.addEventListener("dragover", (e) => e.dataTransfer?.types.includes("Files") && e.preventDefault());
stage.addEventListener("drop", (e) => {
  const [file] = e.dataTransfer?.files ?? [];
  if (!file) return;
  e.preventDefault();
  press(/json/i.test(file.type) || /\.(?:json|toon)$/i.test(file.name) ? "open" : /\.(?:md|markdown)$/i.test(file.name) ? "markdown" : "image", file);
});
window.addEventListener("pagehide", () => { heldState = null; });
window.addEventListener("pageshow", event => { if (event.persisted) render(); });
document.addEventListener("keydown", (e) => {
  if (e.defaultPrevented || editing || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return; // ← → Home End: the pager's own keys
  if ((e.key === "Delete" || e.key === "Backspace") && selected) run(acts.delete);
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") run(e.shiftKey ? acts.redo : acts.undo);
});
try {
  const saved = localStorage.getItem(STORE);
  if (saved) restore(saved);
} catch {
  deck = { schema: D.SCHEMA, title: "Ironmate", slides: [blank()] };
}
stage.style.setProperty("--k", stage.clientWidth / slide().width);
PySaiyanWeBoo.bindLabels(); // 💻 To textual ↔️ 📱 To iconic: 絵文字（既定）と短い言葉を、同じページで切り替え（覚えておく）

function bindObjectElementAppearance(scope, hooks) {
  const root = document.querySelector(`[data-object-appearance-scope="${scope}"]`);
  const elementSel = document.getElementById(`${scope}-element`);
  const colorEl = document.getElementById(`${scope}-appearance-color`);
  const fontEl = document.getElementById(`${scope}-appearance-font`);
  const sizeEl = document.getElementById(`${scope}-appearance-size`);
  const fontRow = fontEl?.closest("[data-appearance-font-row]");
  const sizeRow = sizeEl?.closest("[data-appearance-size-row]");
  const defaults = hooks.defaults || { color: "#000000", font: "Meiryo", size: 16 };
  const merge = (base, patch) => ({ ...defaults, ...base, ...patch });
  const selectedId = () => (hooks.selectedId ? hooks.selectedId() : elementSel?.value);
  const target = () => {
    const id = selectedId();
    return id && hooks.elementById ? hooks.elementById(id) : null;
  };
  const sync = () => {
    const el = target();
    if (root) root.hidden = hooks.hideWhenEmpty !== false && !el;
    if (!el) return;
    const app = merge({}, hooks.read(el));
    colorEl.value = app.color.slice(0, 7);
    if (fontRow) fontRow.hidden = !hooks.showFont(el);
    if (sizeRow) sizeRow.hidden = !hooks.showSize(el);
    if (fontEl && hooks.showFont(el)) fontEl.value = app.font;
    if (sizeEl && hooks.showSize(el)) sizeEl.value = app.size;
  };
  const applyPatch = patch => {
    const el = target();
    if (!el) return;
    hooks.apply(el, patch);
    sync();
  };
  const resetOne = () => {
    const el = target();
    if (!el || !hooks.resetOne) return;
    hooks.resetOne(el);
    sync();
  };
  const resetAll = () => {
    if (hooks.resetAll) hooks.resetAll();
    sync();
  };
  elementSel?.addEventListener("change", sync);
  colorEl.addEventListener(hooks.colorCommit ? "change" : "input", () => applyPatch({ color: colorEl.value }));
  fontEl?.addEventListener("change", () => applyPatch({ font: fontEl.value }));
  sizeEl?.addEventListener("change", () => applyPatch({ size: Number(sizeEl.value) }));
  document.getElementById(`${scope}-reset-appearance`)?.addEventListener("click", resetOne);
  document.getElementById(`${scope}-reset-appearances`)?.addEventListener("click", resetAll);
  hooks.onSync = sync;
  if (hooks.onReady) hooks.onReady(sync);
  sync();
}

let syncLayerAppearance = () => {};
const appearanceDefaults = {"color": "#000000", "font": "Meiryo", "size": 16.0};
// Keyed by the current layer object, not IDs that can recur across slides and decks.
const layerAppearanceBaseline = new WeakMap();
function readStudioLayerAppearance(layer) {
  const app = { ...appearanceDefaults };
  if (layer.fill?.startsWith?.("#")) app.color = layer.fill.slice(0, 7).toLowerCase();
  if (layer.kind === "text") {
    app.font = layer.font === "mono" ? "mono" : "Meiryo";
    app.size = layer.fontSize;
  }
  return app;
}
function applyStudioLayerAppearance(layer, patch) {
  // Keep the picker fallback out of the document. Snapshot only fields actually changed.
  let baseline = layerAppearanceBaseline.get(layer);
  if (!baseline) layerAppearanceBaseline.set(layer, baseline = new Map());
  const set = (key, value) => {
    if (layer[key] === value) return false;
    if (!baseline.has(key)) baseline.set(key, {has: Object.hasOwn(layer, key), value: layer[key]});
    layer[key] = value;
    return true;
  };
  if (Object.hasOwn(patch, "color")) set("fill", patch.color.toUpperCase());
  if (layer.kind === "text") {
    const font = Object.hasOwn(patch, "font") && set("font", patch.font === "mono" ? "mono" : "sans");
    const size = Object.hasOwn(patch, "size") && set("fontSize", patch.size);
    if (font || size) fit(layer);
  }
}
function resetStudioLayerAppearance(layer) {
  const baseline = layerAppearanceBaseline.get(layer);
  if (!baseline) return;
  let reflow = false;
  for (const [key, {has, value}] of baseline) {
    if (layer[key] === value && Object.hasOwn(layer, key) === has) continue;
    if (has) layer[key] = value;
    else delete layer[key];
    reflow ||= key === "font" || key === "fontSize";
  }
  if (reflow) fit(layer);
}
bindObjectElementAppearance("slides-layer", {
  defaults: appearanceDefaults,
  hideWhenEmpty: true,
  selectedId: () => picked()?.id,
  elementById: id => slide().layers.find(l => l.id === id),
  read: readStudioLayerAppearance,
  showFont: l => l.kind === "text",
  showSize: l => l.kind === "text",
  apply: (layer, patch) => run(() => change(() => applyStudioLayerAppearance(layer, patch))),
  resetOne: layer => run(() => change(() => resetStudioLayerAppearance(layer))),
  resetAll: () => run(() => change(() => slide().layers.forEach(resetStudioLayerAppearance))),
  onReady: fn => { syncLayerAppearance = fn; },
});

render();
window.IronmateSlideStudio = {
  get deck() {
    return C.clone(deck);
  },
  get active() {
    return active;
  },
  get selected() {
    return selected;
  },
  get level() {
    return level;
  },
  // 🧰 what a toolbar press runs, awaitable from Node or a host: act("undo"), act("emoji", "🌱"), act("image", file) (a File or Blob)
  act: (name, value) => press(name, value),
};
})();