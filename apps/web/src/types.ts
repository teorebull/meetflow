export type Segment = {
  id: string;
  speaker: string;
  raw_text: string;
  line_number: number;
  timestamp_ms: number;
};

export type Meeting = {
  id: string;
  title: string;
  started_at: string;
  timezone: string;
  segments: Segment[];
};

export type DemoMeetingResponse = {
  workspace: {
    id: string;
    name: string;
  };
  meeting: Meeting;
};

export type TimelineEvidence = {
  id: string;
  segment_id: string;
  meeting_id: string;
  speaker: string;
  raw_text: string;
  line_number: number;
  timestamp_ms: number;
  role: string;
  quoted_span: string | null;
};

export type TimelineEvent = {
  id: string;
  event_type: string;
  meeting_id: string;
  actor_id: string | null;
  actor_name: string | null;
  old_value: Record<string, unknown>;
  new_value: Record<string, unknown>;
  reason_status: string;
  reason_text: string | null;
  review_state: string;
  sequence: number;
  evidence: TimelineEvidence[];
};

export type CommitmentTimeline = {
  commitment_id: string;
  topic_id: string;
  topic_label: string;
  action: string;
  current_owner_id: string | null;
  current_owner_name: string | null;
  current_due_date: string | null;
  current_status: string;
  events: TimelineEvent[];
};

export type ActivityGraphEvidence = TimelineEvidence;

export type ActivityGraphItem = {
  id: string;
  statement_type: string;
  title: string;
  detail: string;
  topic_label: string | null;
  commitment_id: string | null;
  review_state: string;
  reason_status: string;
  reason_text: string | null;
  evidence: ActivityGraphEvidence[];
};

export type ActivityGraphMeeting = {
  id: string;
  title: string;
  started_at: string;
  timezone: string;
};

export type ActivityGraphPerson = {
  id: string;
  name: string;
  color: string;
};

export type ActivityGraphCell = {
  meeting_id: string;
  person_id: string;
  count: number;
  items: ActivityGraphItem[];
};

export type ActivityGraphResponse = {
  meetings: ActivityGraphMeeting[];
  people: ActivityGraphPerson[];
  cells: ActivityGraphCell[];
};

export type CommitmentLifecycle = {
  commitment_id: string;
  lifecycle_state:
    | "open"
    | "in_progress"
    | "completed"
    | "cancelled"
    | "reopened"
    | "overdue"
    | "stale";
  projected_status: string;
  owner_person_id: string | null;
  due_date: string | null;
  as_of: string;
  overdue: boolean;
  stale: boolean;
  event_count: number;
  last_event_at: string | null;
};

export type PersonTimeline = {
  person_id: string;
  person_name: string;
  events: TimelineEvent[];
};

export type TopicTimeline = {
  topic_id: string;
  topic_label: string;
  commitments: CommitmentTimeline[];
};

export type AnswerSentence = {
  text: string;
  evidence_segment_ids: string[];
};

export type QuestionResponse = {
  answer_status: "supported" | "partial" | "insufficient_evidence";
  question: string;
  sentences: AnswerSentence[];
  limitations: string[];
  query_trace_id: string;
};

export type ExtractionRunResponse = {
  id: string;
  workspace_id: string;
  provider: string;
  model: string | null;
  prompt_version: string;
  status: string;
  proposal_count: number;
  proposals: ExtractionProposal[];
};

export type OllamaModel = {
  name: string;
  size: number | null;
  modified_at: string | null;
};

export type OllamaModelListResponse = {
  available: boolean;
  models: OllamaModel[];
  error: string | null;
};

export type ModelStatusResponse = {
  provider: "fixture" | "ollama" | "gemini" | string;
  ollama_url: string;
  ollama_available: boolean;
  selected_model: string | null;
  error: string | null;
  gemini_available: boolean;
  gemini_model: string | null;
};

export type MeetingSummary = {
  id: string;
  title: string;
  started_at: string;
  timezone: string;
  segment_count: number;
};

export type MeetingListResponse = {
  meetings: MeetingSummary[];
};

export type MeetingImportResponse = {
  status: "created" | "duplicate";
  meeting: MeetingSummary;
};

