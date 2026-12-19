/** Offline text drafts: demo-only IndexedDB, not encrypted at rest.
 * Do not store sensitive/identity-hidden cases until an encrypted storage design is implemented.
 * Drafts are NOT server-submitted grievances. User explicitly resubmits when back online.
 */
export type SetuOperation={id:string;hash:string};
export type SetuSyncedFields={description:string;category_id:string;broad_location:string};
export type OfflineDraft={id:string;owner_id?:number;district_code?:string|null;subdistrict_code?:string|null;locality_code?:string|null;description:string;category_id:string;broad_location:string;created_at:string;
  setu_version?:number;setu_gid?:string;setu_confirmed?:boolean;setu_conflict?:boolean;setu_synced?:SetuSyncedFields;setu_ops?:Record<string,SetuOperation>;};
// Extra local privacy check for miscategorized text. This can only prevent
// device storage, never grant access or decide how the server routes a case.
export function privateDraftText(...fields:string[]) {
  const text = fields.join(' ').normalize('NFKC').toLowerCase().replace(/\p{Cf}/gu,'');
  if (/\S+@\S+\.\S+|(?:\p{Nd}[ \-()]*){10,}/u.test(text)) return true;
  const words = text.split(/[^\p{L}\p{M}\p{N}]+/u);
  const has = (...prefixes:string[]) => words.some(word=>prefixes.some(prefix=>word.startsWith(prefix)));
  return has('harass','molest','stalk','assault','blackmail','threat','dhamk','abuse','confidential',
    'छेड़','छेड','पाठलाग','पीछा','पिछा','धमक','छळ','शोषण','गोपनीय','यौन','लैंगिक','अत्याचार',
    'मारपीट','दहशत','हल्ला','हमला','हथियार','असुरक्षित','नाबालिग','आत्महत्या') ||
    (has('follow','wait','afraid','unsafe','scared','डर','भीती') && has('me','my','alone','her','मुझे','माझ','मला','मेरा')) ||
    (has('medical','health','hospital','doctor','मेडिकल','आरोग्य','रुग्णालय') && has('leak','share','disclos','private','साझा','उघड')) ||
    (has('child','kid','minor','बच्च','मुल') && has('harm','hurt','missing','unsafe','risk','गहाळ','मार','त्रास')) ||
    (has('wire','cable','electric','बिजली','विद्युत','तार') && has('live','expos','bare','spark','shock','झटका','खुल','उघड'));
}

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
  if (privateDraftText(draft.description, draft.broad_location, draft.setu_synced?.description ?? '',
    draft.setu_synced?.broad_location ?? '')) throw new Error('Online reporting required');
  const db=await openDb();try{await new Promise<void>((res,rej)=>{const tx=db.transaction(STORE,'readwrite');tx.objectStore(STORE).put(draft);tx.oncomplete=()=>res();tx.onerror=()=>rej(tx.error);});}finally{db.close();}
}
export async function listDrafts():Promise<OfflineDraft[]>{
  const db=await openDb();try{return await new Promise((res,rej)=>{const tx=db.transaction(STORE,'readonly');const req=tx.objectStore(STORE).getAll();req.onsuccess=()=>res(req.result);req.onerror=()=>rej(req.error);});}finally{db.close();}
}
export async function deleteDraft(id:string):Promise<void>{
  const db=await openDb();try{await new Promise<void>((res,rej)=>{const tx=db.transaction(STORE,'readwrite');tx.objectStore(STORE).delete(id);tx.oncomplete=()=>res();tx.onerror=()=>rej(tx.error);});}finally{db.close();}
}
