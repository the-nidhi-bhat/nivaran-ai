// Run from frontend. Check literal translations, including conditional errors and labels.
const ts=require('typescript');
const fs=require('node:fs'), path=require('node:path');
process.chdir(path.resolve(__dirname,'..'));
const read=file=>ts.createSourceFile(file,fs.readFileSync(file,'utf8'),ts.ScriptTarget.Latest,true);
function walk(node,visit){visit(node);ts.forEachChild(node,child=>walk(child,visit))}
const dirs=['account','citizen','officer','admin','auditor'];
const entries={};
for(const dir of dirs){
 const dict=entries[dir]=new Map();
 for(const file of fs.readdirSync('components/'+dir).filter(f=>f.endsWith('copy.ts'))){
  walk(read('components/'+dir+'/'+file),node=>{
   if(!ts.isPropertyAssignment(node)||!ts.isArrayLiteralExpression(node.initializer))return;
   const pair=node.initializer.elements;
   if(pair.length===2&&pair.every(ts.isStringLiteral))dict.set(node.name.text,pair.map(x=>x.text))
  });
 }
}
let failed=0;
for(const dir of dirs){
 const deps={account:[],citizen:['account'],admin:['account','officer'],auditor:['admin','account','officer'],officer:[]};
 const keys=new Set();
 for(const root of ['app/'+dir,'components/'+dir]){
  if(!fs.existsSync(root))continue;
  for(const name of fs.readdirSync(root,{recursive:true}).filter(n=>n.endsWith('.tsx'))){
   walk(read(path.join(root,name)),node=>{
    if(ts.isCallExpression(node)&&node.expression.getText()==='t'&&node.arguments.length&&ts.isStringLiteral(node.arguments[0]))keys.add(node.arguments[0].text)
   })
  }
 }
 for(const key of keys){
  const pair=[dir,...deps[dir]].map(x=>entries[x].get(key)).find(Boolean);
  if(!pair||pair.some(x=>!x.trim())){console.log('Missing',dir,key);failed++}
 }
 console.log(dir,keys.size,'literal labels');
}
if(failed)process.exitCode=1;
