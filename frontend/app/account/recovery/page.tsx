"use client";

import {useState} from "react";
import styles from "../../citizen/service.module.css";

const API = process.env.NEXT_PUBLIC_NIVARAN_API_BASE || "http://127.0.0.1:8000";

export default function RecoveryPage() {
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setMessage("");
    setError("");
    try {
      const response = await fetch(`${API}/api/auth/recover`, {
        method:"POST",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({recovery_code:code,new_password:password}),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Recovery failed");
      setMessage("Password replaced and existing sessions revoked.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Recovery failed");
    }
  }

  return (
    <main className={styles.wrap}>
      <h1>Account recovery</h1>
      <p>Use a one-time recovery code issued by an authenticated account or authorized staff process.</p>
      <form onSubmit={submit} className={styles.form}>
        <label>Recovery code<input value={code} onChange={e=>setCode(e.target.value)} required /></label>
        <label>New password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} required minLength={12} /></label>
        {message && <p role="status">{message}</p>}
        {error && <p role="alert">{error}</p>}
        <button type="submit">Replace password</button>
      </form>
    </main>
  );
}
