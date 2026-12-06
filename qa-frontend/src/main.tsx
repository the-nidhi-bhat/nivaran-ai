import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

type Session = { access_token: string; role: string; user: Record<string, unknown> };
type Notice = { kind: "success" | "error" | "info"; text: string } | null;

const API_DEFAULT = "http://127.0.0.1:8001";

function readStoredSession(): Session | null {
  try {
    const raw = localStorage.getItem("qa_session");
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed.access_token !== "string" || typeof parsed.role !== "string") return null;
    return parsed as Session;
  } catch {
    localStorage.removeItem("qa_session");
    return null;
  }
}

class QaErrorBoundary extends React.Component<
  { children: React.ReactNode },
  { error: string | null }
> {
  state = { error: null as string | null };

  static getDerivedStateFromError(error: unknown) {
    return { error: error instanceof Error ? error.message : "The QA interface stopped unexpectedly." };
  }

  render() {
    if (this.state.error) {
      return (
        <main className="recoveryShell" role="alert">
          <div className="formCard">
            <h1>NIVARAN QA needs to restart</h1>
            <p>The interface stopped before it could complete the requested action.</p>
            <pre className="jsonPanel">{this.state.error}</pre>
            <button className="primary" onClick={() => window.location.reload()}>Reload interface</button>
            <button onClick={() => { localStorage.removeItem("qa_session"); window.location.assign("/"); }}>Clear session and restart</button>
          </div>
        </main>
      );
    }
    return this.props.children;
  }
}

function App() {
  const [apiBase, setApiBase] = useState(localStorage.getItem("qa_api") || API_DEFAULT);
  const [session, setSession] = useState<Session | null>(readStoredSession);
  const [view, setView] = useState("landing");
  const [notice, setNotice] = useState<Notice>(null);
  const [result, setResult] = useState<Record<string, unknown> | unknown[] | null>(null);
  const [health, setHealth] = useState<Record<string, unknown> | null>(null);

  useEffect(() => localStorage.setItem("qa_api", apiBase), [apiBase]);

  async function api(path: string, options: RequestInit = {}) {
    const headers = new Headers(options.headers || {});
    if (session?.access_token) headers.set("Authorization", `Bearer ${session.access_token}`);
    if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    const started = performance.now();
    let response: Response;
    try {
      response = await fetch(`${apiBase}${path}`, { ...options, headers });
    } catch (error) {
      setNotice({ kind: "error", text: `Request failed: ${error instanceof Error ? error.message : "network unavailable"}` });
      throw error;
    }
    const elapsed = Math.round(performance.now() - started);
    let body: unknown = null;
    try { body = await response.json(); } catch { body = { text: "No JSON response" }; }
    if (!response.ok) {
      const error = Object.assign(new Error(typeof body === "object" ? JSON.stringify(body) : String(body)), { status: response.status, elapsed, body });
      setNotice({ kind: "error", text: `${path} — ${response.status}: ${error.message}` });
      throw error;
    }
    setResult(body as Record<string, unknown>);
    setNotice({ kind: "success", text: `${options.method || "GET"} ${path} — ${response.status} — ${elapsed} ms` });
    return body;
  }

  function logout() {
    localStorage.removeItem("qa_session");
    setSession(null);
    setView("landing");
  }

  async function refreshHealth() {
    try {
      const response = await fetch(`${apiBase}/health`);
      setHealth(await response.json());
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Health unavailable" });
    }
  }

  useEffect(() => { refreshHealth(); }, [apiBase]);

  if (!session) {
    return <PublicShell api={api} apiBase={apiBase} setApiBase={setApiBase}
      view={view} setView={setView} setSession={(s) => { localStorage.setItem("qa_session", JSON.stringify(s)); setSession(s); }}
      notice={notice} setNotice={setNotice} result={result} health={health} />;
  }

  const role = String(session.role || "");
  const menu = [
    ["dashboard", "Dashboard"],
    ["report", "Report"],
    ["grievances", "Grievances"],
    ["setu", "Setu sync"],
    ["saathi", "Saathi"],
    ["profile", "Profile"],
    ["officer", "Officer tools"],
    ["admin", "Regional Admin"],
    ["auditor", "Auditor"],
    ["diagnostics", "Diagnostics"],
  ].filter(([key]) => {
    if (["report", "grievances", "setu", "saathi", "profile"].includes(key)) return role === "citizen";
    if (key === "officer") return ["officer", "regional_admin"].includes(role);
    if (key === "admin") return role === "regional_admin";
    if (key === "auditor") return role === "auditor";
    return true;
  });

  return (
    <div className="appShell">
      <aside>
        <div className="brandMark">N</div>
        <div className="brandText"><strong>NIVARAN</strong><span>Internal Functional QA</span></div>
        <nav aria-label="Portal navigation">
          {menu.map(([key, label]) => (
            <button key={key} className={view === key ? "active" : ""} onClick={() => setView(key)}>{label}</button>
          ))}
        </nav>
        <button className="logout" onClick={logout}>Sign out</button>
      </aside>
      <main>
        <header>
          <div>
            <p className="eyebrow">NIVARAN AI V4.0 — INTERNAL FUNCTIONAL QA</p>
            <h1>{menu.find(([key]) => key === view)?.[1] || "Dashboard"}</h1>
          </div>
          <label className="apiBox">API
            <input value={apiBase} onChange={(e) => setApiBase(e.target.value)} />
          </label>
        </header>
        {notice && <div className={`notice ${notice.kind}`} role={notice.kind === "error" ? "alert" : "status"}>{notice.text}</div>}
        {view === "dashboard" && <Dashboard role={role} api={api} result={result} />}
        {view === "report" && <CitizenReport api={api} />}
        {view === "grievances" && <CitizenGrievances api={api} />}
        {view === "setu" && <SetuWorkspace api={api} />}
        {view === "saathi" && <SaathiWorkspace api={api} />}
        {view === "profile" && <ProfileWorkspace api={api} />}
        {view === "officer" && <OfficerTools api={api} />}
        {view === "admin" && <AdminTools api={api} />}
        {view === "auditor" && <AuditorTools api={api} />}
        {view === "diagnostics" && <Diagnostics api={api} health={health} refreshHealth={refreshHealth} result={result} />}
      </main>
    </div>
  );
}

