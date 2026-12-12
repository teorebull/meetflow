import { useEffect, useState } from "react";

import { fetchDemoMeeting, fetchPaginationTimeline } from "./api";
import type {
  CommitmentTimeline,
  DemoMeetingResponse,
  TimelineEvidence,
} from "./types";

import "./styles.css";

export function App() {
  const [data, setData] = useState<DemoMeetingResponse | null>(null);
  const [timeline, setTimeline] = useState<CommitmentTimeline | null>(null);
  const [selectedEvidence, setSelectedEvidence] =
    useState<TimelineEvidence | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([fetchDemoMeeting(), fetchPaginationTimeline()])
      .then(([meeting, commitmentTimeline]) => {
        setData(meeting);
        setTimeline(commitmentTimeline);
      })
      .catch((reason: unknown) => {
        setError(
          reason instanceof Error ? reason.message : "Unable to load MeetFlow demo",
        );
      });
  }, []);

  if (error) {
    return <main className="page"><p className="error">{error}</p></main>;
  }

  if (!data || !timeline) {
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

      <section className="card" aria-labelledby="timeline-title">
        <p className="eyebrow">Accepted timeline</p>
        <h2 id="timeline-title">{timeline.topic_label}</h2>
        <p className="metadata">
          {timeline.current_owner_name ?? "Unknown owner"} · due {timeline.current_due_date ?? "unknown"} · {timeline.current_status}
        </p>
        <div className="timeline">
          {timeline.events.map((event) => (
            <article className="timeline-event" key={event.id}>
              <div className="event-heading">
                <strong>{event.event_type.replaceAll("_", " ")}</strong>
                <span>{event.meeting_id}</span>
              </div>
              <p>
                {event.actor_name ?? "Unknown speaker"} · reason: {event.reason_status}
              </p>
              {event.reason_text && <p className="metadata">{event.reason_text}</p>}
              <div className="evidence-links">
                {event.evidence.map((evidence) => (
                  <button
                    className="evidence-button"
                    key={evidence.id}
                    onClick={() => setSelectedEvidence(evidence)}
                    type="button"
                  >
                    Open {evidence.segment_id}
                  </button>
                ))}
              </div>
            </article>
          ))}
        </div>
        {selectedEvidence && (
          <aside className="source-panel" aria-live="polite">
            <p className="eyebrow">Source evidence</p>
            <strong>
              {selectedEvidence.meeting_id} · {selectedEvidence.segment_id} · {selectedEvidence.speaker}
            </strong>
            <blockquote>{selectedEvidence.raw_text}</blockquote>
            {selectedEvidence.quoted_span && (
              <p>Quoted span: “{selectedEvidence.quoted_span}”</p>
            )}
          </aside>
        )}
      </section>
    </main>
  );
}
