"use client";

import {useEffect, useState} from "react";

const API = process.env.NEXT_PUBLIC_NIVARAN_API_BASE || "http://127.0.0.1:8000";

export default function AuditorPage() {
  const [token,setToken]=useState("");
  const [data,setData]=useState<Record<string,unknown>|null>(null);
  const [error,setError]=useState("");
  useEffect(()=>{
    const stored=sessionStorage.getItem("nivaran_access_token")||"";
    setToken(stored);
    if(stored) void load(stored);
  },[]);
  async function load(sessionToken: string = token){
    setError("");
    try{
      const response=await fetch(`${API}/api/auditor/dashboard`,{headers:{Authorization:`Bearer ${sessionToken}`},cache:"no-store"});
      const body=await response.json();
      if(!response.ok)throw new Error(body.detail||"Auditor access denied");
      setData(body);
    }catch(caught){setError(caught instanceof Error?caught.message:"Dashboard unavailable");}
  }
  return <main className="wrap"><h1>Auditor workspace</h1>{!token?<p role="status"><a href="/login">Sign in</a> to load the read-only audit dashboard.</p>:<button type="button" onClick={()=>void load()}>Refresh read-only audit dashboard</button>}<button type="button" onClick={()=>{sessionStorage.removeItem("nivaran_access_token");setToken("");setData(null);}}>Logout</button>{error&&<p role="alert">{error}</p>}<pre>{data?JSON.stringify(data,null,2):"No audit dashboard loaded."}</pre></main>;
}