function RecoveryView({ api }: { api: ApiFn }) {
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  async function recover() {
    await api("/api/auth/recover", { method: "POST", body: JSON.stringify({ recovery_code: code, new_password: password }) });
  }
  return (
    <section className="formCard">
      <h2>Account recovery</h2>
      <p>Use a recovery code issued only by an account’s authenticated recovery flow.</p>
      <label>Recovery code<input value={code} onChange={(e) => setCode(e.target.value)} /></label>
      <label>New password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
      <button className="primary" onClick={recover}>Reset password</button>
    </section>
  );
}

function Dashboard({ role, api, result }: { role: string; api: ApiFn; result: unknown }) {
  const [cards, setCards] = useState<Record<string, unknown> | null>(null);
  useEffect(() => {
    const path = role === "citizen" ? "/api/citizen/dashboard"
      : role === "officer" ? "/api/officer/dashboard"
      : role === "regional_admin" ? "/api/admin/dashboard"
      : "/api/auditor/dashboard";
    api(path).then((body) => setCards(body)).catch(() => setCards(null));
  }, [role]);
  return (
    <section>
      <div className="cards">
        {cards ? Object.entries(cards).slice(0, 8).map(([key, value]) => (
          <article key={key}><span>{key.replaceAll("_", " ")}</span><strong>{typeof value === "number" ? value : "—"}</strong></article>
        )) : <article><span>Loading</span><strong>…</strong></article>}
      </div>
      {result !== null && <JsonPanel value={result} />}
    </section>
  );
}

