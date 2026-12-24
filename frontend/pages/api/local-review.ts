import type {NextApiRequest,NextApiResponse} from 'next';
export const config={api:{bodyParser:false,responseLimit:false}};

export default async function localReview(req:NextApiRequest,res:NextApiResponse){
  res.setHeader('Cache-Control','private, no-store');
  const h=req.headers;
  const key=process.env.NIVARAN_REVIEW_KEY;
  if(process.env.NODE_ENV!=='development'||process.env.NIVARAN_LOCAL_DEMO!=='1'||!key||key.length<48||
    !['127.0.0.1','::ffff:127.0.0.1'].includes(req.socket.remoteAddress||'')||
    h.host!=='127.0.0.1:3320'||h.origin!=='http://127.0.0.1:3320'||h['sec-fetch-site']!=='same-origin'||
    req.method!=='POST'||h['x-nivaran-review']!=='1'||h.forwarded||
    (h['x-forwarded-host'] && h['x-forwarded-host']!==h.host)||
    (h['x-forwarded-for'] && !['127.0.0.1','::ffff:127.0.0.1'].includes(String(h['x-forwarded-for'])))){
    return void res.status(404).end();
  }
  const tab=h['x-review-tab'];
  if(typeof tab!=='string'||!/^[a-f0-9-]{36}$/.test(tab))return void res.status(404).end();
  const cookie='nivaran_review_'+tab;
  try {
    const headers=new Headers({'x-review-key':key,'x-review-id':req.cookies[cookie]||''});
    for(const name of ['x-review-action','x-review-path','x-review-method','content-type','idempotency-key','x-citizen-token']){
      const value=h[name];
      if(typeof value==='string') headers.set(name,value);
    }
    const chunks:Buffer[]=[];
    let size=0;
    for await(const chunk of req){
      size+=chunk.length;
      if(size>32*1024*1024)return void res.status(413).end();
      chunks.push(chunk);
    }
    const upstream=await fetch('http://127.0.0.1:8320/_review',{
      method:'POST',headers,body:new Uint8Array(Buffer.concat(chunks)),cache:'no-store',redirect:'error',
      signal:AbortSignal.timeout(60000)
    });
    const handle=upstream.headers.get('x-review-id');
    if(handle && /^[a-f0-9]{64}$/.test(handle)){
      res.setHeader('Set-Cookie',cookie+'='+handle+'; Path=/api/local-review; HttpOnly; SameSite=Strict');
    }else if(upstream.status===401||h['x-review-path']==='/api/auth/logout'&&upstream.ok){
      res.setHeader('Set-Cookie',cookie+'=; Path=/api/local-review; HttpOnly; SameSite=Strict; Max-Age=0');
    }
    res.setHeader('X-Content-Type-Options','nosniff');
    res.setHeader('Content-Type',upstream.headers.get('content-type')||'application/octet-stream');
    res.status(upstream.status).end(Buffer.from(await upstream.arrayBuffer()));
  }catch{res.status(503).end()}
}
