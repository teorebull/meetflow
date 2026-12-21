import { useEffect, useRef, useState, type FormEvent } from "react";

import {
  askQuestion,
  correctTranscriptSegment,
  deleteRecording,
  fetchDemoMeeting,
  fetchEvidenceSegment,
  fetchPaginationTimeline,
  fetchRecordingTranscript,
  fetchRecordings,
  fetchPersonTimeline,
  fetchProposals,
  fetchTopicTimeline,
  fetchWorkspaceMeetings,
  reviewProposal,
  setRecordingRetention,
  searchSegments,
} from "./api";
import type {
  CommitmentTimeline,
  DemoMeetingResponse,
  ExtractionProposal,
  EvidenceSegment,
  PersonTimeline,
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
          fetchRecordings(meeting.workspace.id),
          fetchProposals(meeting.workspace.id),
          fetchPersonTimeline(meeting.workspace.id, "project-alpha:person:anna"),
          fetchTopicTimeline(meeting.workspace.id, "api-pagination"),
        ]);
      })
      .then(async ([commitmentTimeline, meetingList, recordingList, proposalList, person, topic]) => {
        setTimeline(commitmentTimeline);
        setMeetings(meetingList.meetings);
        setRecordings(recordingList.recordings);
        setProposals(proposalList.proposals);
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
