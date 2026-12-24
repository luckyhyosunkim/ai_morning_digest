"use client";

import { useState, type SubmitEvent } from "react";

const topics = ["Artificial intelligence", "Machine Learning", "Startups", "Cybersecurity", "Robotics", "Space", "Semiconductors"];
const sources = ["Tech publications", "Research papers", "GitHub", "Company blogs", "Independent writers"];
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

export default function Home() {
  const [selectedTopics, setTopics] = useState([topics[0], topics[2]]);
  const [selectedSources, setSources] = useState(sources.slice(0, 2));
  const [level, setLevel] = useState("Balanced");
  const [time, setTime] = useState("07:00");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");

  async function save(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedTopics.length || !selectedSources.length) {
      setMessage("Choose at least one topic and one source.");
      return;
    }
    setSaving(true);
    setMessage("");
    try {
      const response = await fetch("/api/preferences", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topics: selectedTopics, sources: selectedSources, evidence_level: level.toLowerCase(), delivery_time: time, timezone: Intl.DateTimeFormat().resolvedOptions().timeZone }),
      });
      if (!response.ok) throw new Error();
      setMessage("Preferences saved.");
    } catch {
      setMessage("Couldn’t save your preferences. Please try again.");
    } finally {
      setSaving(false);
    }
  }

  return <>
    <header><div className="bar"><span className="brand"><i aria-hidden="true" className="brandmark"/>Morning Digest</span><span className="workspace">Personal workspace</span></div></header>
    <main>
      <div className="intro"><div className="eyebrow"><span className="dash"/>Preference dashboard</div>
        <h1>Your daily briefing<span>.</span></h1>
        <p>Choose what makes the cut in your morning digest.</p>
      </div>
      <div className="columns">
        <form onSubmit={save}>
          <div className="formhead"><span className="eyebrow">Edition settings</span></div>
          <fieldset disabled={saving} className="controls" onClick={() => setMessage("")} onChange={() => setMessage("")}>
            <Choices title="Topics" hint="Choose the beats you want to follow." options={topics} selected={selectedTopics} onChange={setTopics}/>
            <Choices title="Preferred sources" hint="Select where your stories and supporting evidence come from." options={sources} selected={selectedSources} onChange={setSources}/>
            <fieldset className="section"><legend>Evidence level</legend><p>Set the evidence standard for your edition.</p>
              <div className="levels">{levels.map(([name, description]) => <label key={name}>
                <input type="radio" name="level" checked={level === name} onChange={() => setLevel(name)}/>
                <strong>{name}</strong><small>{description}</small></label>)}</div>
            </fieldset>
            <div className="section"><label htmlFor="delivery" className="section-title">Delivery time</label><p>Choose when your digest arrives in your local time zone.</p>
              <input id="delivery" type="time" required value={time} onChange={e => setTime(e.target.value)}/></div>
          </fieldset>
          <div className="actions"><button className="save" disabled={saving}>{saving ? "Saving…" : "Save preferences"} <span aria-hidden="true">→</span></button><span role="status" className="text-red-700">{message}</span></div>
        </form>
        <aside aria-label="Edition preview"><div className="cover"><div className="covertext"><div className="eyebrow">Edition preview</div><h2>The Morning<br/><em>Digest</em></h2></div>
          <div className="land" aria-hidden="true"><i className="sun"/><i className="ridge far"/><i className="ridge near"/></div></div>
          <div className="summary"><div className="eyebrow">Briefing details</div><dl>
            <div><dt>Topics</dt><dd>{selectedTopics.length} selected</dd></div>
            <div><dt>Sources</dt><dd>{selectedSources.length} selected</dd></div>
            <div><dt>Evidence level</dt><dd>{level}</dd></div>
            <div><dt>Daily delivery</dt><dd>{formatTime(time)}</dd></div>
          </dl></div>
        </aside>
      </div>
    </main>
  </>;
}
