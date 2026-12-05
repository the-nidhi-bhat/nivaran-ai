"use client";

import {useState} from "react";
import Link from "next/link";
import styles from "../citizen/service.module.css";

const API = process.env.NEXT_PUBLIC_NIVARAN_API_BASE || "http://127.0.0.1:8000";

export default function RegisterPage() {
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setMessage("");
    setError("");
    try {
      const response = await fetch(`${API}/api/auth/register`, {
        method:"POST",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({username,email,password}),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Registration failed");
      setMessage("Citizen account created. Sign in to continue.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Registration failed");
    }
  }

  return (
    <main className={styles.wrap}>
      <h1>Create citizen account</h1>
      <p>Public registration creates a citizen account only. Privileged roles require controlled provisioning.</p>
      <form onSubmit={submit} className={styles.form}>
        <label>Username<input value={username} onChange={e=>setUsername(e.target.value)} required minLength={3} /></label>
        <label>Email<input type="email" value={email} onChange={e=>setEmail(e.target.value)} required /></label>
        <label>Password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} required minLength={12} /></label>
        {message && <p role="status">{message}</p>}
        {error && <p role="alert">{error}</p>}
        <button type="submit">Create account</button>
      </form>
      <p><Link href="/login">Sign in</Link></p>
    </main>
  );
}
