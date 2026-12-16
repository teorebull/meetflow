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
};

export type ExtractionProposalListResponse = {
  proposals: ExtractionProposal[];
};
