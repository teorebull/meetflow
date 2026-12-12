import type {
  CommitmentTimeline,
  DemoMeetingResponse,
  QuestionResponse,
} from "./types";

export async function fetchDemoMeeting(): Promise<DemoMeetingResponse> {
  const response = await fetch("/api/v1/demo/meeting");
  if (!response.ok) {
    throw new Error(`Unable to load demo meeting (${response.status})`);
  }
  return (await response.json()) as DemoMeetingResponse;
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
