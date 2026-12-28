/* File metadata only. The host supplies the canonical pixel-grid.js base64Length. */
export function bindFileCapacity(root,length){
 if(typeof length!=="function")throw new TypeError("base64Length provider required");
 const selector="[data-ui-file-capacity]";
 const boxes=[...(root.matches?.(selector)?[root]:[]),...root.querySelectorAll(selector)];
 for(const box of boxes){
  const input=box.querySelector('input[type="file"]'),out=box.querySelector("[data-ui-file-capacity-output]");
  if(!input||!out)throw new Error("file capacity needs its input and output");
  if(!once("file-capacity",input))continue;
  const update=()=>{
   const file=input.files?.[0];
   out.textContent=file?`${file.name}\n元データ: ${file.size} bytes\nBase64: ${length(file.size)} 文字\nPNG data URIなら: ${length(file.size,true)} 文字`:"ファイル未選択";
  };
  input.addEventListener("change",update);
  update();
 }
}