function CitizenReport({ api }: { api: ApiFn }) {
  const [language, setLanguage] = useState("en");
  const [description, setDescription] = useState("");
  const [broadLocation, setBroadLocation] = useState("Bhokar");
  const [district, setDistrict] = useState("485");
  const [subdistrict, setSubdistrict] = useState("4102");
  const [locality, setLocality] = useState("VILLAGE:544811");
  const [draft, setDraft] = useState<any>(null);
  const [grievance, setGrievance] = useState<any>(null);
  const [gid, setGid] = useState("");
  const [media, setMedia] = useState<File | null>(null);
  const [recording, setRecording] = useState(false);
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);

  async function suggest() {
    const body = await api("/api/intake/draft", { method: "POST", body: JSON.stringify({ description, language, broad_location: broadLocation }) });
    setDraft(body);
  }

  async function submit() {
    const body = await api("/api/grievances", { method: "POST", body: JSON.stringify({
      description, category_id: draft?.category_suggestion?.category_id, broad_location: broadLocation,
      district_code: district, subdistrict_code: subdistrict, locality_code: locality,
    }) });
    setGrievance(body);
    setGid(body.grievance_id);
  }

  async function confirm() {
    await api(`/api/grievances/${gid}/confirm`, { method: "POST", body: "{}" });
  }

  async function startRecording() {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    recorder.current = new MediaRecorder(stream);
    chunks.current = [];
    recorder.current.ondataavailable = (event) => chunks.current.push(event.data);
    recorder.current.onstop = () => {
      const blob = new Blob(chunks.current, { type: "audio/webm" });
      setMedia(new File([blob], "citizen-recording.webm", { type: "audio/webm" }));
      stream.getTracks().forEach((track) => track.stop());
    };
    recorder.current.start();
    setRecording(true);
  }

  function stopRecording() {
    recorder.current?.stop();
    setRecording(false);
  }

  async function transcribe() {
    if (!media) return;
    const form = new FormData();
    form.append("audio", media);
    form.append("consent", "true");
    form.append("language", language);
    const body = await api("/api/voice/transcribe", { method: "POST", body: form });
    const transcript = (body as any).transcript;
    if (typeof transcript === "string") setDescription(transcript);
  }

  return (
    <section className="workGrid">
      <div className="panel">
        <h2>New grievance</h2>
        <label>Language<select value={language} onChange={(e) => setLanguage(e.target.value)}><option value="en">English</option><option value="hi">हिंदी</option><option value="mr">मराठी</option></select></label>
        <label>Complaint<textarea rows={5} value={description} onChange={(e) => setDescription(e.target.value)} /></label>
        <label>Broad location<input value={broadLocation} onChange={(e) => setBroadLocation(e.target.value)} /></label>
        <div className="geoGrid">
          <label>District<input value={district} onChange={(e) => setDistrict(e.target.value)} /></label>
          <label>Subdistrict<input value={subdistrict} onChange={(e) => setSubdistrict(e.target.value)} /></label>
          <label>Locality<input value={locality} onChange={(e) => setLocality(e.target.value)} /></label>
        </div>
        <div className="buttonRow">
          <button onClick={suggest}>Get AI draft</button>
          <button className="primary" onClick={submit}>Create server draft</button>
          {grievance && <button onClick={confirm}>Confirm explicitly</button>}
        </div>
      </div>
      <div className="panel">
        <h2>Voice reporting</h2>
        <div className="buttonRow">
          <button onClick={recording ? stopRecording : startRecording}>{recording ? "Stop recording" : "Record"}</button>
          <label className="fileButton">Upload audio<input type="file" accept="audio/*" onChange={(e) => setMedia(e.target.files?.[0] || null)} /></label>
        </div>
        {media && <p className="hint">Selected: {media.name}</p>}
        <button onClick={transcribe} disabled={!media}>Transcribe with consent</button>
      </div>
      {draft && <div className="panel span2"><h2>AI extraction</h2><JsonPanel value={draft} /></div>}
      {grievance && <div className="panel span2"><h2>Submission receipt</h2><JsonPanel value={grievance} /></div>}
    </section>
  );
}

