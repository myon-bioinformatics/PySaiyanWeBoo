/* 💬 PSWB chat: bubbles in a log, a box that sends on Enter (Shift+Enter: a new line; never while an IME composes), chips that send
   their text, emoji reactions on every bubble (memory only; each change is a ui-chat-react event). The answer is the page's:
   bindChat(root, {respond}) where respond(text, reply) returns trusted HTML (or a Promise of it), or writes through reply.text / reply.html.
   With data-chat-share: 🔗 on your bubbles copies a link to the message (a ui-chat-link event), and #message sends it once the bot is in.
   With data-chat-python: a Python module answers, in the shared room (pythonAnswers, below).
   🔥 chat.warm({ask, run, yes, no}): something heavy done before the first question, after a 🔥 on the bubble that offers it (each word a text or {ja, en, …}).
   With data-chat-keep: 💾 the conversation is kept in this browser (keeper: ui-chat:ID, as the journal keeps its entries) and comes back
   on a reload; ↓ JSON / ↓ Markdown download it (records.js's downloadText), 🗑️ twice forgets it.
   chatReact, chatLink, chatMessage and chatMarkdown are pysaiyanweboo.chat_react's, chat_link's, chat_message's and chat_markdown's twins. */
/** 💾 One kept message {who, text, at} (who: you or bot; at: toISOString's exact time, year 1900 or later), or an Error. */
export function chatMessage(raw){if(!raw||typeof raw!=="object"||Array.isArray(raw))throw new Error("a chat message is an object");
 const{who,text,at}=raw;if(who!=="you"&&who!=="bot")throw new Error("a chat message's who is you or bot");
 if(typeof text!=="string")throw new Error("a chat message's text is a string");
 const t=typeof at==="string"&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/.test(at)?new Date(at):null;
 if(!t||Number.isNaN(t.getTime())||t.toISOString()!==at||t.getUTCFullYear()<1900)throw new Error("a chat message's at is an ISO time as toISOString writes it (YYYY-MM-DDTHH:MM:SS.sssZ)");
 return{who,text,at}}
