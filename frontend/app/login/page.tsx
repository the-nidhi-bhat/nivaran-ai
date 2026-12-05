"use client";

import {useState} from "react";
import Link from "next/link";
import styles from "../citizen/service.module.css";

const API = process.env.NEXT_PUBLIC_NIVARAN_API_BASE || "http://127.0.0.1:8000";

export default function LoginPage() {
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const response = await fetch(`${API}/api/auth/login`, {
        method: "POST",
        headers: {"Content-Type":"application/json"},
        body: JSON.stringify({identifier, password}),
        cache:"no-store",
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Login failed");
      sessionStorage.setItem("nivaran_access_token", data.access_token);
      const role = data.user?.role;
      const destination =
        role === "officer" ? "/officer" :
        role === "regional_admin" ? "/admin" :
        role === "auditor" ? "/auditor" : "/citizen/dashboard";
      window.location.assign(destination);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Login failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className={styles.wrap}>
      <h1>Sign in</h1>
      <p>Use a synthetic acceptance account or a locally provisioned account.</p>
      <form onSubmit={submit} className={styles.form}>
        <label>Username or email<input value={identifier} onChange={e=>setIdentifier(e.target.value)} autoComplete="username" required /></label>
        <label>Password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} autoComplete="current-password" required /></label>
        {error && <p role="alert">{error}</p>}
        <button type="submit" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
      <p><Link href="/register">Create citizen account</Link> · <Link href="/account/recovery">Recover account</Link></p>
    </main>
  );
}