function CitizenGrievances({ api }: { api: ApiFn }) {
  const [items, setItems] = useState<any[]>([]);
  const [gid, setGid] = useState("");
  const [feedback, setFeedback] = useState("resolved");
  useEffect(() => { api("/api/citizen/grievances").then((body: any) => setItems(body.cases || body.grievances || body.items || [])).catch(() => setItems([])); }, []);
  async function load() { await api(`/api/grievances/${gid}`); }
  async function sendFeedback() {
    await api(`/api/grievances/${gid}/feedback`, { method: "POST", body: JSON.stringify({ resolution: feedback }) });
  }
  return (
    <section className="workGrid">
      <div className="panel span2">
        <h2>My grievances</h2>
        {items.length === 0 ? <p className="empty">No grievances returned yet.</p> : <div className="tableWrap"><table><thead><tr><th>ID</th><th>Status</th><th>Category</th></tr></thead><tbody>{items.map((item) => <tr key={item.grievance_id}><td>{item.grievance_id}</td><td>{item.status}</td><td>{item.category_id}</td></tr>)}</tbody></table></div>}
      </div>
      <div className="panel span2">
        <h2>Tracking and ProofLock</h2>
        <div className="buttonRow"><label>Grievance ID<input value={gid} onChange={(e) => setGid(e.target.value)} /></label><button onClick={load}>Load details</button></div>
        <label>Resolution<select value={feedback} onChange={(e) => setFeedback(e.target.value)}><option value="resolved">Resolved</option><option value="not_resolved">Not resolved</option><option value="partial">Partial resolution</option></select></label>
        <button onClick={sendFeedback}>Submit feedback</button>
      </div>
    </section>
  );
}

function OfficerTools({ api }: { api: ApiFn }) {
  const [queue, setQueue] = useState<any>(null);
  const [gid, setGid] = useState("");
  const [orderId, setOrderId] = useState("");
  const [search, setSearch] = useState("");
  async function loadQueue() {
    setQueue(await api(`/api/officer/queue?search=${encodeURIComponent(search)}&limit=50`));
  }
  useEffect(() => { loadQueue(); }, []);
  async function workbench() { if (gid) await api(`/api/officer/grievances/${gid}/workbench`); }
  async function complete() { if (orderId) await api(`/api/officer/work-orders/${orderId}/complete`, { method: "POST", body: JSON.stringify({ completion_note: "Synthetic QA completion assertion." }) }); }
  async function insights() { await api("/api/officer/insights"); }
  return (
    <section className="workGrid">
      <div className="panel span2">
        <h2>Authorized grievance queue</h2>
        <div className="buttonRow"><label>Search<input value={search} onChange={(e) => setSearch(e.target.value)} /></label><button onClick={loadQueue}>Refresh</button></div>
        {queue ? <JsonPanel value={queue} /> : <p className="empty">Loading queue…</p>}
      </div>
      <div className="panel">
        <h2>Case workbench</h2>
        <label>Grievance ID<input value={gid} onChange={(e) => setGid(e.target.value)} /></label>
        <button onClick={workbench}>Open workbench</button>
      </div>
      <div className="panel">
        <h2>Work order and intelligence</h2>
        <label>Work order ID<input value={orderId} onChange={(e) => setOrderId(e.target.value)} /></label>
        <div className="buttonRow"><button onClick={complete}>Record completion</button><button onClick={insights}>Load Radar/SLA</button></div>
      </div>
    </section>
  );
}

