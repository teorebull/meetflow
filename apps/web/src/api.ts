import type {
  CommitmentTimeline,
  ActivityGraphResponse,
  CommitmentLifecycle,
  DemoMeetingResponse,
  ExtractionProposal,
  ExtractionProposalListResponse,
  ExtractionRunResponse,
  EvidenceSegment,
  PersonTimeline,
  ProjectAction,
  ProjectActionListResponse,
  Recording,
  RecordingListResponse,
  LiveTranscriptionSession,
  TranscriptResponse,
  TopicTimeline,
  WorkspaceOverview,
  MeetingListResponse,
  MeetingImportResponse,
  QuestionResponse,
  ModelStatusResponse,
  OllamaModelListResponse,
  SegmentSearchResponse,
  WorkspacePerson,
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

export async function importTeamsVtt(
  workspaceId: string,
  metadata: {
    meetingId: string;
    title: string;
    startedAt: string;
    timezone: string;
  },
  transcriptText: string,
): Promise<MeetingImportResponse> {
  const response = await fetch(`/api/v1/workspaces/${workspaceId}/meetings`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      meeting_id: metadata.meetingId,
      title: metadata.title,
      started_at: metadata.startedAt,
      timezone: metadata.timezone,
      source_format: "teams_vtt",
      transcript_text: transcriptText,
    }),
  });
  if (!response.ok) {
    throw new Error(`Unable to import Teams transcript (${response.status})`);
  }
  return (await response.json()) as MeetingImportResponse;
}

export async function fetchWorkspaceOverview(
  workspaceId: string,
): Promise<WorkspaceOverview> {
  const response = await fetch(`/api/v1/workspaces/${workspaceId}/overview`);
  if (!response.ok) {
    throw new Error(`Unable to load workspace overview (${response.status})`);
  }
  return (await response.json()) as WorkspaceOverview;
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

export async function uploadRecording(
  workspaceId: string,
  file: File,
  metadata: {
    meetingId: string;
    title: string;
    startedAt: string;
    timezone: string;
    durationMs: number;
  },
): Promise<Recording> {
  const params = new URLSearchParams({
    meeting_id: metadata.meetingId,
    title: metadata.title,
    started_at: metadata.startedAt,
    timezone: metadata.timezone,
    duration_ms: String(metadata.durationMs),
    consent_confirmed: "true",
  });
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/recordings?${params.toString()}`,
    {
      method: "POST",
      headers: {
        "Content-Type": file.type || "application/octet-stream",
        "X-Filename": file.name,
      },
      body: file,
    },
  );
  if (!response.ok) {
    throw new Error(`Unable to upload recording (${response.status})`);
  }
  return (await response.json()) as Recording;
}

export async function startLiveTranscription(
  workspaceId: string,
  metadata: {
    title: string;
    startedAt: string;
    timezone: string;
    provider: "gemini" | "fixture" | "faster-whisper";
  },
): Promise<LiveTranscriptionSession> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/live-transcriptions`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: metadata.title,
        started_at: metadata.startedAt,
        timezone: metadata.timezone,
        provider: metadata.provider,
        consent_confirmed: true,
      }),
    },
  );
  if (!response.ok) {
    throw new Error(`Unable to start live transcription (${response.status})`);
  }
  return (await response.json()) as LiveTranscriptionSession;
}

export function connectLiveTranscription(
  workspaceId: string,
  sessionId: string,
): WebSocket {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return new WebSocket(
    `${protocol}//${window.location.host}/api/v1/workspaces/${workspaceId}/live-transcriptions/${sessionId}/stream`,
  );
}

