import type {
  CommitmentTimeline,
  DemoMeetingResponse,
  ExtractionProposal,
  ExtractionProposalListResponse,
  MeetingListResponse,
  QuestionResponse,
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

export async function fetchPaginationTimeline(): Promise<CommitmentTimeline> {
  const response = await fetch(
    "/api/v1/commitments/c-api-pagination/timeline",
  );
  if (!response.ok) {
    throw new Error(`Unable to load pagination timeline (${response.status})`);
  }
  return (await response.json()) as CommitmentTimeline;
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