function AdminTools({ api }: { api: ApiFn }) {
  const [staff, setStaff] = useState({ username:"",email:"",password:"Synthetic staff password 2026",role:"officer",authorized_district_code:"485",department_assignment:"D003" });
  async function loadDashboard() { await api("/api/admin/dashboard"); }
  async function listStaff() { await api("/api/admin/staff"); }
  async function provision() { await api("/api/auth/staff", { method:"POST", body:JSON.stringify(staff) }); }
  async function scanSla() { await api("/api/officer/sla/scan", { method:"POST" }); }
  return (
    <section className="workGrid">
      <div className="panel span2">
        <h2>Regional governance</h2>
        <div className="buttonRow"><button onClick={loadDashboard}>Regional dashboard</button><button onClick={listStaff}>Staff list</button><button onClick={scanSla}>Run SLA scan</button></div>
      </div>
      <div className="panel span2">
        <h2>Provision staff</h2>
        <div className="geoGrid">
          <label>Username<input value={staff.username} onChange={(e)=>setStaff({...staff,username:e.target.value})}/></label>
          <label>Email<input value={staff.email} onChange={(e)=>setStaff({...staff,email:e.target.value})}/></label>
          <label>Role<select value={staff.role} onChange={(e)=>setStaff({...staff,role:e.target.value})}><option value="officer">Officer</option><option value="auditor">Auditor</option><option value="regional_admin">Regional Admin</option></select></label>
          <label>District<input value={staff.authorized_district_code} onChange={(e)=>setStaff({...staff,authorized_district_code:e.target.value})}/></label>
        </div>
        <button className="primary" onClick={provision}>Provision account</button>
      </div>
    </section>
  );
}

function AuditorTools({ api }: { api: ApiFn }) {
  async function dashboard() { await api("/api/auditor/dashboard"); }
  async function audit() { await api("/api/auditor/audit"); }
  async function forbidden() { await api("/api/grievances/NIV-E79FE6DF0D", { method:"PATCH", body:JSON.stringify({description:"Mutation attempt"}) }); }
  return (
    <section className="workGrid">
      <div className="panel span2"><h2>Regional read-only oversight</h2><div className="buttonRow"><button onClick={dashboard}>Auditor dashboard</button><button onClick={audit}>Audit records</button><button className="danger" onClick={forbidden}>Test mutation rejection</button></div></div>
    </section>
  );
}

function Diagnostics({ api, health, refreshHealth, result }: { api: ApiFn; health: Record<string, unknown>|null; refreshHealth:()=>void; result:unknown }) {
  async function openapi() { await api("/openapi.json"); }
  async function geography() { await api("/geography/hierarchy/Nanded?entity_type=district"); }
  return (
    <section className="workGrid">
      <div className="panel"><h2>Runtime diagnostics</h2><button onClick={refreshHealth}>Refresh health</button>{health && <JsonPanel value={health}/>}</div>
      <div className="panel"><h2>API diagnostics</h2><div className="buttonRow"><button onClick={openapi}>OpenAPI</button><button onClick={geography}>Geography</button></div></div>
      <div className="panel span2"><h2>Sanitized last response</h2>{result ? <JsonPanel value={result}/> : <p className="empty">No response captured.</p>}</div>
    </section>
  );
}

function SetuWorkspace({ api }: { api: ApiFn }) {
  const [draftId] = useState(() => crypto.randomUUID());
  const [operationId, setOperationId] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("C003");
  const [location, setLocation] = useState("Bhokar");
  const [receipt, setReceipt] = useState<any>(null);

  async function sync() {
    const op = crypto.randomUUID();
    setOperationId(op);
    const body = await api("/api/setu/sync", { method: "POST", body: JSON.stringify({ operations: [{
      operation_id: op,
      draft_id: draftId,
      action: "create",
      expected_version: 0,
      fields: { description, category_id: category, broad_location: location },
    }] }) });
    setReceipt(body);
  }
  async function retry() {
    if (!operationId) return;
    await api(`/api/setu/receipts/${operationId}`);
  }
  return (
    <section className="workGrid">
      <div className="panel span2">
        <h2>Setu offline synchronization</h2>
        <p>Prepare one stable draft, reconnect and retry. The server persists exactly-once receipts.</p>
        <label>Complaint<textarea rows={4} value={description} onChange={(e) => setDescription(e.target.value)} /></label>
        <div className="geoGrid">
          <label>Category<select value={category} onChange={(e)=>setCategory(e.target.value)}><option value="C003">Water supply</option><option value="C001">Road</option><option value="C009">Street lighting</option></select></label>
          <label>Broad location<input value={location} onChange={(e)=>setLocation(e.target.value)} /></label>
        </div>
        <div className="buttonRow"><button className="primary" onClick={sync}>Sync draft</button><button onClick={retry} disabled={!operationId}>Recover lost receipt</button></div>
        {receipt && <JsonPanel value={receipt} />}
      </div>
    </section>
  );
}

