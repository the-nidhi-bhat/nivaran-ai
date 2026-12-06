/** Offline text drafts: demo-only IndexedDB, not encrypted at rest.
 * Do not store sensitive/identity-hidden cases until an encrypted storage design is implemented.
 * Drafts are NOT server-submitted grievances. User explicitly resubmits when back online.
 */
export type OfflineDraft={id:string;description:string;category_id:string;broad_location:string;created_at:string};
const DB='nivaran-offline-text-v1', STORE='drafts';
function openDb():Promise<IDBDatabase>{
  return new Promise((resolve,reject)=>{
    if(typeof indexedDB==='undefined'){reject(new Error('Offline storage not supported here'));return;}
    const req=indexedDB.open(DB,1);
    req.onupgradeneeded=()=>{if(!req.result.objectStoreNames.contains(STORE))req.result.createObjectStore(STORE,{keyPath:'id'});};
    req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);
  });
}
export async function saveDraft(draft:OfflineDraft):Promise<void>{
  const db=await openDb();try{await new Promise<void>((res,rej)=>{const tx=db.transaction(STORE,'readwrite');tx.objectStore(STORE).put(draft);tx.oncomplete=()=>res();tx.onerror=()=>rej(tx.error);});}finally{db.close();}
}
export async function listDrafts():Promise<OfflineDraft[]>{
  const db=await openDb();
  try{
    const stored=await new Promise<Array<OfflineDraft & {request_id?:string;request_secret?:string}>>((res,rej)=>{
      const tx=db.transaction(STORE,'readonly');const req=tx.objectStore(STORE).getAll();
      req.onsuccess=()=>res(req.result);req.onerror=()=>rej(req.error);
    });
    const drafts=stored.map(({request_id,request_secret,...draft})=>draft);
    if(stored.some(draft=>'request_id' in draft||'request_secret' in draft)){
      await new Promise<void>((res,rej)=>{
        const tx=db.transaction(STORE,'readwrite');const store=tx.objectStore(STORE);
        drafts.forEach(draft=>store.put(draft));
        tx.oncomplete=()=>res();tx.onerror=()=>rej(tx.error);tx.onabort=()=>rej(tx.error);
      });
    }
    return drafts;
  }finally{db.close();}
}
export async function deleteDraft(id:string):Promise<void>{
  const db=await openDb();try{await new Promise<void>((res,rej)=>{const tx=db.transaction(STORE,'readwrite');tx.objectStore(STORE).delete(id);tx.oncomplete=()=>res();tx.onerror=()=>rej(tx.error);});}finally{db.close();}
}
