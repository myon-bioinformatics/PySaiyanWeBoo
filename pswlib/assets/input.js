/* ⚠️ input_field (#269 投稿 2-12): setInputError(input, message) and the ui-input-error event (detail: {message}) for pages that do not
   import this module (dispatch one on the input or a parent). An empty or null message clears the error. The message is textContent, never markup. No shake. */
export function setInputError(input,message){
  if(!(input instanceof Element)||input.tagName!=="INPUT")throw new TypeError("setInputError needs an input");
  if(!input.id)throw new Error("the input needs an id");
  const errId=input.id+"-error";
  const described=(input.getAttribute("aria-describedby")||"").split(/\s+/).filter(token=>token&&token!==errId);
  if(message==null||message===""){
    input.removeAttribute("aria-invalid");
    if(described.length)input.setAttribute("aria-describedby",described.join(" "));
    else input.removeAttribute("aria-describedby");
    const node=document.getElementById(errId);
    if(node)node.remove();
    return input;
  }
  if(typeof message!=="string")throw new TypeError("the error message is text");
  input.setAttribute("aria-invalid","true");
  described.push(errId);
  input.setAttribute("aria-describedby",described.join(" "));
  let node=document.getElementById(errId);
  if(!node){
    node=document.createElement("p");
    node.className="ui-field-error";
    node.id=errId;
    input.insertAdjacentElement("afterend",node);
  }
  node.textContent=message;
  return input;
}
if(typeof document!=="undefined"){
  document.addEventListener("ui-input-error",event=>{
    const input=event.target instanceof Element&&(event.target.closest("input")||event.target.querySelector("input"));
    if(input)setInputError(input,event.detail&&event.detail.message);
  });
}