/** 💾 A conversation as Markdown: # 💬 title, then ### who · at and the text of each message inside a backtick fence longer than any run of backticks in it (at least three). */
export function chatMarkdown(messages,title="chat"){const fence=t=>"`".repeat(Math.max(3,...(t.match(/`+/g)||[]).map(r=>r.length+1)));
 return["# 💬 "+title,...messages.map(chatMessage).map(m=>"### "+m.who+" · "+m.at+"\n\n"+fence(m.text)+"\n"+m.text+"\n"+fence(m.text))].join("\n\n")+"\n"}
export function chatLink(href,text){text=String(text??"");if(!text.trim()||[...text].length>2000)throw new Error("a shared message is 1 to 2000 characters");
 return String(href).split("#")[0]+"#"+encodeURIComponent(text)}
export function chatReact(state,emoji,who="me",on=null){
 if(typeof emoji!=="string"||!emoji.trim()||[...emoji].length>16)throw new Error("a reaction is one emoji (1 to 16 characters)");
 if(typeof who!=="string"||!who||[...who].length>64)throw new Error("who is 1 to 64 characters");
 const next={},entries=Object.entries(state||{});if(!entries.some(([k])=>k===emoji))entries.push([emoji,[]]);
 for(let [key,people] of entries){people=[...new Set(people)];
  if(key===emoji){const has=people.includes(who),want=on===null?!has:!!on;if(has!==want)people=want?[...people,who]:people.filter(p=>p!==who)}
  if(people.length)next[key]=people}
 return next}
const make=(tag,props={},data={})=>{const node=Object.assign(document.createElement(tag),props);Object.assign(node.dataset,data);return node};
function paint(chat,node){const bar=node.querySelector("[data-chat-reactions]"),picker=bar.querySelector("[data-chat-picker]"),plus=bar.querySelector("[data-chat-react]");
 bar.querySelectorAll("[data-chat-reaction]").forEach(b=>b.remove());
 for(const [emoji,people] of Object.entries(node.chatReactions||{})){
  const b=make("button",{type:"button",className:"ui-chat-reaction",textContent:emoji+" "+people.length,title:people.join(", ")},{chatReaction:emoji});
  b.setAttribute("aria-pressed",String(people.includes("me")));bar.insertBefore(b,plus)}
 picker.replaceChildren(...chat.reactions.map(e=>make("button",{type:"button",textContent:e},{chatPick:e})))}
function react(chat,node,emoji,who="me",on=null){const before=node.chatReactions||{},after=chatReact(before,emoji,who,on);node.chatReactions=after;paint(chat,node);
 const on_=(after[emoji]||[]).includes(who);if(on_!==(before[emoji]||[]).includes(who))
  chat.box.dispatchEvent(new CustomEvent("ui-chat-react",{bubbles:true,detail:{id:node.dataset.chatId,emoji,who,on:on_,state:after,text:node.querySelector(".ui-chat-body").textContent}}));
 return after}
function makeChat(box){const $=s=>box.querySelector(s),log=$("[data-chat-log]"),form=$("[data-chat-form]"),input=$("[data-chat-input]"),send=$("[data-chat-send]"),line=$("[data-chat-status]");
 // 🗣 the names a screen reader says, in the page's language (the markup's English ones stay where no script runs)
 const named=(el,ja,en)=>{el?.setAttribute("aria-label",box.closest("[lang]")?.lang==="ja"?ja:en);return el};
 named(input,"💬 メッセージ","💬 message");named(send,"送信","send");
 const chat={box,respond:null,reactions:JSON.parse(box.dataset.chatReactions||"[]"),count:0,busy:false,shared:false},share="chatShare" in box.dataset;
 const scroll=()=>{log.scrollTop=log.scrollHeight};
 chat.bubble=(who,{html,text}={})=>{const node=make("div",{className:"ui-chat-msg ui-chat-"+who},{chatWho:who,chatId:String(++chat.count)}),body=make("div",{className:"ui-chat-body"});
  if(text!==undefined)body.textContent=text;else body.innerHTML=html??"";
  const bar=make("div",{className:"ui-chat-reactions"},{chatReactions:""}),plus=make("button",{type:"button",className:"ui-chat-react",textContent:"😀＋"},{chatReact:""});
  named(plus,"リアクション","react");
  const picker=make("span",{className:"ui-chat-picker",popover:"auto"},{chatPicker:""});plus.popoverTargetElement=picker;bar.append(plus,picker);node.append(body,bar);node.chatReactions={};
  if(share&&who==="you"){const link=make("button",{type:"button",className:"ui-chat-link",textContent:"🔗"},{chatLink:""});named(link,"リンクをコピー","copy a link");bar.prepend(link)}
  paint(chat,node);log.append(node);scroll();return node};
 chat.react=(node,emoji,who="me",on=null)=>react(chat,node,emoji,who,on);
 // ⏳ status(text, part): the line says it. With ``part`` a gauge shows under it: {value, max} how far, {} only that it is at work.
 // The gauge is the shared progress bar (progress_html's, busy.css): the line above it is its label.
 chat.status=(text,part)=>{line.textContent=text;let bar=line.nextElementSibling;if(!bar?.matches("[data-chat-progress]"))bar=null;
  if(part&&!bar){bar=Object.assign(document.createElement("progress"),{className:"ui-progress-bar"});bar.dataset.chatProgress="";line.after(bar)}
  if(!bar)return;bar.hidden=!part;bar.setAttribute("aria-label",text);
  if(part?.max>0){bar.max=part.max;bar.value=Math.min(Math.max(part.value||0,0),part.max)}else bar.removeAttribute("value")};
 // 💾 data-chat-keep: every message said (yours, and each answer once it is done) as {who, text, at}, kept like the journal's entries
 const keep="chatKeep" in box.dataset,[read,write]=keeper("ui-chat:"+box.id),io=$("[data-chat-io]");chat.messages=[];chat.forgot=0;   // forgot counts the 🗑️s: an answer still on its way when one happens is not kept
 const persist=()=>!keep||write(JSON.stringify({version:1,messages:chat.messages}))||(chat.status("⚠️ ブラウザに保存できない（↓ JSON で残す）"),false);
 const note=(who,text)=>{const at=new Date().toISOString();chat.messages.push({who,text,at});persist();return at};
 if(keep){io.hidden=false;
  try{const raw=read();if(raw!==null){const d=JSON.parse(raw);if(!d||d.version!==1||!Array.isArray(d.messages))throw new Error();
   const kept=d.messages.map(chatMessage);for(const m of kept)chat.bubble(m.who,{text:m.text}).dataset.chatAt=m.at;chat.messages=kept}}
  catch{chat.status("⚠️ 保存した会話を読めない（次に話すと上書き）")}
  io.addEventListener("click",e=>{const out=e.target.closest("[data-chat-export]"),forget=e.target.closest("[data-chat-forget]");
   if(out){const md=out.dataset.chatExport==="md";
    downloadText(box.id+(md?".md":".json"),md?chatMarkdown(chat.messages,box.id):JSON.stringify({kind:"ui-chat",id:box.id,version:1,exported_at:new Date().toISOString(),messages:chat.messages},null,2),
     md?"text/markdown":"application/json");chat.status("↓ "+chat.messages.length)}
   if(forget){if(forget.dataset.armed===undefined){forget.dataset.armed="";forget.textContent="🗑️?";return}
    delete forget.dataset.armed;forget.textContent="🗑️";chat.messages=[];chat.forgot++;log.replaceChildren();write(null);chat.status("🗑️ 削除")}})}
 chat.ready=(on=true)=>{send.disabled=!on;send.textContent=on?"📤":"⏳";box.dataset.chatReady=String(!!on);chat.fromLink()};
 chat.fromLink=()=>{if(!share||chat.shared||!chat.respond||send.disabled)return;chat.shared=true;   // #message: sent once, when the bot is in
  let text="";try{text=decodeURIComponent(location.hash.slice(1))}catch{return}if(text.trim()&&[...text].length<=2000)chat.say(text)};
 // 🔥 chat.warm({ask, run}): something heavy the answers need (a model's weights) that can start before the first question, only on a yes:
 // the first time the chat opens (outside the header's 💬: the first time its box is touched) a bot bubble asks ``ask`` with 🔥 and あとで.
 // 🔥 runs run(); あとで takes the bubble away for this page (the first question then waits, as before). The box takes text meanwhile.
 // 🌐 ask, yes and no are a text, or one per language ({ja, en, …}): the language around the chat (its chrome's, else the page's) picks,
 // and data-texts keeps them in step when 🌐 changes. 🔥 あとで sit beside 😀＋, on its row (#761).
 chat.warm=({ask,run,yes={ja:"🔥 温める",en:"🔥 Warm up"},no={ja:"あとで",en:"Later"}})=>{let asked=false;const menu=box.closest("[data-menu=chat]"),
  say=(el,text)=>{if(typeof text==="string"){el.textContent=text;return}const lang=box.closest("[lang]")?.lang;el.dataset.texts=JSON.stringify(text);el.textContent=text[lang]||text.en||text.ja;el.dir="auto"},
  offer=()=>{if(asked)return;asked=true;
   const node=chat.bubble("bot",{text:""}),body=node.querySelector(".ui-chat-body"),row=make("p",{className:"ui-chat-chips"},{chatWarm:""}),
    pick=(label,go)=>{const b=make("button",{type:"button",className:"ui-button"});say(b,label);b.addEventListener("click",()=>{row.remove();go(b.textContent)});return b};
   say(body,ask);
   row.append(pick(yes,said=>{delete body.dataset.texts;body.append(" → "+said);Promise.resolve().then(run).catch(()=>{})}),pick(no,()=>node.remove()));
   node.querySelector("[data-chat-reactions]").prepend(row);scroll()};
  if(!menu){box.addEventListener("focusin",offer,{once:true});return}
  document.addEventListener("ui-chrome-chat",e=>{if(e.detail?.box===box&&e.detail.open)offer()});if(menu.open)offer()};
 chat.say=async (text,{clearInput=false}={})=>{text=String(text??"");if(!text.trim()||send.disabled||chat.busy)return null;
  if(clearInput)input.value="";chat.bubble("you",{text}).dataset.chatAt=note("you",text);
  box.dispatchEvent(new CustomEvent("ui-chat-say",{bubbles:true,detail:{text}}));if(!chat.respond)return null;
  const era=chat.forgot;chat.busy=true;send.disabled=true;const node=chat.bubble("bot",{text:"⏳"}),body=node.querySelector(".ui-chat-body");
  const reply={node,text:t=>{body.textContent=t;scroll()},html:h=>{body.innerHTML=h;scroll()}};
  await new Promise(done=>setTimeout(done,0));   // paint the question before a slow answer blocks
  try{const out=await chat.respond(text,reply);if(out!==undefined&&out!==null)reply.html(String(out))}catch(error){reply.text("⚠️ "+(error?.message??error))}
  if(era===chat.forgot)node.dataset.chatAt=note("bot",body.textContent);chat.busy=false;send.disabled=false;input.focus();return node};
 form.addEventListener("submit",e=>{e.preventDefault();chat.say(input.value,{clearInput:true})});
 input.addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){e.preventDefault();form.requestSubmit()}});
 box.addEventListener("click",e=>{const chip=e.target.closest("[data-chat-say]");if(chip&&box.contains(chip)){chat.say(chip.dataset.chatSay);return}
  const node=e.target.closest(".ui-chat-msg");if(!node)return;const plus=e.target.closest("[data-chat-react]"),pick=e.target.closest("[data-chat-pick]"),has=e.target.closest("[data-chat-reaction]");
  if(plus)return;   // 😀＋ opens its picker as a popover (popovertarget): the browser toggles it, closes it on Esc or outside
  if(pick){react(chat,node,pick.dataset.chatPick);node.querySelector("[data-chat-picker]").hidePopover();return}
  const link=e.target.closest("[data-chat-link]");
  if(link){const text=node.querySelector(".ui-chat-body").textContent,url=chatLink(location.href,text);
   try{history.replaceState(null,"",url)}catch{}                  // the address bar holds the link even where copying is refused
   const done=mark=>{link.textContent=mark;setTimeout(()=>{link.textContent="🔗"},1200)};
   copyText(url).then(()=>done("✅"),()=>done("📋"));
   box.dispatchEvent(new CustomEvent("ui-chat-link",{bubbles:true,detail:{text,url}}));return}
  if(has)react(chat,node,has.dataset.chatReaction)});
 box.dataset.chatBound="";if(!send.disabled)box.dataset.chatReady="true";
 if(box.dataset.chatPython&&typeof pythonRoom==="function")pythonAnswers(chat,JSON.parse(box.dataset.chatPython));return chat}
// 🐍 data-chat-python (chat_html's python): a Python module answers, in the shared room (async-task.js's pythonRoom). chat.python(name,
// args, kwargs) starts the room when it must and calls it; the default respond calls the module's ``reply`` with the text, and with
// chat.context() (the page's, if any) as keyword arguments. ``warm`` says how early the room starts: "open" (the chat opens or its box is
// touched), "hover" (also a hand near 💬, its box or a link to it), "idle" (also when the page is idle), "now" (at once). hover and idle
// wait on a data saver or a 2G line. The status line says ⏳ 🐍 (with an indefinite gauge), ✅ 🐍 3.x, or ⚠️ 🐍 … — 📤 then starts it again.
function pythonAnswers(chat,cfg){
 const at=v=>v&&typeof v==="object"&&typeof v.url==="string"?new URL(v.url,location.href).href:v,level=["open","hover","idle","now"].indexOf(cfg.warm??"hover");
 const lost=error=>{booting=null;chat.status("⚠️ 🐍 "+String(error?.message??error).trim().split("\n").pop());chat.ready()};
 const room=pythonRoom({runtime:cfg.runtime,sources:cfg.sources,module:cfg.module,setup:cfg.setup?cfg.setup.map(at):null,onLost:lost});
 let booting=null,started=false;
 const boot=()=>{if(room.ready)return Promise.resolve();if(booting)return booting;started=true;chat.ready(false);chat.status("⏳ 🐍 Pyodide …",{});
  return booting=room.boot().then(({python,setup})=>{booting=null;chat.status("✅ 🐍 "+python+(typeof setup==="string"&&setup?" · "+setup:""));chat.ready()},
   error=>{lost(error);throw error})};
 const frugal=()=>{const c=navigator.connection;return!!(c?.saveData||/(^|-)2g$/.test(c?.effectiveType??""))};
 const ahead=()=>{if(!frugal())boot().catch(()=>{})};
 chat.python=async(name,args=[],kwargs)=>{await boot();return room.call(name,args,kwargs)};
 Object.assign(chat.python,{boot,room});
 if(cfg.reply)chat.respond=text=>chat.python(cfg.reply,[text],chat.context?.());
 const menu=chat.box.closest("[data-menu=chat]"),near=e=>e.target.closest?.("a[href$='#"+chat.box.id+"']")||(menu&&menu.firstElementChild.contains(e.target))||chat.box.contains(e.target);
 for(const type of["focusin","pointerdown"])chat.box.addEventListener(type,()=>boot().catch(()=>{}));
 document.addEventListener("ui-chrome-chat",e=>{if(e.detail?.box===chat.box&&e.detail.open)boot().catch(()=>{})});
 if(menu?.open)boot().catch(()=>{});
 if(level>=1)for(const type of["pointerover","focusin","touchstart"])document.addEventListener(type,e=>{if(near(e))ahead()},{passive:true});
 if(level===2){const idle=()=>(globalThis.requestIdleCallback||setTimeout)(ahead);if(document.readyState==="complete")idle();else addEventListener("load",idle)}
 if(level===3)boot().catch(()=>{});
 addEventListener("pagehide",()=>{booting=null;room.close()});
 addEventListener("pageshow",e=>{if(e.persisted&&started)boot().catch(()=>{})});
}
export function bindChat(root=document,{respond,reactions}={}){return[...root.querySelectorAll("[data-ui-chat]")].map(box=>{
 const chat=box.pswbChat||(box.pswbChat=makeChat(box));if(respond)chat.respond=respond;if(reactions)chat.reactions=[...reactions];chat.fromLink();return chat})}
globalThis.pswbChat={chatReact,chatLink,chatMessage,chatMarkdown,bindChat};
if(typeof document!=="undefined")bindChat();
