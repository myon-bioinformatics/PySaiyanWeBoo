/* PSWB curl: the editor's curl subset, read in the page and never run or sent. Python (MAKIMONO's makimono.parse_curl, vendored as vendor/makimono_curl.py for the tests) is the reference; this must agree with it. */
const P="httpDraft.curl.",MAX_BYTES=65536,MAX_TOKENS=4096;
const fail=n=>{throw new Error(P+"error."+n)};
const OPTIONS=new Map(Object.entries({"-X":"method","--request":"method","--url":"url","-H":"header","--header":"header","-d":"data","--data":"data","--data-raw":"data","--data-binary":"data","--data-urlencode":"urlencode","-u":"user","--user":"user","-A":"agent","--user-agent":"agent","-e":"referer","--referer":"referer"}));
const IGNORED=new Set(["-s","-S","-i","-v","-k","--silent","--show-error","--include","--verbose","--insecure"]),METHODS=new Set(["GET","POST","PUT","PATCH","DELETE","HEAD","OPTIONS"]);
const SECRET_NAMES=new Set(["authorization","proxy-authorization","cookie","set-cookie","x-api-key","api-key","x-auth-token","key","sig","sas"]);
const SECRET_PARTS=["api-key","api_key","token","secret","password","signature","credential","access_key","access-key","sharedaccesssignature"];
const strip=pyStrip,lstrip=s=>s.replace(new RegExp("^["+SPACE+"]+"),"");
export function curlTokenize(raw){
 if(typeof raw!=="string")fail("inputType");
 if(!raw.isWellFormed())fail("encoding");
 if(new TextEncoder().encode(raw).length>MAX_BYTES)fail("inputTooLarge");
 if(raw.includes("\0"))fail("nul");
 let text=strip(ascii(raw));if(!text)fail("empty");
 text=text.replace(/\\\r?\n/g," ");
 const tokens=[];let buf="",quote="",started=false;
 const flush=()=>{if(started){tokens.push(buf);if(tokens.length>MAX_TOKENS)fail("tooManyTokens");buf="";started=false}};
 for(let i=0;i<text.length;i++){const c=text[i];
  if(quote){if(c===quote)quote="";else if(quote==='"'&&c==="\\"&&i+1<text.length){i++;const f=text[i];if(!'$`"\\\n'.includes(f))buf+="\\";buf+=f}else buf+=c}
  else if(c==="'"||c==='"'){quote=c;started=true}
  else if("`$|;<>".includes(c))fail("shellMeta");
  else if(" \t\r\n".includes(c))flush();
  else{started=true;buf+=c}}
 if(quote)fail("unbalancedQuotes");
 flush();return tokens}
const field=(name,value,sensitive=false)=>({name,value,sensitive});
const isSensitive=name=>{name=strip(ascii(name)).toLowerCase();return SECRET_NAMES.has(name)||name.endsWith("_key")||name.endsWith("-key")||SECRET_PARTS.some(p=>name.includes(p))};
const pairs=raw=>{if(/%(?![0-9a-fA-F]{2})/.test(raw))fail("queryEncoding");const out=[];
 for(const part of raw.split("&")){if(!part)continue;const i=part.indexOf("="),n=i<0?part:part.slice(0,i),v=i<0?"":part.slice(i+1);
  try{out.push(field(decodeURIComponent(n.replace(/\+/g," ")),decodeURIComponent(v.replace(/\+/g," "))))}catch(e){fail("queryEncoding")}}
 return out};
