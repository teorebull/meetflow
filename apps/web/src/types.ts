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