export async function transcribeRecording(
  workspaceId: string,
  recordingId: string,
  provider: "fixture" | "faster-whisper" | "gemini",
  model?: string,
): Promise<TranscriptResponse> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/recordings/${recordingId}/transcribe`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider, model_size: "tiny", ...(model ? { model } : {}) }),
    },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`Unable to transcribe recording (${response.status}): ${detail}`);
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

export async function fetchWorkspacePeople(
  workspaceId: string,
): Promise<WorkspacePerson[]> {
  const response = await fetch(`/api/v1/workspaces/${workspaceId}/people`);
  if (!response.ok) {
    throw new Error(`Unable to load workspace people (${response.status})`);
  }
  return (await response.json()) as WorkspacePerson[];
}

export async function assignTranscriptSpeaker(
  workspaceId: string,
  recordingId: string,
  segmentId: string,
  speakerPersonId: string,
): Promise<TranscriptResponse> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/recordings/${recordingId}`
      + "/transcript/speaker-corrections",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        segment_id: segmentId,
        speaker_person_id: speakerPersonId,
        editor: "local-user",
      }),
    },
  );
  if (!response.ok) {
    throw new Error(`Unable to assign transcript speaker (${response.status})`);
  }
  return (await response.json()) as TranscriptResponse;
}

export async function reextractRecordingTranscript(
  workspaceId: string,
  recordingId: string,
  provider: "fixture" | "gemini",
): Promise<ExtractionRunResponse> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/recordings/${recordingId}/transcript/re-extract`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider }),
    },
  );
  if (!response.ok) {
    throw new Error(`Unable to re-extract transcript (${response.status})`);
  }
  return (await response.json()) as ExtractionRunResponse;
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

export async function fetchActivityGraph(
  workspaceId: string,
): Promise<ActivityGraphResponse> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/activity-graph`,
  );
  if (!response.ok) {
    throw new Error(`Unable to load activity graph (${response.status})`);
  }
  return (await response.json()) as ActivityGraphResponse;
}

export async function downloadWorkspaceExport(
  workspaceId: string,
  format: "json" | "markdown",
): Promise<void> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/export?format=${format}`,
  );
  if (!response.ok) {
    throw new Error(`Unable to export workspace (${response.status})`);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `meetflow-${workspaceId}.${format === "json" ? "json" : "md"}`;
  link.click();
  URL.revokeObjectURL(url);
}

export async function fetchCommitmentLifecycle(
  workspaceId: string,
  commitmentId: string,
): Promise<CommitmentLifecycle> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/commitments/${commitmentId}/lifecycle`,
  );
  if (!response.ok) {
    throw new Error(`Unable to load commitment lifecycle (${response.status})`);
  }
  return (await response.json()) as CommitmentLifecycle;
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
  options: { provider: "fixture" | "ollama" | "gemini"; model?: string } = {
    provider: "fixture",
  },
): Promise<QuestionResponse> {
  const response = await fetch(`/api/v1/workspaces/${workspaceId}/questions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, ...options }),
  });
  if (!response.ok) {
    throw new Error(`Unable to answer question (${response.status})`);
  }
  return (await response.json()) as QuestionResponse;
}

export async function fetchModelStatus(): Promise<ModelStatusResponse> {
  const response = await fetch("/api/v1/models/status");
  if (!response.ok) {
    throw new Error(`Unable to load model status (${response.status})`);
  }
  return (await response.json()) as ModelStatusResponse;
}

export async function fetchOllamaModels(): Promise<OllamaModelListResponse> {
  const response = await fetch("/api/v1/models/ollama");
  if (!response.ok) {
    throw new Error(`Unable to load Ollama models (${response.status})`);
  }
  return (await response.json()) as OllamaModelListResponse;
}

export async function fetchGeminiModels(): Promise<OllamaModelListResponse> {
  const response = await fetch("/api/v1/models/gemini");
  if (!response.ok) {
    throw new Error(`Unable to load Gemini models (${response.status})`);
  }
  return (await response.json()) as OllamaModelListResponse;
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
  includeResolved = false,
): Promise<ExtractionProposalListResponse> {
  const query = includeResolved ? "?include_resolved=true" : "";
  const response = await fetch(`/api/v1/workspaces/${workspaceId}/proposals${query}`);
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

export async function runExtraction(
  workspaceId: string,
  provider: "fixture" | "gemini",
  model?: string,
): Promise<ExtractionRunResponse> {
  const response = await fetch(
    `/api/v1/workspaces/${workspaceId}/extraction-runs`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        provider,
        ...(model ? { model } : {}),
      }),
    },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`Unable to run extraction (${response.status}): ${detail}`);
  }
  return (await response.json()) as ExtractionRunResponse;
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