function SaathiWorkspace({ api }: { api: ApiFn }) {
  const [helperId, setHelperId] = useState("");
  const [language, setLanguage] = useState("en");
  const [consentId, setConsentId] = useState("");
  const [minutes, setMinutes] = useState(30);
  const [fields, setFields] = useState({ description: "", category_id: "C003", broad_location: "Bhokar" });
  const [consentText, setConsentText] = useState("");

  useEffect(() => {
    api("/api/saathi/consent-text").then((body: any) => setConsentText(body.translations?.[language] || "")).catch(() => setConsentText(""));
  }, [language]);

  async function grant() {
    const body: any = await api("/api/saathi/consents", { method:"POST", body:JSON.stringify({
      helper_user_id:Number(helperId), language, accepted:true, allow_clarification:true, minutes,
    }) });
    setConsentId(body.consent_id || "");
  }
  async function revoke() { if(consentId) await api(`/api/saathi/consents/${consentId}`, { method:"DELETE" }); }
  async function draft() { if(consentId) await api(`/api/saathi/consents/${consentId}/draft`, { method:"POST", body:JSON.stringify({ action:"create", fields }) }); }
  return (
    <section className="workGrid">
      <div className="panel span2">
        <h2>Saathi assisted reporting</h2>
        <p>{consentText}</p>
        <div className="geoGrid">
          <label>Helper user ID<input inputMode="numeric" value={helperId} onChange={(e)=>setHelperId(e.target.value)} /></label>
          <label>Language<select value={language} onChange={(e)=>setLanguage(e.target.value)}><option value="en">English</option><option value="hi">हिंदी</option><option value="mr">मराठी</option></select></label>
          <label>Consent minutes<input type="number" min="1" max="1440" value={minutes} onChange={(e)=>setMinutes(Number(e.target.value))} /></label>
        </div>
        <button className="primary" onClick={grant}>Grant scoped consent</button>
        <label>Consent ID<input value={consentId} onChange={(e)=>setConsentId(e.target.value)} /></label>
        <label>Draft description<textarea rows={3} value={fields.description} onChange={(e)=>setFields({...fields,description:e.target.value})}/></label>
        <div className="buttonRow"><button onClick={draft}>Prepare helper draft</button><button className="danger" onClick={revoke}>Revoke consent</button></div>
        <p className="hint">Helper drafts remain unconfirmed; only the represented citizen can confirm.</p>
      </div>
    </section>
  );
}

function ProfileWorkspace({ api }: { api: ApiFn }) {
  const [profile, setProfile] = useState<any>(null);
  const [password, setPassword] = useState("");
  useEffect(() => { api("/api/auth/me").then((body)=>setProfile(body)).catch(()=>setProfile(null)); }, []);
  async function sessions() { await api("/api/auth/sessions"); }
  async function recoveryCode() { await api("/api/auth/recovery-code", { method:"POST", body:JSON.stringify({ password }) }); }
  return (
    <section className="workGrid">
      <div className="panel span2"><h2>Profile and settings</h2>{profile ? <div className="profileGrid"><span><b>Username</b>{profile.username}</span><span><b>Role</b>{profile.role}</span><span><b>Language</b>{profile.preferred_language}</span></div> : <p className="empty">Profile unavailable.</p>}<label>Current password<input type="password" value={password} onChange={(e)=>setPassword(e.target.value)} /></label><div className="buttonRow"><button onClick={sessions}>View sessions</button><button onClick={recoveryCode}>Issue recovery code</button></div></div>
    </section>
  );
}

