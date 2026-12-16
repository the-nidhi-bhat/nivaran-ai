/** Run from frontend with node e2e/control-inventory.cjs. Static controls include conditional states. */
const ts = require('typescript');
const fs = require('node:fs');
const path = require('node:path');
const groups=new Map();
const instrument=process.argv.includes('--instrument');
if(instrument && !/\/reports\/acceptance-run\/[^/]+\/frontend$/.test(fs.realpathSync('.').replaceAll('\\','/'))){
  throw new Error('Instrumentation requires an isolated frontend copy below reports/acceptance-run');
}
// Retain the review ledger IDs when obsolete components leave the route graph.
const previous = new Map();
let high=0;
for(const line of fs.readFileSync('../docs/PORTAL_CONTROLS.tsv','utf8').split(/\r?\n/)){
 const [kind,file,,tag,,hint,id]=line.split('\t');
 if(kind!=='control'||!id)continue;
 high=Math.max(high,Number(id.slice(3)));
 const k=JSON.stringify([file,tag,hint]);
 if(!previous.has(k))previous.set(k,[]);
 if(!previous.get(k).includes(id))previous.get(k).push(id);
}
const files = new Map();
for (const root of ['app','components','lib']) {
  for (const file of fs.readdirSync(root,{recursive:true})) {
    if (!/\.tsx?$/.test(file)) continue;
    const name = root+'/'+file.replaceAll('\\','/');
    const src = ts.createSourceFile(name,fs.readFileSync(name,'utf8'),ts.ScriptTarget.Latest,true);
    const edits=[];
    const row = {imports:[],controls:[],api:[]};
    files.set(name,row);
    function visit(n) {
      if (ts.isImportDeclaration(n)) {
        const mod = n.moduleSpecifier.text;
        if (mod.startsWith('@/')) row.imports.push(mod.slice(2));
        else if (mod.startsWith('.')) row.imports.push(path.posix.join(path.posix.dirname(name),mod));
      }
      const line = () => src.getLineAndCharacterOfPosition(n.getStart()).line+1;
      if (ts.isJsxOpeningElement(n) || ts.isJsxSelfClosingElement(n)) {
        const tag = n.tagName.getText();
        if (/^(a|Link|button|select|input|textarea|summary|form|audio|video)$/.test(tag) || n.attributes.properties.some(a=>a.name?.getText()==='onClick')) {
          const props = n.attributes.properties.filter(a=>/^(aria-label|href|type|name|placeholder|title|id)$/.test(a.name?.getText())).map(a=>a.getText());
          const content = n.parent.children?.map(c=>c.getText()).join(' ') || '';
          // Keep handlers and conditionals distinct, even for identical labels.
          const node=ts.isJsxOpeningElement(n)?n.parent:n;
          const signature=name+'|'+node.getText();
          const hint=(props.join(' ') || content || n.getText()).replace(/\s+/g,' ').slice(0,130).trim();
          if(!groups.has(signature)){
            const id=previous.get(JSON.stringify([name,tag,hint]))?.shift();
            groups.set(signature,id||'UI-'+String(++high).padStart(3,'0'));
          }
          if(instrument) edits.push([n.tagName.end,groups.get(signature)]);
          row.controls.push([line(),tag,groups.get(signature),hint]);
        }
      }
      if ((ts.isStringLiteralLike(n)||ts.isTemplateHead(n)) && n.text.startsWith('/api/')) row.api.push([line(),n.text.split('?')[0]]);
      ts.forEachChild(n,visit);
    }
    visit(src);
    if(edits.length){
      let text=src.text;
      for (const [offset,id] of edits.reverse()) text=text.slice(0,offset)+' data-ui="'+id+'"'+text.slice(offset);
      fs.writeFileSync(name,text);
    }
  }
}
const routes = new Map();
for (const name of files.keys()) {
  if (!name.endsWith('/page.tsx')) continue;
  const route = name.slice(3,-9) || '/';
  const seen = new Set();
  function include(file) {
    if (seen.has(file) || !files.has(file)) return;
    seen.add(file);
    for (const mod of files.get(file).imports) for (const ext of ['.tsx','.ts','/index.tsx','/index.ts']) include(mod+ext);
  }
  include(name);
  include('app/layout.tsx');
  routes.set(route,seen);
}
const out = ['kind\tfile\tline\tcontrol or API prefix\troutes\tsource hint\tgroup'];
for (const [name,row] of files) {
  const used = [...routes].filter(([,set])=>set.has(name)).map(([route])=>route);
  const scope = used.length===routes.size?'all':used.join(' ')||'unlinked';
  for (const [line,tag,group,hint] of row.controls) out.push(['control',name,line,tag,scope,hint,group].join('\t'));
  for (const [line,api] of row.api) out.push(['api',name,line,api,scope,'literal or prefix','-'].join('\t'));
}
if(!instrument) fs.writeFileSync('../docs/PORTAL_CONTROLS.tsv',out.join('\n')+'\n');
console.log(routes.size,'routes',out.length-1,'entries');
