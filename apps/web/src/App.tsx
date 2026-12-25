import { useEffect, useRef, useState, type FormEvent } from "react";

import {
  askQuestion,
  assignTranscriptSpeaker,
  fetchActivityGraph,
  correctTranscriptSegment,
  deleteRecording,
  downloadWorkspaceExport,
  fetchDemoMeeting,
  fetchEvidenceSegment,
  fetchPaginationTimeline,
  fetchCommitmentLifecycle,
  fetchGeminiModels,
  fetchModelStatus,
  fetchOllamaModels,
  fetchProjectActions,
  fetchWorkspacePeople,
  fetchRecordingTranscript,
  fetchRecordings,
  fetchPersonTimeline,
  fetchProposals,
  fetchTopicTimeline,
  fetchWorkspaceOverview,
  fetchWorkspaceMeetings,
  connectLiveTranscription,
  reviewProposal,
  reextractRecordingTranscript,
  runExtraction,
  setProjectActionStatus,
  setRecordingRetention,
  searchSegments,
  startLiveTranscription,
  importTeamsVtt,
  transcribeRecording,
  uploadRecording,
  updateProjectAction,
} from "./api";
import { ActivityGraph } from "./ActivityGraph";
import type {
  ActivityGraphResponse,
  CommitmentTimeline,
  CommitmentLifecycle,
  DemoMeetingResponse,
  ExtractionProposal,
  EvidenceSegment,
  PersonTimeline,
  ProjectAction,
  TopicTimeline,
  MeetingSummary,
  QuestionResponse,
  ModelStatusResponse,
  OllamaModel,
  Recording,
  LiveTranscriptionSession,
  Segment,
  WorkspacePerson,
  TranscriptResponse,
  WorkspaceOverview,
} from "./types";

import "./styles.css";

