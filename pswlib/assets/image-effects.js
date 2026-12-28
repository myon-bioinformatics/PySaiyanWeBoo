export function imageEffects(l){
 const c=l.crop,b=l.blur,n=(v,lo,hi)=>typeof v==="number"&&Number.isFinite(v)&&v>=lo&&v<=hi;
 if(c!==undefined&&(c===null||typeof c!=="object"||Array.isArray(c)||!["x","y","w","h"].every(k=>n(c[k],0,1))||!(c.w>0)||!(c.h>0)||c.x+c.w>1+1e-9||c.y+c.h>1+1e-9))throw new TypeError("切り抜きの指定が不正です");
 if(b!==undefined&&!n(b,0,64))throw new TypeError("ぼかしの指定が不正です");
 return{crop:c===undefined||(c.x===0&&c.y===0&&c.w===1&&c.h===1)?null:c,blur:b===undefined?0:b}}
export function imageSVG(l,href,id){
 const{crop,blur}=imageEffects(l),rendering=l.sampling==="smooth"?"auto":"pixelated";
 let body=crop?`<svg width="${l.w}" height="${l.h}" viewBox="${crop.x} ${crop.y} ${crop.w} ${crop.h}" preserveAspectRatio="none"><image href="${href}" width="1" height="1" preserveAspectRatio="none" image-rendering="${rendering}"/></svg>`
  :`<image href="${href}" width="${l.w}" height="${l.h}" preserveAspectRatio="none" image-rendering="${rendering}"/>`;
 if(blur)body=`<defs><clipPath id="box-${id}"><rect width="${l.w}" height="${l.h}"/></clipPath><filter id="blur-${id}" filterUnits="userSpaceOnUse" x="${-3*blur}" y="${-3*blur}" width="${l.w+6*blur}" height="${l.h+6*blur}" color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="${blur}"/></filter></defs><g clip-path="url(#box-${id})"><g filter="url(#blur-${id})">${body}</g></g>`;
 return body}
export function imageCropRect(l,width,height){
 const{crop}=imageEffects(l);if(!crop)return[0,0,width,height];
 const x=Math.min(width-1,Math.floor(crop.x*width)),y=Math.min(height-1,Math.floor(crop.y*height));
 return[x,y,Math.max(1,Math.min(width,Math.ceil((crop.x+crop.w)*width))-x),Math.max(1,Math.min(height,Math.ceil((crop.y+crop.h)*height))-y)]}
export function imageCropped(l,crop,cos=Math.cos,sin=Math.sin){
 const whole={x:0,y:0,w:1,h:1},old=imageEffects(l).crop||whole,next={...l,crop:crop===null?whole:crop},clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
 let now=imageEffects(next).crop;if(!now){delete next.crop;now=whole}
 const fw=l.w/old.w,fh=l.h/old.h,w=clamp(fw*now.w,1,8192),h=clamp(fh*now.h,1,8192),a=l.rotation*Math.PI/180,c=cos(a),s=sin(a);
 const dx=(now.x-old.x)*fw+(w-l.w)/2,dy=(now.y-old.y)*fh+(h-l.h)/2;
 return{...next,x:clamp(l.x+l.w/2+c*dx-s*dy-w/2,-8192,8192),y:clamp(l.y+l.h/2+s*dx+c*dy-h/2,-8192,8192),w,h}}