function JsonPanel({ value }: { value: unknown }) {
  return <pre className="jsonPanel">{JSON.stringify(value, null, 2)}</pre>;
}

const rootElement = document.getElementById("root");
if (!rootElement) throw new Error("QA root element is missing");
const existingRoot = (rootElement as HTMLElement & { __nivaranRoot?: ReturnType<typeof createRoot> }).__nivaranRoot;
const root = existingRoot || createRoot(rootElement);
(rootElement as HTMLElement & { __nivaranRoot?: ReturnType<typeof createRoot> }).__nivaranRoot = root;
root.render(
  <React.StrictMode>
    <QaErrorBoundary>
      <App />
    </QaErrorBoundary>
  </React.StrictMode>,
);

type ApiFn = (path: string, options?: RequestInit) => Promise<any>;

function PublicShell(props: {
  api: ApiFn; apiBase: string; setApiBase: (value: string) => void; view: string; setView: (value: string) => void;
  setSession: (value: Session) => void; notice: Notice; setNotice: (value: Notice) => void;
  result: Record<string, unknown> | unknown[] | null; health: Record<string, unknown> | null;
}) {
  const [language, setLanguage] = useState("en");
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [signUp, setSignUp] = useState({ username: "", email: "", password: "", district_code: "485", subdistrict_code: "4102", locality_code: "VILLAGE:544811" });
  const [geo, setGeo] = useState<{ subdistricts: any[]; localities: any[] }>({ subdistricts: [], localities: [] });

  useEffect(() => {
    fetch(`${props.apiBase}/geography/districts/${encodeURIComponent(signUp.district_code)}/subdistricts?limit=50`)
      .then((response) => response.json())
      .then((body) => setGeo((old) => ({ ...old, subdistricts: body.subdistricts || [] })))
      .catch(() => setGeo((old) => ({ ...old, subdistricts: [] })));
  }, [props.apiBase, signUp.district_code]);

  useEffect(() => {
    const subdistrict = signUp.subdistrict_code;
    if (!subdistrict) return;
    fetch(`${props.apiBase}/geography/subdistricts/${encodeURIComponent(subdistrict)}/localities?limit=100`)
      .then((response) => response.json())
      .then((body) => setGeo((old) => ({ ...old, localities: body.localities || [] })))
      .catch(() => setGeo((old) => ({ ...old, localities: [] })));
  }, [props.apiBase, signUp.subdistrict_code]);

  async function login() {
    try {
      const body = await props.api("/api/auth/login", { method: "POST", body: JSON.stringify({ identifier, password }) });
      const normalized = body as any;
      props.setSession({ access_token: normalized.access_token, role: normalized.user?.role, user: normalized.user });
      props.setNotice({ kind: "success", text: "Signed in. The server supplied the role and scope." });
    } catch (error) {
      props.setNotice({ kind: "error", text: error instanceof Error ? error.message : "Sign-in failed" });
    }
  }

  async function register() {
    try {
      const body = await props.api("/api/auth/register", { method: "POST", body: JSON.stringify({ ...signUp, preferred_language: language }) });
      const normalized = body as any;
      props.setSession({ access_token: normalized.access_token, role: normalized.user?.role, user: normalized.user });
    } catch (error) {
      props.setNotice({ kind: "error", text: error instanceof Error ? error.message : "Registration failed" });
    }
  }

  return (
    <div className="publicShell">
      <header className="publicHeader">
        <div className="brand"><div className="brandMark">N</div><div><strong>NIVARAN</strong><span>Every voice deserves resolution</span></div></div>
        <nav>
          {["landing", "signin", "signup", "recovery", "help"].map((item) => <button key={item} onClick={() => props.setView(item)}>{item === "signin" ? "Sign in" : item === "signup" ? "Citizen sign up" : item === "recovery" ? "Account recovery" : item[0].toUpperCase() + item.slice(1)}</button>)}
        </nav>
        <select aria-label="Language" value={language} onChange={(e) => setLanguage(e.target.value)}>
          <option value="en">English</option><option value="hi">हिंदी</option><option value="mr">मराठी</option>
        </select>
      </header>
      <main className="publicMain">
        <section className="statusStrip">
          <label>Backend API <input value={props.apiBase} onChange={(e) => props.setApiBase(e.target.value)} /></label>
          <span className={props.health?.ok ? "live" : "down"}>{props.health?.ok ? "Backend online" : "Backend unavailable"}</span>
        </section>
        {props.notice && <div className={`notice ${props.notice.kind}`}>{props.notice.text}</div>}
        {props.view === "landing" && (
          <section className="hero">
            <div>
              <p className="eyebrow">Synthetic Nanded demonstration</p>
              <h1>Report. Verify. Resolve.</h1>
              <p>Functional QA environment for citizen reports, protected review, work orders and regional oversight.</p>
              <button className="primary" onClick={() => props.setView("signup")}>Create citizen account</button>
              <button className="secondary" onClick={() => props.setView("signin")}>Sign in</button>
            </div>
            <div className="heroPanel">
              <strong>One platform</strong>
              <ul><li>Citizen reporting</li><li>Officer workbench</li><li>Regional governance</li><li>Read-only auditor view</li></ul>
            </div>
          </section>
        )}
        {props.view === "signin" && (
          <section className="formCard">
            <h2>Sign in</h2>
            <label>Username or email<input value={identifier} onChange={(e) => setIdentifier(e.target.value)} /></label>
            <label>Password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
            <button className="primary" onClick={login}>Sign in</button>
          </section>
        )}
        {props.view === "signup" && (
          <section className="formCard">
            <h2>Citizen registration</h2>
            <label>Username<input value={signUp.username} onChange={(e) => setSignUp({...signUp, username:e.target.value})} /></label>
            <label>Email<input type="email" value={signUp.email} onChange={(e) => setSignUp({...signUp, email:e.target.value})} /></label>
            <label>Password<input type="password" value={signUp.password} onChange={(e) => setSignUp({...signUp, password:e.target.value})} /></label>
            <div className="geoGrid">
              <label>District<select value={signUp.district_code} onChange={(e) => { const district=e.target.value; setSignUp({...signUp, district_code:district, subdistrict_code:district==="527"?"5436":"4102", locality_code:""}); }}><option value="485">Nanded</option><option value="527">Belagavi</option></select></label>
              <label>Taluk / subdistrict<select value={signUp.subdistrict_code} onChange={(e) => setSignUp({...signUp, subdistrict_code:e.target.value, locality_code:""})}>{geo.subdistricts.map((item) => <option key={item.subdistrict_code} value={item.subdistrict_code}>{item.name_en}</option>)}</select></label>
              <label>Village / locality<select value={signUp.locality_code} onChange={(e) => setSignUp({...signUp, locality_code:e.target.value})}><option value="">Choose locality</option>{geo.localities.map((item) => <option key={item.locality_code} value={item.locality_code}>{item.name_en}</option>)}</select></label>
            </div>
            <button className="primary" onClick={register}>Create citizen account</button>
            <p className="hint">Synthetic Nanded sample: district 485, Bhokar 4102, locality VILLAGE:544811.</p>
          </section>
        )}
        {props.view === "recovery" && <RecoveryView api={props.api} />}
        {props.view === "help" && (
          <section className="formCard wide"><h2>Help</h2><p>Use synthetic complaints and accounts only. Tracking tokens are private and must not be shared in logs or screenshots.</p></section>
        )}
      </main>
    </div>
  );
}
