"use client";

import { useEffect, useState, type ReactNode, type SubmitEvent } from "react";

import type { User } from "@supabase/supabase-js";
import { browserSupabase, passwordSignupEnabled, preferenceHeaders, signInConfigured } from "./supabase";

const topics = ["Artificial intelligence", "Machine Learning", "Startups", "Cybersecurity", "Robotics", "Space", "Semiconductors"];
const sources = ["Tech publications", "Research papers", "GitHub", "Hacker News"];
const levels = [
  ["Exploratory", "Include early signals."],
  ["Balanced", "Favor corroborated stories."],
  ["Strict", "Require strong evidence."],
];

function Choices({ title, hint, options, selected, onChange }: {
  title: string;
  hint: string;
  options: string[];
  selected: string[];
  onChange: (items: string[]) => void;
}) {
  return <fieldset className="section">
    <legend>{title}</legend>
    <p>{hint}</p>
    <div className="chips">{options.map(option => {
      const active = selected.includes(option);
      return <button key={option} type="button" className="chip" aria-pressed={active}
        onClick={() => onChange(active ? selected.filter(item => item !== option) : [...selected, option])}>
        <span aria-hidden="true">{active ? "✓" : "+"}</span>{option}
      </button>;
    })}</div>
  </fieldset>;
}

function formatTime(value: string) {
  if (!value) return "—";
  const [hour, minute] = value.split(":").map(Number);
  return `${hour % 12 || 12}:${String(minute).padStart(2, "0")} ${hour < 12 ? "AM" : "PM"}`;
}

