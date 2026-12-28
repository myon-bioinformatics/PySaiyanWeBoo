/* PSWB pixel-grid: a dot-art grid checked, resized, drawn as SVG and described for a PNG; Base64 length; PNG chunks. pysaiyanweboo.py (pixel_grid_*, base64_length) is the reference; this must agree. */
export const PIXEL_GRID_SCHEMA=__PIXEL_GRID_SCHEMA__;
export function pixelGridValidate(value){
 const g=JSON.parse(JSON.stringify(value));
 if(!g||typeof g!=="object"||Array.isArray(g)||g.schema!==PIXEL_GRID_SCHEMA||![g.width,g.height].every(n=>Number.isInteger(n)&&n>=1&&n<=256))throw new Error("グリッドは1〜256セル／辺です。");
 if(!Array.isArray(g.colors)||!g.colors.length||g.colors.length>65536||g.colors.some(c=>typeof c!=="string"||!/^#[0-9a-f]{8}$/i.test(c)))throw new Error("色表は#RRGGBBAAで指定してください。");
 if(!Array.isArray(g.pixels)||g.pixels.length!==g.height||g.pixels.some(r=>!Array.isArray(r)||r.length!==g.width||r.some(i=>!Number.isInteger(i)||i<0||i>=g.colors.length)))throw new Error("色番号または行列の寸法が不正です。");
 return g}
export function pixelGridResize(value,width,height){
 const g=pixelGridValidate(value);
 if(![width,height].every(n=>Number.isInteger(n)&&n>=1&&n<=256))throw new Error("幅・高さは1〜256の整数です。");
 const pixels=Array.from({length:height},(_,y)=>Array.from({length:width},(_,x)=>g.pixels[Math.min(g.height-1,Math.floor(((y+0.5)*g.height)/height))][Math.min(g.width-1,Math.floor(((x+0.5)*g.width)/width))]));
 return{...g,width,height,pixels,resampling:"nearest"}}
export function pixelGridSvg(value,scale=1){
 const g=pixelGridValidate(value);
 if(!Number.isInteger(scale)||scale<1||scale>16)throw new Error("倍率は1〜16です。");
 const cells=[];
 g.pixels.forEach((row,y)=>row.forEach((i,x)=>{const c=g.colors[i],a=parseInt(c.slice(7),16)/255;if(a)cells.push(`<rect x="${x}" y="${y}" width="1" height="1" fill="${c.slice(0,7)}" fill-opacity="${a}"/>`)}));
 return`<svg xmlns="http://www.w3.org/2000/svg" width="${g.width*scale}" height="${g.height*scale}" viewBox="0 0 ${g.width} ${g.height}" shape-rendering="crispEdges">${cells.join("")}</svg>`}
export function pixelGridRGBA(value,scale=1,scanlines=false){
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
export function pixelGridHeader(value){
 const g=pixelGridValidate(value),always=["schema","width","height","colors"];
 return Object.fromEntries([...always,"mask","palette","effect","resampling"].filter(k=>Object.hasOwn(g,k)&&(always.includes(k)||g[k]===null||(typeof g[k]==="string"&&/^[A-Za-z0-9_./-]{1,64}$/.test(g[k])))).map(k=>[k,g[k]]))}
export function base64Length(bytes,dataUri=false){
 if(!Number.isSafeInteger(bytes)||bytes<0||bytes>Number.MAX_SAFE_INTEGER/2)throw new Error("ファイルサイズが大きすぎます。");
 return 4*Math.ceil(bytes/3)+(dataUri?22:0)}
export function crc32(bytes){let c=0xffffffff;for(const b of bytes){c^=b;for(let k=0;k<8;k++)c=(c>>>1)^(c&1?0xedb88320:0)}return(c^0xffffffff)>>>0}
export function pngChunk(type,body){
 const out=new Uint8Array(body.length+12),view=new DataView(out.buffer);
 view.setUint32(0,body.length);out.set(new TextEncoder().encode(type),4);out.set(body,8);view.setUint32(out.length-4,crc32(out.subarray(4,out.length-4)));
 return out}