export function App() {
  const [data, setData] = useState<DemoMeetingResponse | null>(null);
  const [meetings, setMeetings] = useState<MeetingSummary[]>([]);
  const [activityGraph, setActivityGraph] = useState<ActivityGraphResponse | null>(null);
  const [recordings, setRecordings] = useState<Recording[]>([]);
  const [workspacePeople, setWorkspacePeople] = useState<WorkspacePerson[]>([]);
  const [recordingTranscript, setRecordingTranscript] = useState<TranscriptResponse | null>(null);
  const [liveSession, setLiveSession] = useState<LiveTranscriptionSession | null>(null);
  const [liveSegments, setLiveSegments] = useState<Segment[]>([]);
  const [liveElapsedSeconds, setLiveElapsedSeconds] = useState(0);
  const [editingAudioSegmentId, setEditingAudioSegmentId] = useState<string | null>(null);
  const [audioCorrection, setAudioCorrection] = useState("");
  const [retentionDate, setRetentionDate] = useState("");
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [audioTitle, setAudioTitle] = useState("");
  const [teamsVttFile, setTeamsVttFile] = useState<File | null>(null);
  const [teamsVttTitle, setTeamsVttTitle] = useState("");
  const [teamsVttMeetingId, setTeamsVttMeetingId] = useState("");
  const [teamsVttStartedAt, setTeamsVttStartedAt] = useState(
    new Date().toISOString().slice(0, 16),
  );
  const [consentConfirmed, setConsentConfirmed] = useState(false);
  const [transcriptionProvider, setTranscriptionProvider] = useState<
    "fixture" | "faster-whisper" | "gemini"
  >("faster-whisper");
  const [isUploadingAudio, setIsUploadingAudio] = useState(false);
  const [transcribingRecordingId, setTranscribingRecordingId] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const liveRecorderRef = useRef<MediaRecorder | null>(null);
  const liveFinalRecorderRef = useRef<MediaRecorder | null>(null);
  const liveSocketRef = useRef<WebSocket | null>(null);
  const liveStreamRef = useRef<MediaStream | null>(null);
  const liveTimerRef = useRef<number | null>(null);
  const audioFileInputRef = useRef<HTMLInputElement | null>(null);
  const lastLoadAttempt = useRef<number | null>(null);
  const [timeline, setTimeline] = useState<CommitmentTimeline | null>(null);
  const [commitmentLifecycle, setCommitmentLifecycle] = useState<CommitmentLifecycle | null>(null);
  const [personTimeline, setPersonTimeline] = useState<PersonTimeline | null>(null);
  const [topicTimeline, setTopicTimeline] = useState<TopicTimeline | null>(null);
  const [overview, setOverview] = useState<WorkspaceOverview | null>(null);
  const [selectedSegmentId, setSelectedSegmentId] = useState<string | null>(null);
  const [question, setQuestion] = useState("What did Anna originally promise?");
  const [answer, setAnswer] = useState<QuestionResponse | null>(null);
  const [modelProvider, setModelProvider] = useState<
    "fixture" | "ollama" | "gemini"
  >("fixture");
  const [selectedModel, setSelectedModel] = useState("");
  const [ollamaModels, setOllamaModels] = useState<OllamaModel[]>([]);
  const [geminiModels, setGeminiModels] = useState<OllamaModel[]>([]);
  const [modelStatus, setModelStatus] = useState<ModelStatusResponse | null>(null);
  const [resolvedEvidence, setResolvedEvidence] = useState<EvidenceSegment | null>(null);
  const [searchText, setSearchText] = useState("");
  const [searchResults, setSearchResults] = useState<EvidenceSegment[]>([]);
  const [proposals, setProposals] = useState<ExtractionProposal[]>([]);
  const [reviewFilter, setReviewFilter] = useState<"pending" | "proposed" | "needs_review" | "accepted" | "rejected" | "all">("pending");
  const [actions, setActions] = useState<ProjectAction[]>([]);
  const [editingProposalId, setEditingProposalId] = useState<string | null>(null);
  const [editingActionId, setEditingActionId] = useState<string | null>(null);
  const [actionTitleDraft, setActionTitleDraft] = useState("");
  const [actionOwnerDraft, setActionOwnerDraft] = useState("");
  const [actionDueDateDraft, setActionDueDateDraft] = useState("");
  const [isAsking, setIsAsking] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [reviewingProposalId, setReviewingProposalId] = useState<string | null>(null);
  const [isRunningExtraction, setIsRunningExtraction] = useState(false);
  const [busyActionId, setBusyActionId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (lastLoadAttempt.current === loadAttempt) return;
    lastLoadAttempt.current = loadAttempt;
    setIsLoading(true);
    setError(null);
    fetchDemoMeeting()
      .then((meeting) => {
        setData(meeting);
        return Promise.all([
          fetchPaginationTimeline(),
          fetchWorkspaceMeetings(meeting.workspace.id),
          fetchWorkspacePeople(meeting.workspace.id),
          fetchActivityGraph(meeting.workspace.id),
          fetchRecordings(meeting.workspace.id),
          fetchProposals(meeting.workspace.id, true),
          fetchProjectActions(meeting.workspace.id),
          fetchWorkspaceOverview(meeting.workspace.id),
          fetchPersonTimeline(meeting.workspace.id, "project-alpha:person:anna"),
          fetchTopicTimeline(meeting.workspace.id, "api-pagination"),
        ]);
      })
      .then(async ([commitmentTimeline, meetingList, people, graph, recordingList, proposalList, actionList, workspaceOverview, person, topic]) => {
        setTimeline(commitmentTimeline);
        setMeetings(meetingList.meetings);
        setActivityGraph(graph);
        setRecordings(recordingList.recordings);
        setWorkspacePeople(people);
        setProposals(proposalList.proposals);
        setActions(actionList.actions);
        setOverview(workspaceOverview);
        setPersonTimeline(person);
        setTopicTimeline(topic);
        const newestRecording = recordingList.recordings.at(-1);
        if (newestRecording?.status === "transcribed") {
          setRecordingTranscript(
            await fetchRecordingTranscript(
              "project-alpha",
              newestRecording.id,
            ),
          );
        }
      })
      .catch((reason: unknown) => {
        setError(
          reason instanceof Error ? reason.message : "Unable to load MeetFlow demo",
        );
      })
      .finally(() => setIsLoading(false));
  }, [loadAttempt]);

  useEffect(() => {
    Promise.all([fetchModelStatus(), fetchOllamaModels(), fetchGeminiModels()])
      .then(([status, modelList, geminiList]) => {
        setModelStatus(status);
        setOllamaModels(modelList.models);
        setGeminiModels(geminiList.models);
        if (
          status.provider === "ollama" ||
          status.provider === "gemini" ||
          status.provider === "fixture"
        ) {
          setModelProvider(status.provider);
        }
        setSelectedModel(
          status.selected_model ??
            (status.provider === "gemini"
              ? geminiList.models[0]?.name
              : modelList.models[0]?.name) ??
            "",
        );
      })
      .catch((reason: unknown) => {
        setModelStatus({
          provider: "fixture",
          ollama_url: "http://127.0.0.1:11434",
          ollama_available: false,
          selected_model: null,
          error: reason instanceof Error ? reason.message : "Unable to load model status",
          gemini_available: false,
          gemini_model: null,
        });
      });
  }, []);

  useEffect(() => {
    if (!data) return;
    fetchCommitmentLifecycle(data.workspace.id, "c-api-pagination")
      .then(setCommitmentLifecycle)
      .catch(() => setCommitmentLifecycle(null));
  }, [data]);

  async function handleAsk(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!data || !question.trim()) return;
    setIsAsking(true);
    setError(null);
    try {
      setAnswer(
        await askQuestion(data.workspace.id, question, {
          provider: modelProvider,
          ...(modelProvider !== "fixture" && selectedModel
            ? { model: selectedModel }
            : {}),
        }),
      );
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to answer question");
    } finally {
      setIsAsking(false);
    }
  }

  async function handleRunExtraction() {
    if (!data) return;
    setIsRunningExtraction(true);
    setError(null);
    try {
      const provider = modelProvider === "gemini" ? "gemini" : "fixture";
      const run = await runExtraction(
        data.workspace.id,
        provider,
        provider === "gemini" ? selectedModel : undefined,
      );
      setProposals((current) => {
        const byId = new Map(current.map((proposal) => [proposal.id, proposal]));
        for (const proposal of run.proposals) byId.set(proposal.id, proposal);
        return [...byId.values()];
      });
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to run extraction");
    } finally {
      setIsRunningExtraction(false);
    }
  }

  async function openEvidence(segmentId: string) {
    if (!data) return;
    try {
      setSelectedSegmentId(segmentId);
      const evidence = await fetchEvidenceSegment(data.workspace.id, segmentId);
      setResolvedEvidence(evidence);
      const audioSegment = recordingTranscript?.segments.find(
        (segment) => segment.id === segmentId,
      );
      if (audioSegment && audioRef.current) {
        audioRef.current.currentTime = audioSegment.timestamp_ms / 1000;
      }
      document.getElementById("commitments")?.scrollIntoView({
        behavior: "smooth",
        block: "center",
      });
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

  async function assignSpeaker(segmentId: string, personId: string) {
    if (!data || !recordingTranscript || !personId) return;
    try {
      setRecordingTranscript(
        await assignTranscriptSpeaker(
          data.workspace.id,
          recordingTranscript.recording.id,
          segmentId,
          personId,
        ),
      );
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to assign speaker");
    }
  }

  async function reextractCurrentRecording() {
    if (!data || !recordingTranscript) return;
    setIsRunningExtraction(true);
    try {
      const run = await reextractRecordingTranscript(
        data.workspace.id,
        recordingTranscript.recording.id,
        modelProvider === "gemini" ? "gemini" : "fixture",
      );
      setProposals((current) => [...current, ...run.proposals]);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to re-extract transcript");
    } finally {
      setIsRunningExtraction(false);
    }
  }

  function readAudioDuration(file: File): Promise<number> {
    return new Promise((resolve, reject) => {
      const objectUrl = URL.createObjectURL(file);
      const audio = new Audio();
      audio.onloadedmetadata = () => {
        URL.revokeObjectURL(objectUrl);
        if (!Number.isFinite(audio.duration) || audio.duration <= 0) {
          reject(new Error("Unable to read the audio duration"));
          return;
        }
        resolve(Math.round(audio.duration * 1000));
      };
      audio.onerror = () => {
        URL.revokeObjectURL(objectUrl);
        reject(new Error("Unable to read the audio metadata"));
      };
      audio.src = objectUrl;
    });
  }

  async function handleAudioUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!data || !audioFile || !consentConfirmed) return;
    setError(null);
    setIsUploadingAudio(true);
    try {
      const durationMs = await readAudioDuration(audioFile);
      const recording = await uploadRecording(data.workspace.id, audioFile, {
        meetingId: `audio-${Date.now()}`,
        title: audioTitle.trim() || audioFile.name,
        startedAt: new Date().toISOString(),
        timezone: "UTC",
        durationMs,
      });
      setRecordings((current) => {
        const existing = current.some((item) => item.id === recording.id);
        return existing
          ? current.map((item) => (item.id === recording.id ? recording : item))
          : [...current, recording];
      });
      setAudioFile(null);
      setAudioTitle("");
      setConsentConfirmed(false);
      if (audioFileInputRef.current) audioFileInputRef.current.value = "";
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to upload recording");
    } finally {
      setIsUploadingAudio(false);
    }
  }

  async function handleTeamsVttImport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!data || !teamsVttFile || !teamsVttTitle || !teamsVttMeetingId) return;
    try {
      await importTeamsVtt(
        data.workspace.id,
        {
          meetingId: teamsVttMeetingId,
          title: teamsVttTitle,
          startedAt: new Date(teamsVttStartedAt).toISOString(),
          timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
        },
        await teamsVttFile.text(),
      );
      setMeetings((await fetchWorkspaceMeetings(data.workspace.id)).meetings);
      setProposals(
        (await fetchProposals(data.workspace.id, true)).proposals,
      );
      setTeamsVttFile(null);
      setTeamsVttTitle("");
      setTeamsVttMeetingId("");
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to import Teams transcript");
    }
  }

  async function startLiveMicrophone() {
    if (!data || liveSession) return;
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const session = await startLiveTranscription(data.workspace.id, {
        title: "Live microphone meeting",
        startedAt: new Date().toISOString(),
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
        provider: "gemini",
      });
      const socket = connectLiveTranscription(data.workspace.id, session.id);
      liveStreamRef.current = stream;
      liveSocketRef.current = socket;
      setLiveSession(session);
      setLiveSegments([]);
      setLiveElapsedSeconds(0);
      socket.onmessage = (event) => {
        const update = JSON.parse(event.data) as LiveTranscriptionSession;
        setLiveSession(update);
        setLiveSegments(
          update.status === "finalized"
            ? update.finalized_segments
            : update.provisional_segments,
        );
        if (update.status === "finalized" && update.recording_id && data) {
          void Promise.all([
            fetchRecordings(data.workspace.id),
            fetchRecordingTranscript(data.workspace.id, update.recording_id),
            fetchProposals(data.workspace.id, true),
          ]).then(([recordingList, transcript, proposalList]) => {
            setRecordings(recordingList.recordings);
            setRecordingTranscript(transcript);
            setProposals(proposalList.proposals);
          });
        }
      };
      socket.onclose = () => {
        liveStreamRef.current?.getTracks().forEach((track) => track.stop());
        liveStreamRef.current = null;
        liveSocketRef.current = null;
        liveRecorderRef.current = null;
        liveFinalRecorderRef.current = null;
        if (liveTimerRef.current !== null) {
          window.clearInterval(liveTimerRef.current);
          liveTimerRef.current = null;
        }
      };
      socket.onerror = () => {
        setError("Live microphone connection failed");
      };
      socket.onopen = () => {
        const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
          ? "audio/webm;codecs=opus"
          : "audio/webm";
        socket.send(JSON.stringify({ type: "configure", media_type: mimeType }));
        const finalRecorder = new MediaRecorder(stream, { mimeType });
        finalRecorder.ondataavailable = (event) => {
          if (event.data.size > 0 && socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: "final_audio", media_type: mimeType }));
            socket.send(event.data);
          }
        };
        finalRecorder.onstop = () => {
          if (socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: "stop" }));
          }
        };
        liveFinalRecorderRef.current = finalRecorder;
        liveRecorderRef.current = finalRecorder;
        finalRecorder.start();
        liveTimerRef.current = window.setInterval(
          () => setLiveElapsedSeconds((current) => current + 1),
          1000,
        );
      };
    } catch (reason: unknown) {
      liveStreamRef.current?.getTracks().forEach((track) => track.stop());
      setError(reason instanceof Error ? reason.message : "Unable to start microphone");
    }
  }

  function toggleLivePause() {
    const recorder = liveRecorderRef.current;
    const socket = liveSocketRef.current;
    if (!recorder || !socket || socket.readyState !== WebSocket.OPEN) return;
    if (recorder.state === "recording") {
      recorder.pause();
      liveFinalRecorderRef.current?.pause();
      socket.send(JSON.stringify({ type: "pause" }));
      setLiveSession((current) => current && { ...current, status: "paused" });
    } else if (recorder.state === "paused") {
      recorder.resume();
      liveFinalRecorderRef.current?.resume();
      socket.send(JSON.stringify({ type: "resume" }));
      setLiveSession((current) => current && { ...current, status: "recording" });
    }
  }

  function stopLiveMicrophone() {
    const recorder = liveRecorderRef.current;
    if (!recorder) return;
    if (recorder.state === "recording" || recorder.state === "paused") {
      recorder.stop();
    }
    const finalRecorder = liveFinalRecorderRef.current;
    if (finalRecorder?.state === "recording" || finalRecorder?.state === "paused") {
      finalRecorder.stop();
    }
  }

  async function handleRecordingTranscription(recording: Recording) {
    if (!data) return;
    setError(null);
    setTranscribingRecordingId(recording.id);
    try {
      const transcript = await transcribeRecording(
        data.workspace.id,
        recording.id,
        transcriptionProvider,
        undefined,
      );
      setRecordingTranscript(transcript);
      setRecordings((current) =>
        current.map((item) =>
          item.id === transcript.recording.id ? transcript.recording : item,
        ),
      );
      const updatedProposals = await fetchProposals(data.workspace.id, true);
      setProposals(updatedProposals.proposals);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to transcribe recording");
    } finally {
      setTranscribingRecordingId(null);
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
    setReviewingProposalId(proposal.id);
    try {
      const reviewed = await reviewProposal(
        data.workspace.id,
        proposal.id,
        action,
        action === "edit" ? proposal : undefined,
      );
      setProposals((current) =>
        current.map((item) => (item.id === reviewed.id ? reviewed : item)),
      );
      setActions((await fetchProjectActions(data.workspace.id)).actions);
      setOverview(await fetchWorkspaceOverview(data.workspace.id));
      setEditingProposalId(null);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to review proposal");
    } finally {
      setReviewingProposalId(null);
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
    setBusyActionId(action.id);
    try {
      const updated = await updateProjectAction(data.workspace.id, action.id, {
        title: actionTitleDraft.trim(),
        owner_person_id: actionOwnerDraft.trim() || null,
        due_date: actionDueDateDraft || null,
      });
      setActions((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setOverview(await fetchWorkspaceOverview(data.workspace.id));
      setEditingActionId(null);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to update project action");
    } finally {
      setBusyActionId(null);
    }
  }

  async function changeActionStatus(
    action: ProjectAction,
    status: ProjectAction["status"],
  ) {
    if (!data) return;
    setError(null);
    setBusyActionId(action.id);
    try {
      const updated = await setProjectActionStatus(data.workspace.id, action.id, status);
      setActions((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setOverview(await fetchWorkspaceOverview(data.workspace.id));
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Unable to change project action status");
    } finally {
      setBusyActionId(null);
    }
  }

  if (isLoading) {
    return <main className="page"><p className="loading-state">Loading synthetic workspace…</p></main>;
  }

  if (!data || !timeline) {
    return (
      <main className="page">
        <div className="error-banner" role="alert">
          <p>{error ?? "The workspace could not be loaded."}</p>
          <button type="button" onClick={() => setLoadAttempt((attempt) => attempt + 1)}>
            Try again
          </button>
        </div>
      </main>
    );
  }

  const { meeting } = data;
  const selectedDemoSegment = selectedSegmentId
    ? meeting.segments.find((segment) => segment.id === selectedSegmentId)
    : null;
  const selectedTimelineEvidence = timeline.events
    .flatMap((event) => event.evidence)
    .find((evidence) => evidence.segment_id === selectedSegmentId);
  const selectedSegment = selectedTimelineEvidence ?? resolvedEvidence ?? selectedDemoSegment;
  const selectedSegmentLabel = selectedSegment
    ? "segment_id" in selectedSegment
      ? selectedSegment.segment_id
      : selectedSegment.id
    : null;
  const pendingProposalCount = proposals.filter(
    (proposal) => proposal.review_state === "proposed" || proposal.review_state === "needs_review",
  ).length;
  const visibleProposals = proposals.filter((proposal) => {
    if (reviewFilter === "all") return true;
    if (reviewFilter === "pending") {
      return proposal.review_state === "proposed" || proposal.review_state === "needs_review";
    }
    return proposal.review_state === reviewFilter;
  });
  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Primary navigation">
        <div className="brand-mark">
          <span className="brand-icon" aria-hidden="true">∿</span>
          <span>MeetFlow</span>
        </div>
        <label className="workspace-picker">
          <span>Workspace</span>
          <select aria-label="Current workspace" defaultValue={data.workspace.id}>
            <option value={data.workspace.id}>{data.workspace.name}</option>
          </select>
        </label>
        <nav className="sidebar-nav">
          <a className="nav-link active" href="#overview">⌂ <span>Overview</span></a>
          <a className="nav-link" href="#meetings">▣ <span>Meetings</span><strong>{meetings.length}</strong></a>
          <a className="nav-link" href="#commitments">✓ <span>Commitments</span></a>
          <a className="nav-link" href="#commitments">◇ <span>Decisions</span></a>
          <a className="nav-link" href="#ask-title">✦ <span>Ask MeetFlow</span></a>
          <a className="nav-link" href="#review-center">▤ <span>Review Center</span><strong>{pendingProposalCount}</strong></a>
        </nav>
        <div className="sidebar-footer">
          <span className="avatar">TR</span>
          <span><strong>Teo Rebull</strong><small>Local workspace</small></span>
        </div>
      </aside>

      <main className="page dashboard-page" id="overview">
        <header className="app-header">
          <div>
            <p className="eyebrow">Project workspace</p>
            <h1>Good evening, Teo <span aria-hidden="true">👋</span></h1>
            <p className="intro">Here’s the latest from {data.workspace.name}.</p>
          </div>
          <div className="header-context">
            <span className="date-range">⌑ Last 14 days</span>
            <span className="local-badge">Synthetic demo</span>
          </div>
        </header>

      {error && (
        <div className="error-banner" role="alert">
          <span>{error}</span>
          <button type="button" onClick={() => setError(null)}>Dismiss</button>
        </div>
      )}

      {overview && (
        <>
          <section className="overview-cards" aria-label="Workspace summary">
            <article className="summary-card">
              <span className="summary-icon blue">▣</span>
              <div><span>Meetings</span><strong>{overview.meeting_count}</strong><small>Imported in this workspace</small></div>
            </article>
            <article className="summary-card">
              <span className="summary-icon green">✓</span>
              <div><span>Active commitments</span><strong>{overview.active_commitment_count}</strong><small>Current project work</small></div>
            </article>
            <article className="summary-card">
              <span className="summary-icon purple">◇</span>
              <div><span>Open decisions</span><strong>{overview.open_decision_count}</strong><small>Accepted decision actions</small></div>
            </article>
            <article className="summary-card warning-card">
              <span className="summary-icon amber">!</span>
              <div><span>Requires review</span><strong>{overview.review_count}</strong><small>{overview.review_count > 0 ? "Evidence needs attention" : "Queue is clear"}</small></div>
            </article>
          </section>
          {activityGraph && (
            <section className="card activity-graph-card" aria-labelledby="activity-graph-heading">
              <div className="panel-heading">
                <div>
                  <p className="eyebrow">Meeting activity</p>
                  <h2 id="activity-graph-heading">Who contributed what, and when</h2>
                </div>
                <span className="review-count">Relevant statements</span>
              </div>
              <div className="activity-graph-actions">
                <button
                  type="button"
                  onClick={() => void downloadWorkspaceExport(data.workspace.id, "markdown")}
                >
                  Export Markdown
                </button>
                <button
                  type="button"
                  onClick={() => void downloadWorkspaceExport(data.workspace.id, "json")}
                >
                  Export JSON
                </button>
              </div>
              <ActivityGraph graph={activityGraph} onEvidenceSelect={(segmentId) => void openEvidence(segmentId)} />
            </section>
          )}

          <section className="dashboard-panels" aria-label="Workspace activity">
            <article className="card dashboard-panel">
              <div className="panel-heading"><div><p className="eyebrow">Recent activity</p><h2>Project history</h2></div><a href="#commitments">View all →</a></div>
              {overview.recent_activity.length === 0 ? (
                <p className="empty-state">No accepted activity yet.</p>
              ) : (
                <div className="activity-list">
                  {overview.recent_activity.slice(0, 5).map((activity) => (
                    <div className="activity-item" key={activity.id}>
                      <span className="activity-dot" aria-hidden="true">✓</span>
                      <div><strong>{activity.title}</strong><span>{activity.detail}</span></div>
                      <time dateTime={activity.occurred_at}>{new Date(activity.occurred_at).toLocaleDateString()}</time>
                    </div>
                  ))}
                </div>
              )}
            </article>
            <article className="card dashboard-panel">
              <div className="panel-heading"><div><p className="eyebrow">Upcoming work</p><h2>Internal actions</h2></div><a href="#review-center">Review →</a></div>
              {overview.upcoming_actions.length === 0 ? (
                <p className="empty-state">Accept a proposal to create upcoming work.</p>
              ) : (
                <div className="upcoming-list">
                  {overview.upcoming_actions.map((action) => (
                    <div className="upcoming-item" key={action.id}>
                      <span className="upcoming-dot" aria-hidden="true" />
                      <div><strong>{action.title}</strong><span>{action.owner_name ?? "Unknown owner"}</span></div>
                      <time>{action.due_date ?? "No deadline"}</time>
                    </div>
                  ))}
                </div>
              )}
            </article>
          </section>
        </>
      )}

      <div className="workspace-content">
        <div className="primary-content">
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
        {searchText && searchResults.length === 0 && (
          <p className="empty-state">No exact transcript segments matched “{searchText}”.</p>
        )}
      </section>

      <section className="card" id="meetings" aria-labelledby="meeting-list-title">
        <p className="eyebrow">Project Alpha source meetings</p>
        <h2 id="meeting-list-title">{meetings.length} imported meetings</h2>
        <ol>
          {meetings.map((item) => (
            <li key={item.id}>
              <strong>{item.title}</strong> · {item.id} · {item.segment_count} segments
            </li>
          ))}
        </ol>
        <form className="teams-import-form" onSubmit={handleTeamsVttImport}>
          <p className="eyebrow">Import from Microsoft Teams</p>
          <label>
            Teams WebVTT transcript
            <input
              accept=".vtt,text/vtt"
              type="file"
              onChange={(event) => setTeamsVttFile(event.target.files?.[0] ?? null)}
            />
          </label>
          <label>
            Meeting title
            <input
              value={teamsVttTitle}
              onChange={(event) => setTeamsVttTitle(event.target.value)}
              placeholder="Weekly project meeting"
            />
          </label>
          <label>
            Meeting ID
            <input
              value={teamsVttMeetingId}
              onChange={(event) => setTeamsVttMeetingId(event.target.value)}
              placeholder="teams-2026-12-25"
            />
          </label>
          <label>
            Started at
            <input
              type="datetime-local"
              value={teamsVttStartedAt}
              onChange={(event) => setTeamsVttStartedAt(event.target.value)}
            />
          </label>
          <button
            className="secondary-button"
            disabled={!teamsVttFile || !teamsVttTitle || !teamsVttMeetingId}
            type="submit"
          >
            Import Teams transcript
          </button>
        </form>
      </section>

      <section className="card audio-import-card" aria-labelledby="audio-import-title">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">Audio recordings</p>
            <h2 id="audio-import-title">Upload a meeting recording</h2>
          </div>
          <span className="local-badge">Local processing</span>
        </div>
        <form className="audio-upload-form" onSubmit={handleAudioUpload}>
          <label>
            Audio file
            <input
              ref={audioFileInputRef}
              accept="audio/mpeg,audio/wav,audio/x-wav,audio/mp4,audio/ogg,audio/webm"
              type="file"
              onChange={(event) => {
                const file = event.target.files?.[0] ?? null;
                setAudioFile(file);
                setAudioTitle(file ? file.name.replace(/\.[^/.]+$/, "") : "");
              }}
            />
          </label>
          <label>
            Meeting title
            <input
              placeholder="Weekly project meeting"
              value={audioTitle}
              onChange={(event) => setAudioTitle(event.target.value)}
            />
          </label>
          <label className="consent-check">
            <input
              checked={consentConfirmed}
              type="checkbox"
              onChange={(event) => setConsentConfirmed(event.target.checked)}
            />
            I confirm this recording is authorized for local processing.
          </label>
          <button
            className="primary-button"
            disabled={!audioFile || !consentConfirmed || isUploadingAudio}
            type="submit"
          >
            {isUploadingAudio ? "Uploading…" : "Upload recording"}
          </button>
        </form>
        <div className="recording-list">
          {recordings.length === 0 ? (
            <p className="empty-state">No recordings uploaded yet.</p>
          ) : (
            recordings.map((recording) => (
              <div className="recording-row" key={recording.id}>
                <div>
                  <strong>{recording.original_filename}</strong>
                  <span>{Math.round(recording.duration_ms / 1000)}s · {recording.status}</span>
                </div>
                <label className="provider-select">
                  <span className="sr-only">Transcription provider</span>
                  <select
                    value={transcriptionProvider}
                    onChange={(event) =>
                      setTranscriptionProvider(
                        event.target.value as "fixture" | "faster-whisper",
                      )
                    }
                  >
                    <option value="faster-whisper">Local Whisper</option>
                    <option value="fixture">Fixture demo</option>
                    <option value="gemini">Gemini cloud</option>
                  </select>
                </label>
                <button
                  className="secondary-button"
                  disabled={transcribingRecordingId === recording.id}
                  type="button"
                  onClick={() => void handleRecordingTranscription(recording)}
                >
                  {transcribingRecordingId === recording.id
                    ? "Transcribing…"
                    : recording.status === "transcribed"
                      ? "Open transcript"
                      : "Transcribe"}
                </button>
              </div>
            ))
          )}
        </div>
      </section>

      <section className="card live-transcription-card" aria-labelledby="live-transcription-title">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">Live microphone</p>
            <h2 id="live-transcription-title">Record a live local session</h2>
          </div>
          <span className="local-badge">Microphone only</span>
        </div>
        {!liveSession ? (
          <div className="live-start-controls">
            <label className="consent-check">
              <input type="checkbox" checked={consentConfirmed} onChange={(event) => setConsentConfirmed(event.target.checked)} />
              I authorize microphone processing for this live session.
            </label>
            <button
              className="primary-button"
              disabled={!consentConfirmed}
              type="button"
              onClick={() => void startLiveMicrophone()}
            >
              Start live microphone
            </button>
          </div>
        ) : (
          <>
            <div className="live-recording-tile">
              <span className={liveSession.status === "recording" ? "live-indicator active" : "live-indicator"} />
              <strong>{String(Math.floor(liveElapsedSeconds / 60)).padStart(2, "0")}:{String(liveElapsedSeconds % 60).padStart(2, "0")}</strong>
            </div>
            <div className="live-session-controls">
              {liveSession.status !== "finalized" && (
                <>
                  <button type="button" onClick={toggleLivePause}>
                    {liveSession.status === "paused" ? "Resume" : "Pause"}
                  </button>
                  <button className="secondary-button" type="button" onClick={stopLiveMicrophone}>
                    Stop
                  </button>
                </>
              )}
              {liveSession.status === "finalized" && (
                <button
                  type="button"
                  onClick={() => {
                    setLiveSession(null);
                    setLiveSegments([]);
                  }}
                >
                  Start another session
                </button>
              )}
            </div>
            {liveSession.status === "finalized" && (
              <p className="metadata">Recording saved and transcribed.</p>
            )}
          </>
        )}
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
            <button
              type="button"
              onClick={() => void reextractCurrentRecording()}
              disabled={isRunningExtraction}
            >
              {isRunningExtraction ? "Re-extracting…" : "Re-extract corrected transcript"}
            </button>
          </div>
          <audio
            key={recordingTranscript.recording.id}
            controls
            preload="auto"
            ref={audioRef}
            src={`/api/v1/workspaces/${data.workspace.id}/recordings/${recordingTranscript.recording.id}/audio`}
            onError={() =>
              setError("Unable to play this recording. Open a newer recording or re-record it.")
            }
          />
          <div className="audio-transcript">
            {recordingTranscript.segments.map((segment) => (
              <article className="audio-segment" key={segment.id}>
                <label className="speaker-assignment">
                  Speaker
                  <select
                    value={workspacePeople.find(
                      (person) => person.display_name === segment.speaker,
                    )?.id ?? ""}
                    onChange={(event) =>
                      void assignSpeaker(segment.id, event.target.value)
                    }
                  >
                    <option value="">{segment.speaker}</option>
                    {workspacePeople.map((person) => (
                      <option key={person.id} value={person.id}>
                        {person.display_name}
                      </option>
                    ))}
                  </select>
                </label>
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

      {!recordingTranscript && (
        <section className="card empty-card" aria-labelledby="recording-empty-title">
          <p className="eyebrow">Audio recordings</p>
          <h2 id="recording-empty-title">No transcribed recording selected</h2>
          <p className="empty-state">
            {recordings.length === 0
              ? "Import an authorized recording to see playback and timestamped transcript text here."
              : "The available recordings do not have a completed transcript yet."}
          </p>
        </section>
      )}

        <section className="card" id="review-center" aria-labelledby="review-title">
        <div className="review-heading">
          <div>
            <p className="eyebrow">Review Center</p>
            <h2 id="review-title">{pendingProposalCount} proposals need review</h2>
          </div>
          <span className="review-count">{proposals.length} total</span>
          <button
            className="secondary-button"
            disabled={isRunningExtraction}
            type="button"
            onClick={() => void handleRunExtraction()}
          >
            {isRunningExtraction
              ? "Extracting…"
              : `Run ${modelProvider === "gemini" ? "Gemini" : "fixture"} extraction`}
          </button>
        </div>
        <div className="review-filters" role="group" aria-label="Review filters">
          {([
            ["pending", `Needs review (${pendingProposalCount})`],
            ["proposed", "Proposed"],
            ["needs_review", "Needs review"],
            ["accepted", "Accepted"],
            ["rejected", "Rejected"],
            ["all", "All"],
          ] as const).map(([value, label]) => (
            <button
              className={reviewFilter === value ? "filter-button selected" : "filter-button"}
              key={value}
              type="button"
              onClick={() => setReviewFilter(value)}
            >
              {label}
            </button>
          ))}
        </div>
        {visibleProposals.length === 0 && (
          <p className="metadata">
            {reviewFilter === "pending" ? "The review queue is clear." : "No proposals match this filter."}
          </p>
        )}
        <div className="proposal-list">
          {visibleProposals.map((proposal) => (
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
                <button
                  disabled={reviewingProposalId === proposal.id}
                  type="button"
                  onClick={() => void handleProposalReview(proposal, "accept")}
                >
                  {reviewingProposalId === proposal.id ? "Saving…" : "Accept"}
                </button>
                <button
                  disabled={reviewingProposalId === proposal.id}
                  type="button"
                  onClick={() => void handleProposalReview(proposal, "reject")}
                >
                  Reject
                </button>
                {editingProposalId === proposal.id ? (
                  <button
                    disabled={reviewingProposalId === proposal.id}
                    type="button"
                    onClick={() => void handleProposalReview(proposal, "edit")}
                  >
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
                    disabled={busyActionId === action.id}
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
                  <button
                    disabled={busyActionId === action.id}
                    type="button"
                    onClick={() => void saveActionEdit(action)}
                  >
                    {busyActionId === action.id ? "Saving…" : "Save action"}
                  </button>
                ) : (
                  <button
                    disabled={busyActionId === action.id}
                    type="button"
                    onClick={() => beginActionEdit(action)}
                  >
                    Edit action
                  </button>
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

      <section className="card" id="meetings-detail" aria-labelledby="meeting-title">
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

      <section className="card featured-commitment" id="commitments" aria-labelledby="timeline-title">
        <p className="eyebrow">Accepted timeline</p>
        <h2 id="timeline-title">{timeline.topic_label}</h2>
        <div className="commitment-facts">
          <span><small>Owner</small><strong>{timeline.current_owner_name ?? "Unknown owner"}</strong></span>
          <span><small>Due date</small><strong>{timeline.current_due_date ?? "Unknown"}</strong></span>
          <span><small>Status</small><strong>{timeline.current_status}</strong></span>
          {commitmentLifecycle && (
            <span>
              <small>Lifecycle</small>
              <strong>{commitmentLifecycle.lifecycle_state.replaceAll("_", " ")}</strong>
            </span>
          )}
          <span><small>Events</small><strong>{timeline.events.length} linked</strong></span>
        </div>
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
              {selectedTimelineEvidence?.meeting_id ?? resolvedEvidence?.meeting_title ?? meeting.id} · {selectedSegmentLabel} · {selectedSegment.speaker}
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
        </div>

        <aside className="ask-rail card" aria-labelledby="ask-title">
          <div className="ask-rail-heading">
            <div>
              <p className="eyebrow">Ask MeetFlow</p>
              <h2 id="ask-title">Project answers</h2>
            </div>
            <span className="sparkle" aria-hidden="true">✦</span>
          </div>
          <div className="suggested-questions" aria-label="Suggested questions">
            {[
              "Why was the API release delayed?",
              "What did Anna originally promise?",
              "What changed between meetings two and four?",
            ].map((suggestion) => (
              <button
                key={suggestion}
                type="button"
                onClick={() => setQuestion(suggestion)}
              >
                {suggestion}
              </button>
            ))}
          </div>
          <div className="model-controls">
            <label>
              Answer provider
              <select
                value={modelProvider}
                onChange={(event) =>
                  setModelProvider(
                    event.target.value as "fixture" | "ollama" | "gemini",
                  )
                }
              >
                <option value="fixture">Fixture (deterministic)</option>
                <option value="ollama">Ollama (local)</option>
                <option value="gemini">Gemini (cloud)</option>
              </select>
            </label>
            {modelProvider === "ollama" && (
              <label>
                Ollama model
                <select
                  disabled={!modelStatus?.ollama_available || ollamaModels.length === 0}
                  value={selectedModel}
                  onChange={(event) => setSelectedModel(event.target.value)}
                >
                  {ollamaModels.length === 0 ? (
                    <option value="">No installed models</option>
                  ) : (
                    ollamaModels.map((model) => (
                      <option key={model.name} value={model.name}>{model.name}</option>
                    ))
                  )}
                </select>
              </label>
            )}
            {modelProvider === "gemini" && (
              <label>
                Gemini model
                <select
                  disabled={!modelStatus?.gemini_available || geminiModels.length === 0}
                  value={selectedModel}
                  onChange={(event) => setSelectedModel(event.target.value)}
                >
                  {geminiModels.length === 0 ? (
                    <option value="">No available Gemini models</option>
                  ) : (
                    geminiModels.map((model) => (
                      <option key={model.name} value={model.name}>
                        {model.name}
                      </option>
                    ))
                  )}
                </select>
              </label>
            )}
            <p
              className={
                (modelProvider === "gemini"
                  ? modelStatus?.gemini_available
                  : modelStatus?.ollama_available)
                  ? "model-status available"
                  : "model-status"
              }
            >
              {(modelProvider === "gemini"
                ? modelStatus?.gemini_available
                : modelStatus?.ollama_available)
                ? modelProvider === "gemini"
                  ? `Gemini available · ${selectedModel || "configured model"}`
                  : `Ollama available · ${ollamaModels.length} installed model${ollamaModels.length === 1 ? "" : "s"}`
                : modelProvider === "gemini"
                  ? `Gemini unavailable${modelStatus?.error ? ` · ${modelStatus.error}` : ""}`
                  : `Ollama unavailable${modelStatus?.error ? ` · ${modelStatus.error}` : ""}`}
            </p>
          </div>
          <form className="question-form" onSubmit={handleAsk}>
            <label htmlFor="question">Ask about meetings, commitments, or decisions</label>
            <div className="question-controls">
              <input
                id="question"
                onChange={(event) => setQuestion(event.target.value)}
                placeholder="Ask a source-backed question…"
                value={question}
              />
              <button disabled={isAsking} type="submit" aria-label="Ask MeetFlow">
                {isAsking ? "…" : "➤"}
              </button>
            </div>
          </form>
          {answer && (
            <div className="answer" aria-live="polite">
              <p className="answer-status">{answer.answer_status}</p>
              {answer.sentences.map((sentence) => (
                <article className="answer-sentence" key={sentence.text}>
                  <p>{sentence.text}</p>
                  <div className="evidence-links">
                    {sentence.evidence_segment_ids.map((segmentId) => (
                      <button
                        className="evidence-button"
                        key={segmentId}
                        onClick={() => void openEvidence(segmentId)}
                        type="button"
                      >
                        Source {segmentId}
                      </button>
                    ))}
                  </div>
                </article>
              ))}
              {answer.limitations.map((limitation) => (
                <p className="metadata" key={limitation}>{limitation}</p>
              ))}
            </div>
          )}
          {resolvedEvidence && (
            <details className="source-panel" open>
              <summary>Resolved source</summary>
              <strong>
                {resolvedEvidence.meeting_title} · {resolvedEvidence.segment_id} · {resolvedEvidence.speaker}
              </strong>
              <blockquote>{resolvedEvidence.raw_text}</blockquote>
            </details>
          )}
        </aside>
      </div>
      </main>
    </div>
  );
}
