import type { RelayBreakdownRelay } from "@/lib/api/relays";
import { Fragment } from "react";

interface RelayBreakdownGridProps {
  relay: RelayBreakdownRelay;
  timestamps: string[];
  interval: number;
}

interface BreakdownCell {
  start: Date;
  end: Date;
  state: string | null;
  mode: string | null;
}

interface BreakdownRow {
  key: string;
  label: string;
  offset: number;
  cells: BreakdownCell[];
}

function pad(value: number): string {
  return String(value).padStart(2, "0");
}

function formatClock(date: Date): string {
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function buildRows(relay: RelayBreakdownRelay, timestamps: string[], interval: number): BreakdownRow[] {
  const rows = new Map<string, BreakdownRow>();
  const intervalMs = interval * 1000;

  for (const [index, timestamp] of timestamps.entries()) {
    const start = new Date(timestamp);
    const hour = start.getHours();
    const key = `${start.getFullYear()}-${start.getMonth()}-${start.getDate()}-${hour}`;
    let row = rows.get(key);
    if (!row) {
      row = { key, label: `${pad(hour)}:00`, offset: Math.floor(start.getMinutes() / 5), cells: [] };
      rows.set(key, row);
    }
    row.cells.push({
      start,
      end: new Date(start.getTime() + intervalMs),
      state: relay.states[index] ?? null,
      mode: relay.modes[index] ?? null,
    });
  }

  return [...rows.values()];
}

function cellClassName(state: string | null): string {
  switch (state) {
    case "ON":
      return "relay-breakdown__cell relay-breakdown__cell--on";
    case "OFF":
      return "relay-breakdown__cell relay-breakdown__cell--off";
    default:
      return "relay-breakdown__cell relay-breakdown__cell--unknown";
  }
}

function cellTitle(cell: BreakdownCell): string {
  const range = `${formatClock(cell.start)}–${formatClock(cell.end)}`;
  const state = cell.state ?? "unknown";
  return cell.mode ? `${range} · ${state} · ${cell.mode}` : `${range} · ${state}`;
}

export function RelayBreakdownGrid({ relay, timestamps, interval }: RelayBreakdownGridProps) {
  const rows = buildRows(relay, timestamps, interval);

  return (
    <div className="relay-breakdown__grid" data-relay-id={relay.relay_id}>
      {rows.map((row) => (
        <Fragment key={row.key}>
          <span className="relay-breakdown__hour">{row.label}</span>
          {row.cells.map((cell, cellIndex) => (
            <span
              key={cell.start.toISOString()}
              className={cellClassName(cell.state)}
              title={cellTitle(cell)}
              data-state={cell.state ?? ""}
              style={cellIndex === 0 && row.offset > 0 ? { gridColumnStart: row.offset + 2 } : undefined}
            />
          ))}
        </Fragment>
      ))}
    </div>
  );
}
