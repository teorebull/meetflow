import { useEffect, useRef, useState, type FormEvent } from "react";

import {
  askQuestion,
  correctTranscriptSegment,
  deleteRecording,
  fetchDemoMeeting,
  fetchEvidenceSegment,
  fetchPaginationTimeline,
  fetchProjectActions,
  fetchRecordingTranscript,
  fetchRecordings,
  fetchPersonTimeline,
  fetchProposals,
  fetchTopicTimeline,
  fetchWorkspaceMeetings,
  reviewProposal,
  setProjectActionStatus,
  setRecordingRetention,
  searchSegments,
  updateProjectAction,
} from "./api";
import type {
  CommitmentTimeline,
  DemoMeetingResponse,
  ExtractionProposal,
  EvidenceSegment,
  PersonTimeline,
  ProjectAction,
  TopicTimeline,
  MeetingSummary,
  QuestionResponse,
  Recording,
  TranscriptResponse,
} from "./types";

import "./styles.css";

export function App() {
  const [data, setData] = useState<DemoMeetingResponse | null>(null);
  const [meetings, setMeetings] = useState<MeetingSummary[]>([]);
  const [recordings, setRecordings] = useState<Recording[]>([]);
  const [recordingTranscript, setRecordingTranscript] = useState<TranscriptResponse | null>(null);
  const [editingAudioSegmentId, setEditingAudioSegmentId] = useState<string | null>(null);
  const [audioCorrection, setAudioCorrection] = useState("");
  const [retentionDate, setRetentionDate] = useState("");
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [timeline, setTimeline] = useState<CommitmentTimeline | null>(null);
  const [personTimeline, setPersonTimeline] = useState<PersonTimeline | null>(null);
  const [topicTimeline, setTopicTimeline] = useState<TopicTimeline | null>(null);
  const [selectedSegmentId, setSelectedSegmentId] = useState<string | null>(null);
  const [question, setQuestion] = useState("What did Anna originally promise?");
  const [answer, setAnswer] = useState<QuestionResponse | null>(null);
  const [resolvedEvidence, setResolvedEvidence] = useState<EvidenceSegment | null>(null);
  const [searchText, setSearchText] = useState("");
  const [searchResults, setSearchResults] = useState<EvidenceSegment[]>([]);
  const [proposals, setProposals] = useState<ExtractionProposal[]>([]);
  const [actions, setActions] = useState<ProjectAction[]>([]);
  const [editingProposalId, setEditingProposalId] = useState<string | null>(null);
  const [editingActionId, setEditingActionId] = useState<string | null>(null);
  const [actionTitleDraft, setActionTitleDraft] = useState("");
  const [actionOwnerDraft, setActionOwnerDraft] = useState("");
  const [actionDueDateDraft, setActionDueDateDraft] = useState("");
  const [isAsking, setIsAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchDemoMeeting()
      .then((meeting) => {
        setData(meeting);
        return Promise.all([
          fetchPaginationTimeline(),
          fetchWorkspaceMeetings(meeting.workspace.id),
          fetchRecordings(meeting.workspace.id),
          fetchProposals(meeting.workspace.id),
          fetchProjectActions(meeting.workspace.id),
          fetchPersonTimeline(meeting.workspace.id, "project-alpha:person:anna"),
          fetchTopicTimeline(meeting.workspace.id, "api-pagination"),
        ]);
      })
      .then(async ([commitmentTimeline, meetingList, recordingList, proposalList, actionList, person, topic]) => {
        setTimeline(commitmentTimeline);
        setMeetings(meetingList.meetings);
        setRecordings(recordingList.recordings);
        setProposals(proposalList.proposals);
        setActions(actionList.actions);
        setPersonTimeline(person);
        setTopicTimeline(topic);
        if (recordingList.recordings[0]?.status === "transcribed") {
          setRecordingTranscript(
            await fetchRecordingTranscript(
              "project-alpha",
              recordingList.recordings[0].id,
            ),
          );
        }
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

  async function openEvidence(segmentId: string) {
    if (!data) return;
    try {
      setResolvedEvidence(await fetchEvidenceSegment(data.workspace.id, segmentId));
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to resolve evidence");
    }
  }

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!data || !searchText.trim()) return;
    try {
      setSearchResults((await searchSegments(data.workspace.id, searchText)).results);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to search transcript");
    }
  }

  async function saveAudioCorrection(segmentId: string) {
    if (!data || !recordingTranscript || !audioCorrection.trim()) return;
    try {
      setRecordingTranscript(
        await correctTranscriptSegment(
          data.workspace.id,
          recordingTranscript.recording.id,
          segmentId,
          audioCorrection,
        ),
      );
      setEditingAudioSegmentId(null);
      setAudioCorrection("");
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to correct transcript");
    }
  }

  async function saveRetention() {
    if (!data || !recordingTranscript) return;
    try {
      const updated = await setRecordingRetention(
        data.workspace.id,
        recordingTranscript.recording.id,
        retentionDate ? `${retentionDate}T00:00:00Z` : null,
      );
      setRecordings((current) =>
        current.map((recording) => (recording.id === updated.id ? updated : recording)),
      );
      setRecordingTranscript((current) =>
        current ? { ...current, recording: updated } : current,
      );
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to update retention");
    }
  }

  async function removeRecording() {
    if (!data || !recordingTranscript || !window.confirm("Delete this recording and transcript?")) {
      return;
    }
    try {
      await deleteRecording(data.workspace.id, recordingTranscript.recording.id);
      setRecordings((current) =>
        current.filter((recording) => recording.id !== recordingTranscript.recording.id),
      );
      setRecordingTranscript(null);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to delete recording");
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
      setActions((await fetchProjectActions(data.workspace.id)).actions);
      setEditingProposalId(null);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to review proposal");
    }
  }

  function beginActionEdit(action: ProjectAction) {
    setEditingActionId(action.id);
    setActionTitleDraft(action.title);
    setActionOwnerDraft(action.owner_person_id ?? "");
    setActionDueDateDraft(action.due_date ?? "");
  }

  async function saveActionEdit(action: ProjectAction) {
    if (!data || !actionTitleDraft.trim()) return;
    setError(null);
    try {
      const updated = await updateProjectAction(data.workspace.id, action.id, {
        title: actionTitleDraft.trim(),
        owner_person_id: actionOwnerDraft.trim() || null,
        due_date: actionDueDateDraft || null,
      });
      setActions((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setEditingActionId(null);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to update project action");
    }
  }

  async function changeActionStatus(
    action: ProjectAction,
    status: ProjectAction["status"],
  ) {
    if (!data) return;
    setError(null);
    try {
      const updated = await setProjectActionStatus(data.workspace.id, action.id, status);
      setActions((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to change project action status");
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
        <p className="eyebrow">MeetFlow · Milestone 3 timelines</p>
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
                    onClick={() => void openEvidence(segmentId)}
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
        {resolvedEvidence && (
          <aside className="source-panel" aria-live="polite">
            <p className="eyebrow">Resolved citation</p>
            <strong>
              {resolvedEvidence.meeting_title} · {resolvedEvidence.segment_id} · {resolvedEvidence.speaker}
            </strong>
            <blockquote>{resolvedEvidence.raw_text}</blockquote>
          </aside>
        )}
      </section>

      <section className="card" aria-labelledby="search-title">
        <p className="eyebrow">Transcript search</p>
        <h2 id="search-title">Find exact meeting text</h2>
        <form className="question-form" onSubmit={handleSearch}>
          <label htmlFor="search">Search terms</label>
          <div className="question-controls">
            <input
              id="search"
              onChange={(event) => setSearchText(event.target.value)}
              placeholder="authentication pagination"
              value={searchText}
            />
            <button type="submit">Search</button>
          </div>
        </form>
        {searchResults.map((result) => (
          <button
            className="search-result"
            key={result.segment_id}
            onClick={() => void openEvidence(result.segment_id)}
            type="button"
          >
            <strong>{result.meeting_title} · {result.speaker}</strong>
            <span>{result.raw_text}</span>
          </button>
        ))}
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

      {recordingTranscript && (
        <section className="card" aria-labelledby="audio-title">
          <p className="eyebrow">Audio transcript</p>
          <h2 id="audio-title">{recordingTranscript.recording.original_filename}</h2>
          <div className="recording-controls">
            <label>
              Retain until
              <input
                type="date"
                value={retentionDate}
                onChange={(event) => setRetentionDate(event.target.value)}
              />
            </label>
            <button type="button" onClick={() => void saveRetention()}>
              Save retention
            </button>
            <button type="button" onClick={() => void removeRecording()}>
              Delete recording
            </button>
          </div>
          <audio
            controls
            ref={audioRef}
            src={`/api/v1/workspaces/${data.workspace.id}/recordings/${recordingTranscript.recording.id}/audio`}
          />
          <div className="audio-transcript">
            {recordingTranscript.segments.map((segment) => (
              <article className="audio-segment" key={segment.id}>
                <button
                  type="button"
                  onClick={() => {
                    if (audioRef.current) audioRef.current.currentTime = segment.timestamp_ms / 1000;
                  }}
                >
                  {segment.timestamp_ms} ms
                </button>
                <p>{segment.raw_text}</p>
                {editingAudioSegmentId === segment.id ? (
                  <div className="edit-control">
                    <input
                      value={audioCorrection}
                      onChange={(event) => setAudioCorrection(event.target.value)}
                    />
                    <button type="button" onClick={() => void saveAudioCorrection(segment.id)}>
                      Save correction
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => {
                      setEditingAudioSegmentId(segment.id);
                      setAudioCorrection(segment.raw_text);
                    }}
                  >
                    Correct text
                  </button>
                )}
              </article>
            ))}
          </div>
        </section>
      )}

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
              <div className="proposal-analysis">
                <p className="metadata">
                  Matches: person {proposal.analysis.actor.status}, topic {proposal.analysis.topic.status},
                  commitment {proposal.analysis.commitment.status}
                </p>
                {proposal.analysis.changes.map((change) => (
                  <p className="change-suggestion" key={change.change_type}>
                    <strong>{change.change_type.replaceAll("_", " ")}</strong>: {change.explanation}
                  </p>
                ))}
              </div>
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

      <section className="card" aria-labelledby="actions-title">
        <p className="eyebrow">Internal project actions</p>
        <h2 id="actions-title">{actions.length} accepted actions</h2>
        {actions.length === 0 && (
          <p className="metadata">Accept an evidence-backed proposal to create an internal action.</p>
        )}
        <div className="action-list">
          {actions.map((action) => (
            <article className="project-action" key={action.id}>
              <div className="event-heading">
                <strong>{action.topic_label}</strong>
                <span>{action.status.replaceAll("_", " ")}</span>
              </div>
              {editingActionId === action.id ? (
                <div className="action-edit-grid">
                  <label>
                    Action title
                    <input value={actionTitleDraft} onChange={(event) => setActionTitleDraft(event.target.value)} />
                  </label>
                  <label>
                    Owner ID (optional)
                    <input value={actionOwnerDraft} onChange={(event) => setActionOwnerDraft(event.target.value)} />
                  </label>
                  <label>
                    Due date
                    <input type="date" value={actionDueDateDraft} onChange={(event) => setActionDueDateDraft(event.target.value)} />
                  </label>
                </div>
              ) : (
                <h3>{action.title}</h3>
              )}
              <p className="metadata">
                {action.owner_name ?? action.owner_person_id ?? "Unknown owner"} · due {action.due_date ?? "unknown"}
              </p>
              <div className="action-controls">
                <label>
                  Status
                  <select
                    value={action.status}
                    onChange={(event) =>
                      void changeActionStatus(action, event.target.value as ProjectAction["status"])
                    }
                  >
                    <option value="open">Open</option>
                    <option value="in_progress">In progress</option>
                    <option value="done">Done</option>
                    <option value="cancelled">Cancelled</option>
                  </select>
                </label>
                {editingActionId === action.id ? (
                  <button type="button" onClick={() => void saveActionEdit(action)}>Save action</button>
                ) : (
                  <button type="button" onClick={() => beginActionEdit(action)}>Edit action</button>
                )}
              </div>
              <div className="proposal-evidence">
                <p className="metadata">Source evidence</p>
                {action.evidence.map((evidence) => (
                  <blockquote key={evidence.id}>
                    <span className="segment-id">{evidence.segment_id}</span>
                    “{evidence.quoted_span ?? evidence.raw_text}”
                  </blockquote>
                ))}
              </div>
              <details className="action-history">
                <summary>History ({action.events.length} events)</summary>
                {action.events.map((event) => (
                  <p className="metadata" key={event.id}>
                    #{event.sequence} {event.event_type.replaceAll("_", " ")} by {event.actor}
                  </p>
                ))}
              </details>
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

      {personTimeline && topicTimeline && (
        <section className="timeline-indexes" aria-label="Linked timelines">
          <article className="card compact-card">
            <p className="eyebrow">Person timeline</p>
            <h2>{personTimeline.person_name}</h2>
            <div className="timeline">
              {personTimeline.events.map((event) => (
                <article className="timeline-event" key={event.id}>
                  <div className="event-heading">
                    <strong>{event.event_type.replaceAll("_", " ")}</strong>
                    <span>{event.meeting_id}</span>
                  </div>
                  <p className="metadata">reason: {event.reason_status}</p>
                </article>
              ))}
            </div>
          </article>
          <article className="card compact-card">
            <p className="eyebrow">Topic timeline</p>
            <h2>{topicTimeline.topic_label}</h2>
            {topicTimeline.commitments.map((item) => (
              <div className="topic-summary" key={item.commitment_id}>
                <strong>{item.action}</strong>
                <p className="metadata">
                  {item.current_owner_name ?? "Unknown owner"} · due {item.current_due_date ?? "unknown"}
                </p>
                <p>{item.events.length} accepted events</p>
              </div>
            ))}
          </article>
        </section>
      )}
    </main>
  );
}
