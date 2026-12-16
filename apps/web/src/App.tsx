import { useEffect, useState, type FormEvent } from "react";

import {
  askQuestion,
  fetchDemoMeeting,
  fetchPaginationTimeline,
  fetchProposals,
  fetchWorkspaceMeetings,
  reviewProposal,
} from "./api";
import type {
  CommitmentTimeline,
  DemoMeetingResponse,
  ExtractionProposal,
  MeetingSummary,
  QuestionResponse,
} from "./types";

import "./styles.css";

export function App() {
  const [data, setData] = useState<DemoMeetingResponse | null>(null);
  const [meetings, setMeetings] = useState<MeetingSummary[]>([]);
  const [timeline, setTimeline] = useState<CommitmentTimeline | null>(null);
  const [selectedSegmentId, setSelectedSegmentId] = useState<string | null>(null);
  const [question, setQuestion] = useState("What did Anna originally promise?");
  const [answer, setAnswer] = useState<QuestionResponse | null>(null);
  const [proposals, setProposals] = useState<ExtractionProposal[]>([]);
  const [editingProposalId, setEditingProposalId] = useState<string | null>(null);
  const [isAsking, setIsAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchDemoMeeting()
      .then((meeting) => {
        setData(meeting);
        return Promise.all([
          fetchPaginationTimeline(),
          fetchWorkspaceMeetings(meeting.workspace.id),
          fetchProposals(meeting.workspace.id),
        ]);
      })
      .then(([commitmentTimeline, meetingList, proposalList]) => {
        setTimeline(commitmentTimeline);
        setMeetings(meetingList.meetings);
        setProposals(proposalList.proposals);
      })
      .catch((reason: unknown) => {
        setError(
          reason instanceof Error ? reason.message : "Unable to load MeetFlow demo",
        );
      });
  }, []);

  async function handleAsk(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!data || !question.trim()) return;
    setIsAsking(true);
    setError(null);
    try {
      setAnswer(await askQuestion(data.workspace.id, question));
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to answer question");
    } finally {
      setIsAsking(false);
    }
  }

  async function handleProposalReview(
    proposal: ExtractionProposal,
    action: "accept" | "reject" | "edit",
  ) {
    if (!data) return;
    setError(null);
    try {
      const reviewed = await reviewProposal(
        data.workspace.id,
        proposal.id,
        action,
        action === "edit" ? proposal : undefined,
      );
      if (reviewed.review_state === "accepted" || reviewed.review_state === "rejected") {
        setProposals((current) => current.filter((item) => item.id !== proposal.id));
      } else {
        setProposals((current) =>
          current.map((item) => (item.id === reviewed.id ? reviewed : item)),
        );
      }
      setEditingProposalId(null);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to review proposal");
    }
  }

  if (error) {
    return <main className="page"><p className="error">{error}</p></main>;
  }

  if (!data || !timeline) {
    return <main className="page"><p>Loading demo meeting…</p></main>;
  }

  const { meeting } = data;
  const selectedDemoSegment = selectedSegmentId
    ? meeting.segments.find((segment) => segment.id === selectedSegmentId)
    : null;
  const selectedTimelineEvidence = timeline.events
    .flatMap((event) => event.evidence)
    .find((evidence) => evidence.segment_id === selectedSegmentId);
  const selectedSegment = selectedTimelineEvidence ?? selectedDemoSegment;
  return (
    <main className="page">
      <header>
        <p className="eyebrow">MeetFlow · Milestone 2 review queue</p>
        <h1>{data.workspace.name}</h1>
        <p className="intro">A source-first view of the synthetic meeting record.</p>
      </header>

      <section className="card" aria-labelledby="ask-title">
        <p className="eyebrow">Ask MeetFlow</p>
        <h2 id="ask-title">What does the accepted history establish?</h2>
        <form className="question-form" onSubmit={handleAsk}>
          <label htmlFor="question">Question</label>
          <div className="question-controls">
            <input
              id="question"
              onChange={(event) => setQuestion(event.target.value)}
              value={question}
            />
            <button disabled={isAsking} type="submit">
              {isAsking ? "Checking…" : "Ask"}
            </button>
          </div>
        </form>
        {answer && (
          <div className="answer" aria-live="polite">
            <p className="answer-status">{answer.answer_status}</p>
            {answer.sentences.map((sentence) => (
              <article className="answer-sentence" key={sentence.text}>
                <p>{sentence.text}</p>
                {sentence.evidence_segment_ids.map((segmentId) => (
                  <button
                    className="evidence-button"
                    key={segmentId}
                    onClick={() => setSelectedSegmentId(segmentId)}
                    type="button"
                  >
                    Cite {segmentId}
                  </button>
                ))}
              </article>
            ))}
            {answer.limitations.map((limitation) => (
              <p className="metadata" key={limitation}>{limitation}</p>
            ))}
          </div>
        )}
      </section>

      <section className="card" aria-labelledby="meeting-list-title">
        <p className="eyebrow">Project Alpha source meetings</p>
        <h2 id="meeting-list-title">{meetings.length} imported meetings</h2>
        <ol>
          {meetings.map((item) => (
            <li key={item.id}>
              <strong>{item.title}</strong> · {item.id} · {item.segment_count} segments
            </li>
          ))}
        </ol>
      </section>

      <section className="card" aria-labelledby="review-title">
        <p className="eyebrow">Human review</p>
        <h2 id="review-title">{proposals.length} proposals need review</h2>
        {proposals.length === 0 && <p className="metadata">The review queue is clear.</p>}
        <div className="proposal-list">
          {proposals.map((proposal) => (
            <article className="proposal" key={proposal.id}>
              <div className="event-heading">
                <strong>{proposal.kind.replaceAll("_", " ")}</strong>
                <span>{proposal.review_state}</span>
              </div>
              <h3>{proposal.topic_label}</h3>
              <p>{proposal.action}</p>
              <p className="metadata">
                {proposal.actor_alias ?? "Unknown owner"} · due {proposal.due_date ?? "unknown"}
              </p>
              {proposal.reason_text && <p className="metadata">{proposal.reason_text}</p>}
              <div className="proposal-evidence">
                {proposal.evidence.map((evidence) => (
                  <blockquote key={evidence.id}>
                    <span className="segment-id">{evidence.segment_id}</span>
                    “{evidence.quoted_span ?? evidence.raw_text}”
                  </blockquote>
                ))}
              </div>
              {editingProposalId === proposal.id && (
                <label className="edit-control">
                  Corrected action
                  <input
                    value={proposal.action}
                    onChange={(event) =>
                      setProposals((current) =>
                        current.map((item) =>
                          item.id === proposal.id
                            ? { ...item, action: event.target.value }
                            : item,
                        ),
                      )
                    }
                  />
                </label>
              )}
              <div className="proposal-actions">
                <button type="button" onClick={() => handleProposalReview(proposal, "accept")}>
                  Accept
                </button>
                <button type="button" onClick={() => handleProposalReview(proposal, "reject")}>
                  Reject
                </button>
                {editingProposalId === proposal.id ? (
                  <button type="button" onClick={() => handleProposalReview(proposal, "edit")}>
                    Save correction
                  </button>
                ) : (
                  <button type="button" onClick={() => setEditingProposalId(proposal.id)}>
                    Edit
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      </section>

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
                    onClick={() => setSelectedSegmentId(evidence.segment_id)}
                    type="button"
                  >
                    Open {evidence.segment_id}
                  </button>
                ))}
              </div>
            </article>
          ))}
        </div>
        {selectedSegment && (
          <aside className="source-panel" aria-live="polite">
            <p className="eyebrow">Source evidence</p>
            <strong>
              {selectedTimelineEvidence?.meeting_id ?? meeting.id} · {selectedSegment.id} · {selectedSegment.speaker}
            </strong>
            <blockquote>{selectedSegment.raw_text}</blockquote>
            {selectedTimelineEvidence?.quoted_span && (
              <p>Quoted span: “{selectedTimelineEvidence.quoted_span}”</p>
            )}
          </aside>
        )}
      </section>
    </main>
  );
}
