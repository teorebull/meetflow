import { useMemo, useState } from "react";

import type { ActivityGraphItem, ActivityGraphResponse } from "./types";

type ActivityGraphProps = {
  graph: ActivityGraphResponse;
  onEvidenceSelect?: (segmentId: string) => void;
};

type ActivitySelection = {
  items: ActivityGraphItem[];
  meetingId: string;
  personId: string;
};

const LABEL_WIDTH = 132;
const COLUMN_WIDTH = 152;
const HEADER_HEIGHT = 62;
const ROW_HEIGHT = 58;

function formatMeetingDate(value: string): string {
  return new Date(value).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
  });
}

const EVENT_GLYPHS: Record<string, string> = {
  commitment: "◆",
  created: "＋",
  decision: "◇",
  due_date_changed: "↗",
  blocker: "!",
  blocked: "!",
  dependency: "⇄",
  dependency_cleared: "✓",
  status_changed: "↻",
};

export function ActivityGraph({ graph, onEvidenceSelect }: ActivityGraphProps) {
  const [typeFilter, setTypeFilter] = useState("all");
  const [reviewFilter, setReviewFilter] = useState("all");
  const [personFilter, setPersonFilter] = useState("all");
  const [dateFilter, setDateFilter] = useState("all");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");
  const [hoveredSelection, setHoveredSelection] = useState<ActivitySelection | null>(null);
  const [selectedSelection, setSelectedSelection] = useState<ActivitySelection | null>(null);
  const visibleMeetings = useMemo(() => {
    if (dateFilter === "all" && !customStart && !customEnd) return graph.meetings;
    const latest = graph.meetings.at(-1)?.started_at ?? new Date().toISOString();
    const latestMs = new Date(latest).getTime();
    const minimumMs = dateFilter === "last_7"
      ? latestMs - 7 * 24 * 60 * 60 * 1000
      : dateFilter === "last_30"
        ? latestMs - 30 * 24 * 60 * 60 * 1000
        : Number.NEGATIVE_INFINITY;
    return graph.meetings.filter((meeting) => {
      const time = new Date(meeting.started_at).getTime();
      const date = meeting.started_at.slice(0, 10);
      return (
        time >= minimumMs &&
        (!customStart || date >= customStart) &&
        (!customEnd || date <= customEnd)
      );
    });
  }, [customEnd, customStart, dateFilter, graph.meetings]);
  const visibleMeetingIds = new Set(visibleMeetings.map((meeting) => meeting.id));
  const width = LABEL_WIDTH + Math.max(visibleMeetings.length, 1) * COLUMN_WIDTH;
  const height = HEADER_HEIGHT + Math.max(graph.people.length, 1) * ROW_HEIGHT;
  const peopleById = new Map(graph.people.map((person) => [person.id, person]));
  const meetingsById = new Map(graph.meetings.map((meeting) => [meeting.id, meeting]));
  const types = useMemo(
    () => Array.from(new Set(graph.cells.flatMap((cell) => cell.items.map((item) => item.statement_type)))).sort(),
    [graph.cells],
  );
  const cells = useMemo(() => {
    const filtered = new Map<string, typeof graph.cells[number]>();
    for (const cell of graph.cells) {
      if (!visibleMeetingIds.has(cell.meeting_id)) continue;
      if (personFilter !== "all" && cell.person_id !== personFilter) continue;
      const items = cell.items.filter((item) => {
        const typeMatches = typeFilter === "all" || item.statement_type === typeFilter;
        const reviewMatches =
          reviewFilter === "all" || item.review_state === reviewFilter;
        return typeMatches && reviewMatches;
      });
      if (items.length > 0) {
        filtered.set(`${cell.meeting_id}:${cell.person_id}`, {
          ...cell,
          count: items.length,
          items,
        });
      }
    }
    return filtered;
  }, [graph.cells, personFilter, reviewFilter, typeFilter, visibleMeetings]);

  if (graph.meetings.length === 0 || graph.people.length === 0) {
    return <p className="empty-state">No relevant meeting activity yet.</p>;
  }

  return (
    <div className="activity-graph-wrap">
      <div className="activity-graph-controls" aria-label="Activity graph filters">
        <label>
          Date range
          <select value={dateFilter} onChange={(event) => setDateFilter(event.target.value)}>
            <option value="all">All meetings</option>
            <option value="last_7">Last 7 days</option>
            <option value="last_30">Last 30 days</option>
            <option value="custom">Custom range</option>
          </select>
        </label>
        {(dateFilter === "custom" || customStart || customEnd) && (
          <>
            <label>
              From
              <input type="date" value={customStart} onChange={(event) => setCustomStart(event.target.value)} />
            </label>
            <label>
              To
              <input type="date" value={customEnd} onChange={(event) => setCustomEnd(event.target.value)} />
            </label>
          </>
        )}
        <label>
          Person
          <select value={personFilter} onChange={(event) => setPersonFilter(event.target.value)}>
            <option value="all">Everyone</option>
            {graph.people.map((person) => (
              <option key={person.id} value={person.id}>{person.name}</option>
            ))}
          </select>
        </label>
        <label>
          Type
          <select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)}>
            <option value="all">All activity</option>
            {types.map((type) => (
              <option key={type} value={type}>{type.replaceAll("_", " ")}</option>
            ))}
          </select>
        </label>
        <label>
          Review state
          <select value={reviewFilter} onChange={(event) => setReviewFilter(event.target.value)}>
            <option value="all">All states</option>
            <option value="accepted">Accepted</option>
            <option value="proposed">Proposed</option>
            <option value="needs_review">Needs review</option>
          </select>
        </label>
      </div>
      <div className="activity-graph-scroll" role="region" aria-label="Meeting activity graph">
      <svg
        aria-labelledby="activity-graph-title"
        className="activity-graph"
        height={height}
        role="img"
        viewBox={`0 0 ${width} ${height}`}
        width={width}
      >
        <title id="activity-graph-title">
          Relevant statements by person and meeting
        </title>
        <line
          className="activity-graph-axis"
          x1={LABEL_WIDTH}
          x2={width}
          y1={HEADER_HEIGHT - 1}
          y2={HEADER_HEIGHT - 1}
        />
        {visibleMeetings.map((meeting, meetingIndex) => {
          const x = LABEL_WIDTH + meetingIndex * COLUMN_WIDTH + COLUMN_WIDTH / 2;
          return (
            <g key={meeting.id}>
              <line
                className="activity-graph-guide"
                x1={x}
                x2={x}
                y1={HEADER_HEIGHT}
                y2={height}
              />
              <text className="activity-graph-date" textAnchor="middle" x={x} y={22}>
                {formatMeetingDate(meeting.started_at)}
              </text>
              <text className="activity-graph-meeting" textAnchor="middle" x={x} y={43}>
                {meeting.title}
              </text>
            </g>
          );
        })}
        {graph.people.map((person, personIndex) => {
          const y = HEADER_HEIGHT + personIndex * ROW_HEIGHT + ROW_HEIGHT / 2;
          return (
            <g key={person.id}>
              <line
                className="activity-graph-row"
                x1={0}
                x2={width}
                y1={y}
                y2={y}
              />
              <circle cx={18} cy={y - 4} fill={person.color} r={5} />
              <text className="activity-graph-person" x={30} y={y + 2}>
                {person.name}
              </text>
              {visibleMeetings.map((meeting, meetingIndex) => {
                const cell = cells.get(`${meeting.id}:${person.id}`);
                if (!cell) return null;
                const x = LABEL_WIDTH + meetingIndex * COLUMN_WIDTH + COLUMN_WIDTH / 2;
                const label = `${person.name}: ${cell.count} relevant statement${cell.count === 1 ? "" : "s"} in ${meetingsById.get(meeting.id)?.title ?? meeting.id}`;
                const selection = {
                  items: cell.items,
                  meetingId: meeting.id,
                  personId: person.id,
                } satisfies ActivitySelection;
                return (
                  <g
                    aria-label={label}
                    className="activity-graph-dot"
                    key={`${meeting.id}:${person.id}`}
                    role="img"
                    tabIndex={0}
                    onClick={() => setSelectedSelection(selection)}
                    onFocus={() => setHoveredSelection(selection)}
                    onMouseEnter={() => setHoveredSelection(selection)}
                  >
                    <title>{label}</title>
                    <circle
                      className={cell.items.every((item) => item.review_state === "accepted") ? "" : "activity-graph-dot-review"}
                      cx={x}
                      cy={y}
                      fill={person.color}
                      r={cell.count > 1 ? 17 : 10}
                    />
                    {cell.count > 1 && (
                      <text className="activity-graph-count" textAnchor="middle" x={x} y={y + 4}>
                        {cell.count}
                      </text>
                    )}
                  </g>
                );
              })}
            </g>
          );
        })}
      </svg>
      </div>
      {(hoveredSelection || selectedSelection) && (
        <ActivityItemCard
          items={(selectedSelection ?? hoveredSelection)!.items}
          meeting={meetingsById.get((selectedSelection ?? hoveredSelection)!.meetingId)}
          person={peopleById.get((selectedSelection ?? hoveredSelection)!.personId)}
          pinned={selectedSelection !== null}
          onClose={() => setSelectedSelection(null)}
          onEvidenceSelect={onEvidenceSelect}
        />
      )}
      <div className="activity-graph-legend" aria-label="Graph legend">
        <strong>People</strong>
        {graph.people.map((person) => (
          <span key={person.id}>
            <i aria-hidden="true" style={{ backgroundColor: person.color }} />
            {person.name}
          </span>
        ))}
        <strong>Meaning</strong>
        <span><i className="activity-graph-legend-symbol">◆</i> Commitment</span>
        <span><i className="activity-graph-legend-symbol">◇</i> Decision</span>
        <span><i className="activity-graph-legend-symbol">!</i> Blocker/dependency</span>
        <span><i className="activity-graph-legend-symbol">↗</i> Change</span>
        <span><i className="activity-graph-legend-outline" /> Proposed/review</span>
      </div>
    </div>
  );
}