function PasswordAuth({ disabled }: { disabled: boolean }) {
  const [register, setRegister] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const credentials = {
      email: String(fields.get("email")).trim(),
      password: String(fields.get("password")),
    };
    if (register && credentials.password !== fields.get("confirmation")) {
      setMessage("Enter the same password in both fields.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const auth = browserSupabase().auth;
      if (register && !(await passwordSignupEnabled())) {
        setMessage("Account creation is unavailable until the project owner turns off Confirm Email in Supabase Auth.");
        return;
      }
      const { data, error } = register
        ? await auth.signUp(credentials)
        : await auth.signInWithPassword(credentials);
      if (error) setMessage(error.message);
      else if (!data.session) setMessage("Your session could not be started. Check the project’s authentication settings.");
    } catch {
      setMessage("Couldn’t reach the authentication service. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return <form className="auth-form" method="post" aria-labelledby="account-heading" onSubmit={submit}>
    <h2 className="section-title" id="account-heading">{register ? "Create account" : "Log in"}</h2>
    <label htmlFor="account-email">Email address</label>
    <input id="account-email" name="email" type="email" autoComplete="username" required />
    <label htmlFor="account-password">Password</label>
    <input key={String(register)} id="account-password" name="password" type="password"
      autoComplete={register ? "new-password" : "current-password"} required />
    {register && <>
      <label htmlFor="confirm-password">Confirm password</label>
      <input id="confirm-password" name="confirmation" type="password" autoComplete="new-password" required />
    </>}
    <button className="save" disabled={disabled || busy}>
      {busy ? "Please wait…" : register ? "Create account" : "Log in"}
    </button>
    <button type="button" className="underline" disabled={busy} onClick={() => {
      setRegister(!register);
      setMessage("");
    }}>{register ? "Already have an account? Log in" : "New here? Create an account"}</button>
    <span role="status">{signInConfigured ? message : "Authentication is unavailable. Check the Supabase configuration."}</span>
  </form>;
}

export default function Home() {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const [authPending, setAuthPending] = useState(false);
  const [authMessage, setAuthMessage] = useState("");

  useEffect(() => {
    if (!signInConfigured) return;
    const { data } = browserSupabase().auth.onAuthStateChange((event, session) => {
      setUser(session?.user ?? null);
      setReady(true);
      if (event === "SIGNED_IN" || event === "SIGNED_OUT") setAuthMessage("");
    });
    return () => data.subscription.unsubscribe();
  }, []);

  async function signOut() {
    setAuthPending(true);
    setAuthMessage("");
    try {
      const { error } = await browserSupabase().auth.signOut({ scope: "local" });
      if (error) throw error;
    } catch {
      setAuthMessage("Couldn’t log out. Please try again.");
    } finally {
      setAuthPending(false);
    }
  }

  return <>
    <header><div className="bar"><span className="brand"><i aria-hidden="true" className="brandmark"/>Morning Digest</span><span className="workspace">{user?.email ?? "Personal workspace"}</span></div></header>
    <main>
      <div className="intro"><div className="eyebrow"><span className="dash"/>Preference dashboard</div>
        <h1>Your daily briefing<span>.</span></h1>
        <p>Choose what makes the cut in your morning digest.</p>
      </div>
      <Dashboard key={user?.id ?? "guest"} userId={user?.id} checkingSession={signInConfigured && !ready}>
        {user ? (
          <section className="auth-form account-card" aria-label="Your account">
            <h2 className="eyebrow">Your account</h2>
            <p>Signed in as <strong>{user.email}</strong></p>
            <button type="button" className="save" disabled={authPending} onClick={signOut}>
              {authPending ? "Logging out…" : "Log out"}
            </button>
            <span role="status">{authMessage}</span>
          </section>
        ) : <PasswordAuth disabled={!ready || authPending} />}
      </Dashboard>
    </main>
  </>;
}

function Dashboard({ userId, checkingSession, children }: {
  userId?: string;
  checkingSession: boolean;
  children: ReactNode;
}) {
  const [selectedTopics, setTopics] = useState([topics[0], topics[2]]);
  const [selectedSources, setSources] = useState(sources.slice(0, 2));
  const [level, setLevel] = useState("Balanced");
  const [time, setTime] = useState("07:00");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");

  const [loadState, setLoadState] = useState<"loading" | "ready" | "failed">(userId ? "loading" : "ready");
  const [attempt, setAttempt] = useState(0);
  const [timezone, setTimezone] = useState("");

  useEffect(() => {
    if (!userId) return;
    const controller = new AbortController();
    async function load(id: string) {
      try {
        const headers = await preferenceHeaders(id);
        const response = await fetch("/api/preferences", { headers, signal: controller.signal, cache: "no-store" });
        if (response.status !== 404) {
          if (!response.ok) throw new Error();
          const saved = await response.json();
          const savedLevel = levels.find(([name]) => name.toLowerCase() === saved.evidence_level);
          if (!savedLevel) throw new Error();
          if (controller.signal.aborted) return;
          setTopics(saved.topics);
          setSources(sources.filter(source => saved.sources.includes(source)));
          setLevel(savedLevel[0]);
          setTime(saved.delivery_time);
          setTimezone(saved.timezone);
        }
        if (!controller.signal.aborted) setLoadState("ready");
      } catch {
        if (!controller.signal.aborted) setLoadState("failed");
      }
    }
    void load(userId);
    return () => controller.abort();
  }, [userId, attempt]);

  async function save(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!userId) {
      setMessage("Sign in to save your preferences.");
      return;
    }
    if (!selectedTopics.length || !selectedSources.length) {
      setMessage("Choose at least one topic and one source.");
      return;
    }
    setSaving(true);
    setMessage("");
    try {
      const response = await fetch("/api/preferences", {
        method: "POST",
        headers: await preferenceHeaders(userId),
        body: JSON.stringify({ topics: selectedTopics, sources: selectedSources, evidence_level: level.toLowerCase(), delivery_time: time, timezone: timezone || Intl.DateTimeFormat().resolvedOptions().timeZone }),
      });
      if (!response.ok) throw new Error();
      setMessage("Preferences saved.");
    } catch {
      setMessage("Couldn’t save your preferences. Please try again.");
    } finally {
      setSaving(false);
    }
  }

  const loading = checkingSession || loadState === "loading";
  return <div className="columns">
        <span className="sr-only" role="status">{loading ? "Loading your preferences…" : ""}</span>
        {loading && <span className="preference-spinner" aria-hidden="true" />}
        <form onSubmit={save} aria-busy={loading} inert={loading}>
          <div className="formhead"><span className="eyebrow">Edition settings</span></div>
          {loadState === "failed" && <div className="actions" role="status">Couldn’t load your preferences.
            <button type="button" className="chip" onClick={() => { setLoadState("loading"); setAttempt(n => n + 1); }}>Retry</button>
          </div>}
          <fieldset disabled={saving || loadState !== "ready"} className="controls" onClick={() => setMessage("")} onChange={() => setMessage("")}>
            <Choices title="Topics" hint="Choose the beats you want to follow." options={topics} selected={selectedTopics} onChange={setTopics}/>
            <Choices title="Preferred sources" hint="Select where your stories and supporting evidence come from." options={sources} selected={selectedSources} onChange={setSources}/>
            <fieldset className="section"><legend>Evidence level</legend><p>Set the evidence standard for your edition.</p>
              <div className="levels">{levels.map(([name, description]) => <label key={name}>
                <input type="radio" name="level" checked={level === name} onChange={() => setLevel(name)}/>
                <strong>{name}</strong><small>{description}</small></label>)}</div>
            </fieldset>
            <div className="section"><label htmlFor="delivery" className="section-title">Delivery time</label><p>Choose when your digest arrives in {timezone || "your local time zone"}.</p>
              <span className="delivery-field"><input id="delivery" type="time" required value={time} onChange={e => setTime(e.target.value)}/></span></div>
          </fieldset>
          <div className="actions"><button className="save" disabled={saving || loadState !== "ready"}>{saving ? "Saving…" : "Save preferences"} <span aria-hidden="true">→</span></button><span role="status" className="text-red-700">{message}</span></div>
        </form>
        <div className="sidebar">
          <aside aria-label="Edition preview"><div className="cover"><div className="covertext"><div className="eyebrow">Edition preview</div><h2>The Morning<br/><em>Digest</em></h2></div>
            <div className="land" aria-hidden="true"><i className="sun"/><i className="ridge far"/><i className="ridge near"/></div></div>
            <div className="summary" aria-busy={loading}><div className="eyebrow">Briefing details</div><dl inert={loading}>
              <div><dt>Topics</dt><dd>{selectedTopics.length} selected</dd></div>
              <div><dt>Sources</dt><dd>{selectedSources.length} selected</dd></div>
              <div><dt>Evidence level</dt><dd>{level}</dd></div>
              <div><dt>Daily delivery</dt><dd>{formatTime(time)}</dd></div>
            </dl></div>
          </aside>
          {children}
        </div>
      </div>;
}
