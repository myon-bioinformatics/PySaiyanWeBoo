/* ⌨️ keyboard_html: a virtual PC keyboard. pressKey(box, key) edits the target
   input/textarea at its caret/selection and dispatches ui-key
   {key, text, value, shift, caps, lang}. Shift is one-shot (consumed by the
   next inserted text), CapsLock persists, and letters follow shift XOR caps
   while digits/punctuation follow shift alone, as on a PC keyboard. The
   Lang key only toggles the visible en/ja state in v1 (detail.lang, the
   box's data-ui-lang): romaji still goes in as letters, so a host can run
   its own conversion; nothing is sent anywhere. bindKeyboard also mirrors
   physical key presses onto the matching on-screen key (data-ui-active). */
import {once} from "./ui.js";

const SHIFTED = {"`":"~","1":"!","2":"@","3":"#","4":"$","5":"%","6":"^","7":"&","8":"*","9":"(","0":")","-":"_","=":"+","[":"{","]":"}","\\":"|",";":":","'":'"',",":"<",".":">","/":"?"};
const states = new WeakMap();

function stateOf(box){
  let state = states.get(box);
  if(!state){
    const pressed = key => [...box.querySelectorAll(`[data-ui-key="${key}"]`)]
      .some(btn => btn.getAttribute("aria-pressed") === "true");
    state = {shift: pressed("Shift"), caps: pressed("CapsLock"),
             lang: box.dataset.uiLang === "ja" ? "ja" : "en"};
    states.set(box, state);
  }
  return state;
}

/* The character one key inserts under the given modifiers, or null. */
export function keyText(key, shift=false, caps=false){
  if(key === "Space") return " ";
  if(key === "Enter") return "\n";
  if(key === "Tab") return "\t";
  if(typeof key !== "string" || key.length !== 1) return null;
  if(/[a-z]/i.test(key)) return shift !== caps ? key.toUpperCase() : key.toLowerCase();
  return shift && SHIFTED[key] ? SHIFTED[key] : key;
}

function paint(box, state){
  for(const btn of box.querySelectorAll("[data-ui-key]")){
    const key = btn.dataset.uiKey;
    if(key === "Shift" || key === "CapsLock")
      btn.setAttribute("aria-pressed", String(key === "Shift" ? state.shift : state.caps));
    else if(key === "Lang"){
      btn.setAttribute("aria-pressed", String(state.lang === "ja"));
      btn.textContent = state.lang === "ja" ? "あ" : "EN";
    }else if(key.length === 1 && (btn.dataset.uiLabel ??= btn.textContent).length === 1)
      btn.textContent = keyText(key, state.shift, state.caps);
  }
  box.dataset.uiLang = state.lang;
}

function editTarget(target, key, text){
  /* Returns the new value, or null when the target took no text edit. */
  const start = target.selectionStart ?? target.value.length;
  const end = target.selectionEnd ?? start;
  let from = start, insert = text;
  if(key === "Backspace"){
    insert = "";
    if(start === end){
      if(start === 0) return target.value;
      from = start - (/[\uD800-\uDBFF]/.test(target.value[start - 2] ?? "") ? 2 : 1);
    }
  }else if(text === null) return null;
  else if((key === "Enter" || key === "Tab") && target.tagName !== "TEXTAREA"){
    if(key === "Enter") target.form?.requestSubmit?.();
    return null;                       // a single-line input takes neither
  }
  if(typeof target.setRangeText === "function") target.setRangeText(insert, from, end, "end");
  else{
    target.value = target.value.slice(0, from) + insert + target.value.slice(end);
    target.selectionStart = target.selectionEnd = from + insert.length;
  }
  const inputType = key === "Backspace" ? "deleteContentBackward" : "insertText";
  target.dispatchEvent(typeof InputEvent === "function"
    ? new InputEvent("input", {bubbles: true, inputType, data: insert || null})
    : new Event("input", {bubbles: true}));
  return target.value;
}

export function pressKey(box, key){
  const state = stateOf(box);
  const applied = {shift: state.shift, caps: state.caps, lang: state.lang};
  let text = null, value = null;
  if(key === "Shift") state.shift = !state.shift;
  else if(key === "CapsLock") state.caps = !state.caps;
  else if(key === "Lang") state.lang = state.lang === "ja" ? "en" : "ja";
  else{
    text = keyText(key, state.shift, state.caps);
    const targetId = box.dataset.uiKeyboardTarget;
    const target = targetId ? document.getElementById(targetId) : null;
    if(target && typeof target.value === "string"){
      value = editTarget(target, key, text);
      if(value === null) value = target.value;
      target.focus?.({preventScroll: true});
    }
    if(text !== null && state.shift) state.shift = false;   // one-shot shift
  }
  paint(box, state);
  box.dispatchEvent(new CustomEvent("ui-key", {bubbles: true,
    detail: {key, text, value, ...applied, lang: state.lang}}));
  return value;
}

const physicalKey = key => key === " " ? "Space"
  : key.length === 1 ? key.toLowerCase() : key;

export function bindKeyboard(root=document){
  for(const box of root.querySelectorAll("[data-ui-keyboard]")){
    if(!once("keyboard", box)) continue;
    paint(box, stateOf(box));
    box.addEventListener("pointerdown", event => {
      /* Keep the target's focus and caret: a tap must not steal them. */
      if(event.target.closest("[data-ui-key]")) event.preventDefault();
    });
    box.addEventListener("click", event => {
      const btn = event.target.closest("[data-ui-key]");
      if(btn && box.contains(btn)) pressKey(box, btn.dataset.uiKey);
    });
    const mirror = (event, on) => {
      const wanted = physicalKey(event.key);
      for(const btn of box.querySelectorAll("[data-ui-key]"))
        if(btn.dataset.uiKey === wanted || btn.dataset.uiKey.toLowerCase() === wanted)
          on ? btn.setAttribute("data-ui-active", "true") : btn.removeAttribute("data-ui-active");
      const caps = event.getModifierState?.("CapsLock");
      if(typeof caps === "boolean" && caps !== stateOf(box).caps){
        stateOf(box).caps = caps;
        paint(box, stateOf(box));
      }
    };
    document.addEventListener("keydown", event => mirror(event, true));
    document.addEventListener("keyup", event => mirror(event, false));
  }
}
if(typeof document !== "undefined") bindKeyboard();
