import { useEffect, useState } from "react";

import { fetchDemoMeeting } from "./api";
import type { DemoMeetingResponse } from "./types";

import "./styles.css";

export function App() {
  const [data, setData] = useState<DemoMeetingResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchDemoMeeting().then(setData).catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : "Unable to load demo meeting");
    });
  }, []);

  if (error) {
    return <main className="page"><p className="error">{error}</p></main>;
  }

  if (!data) {
    return <main className="page"><p>Loading demo meeting…</p></main>;
  }

  const { meeting } = data;
  return (
    <main className="page">
      <header>
        <p className="eyebrow">MeetFlow foundation</p>
        <h1>{data.workspace.name}</h1>
        <p className="intro">A source-first view of the synthetic meeting record.</p>
      </header>

      <section className="card" aria-labelledby="meeting-title">
        <h2 id="meeting-title">{meeting.title}</h2>
        <p className="metadata">
          {new Date(meeting.started_at).toLocaleString()} · {meeting.timezone} · {meeting.id}
        </p>
        <div className="segments">
          {meeting.segments.map((segment) => (
            <article className="segment" key={segment.id}>
              <span className="segment-id">{segment.id}</span>
              <strong>{segment.speaker}</strong>
              <p>{segment.raw_text}</p>
            </article>
          ))}
        </div>
      </section>
    </main>
  );
}
