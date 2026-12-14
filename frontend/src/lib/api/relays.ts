import { api } from "./client";

export type RelayType = "PUMP" | "SERVO" | "VALVE";
export type RelayTargetState = "ON" | "OFF";

export interface RelayPeriod {
  start_time: string;
  end_time: string;
  target_temp?: number | null;
  target_state?: RelayTargetState | null;
}

export interface RelaySchedule {
  periods: RelayPeriod[];
}

export interface RelayContext {
  schedule?: RelaySchedule;
  [key: string]: unknown;
}

export interface Relay {
  relay_id: string;
  name: string;
  type: RelayType;
  state: string | null;
  mode: string | null;
  context: RelayContext;
  target_state: string;
  created_at: string | null;
}

export interface RelayContextUpdate {
  context: {
    schedule?: RelaySchedule;
  };
}

export interface RelayBreakdownRelay {
  relay_id: string;
  name: string;
  type: RelayType;
  states: (string | null)[];
  modes: (string | null)[];
}

export interface RelayBreakdown {
  start: string;
  end: string;
  interval: number;
  timestamps: string[];
  relays: RelayBreakdownRelay[];
}

export interface RelayBreakdownQuery {
  relayId?: string;
  start?: string;
  end?: string;
}

function buildBreakdownSearch(params?: RelayBreakdownQuery): string {
  const search = new URLSearchParams();
  if (params?.relayId) {
    search.set("relay_id", params.relayId);
  }
  if (params?.start) {
    search.set("start", params.start);
  }
  if (params?.end) {
    search.set("end", params.end);
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export const MAX_SCHEDULE_PERIODS = 5;

export const relaysApi = {
  retrieve: (relayId: string) => api.get<Relay>(`relays/${encodeURIComponent(relayId)}/`),
  updateContext: (relayId: string, body: RelayContextUpdate) =>
    api.patch<unknown>(`relays/${encodeURIComponent(relayId)}/`, body),
  breakdown: (params?: RelayBreakdownQuery) =>
    api.get<RelayBreakdown>(`relays/breakdown/${buildBreakdownSearch(params)}`),
};
