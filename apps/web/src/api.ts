import type {
  CommitmentTimeline,
  DemoMeetingResponse,
  ExtractionProposal,
  ExtractionProposalListResponse,
  EvidenceSegment,
  PersonTimeline,
  ProjectAction,
  ProjectActionListResponse,
  Recording,
  RecordingListResponse,
  TranscriptResponse,
  TopicTimeline,
  MeetingListResponse,
  QuestionResponse,
  SegmentSearchResponse,
} from "./types";

export async function fetchDemoMeeting(): Promise<DemoMeetingResponse> {
  const response = await fetch("/api/v1/demo/meeting");
  if (!response.ok) {
    throw new Error(`Unable to load demo meeting (${response.status})`);
  }
  return (await response.json()) as DemoMeetingResponse;
}

export async function fetchWorkspaceMeetings(
  workspaceId: string,
): Promise<MeetingListResponse> {
  const response = await fetch(`/api/v1/workspaces/${workspaceId}/meetings`);
  if (!response.ok) {
    throw new Error(`Unable to load meetings (${response.status})`);
  }
  return (await response.json()) as MeetingListResponse;
}

export async function fetchRecordings(
  workspaceId: string,
): Promise<RecordingListResponse> {
  const response = await fetch(`/api/v1/workspaces/${workspaceId}/recordings`);
  if (!response.ok) {
    throw new Error(`Unable to load recordings (${response.status})`);
  }
  return (await response.json()) as RecordingListResponse;
}

export async function fetchRecordingTranscript(
  workspaceId: string,
  recordingId: string,
): Promise<TranscriptResponse> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/recordings/${recordingId}/transcript`,
  );
  if (!response.ok) {
    throw new Error(`Unable to load transcript (${response.status})`);
  }
  return (await response.json()) as TranscriptResponse;
}

export async function correctTranscriptSegment(
  workspaceId: string,
  recordingId: string,
  segmentId: string,
  correctedText: string,
): Promise<TranscriptResponse> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/recordings/${recordingId}/transcript/corrections`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        segment_id: segmentId,
        corrected_text: correctedText,
        editor: "local-user",
      }),
    },
  );
  if (!response.ok) {
    throw new Error(`Unable to correct transcript (${response.status})`);
  }
  return (await response.json()) as TranscriptResponse;
}

export async function setRecordingRetention(
  workspaceId: string,
  recordingId: string,
  retentionUntil: string | null,
): Promise<Recording> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/recordings/${recordingId}/retention`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        retention_until: retentionUntil,
      }),
    },
  );
  if (!response.ok) {
    throw new Error(`Unable to update retention (${response.status})`);
  }
  return (await response.json()) as Recording;
}

export async function deleteRecording(
  workspaceId: string,
  recordingId: string,
): Promise<void> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/recordings/${recordingId}?confirm=true`,
    { method: "DELETE" },
  );
  if (!response.ok) {
    throw new Error(`Unable to delete recording (${response.status})`);
  }
}

export async function fetchPaginationTimeline(): Promise<CommitmentTimeline> {
  const response = await fetch(
    "/api/v1/commitments/c-api-pagination/timeline",
  );
  if (!response.ok) {
    throw new Error(`Unable to load pagination timeline (${response.status})`);
  }
  return (await response.json()) as CommitmentTimeline;
}

export async function fetchPersonTimeline(
  workspaceId: string,
  personId: string,
): Promise<PersonTimeline> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/people/${personId}/timeline`,
  );
  if (!response.ok) {
    throw new Error(`Unable to load person timeline (${response.status})`);
  }
  return (await response.json()) as PersonTimeline;
}

export async function fetchTopicTimeline(
  workspaceId: string,
  topicId: string,
): Promise<TopicTimeline> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/topics/${topicId}/timeline`,
  );
  if (!response.ok) {
    throw new Error(`Unable to load topic timeline (${response.status})`);
  }
  return (await response.json()) as TopicTimeline;
}

export async function askQuestion(
  workspaceId: string,
  question: string,
): Promise<QuestionResponse> {
  const response = await fetch(`/api/v1/workspaces/${workspaceId}/questions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  if (!response.ok) {
    throw new Error(`Unable to answer question (${response.status})`);
  }
  return (await response.json()) as QuestionResponse;
}

export async function searchSegments(
  workspaceId: string,
  query: string,
): Promise<SegmentSearchResponse> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/search/segments?q=${encodeURIComponent(query)}`,
  );
  if (!response.ok) {
    throw new Error(`Unable to search transcript (${response.status})`);
  }
  return (await response.json()) as SegmentSearchResponse;
}

export async function fetchEvidenceSegment(
  workspaceId: string,
  segmentId: string,
): Promise<EvidenceSegment> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/evidence/${segmentId}`,
  );
  if (!response.ok) {
    throw new Error(`Unable to resolve evidence (${response.status})`);
  }
  return (await response.json()) as EvidenceSegment;
}

export async function fetchProposals(
  workspaceId: string,
): Promise<ExtractionProposalListResponse> {
  const response = await fetch(`/api/v1/workspaces/${workspaceId}/proposals`);
  if (!response.ok) {
    throw new Error(`Unable to load review queue (${response.status})`);
  }
  return (await response.json()) as ExtractionProposalListResponse;
}

export async function reviewProposal(
  workspaceId: string,
  proposalId: string,
  action: "accept" | "reject" | "edit",
  candidate?: ExtractionProposal,
): Promise<ExtractionProposal> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/proposals/${proposalId}/review`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action,
        actor: "local-user",
        candidate: candidate
          ? {
              kind: candidate.kind,
              actor_alias: candidate.actor_alias,
              topic_label: candidate.topic_label,
              action: candidate.action,
              due_date: candidate.due_date,
              due_date_is_explicit: candidate.due_date_is_explicit,
              source_segment_ids: candidate.source_segment_ids,
              reason_status: candidate.reason_status,
              reason_text: candidate.reason_text,
              proposed_update_of: candidate.proposed_update_of,
              model_confidence: candidate.model_confidence,
              review_state: candidate.review_state,
            }
          : undefined,
      }),
    },
  );
  if (!response.ok) {
    throw new Error(`Unable to review proposal (${response.status})`);
  }
  return ((await response.json()) as { proposal: ExtractionProposal }).proposal;
}

export async function fetchProjectActions(
  workspaceId: string,
): Promise<ProjectActionListResponse> {
  const response = await fetch(`/api/v1/workspaces/${workspaceId}/actions`);
  if (!response.ok) {
    throw new Error(`Unable to load project actions (${response.status})`);
  }
  return (await response.json()) as ProjectActionListResponse;
}

export async function updateProjectAction(
  workspaceId: string,
  actionId: string,
  fields: {
    title?: string;
    topic_label?: string;
    owner_person_id?: string | null;
    due_date?: string | null;
  },
): Promise<ProjectAction> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/actions/${actionId}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...fields, actor: "local-user" }),
    },
  );
  if (!response.ok) {
    throw new Error(`Unable to update project action (${response.status})`);
  }
  return (await response.json()) as ProjectAction;
}

export async function setProjectActionStatus(
  workspaceId: string,
  actionId: string,
  status: ProjectAction["status"],
): Promise<ProjectAction> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/actions/${actionId}/status`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status, actor: "local-user" }),
    },
  );
  if (!response.ok) {
    throw new Error(`Unable to change project action status (${response.status})`);
  }
  return (await response.json()) as ProjectAction;
}