export type OverviewActivity = {
  id: string;
  activity_type: string;
  title: string;
  detail: string;
  occurred_at: string;
  reference_id: string;
  evidence_segment_ids: string[];
};

export type OverviewAction = {
  id: string;
  title: string;
  topic_label: string;
  owner_name: string | null;
  due_date: string | null;
  status: string;
};

export type WorkspaceOverview = {
  workspace_id: string;
  workspace_name: string;
  meeting_count: number;
  active_commitment_count: number;
  open_decision_count: number;
  review_count: number;
  recent_activity: OverviewActivity[];
  upcoming_actions: OverviewAction[];
};

export type Recording = {
  id: string;
  meeting_id: string;
  original_filename: string;
  media_type: string;
  size_bytes: number;
  duration_ms: number;
  content_sha256: string;
  consent_confirmed: boolean;
  status: string;
  retention_until: string | null;
};

export type WorkspacePerson = {
  id: string;
  display_name: string;
};

export type LiveTranscriptionSession = {
  id: string;
  workspace_id: string;
  title: string;
  started_at: string;
  timezone: string;
  provider: string;
  model_size: string;
  consent_confirmed: boolean;
  audio_source: "microphone";
  status: string;
  recording_id: string | null;
  transcript_id: string | null;
  extraction_run_id: string | null;
  extraction_status: string;
  provisional_segments: Segment[];
  finalized_segments: Segment[];
};

export type RecordingListResponse = {
  recordings: Recording[];
};

export type TranscriptResponse = {
  recording: Recording;
  transcript_id: string;
  segments: Segment[];
};

export type EvidenceSegment = {
  segment_id: string;
  meeting_id: string;
  meeting_title: string;
  speaker: string;
  raw_text: string;
  line_number: number;
  timestamp_ms: number;
};

export type SegmentSearchResponse = {
  query: string;
  results: EvidenceSegment[];
};

export type ProposalEvidence = {
  id: string;
  segment_id: string;
  meeting_id: string;
  speaker: string;
  raw_text: string;
  line_number: number;
  timestamp_ms: number;
  role: string;
  quoted_span: string | null;
};

export type EntityMatch = {
  status: "exact" | "suggested" | "ambiguous" | "unmatched";
  entity_id: string | null;
  label: string | null;
  reason: string;
};

export type ChangeSuggestion = {
  change_type:
    | "new_commitment"
    | "due_date_changed"
    | "owner_changed"
    | "status_changed"
    | "reversal"
    | "dependency"
    | "no_change";
  target_id: string | null;
  old_value: Record<string, unknown>;
  new_value: Record<string, unknown>;
  reason_status: "explicit" | "inferred_unconfirmed" | "unknown";
  explanation: string;
};

export type ProposalAnalysis = {
  actor: EntityMatch;
  topic: EntityMatch;
  commitment: EntityMatch;
  changes: ChangeSuggestion[];
};

export type ExtractionProposal = {
  id: string;
  run_id: string;
  kind: string;
  actor_alias: string | null;
  topic_label: string;
  action: string;
  due_date: string | null;
  due_date_is_explicit: boolean;
  source_segment_ids: string[];
  reason_status: string;
  reason_text: string | null;
  proposed_update_of: string | null;
  model_confidence: number | null;
  review_state: string;
  provider: string;
  model: string | null;
  prompt_version: string;
  evidence: ProposalEvidence[];
  analysis: ProposalAnalysis;
};

export type ExtractionProposalListResponse = {
  proposals: ExtractionProposal[];
};

export type ProjectActionEvent = {
  id: string;
  event_type: string;
  actor: string;
  old_value: Record<string, unknown>;
  new_value: Record<string, unknown>;
  sequence: number;
  created_at: string;
};

export type ProjectAction = {
  id: string;
  workspace_id: string;
  source_proposal_id: string;
  title: string;
  topic_label: string;
  owner_person_id: string | null;
  owner_name: string | null;
  due_date: string | null;
  status: "open" | "in_progress" | "done" | "cancelled";
  source_segment_ids: string[];
  evidence: ProposalEvidence[];
  events: ProjectActionEvent[];
};

export type ProjectActionListResponse = {
  actions: ProjectAction[];
};
