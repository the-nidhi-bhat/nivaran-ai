"use client";

import {useEffect, useState} from "react";

const API = process.env.NEXT_PUBLIC_NIVARAN_API_BASE || "http://127.0.0.1:8000";

export default function CitizenDashboard() {
  const [data, setData] = useState<Record<string, unknown>|null>(null);
  const [error, setError] = useState("");
  useEffect(()=>{
    const token=sessionStorage.getItem("nivaran_access_token");
    if(!token){setError("Sign in to view your account dashboard.");return;}
    fetch(`${API}/api/citizen/dashboard`,{headers:{Authorization:`Bearer ${token}`},cache:"no-store"})
      .then(async r=>{const body=await r.json();if(!r.ok)throw new Error(body.detail||"Access denied");return body})
      .then(setData)
      .catch(caught=>setError(caught instanceof Error?caught.message:"Dashboard unavailable"));
  },[]);
  return <main className="wrap"><h1>Citizen dashboard</h1>{error&&<p role="alert">{error}</p>}<pre>{data?JSON.stringify(data,null,2):"Loading account-scoped dashboard…"}</pre></main>;
}