type ActivityItemCardProps = {
  items: ActivityGraphItem[];
  meeting: ActivityGraphResponse["meetings"][number] | undefined;
  person: ActivityGraphResponse["people"][number] | undefined;
  pinned: boolean;
  onClose: () => void;
  onEvidenceSelect?: (segmentId: string) => void;
};

function ActivityItemCard({
  items,
  meeting,
  person,
  pinned,
  onClose,
  onEvidenceSelect,
}: ActivityItemCardProps) {
  return (
    <article className={`activity-item-card${pinned ? " pinned" : ""}`} aria-live="polite">
      <div className="activity-item-card-heading">
        <div>
          <p className="eyebrow">{person?.name ?? "Unknown speaker"} · {meeting?.title ?? "Meeting"}</p>
          <h3>{items.length} relevant statement{items.length === 1 ? "" : "s"}</h3>
        </div>
        {pinned && <button type="button" onClick={onClose}>Close</button>}
      </div>
      {items.map((item) => (
        <div className="activity-item-detail" key={item.id}>
                <strong><span className="activity-type-glyph" aria-hidden="true">{EVENT_GLYPHS[item.statement_type] ?? "•"}</span> {item.title}</strong>
          <p>{item.detail}</p>
          {item.topic_label && <p className="metadata">Topic: {item.topic_label}</p>}
          <p className="metadata">
            {item.review_state.replaceAll("_", " ")} · reason: {item.reason_status.replaceAll("_", " ")}
          </p>
          {item.reason_text && <p className="metadata">{item.reason_text}</p>}
          <div className="activity-item-evidence">
            <strong>Evidence</strong>
            {item.evidence.map((evidence) => (
              <blockquote key={evidence.id}>
                <span className="segment-id">{evidence.segment_id}</span>
                <button
                  className="activity-evidence-link"
                  type="button"
                  onClick={() => onEvidenceSelect?.(evidence.segment_id)}
                >
                  <span className="segment-id">{evidence.segment_id}</span>
                  “{evidence.quoted_span ?? evidence.raw_text}”
                </button>
              </blockquote>
            ))}
          </div>
        </div>
      ))}
    </article>
  );
}
