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
  repeated: boolean;
  offset: number;
  cells: BreakdownCell[];
}

function pad(value: number): string {
  return String(value).padStart(2, "0");
}

function formatClock(date: Date): string {
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function formatOffset(date: Date): string {
  const offset = -date.getTimezoneOffset();
  const sign = offset >= 0 ? "+" : "-";
  const absolute = Math.abs(offset);
  return `UTC${sign}${pad(Math.floor(absolute / 60))}:${pad(absolute % 60)}`;
}

function buildRows(relay: RelayBreakdownRelay, timestamps: string[], interval: number): BreakdownRow[] {
  const rows = new Map<string, BreakdownRow>();
  const intervalMs = interval * 1000;

  const hourOffsets = new Map<string, Set<number>>();
  for (const timestamp of timestamps) {
    const start = new Date(timestamp);
    const hourKey = `${start.getFullYear()}-${start.getMonth()}-${start.getDate()}-${start.getHours()}`;
    let offsets = hourOffsets.get(hourKey);
    if (!offsets) {
      offsets = new Set();
      hourOffsets.set(hourKey, offsets);
    }
    offsets.add(start.getTimezoneOffset());
  }

  for (const [index, timestamp] of timestamps.entries()) {
    const start = new Date(timestamp);
    const hour = start.getHours();
    const hourKey = `${start.getFullYear()}-${start.getMonth()}-${start.getDate()}-${hour}`;
    const key = `${hourKey}-${start.getTimezoneOffset()}`;
    let row = rows.get(key);
    if (!row) {
      const repeated = (hourOffsets.get(hourKey)?.size ?? 0) > 1;
      const label = repeated ? `${pad(hour)}:00 ${formatOffset(start)}` : `${pad(hour)}:00`;
      row = { key, label, repeated, offset: Math.floor(start.getMinutes() / 5), cells: [] };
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

function cellClassName(state: string | null, mode: string | null): string {
  switch (mode) {
    case "CYCLE":
      return "relay-breakdown__cell relay-breakdown__cell--cycle";
    case "ANTIFREEZE":
      return "relay-breakdown__cell relay-breakdown__cell--mode-antifreeze";
  }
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
    <div className="relay-breakdown__grid" data-relay-id={relay.relay_id} data-relay-type={relay.type}>
      {rows.map((row, rowIndex) => (
        <Fragment key={row.key}>
          <span className="relay-breakdown__hour">
            {row.repeated || rowIndex % 4 === 0 || rowIndex === rows.length - 1 ? row.label : ""}
          </span>
          {row.cells.map((cell, cellIndex) => (
            <span
              key={cell.start.toISOString()}
              className={cellClassName(cell.state, cell.mode)}
              title={cellTitle(cell)}
              data-state={cell.state ?? ""}
              data-mode={cell.mode ?? ""}
              style={cellIndex === 0 && row.offset > 0 ? { gridColumnStart: row.offset + 2 } : undefined}
            />
          ))}
        </Fragment>
      ))}
    </div>
  );
}
