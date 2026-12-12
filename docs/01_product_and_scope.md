# 01 - Product vision and v0.1 scope

## Why this should exist

Meeting notes usually answer "what was said in meeting X?" Project teams actually need "what did we believe last week, what is our current commitment, and what evidence explains the change?" A standalone summary loses the relationship between meetings.

**North-star outcome:** in a few clicks, an engineer or project lead can reconstruct a commitment's history and locate original supporting statements without rereading four transcripts.

## Initial users

- **Developer / engineer:** asks why a technical decision or deadline changed and finds the source.
- **Tech lead / project manager:** sees a timeline of accepted commitments and dependencies across meetings.
- **Team member:** corrects ambiguous task ownership or explains a change with source evidence.

Begin with one **single-user local workspace** containing synthetic project meetings. Multi-user access, permissions, and team invitations come later.

## Differentiation and competitive reality

Tools such as Granola and Fireflies already handle notes, action items, Q&A, and integrations. MeetFlow cannot differentiate simply by extracting to-dos. Its narrow focus is **cross-meeting provenance**, including:

- Who first committed to something?
- When was it revised, blocked, superseded, or reversed?
- What is the distinction between an explicit explanation and a plausible but unconfirmed inference?
- Which meeting and segment prove each statement?
- Can a person inspect or correct the history?

A "graph of everything mentioned" is not the product. A **useful, verifiable timeline** is.

## User journey: first useful product

1. Create a workspace `Project Alpha`.
2. Import 3-4 plain-text/Markdown meeting transcripts; supply meeting date/time/timezone and known speaker labels.
3. See a queue of proposed commitments, decisions, blockers, and events.
4. Approve/correct proposed records when AI extraction is enabled, or load a pre-labeled demo fixture.
5. Open **People** > Anna and **Topics** > API pagination to view ordered, evidence-linked events.
6. Ask "Why did pagination slip?" and receive an answer with clickable citations and an explicit confidence/evidence status.
7. Correct a mistaken owner or link without losing the original source or prior revision.

## Functional requirements for the first useful release

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| F1 | Import multiple transcripts into one workspace | Import 4 fixtures, each with stable meeting/segment IDs |
| F2 | Represent people and topics across meetings | Anna in four meetings resolves to one participant ID |
| F3 | Store commitments and append-only change events | Previous deadline remains inspectable after revision |
| F4 | Evidence attribution | Every displayed event opens correct raw transcript span |
| F5 | People and topic timelines | Correct chronological ordering, filters and links |
| F6 | Questions about historical changes | Answer the four agreed example questions with citations |
| F7 | Conservative reasoning | No unsupported "because" statements; abstention supported |
| F8 | Correction/review workflow | Edits are attributed to the reviewer and audited |
| F9 | Local reproducible demo | No mandatory cloud, payment, account or API key |

## User interface map

```text
Workspace (Project Alpha)
  |-- Meetings (import, inspect transcript, evidence segments)
  |-- Commitments (current state + history)
  |-- People (per-person commitments and timeline)
  |-- Topics / Decisions (version history and dependencies)
  |-- Ask MeetFlow (source-grounded Q&A)
  |-- Review Queue (ambiguous links, owners, reasons)
  |-- Settings (model provider, privacy, retention; later)
```

### Timeline card contract

Each event card shows:

- event type and effective meeting date;
- speaker/owner (unknown allowed);
- old and new values when a property changes;
- reason state: explicitly cited, suggested/unconfirmed, or unknown;
- evidence link `meeting_id:segment_id` plus timestamp/line range;
- reviewer status and any user correction history.

## Non-goals for v0.1

- Live Teams/Zoom/Meet bot that automatically joins or records calls.
- Automatic speaker diarization from unknown audio.
- Sending messages, creating external tasks, or modifying third-party systems.
- "Employee productivity" scores or blame attribution.
- Universal document/knowledge-base RAG, a vector DB, or a graph database.
- Autonomous multi-agent teams for the sake of using multiple agent labels.
- Predicting real-world causes or claiming to know people's private motives.

## Minimal design principles

1. **Reliability > autonomous behaviour.** An uncertain match goes to review.
2. **Reviewable > impressive sounding.** Show raw transcript sources alongside extracted interpretation.
3. **Longitudinal > isolated.** Queries span several meetings by default when necessary.
4. **Small vertical slices > infrastructure.** Make one full timeline work before adding audio and cloud.
5. **Accessible:** preserve original language; allow English, Spanish, or Catalan transcripts as input later, but evaluate those separately.

## Unresolved product questions (don't block the first sprint)

- How should users identify participants across meetings with ambiguous names?
- Should all commitments require human approval before they become "accepted"? Default yes for MVP.
- What is the policy for canceled/merged tasks and merged topics?
- Which export formats (Markdown/JSON/CSV) are useful after history works?
- What access-control and deletion policies would a multi-user edition need?