const base64=text=>{let b="";for(const x of new TextEncoder().encode(text))b+=String.fromCharCode(x);return btoa(b)};
export function parseCurl(raw){
 const errors=[],warnings=[];
 try{
  const tokens=curlTokenize(raw);if(!tokens.length||tokens[0].toLowerCase()!=="curl")fail("notCurl");
  let method="GET",explicit=false,url=null,useGet=false,index=1;const headers=[],chunks=[],encoded=[];
  while(index<tokens.length){const token=tokens[index++];
   let flag=token,sep=false,inline="";if(token.startsWith("--")){const i=token.indexOf("=");if(i>=0){flag=token.slice(0,i);sep=true;inline=token.slice(i+1)}}
   const kind=OPTIONS.get(flag);
   if(kind){let value;
    if(sep)value=inline;else if(index<tokens.length)value=tokens[index++];else{errors.push(P+"error.missingArg");break}
    if(kind==="method"){const m=strip(value).toUpperCase();if(!METHODS.has(m))errors.push(P+"error.badMethod");else{method=m;explicit=true}}
    else if(kind==="url")url=value;
    else if(kind==="header"){const v=strip(value),i=v.indexOf(":"),name=strip(i<0?v:v.slice(0,i)),content=strip(i<0?"":v.slice(i+1));
     if(i<0||!name||/[\r\n]/.test(name+content))errors.push(P+"error.badHeader");else headers.push(field(name,content,isSensitive(name)||content.includes("***")))}
    else if(kind==="data"||kind==="urlencode"){const at=value.indexOf("@"),eq=value.indexOf("=");
     if(value.startsWith("@")||(kind==="urlencode"&&at>=0&&(eq<0||at<eq)))errors.push(P+"error.fileBody");
     else if(kind==="data")chunks.push(value);
     else{const i=value.indexOf("=");encoded.push(field(i<0?value:value.slice(0,i),i<0?"":value.slice(i+1)))}}
    else if(kind==="user"){headers.push(field("Authorization","Basic "+base64(value),true));warnings.push(P+"warn.basicAuthMapped")}
    else headers.push(field(kind==="agent"?"User-Agent":"Referer",value))}
   else if(flag==="-G"||flag==="--get")useGet=true;
   else if(flag==="-I"||flag==="--head"){method="HEAD";explicit=true}
   else if(flag==="-L"||flag==="--location")warnings.push(P+"warn.ignoredRedirect");
   else if(IGNORED.has(flag))warnings.push(P+"warn.ignoredFlag");
   else if(token.startsWith("-")&&token.length>1)errors.push(P+"error.unsupportedFlag");
   else if(url!==null)errors.push(P+"error.extraPositional");
   else url=token}
  if(errors.length)return{ok:false,draft:null,errors,warnings};
  if(url===null||!strip(url))fail("urlRequired");
  let mode="none",rawBody="",query=[],form=[];
  if(encoded.length){if(useGet)query=encoded;else{mode="formUrlEncoded";form=encoded;if(!explicit)method="POST"}}
  else if(chunks.length){const joined=chunks.join("&");
   if(useGet)query=pairs(joined);
   else{if(!explicit)method="POST";const h=headers.find(h=>h.name.toLowerCase()==="content-type"),type=h?h.value.toLowerCase():"";
    if(type.includes("application/json")){mode="json";rawBody=joined}
    else if(type.includes("application/x-www-form-urlencoded")){mode="formUrlEncoded";form=pairs(joined)}
    else if(/^[{\[]/.test(lstrip(joined))){mode="json";rawBody=joined}
    else if(joined.includes("=")){mode="formUrlEncoded";form=pairs(joined)}
    else{mode="raw";rawBody=joined}}}
  const rows=items=>items.filter(i=>i.name||i.value);
  return{ok:true,draft:{method,url:strip(url),headers:rows(headers),query:rows(query),bodyMode:mode,rawBody,formFields:rows(form)},errors:[],warnings}
 }catch(e){if(e instanceof Error&&e.message.startsWith(P+"error."))return{ok:false,draft:null,errors:[e.message],warnings};throw e}}
export function maskCurl(result){const out=JSON.parse(JSON.stringify(result));for(const g of["headers","query","formFields"])for(const f of(out.draft||{})[g]||[])if(f.sensitive)f.value="***";return out}
export function bindCurl(root=document){return[...root.querySelectorAll("[data-ui-curl]")].map(box=>{
 const input=box.querySelector("[data-curl-input]"),output=box.querySelector("[data-curl-output]"),run=()=>{output.textContent=JSON.stringify(maskCurl(parseCurl(input.value)),null,2)};
 box.querySelector("[data-curl-run]").addEventListener("click",run);input.addEventListener("input",run);run();return box})}
globalThis.pswbCurl={curlTokenize,parseCurl,maskCurl,bindCurl};
if(typeof document!=="undefined")bindCurl();
