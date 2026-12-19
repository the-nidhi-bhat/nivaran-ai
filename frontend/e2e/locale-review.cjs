async function audit(p,id,lang){
 if(lang==='en')return;
 const issues=await p.evaluate(()=>{
 const items=new Set();
 for(const el of document.querySelectorAll('main *,header *,footer *,[role=dialog] *,aside *')){
 if(!el.getClientRects().length||el.closest('script,style,svg,code,pre'))continue;
 const labels=['title','placeholder','aria-label','alt'].map(k=>el.getAttribute(k));
 for(const node of el.childNodes)if(node.nodeType===3)labels.push(node.textContent);
 for(const s of labels)if(s&&/[a-zA-Z]{3}/.test(s)&&!/[ऀ-ॿ]/.test(s)&&s.length<160&&!/[@0-9]/.test(s))items.add(s.trim())
 }
 return [...items]
 });
 console.log('Latin-only text candidates',lang,id,issues.length);
}
module.exports={audit};
