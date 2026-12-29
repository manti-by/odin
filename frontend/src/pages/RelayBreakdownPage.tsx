import { RelayBreakdownGrid } from "@/components/relay/RelayBreakdownGrid";
import { usePollingData } from "@/hooks/usePollingData";
import type { RelayBreakdown, RelayType } from "@/lib/api/relays";
import { relaysApi } from "@/lib/api/relays";
import type { DashboardSensor } from "@/lib/api/sensors-dashboard";
import { sensorsDashboardApi } from "@/lib/api/sensors-dashboard";
import { useCallback, useState } from "react";

const TYPE_ORDER: RelayType[] = ["PUMP", "SERVO", "VALVE"];

const TYPE_TITLES: Record<RelayType, string> = {
  PUMP: "Pumps",
  SERVO: "Servos",
  VALVE: "Valves",
};

const TYPE_FILTER_LABELS: Record<RelayType, string> = {
  PUMP: "Pump",
  SERVO: "Servo",
  VALVE: "Valve",
};

function alignedBreakdownWindow(): { start: string; end: string } {
  const end = new Date();
  end.setMinutes(0, 0, 0);
  const start = new Date(end.getTime() - 24 * 60 * 60 * 1000);
  return { start: start.toISOString(), end: end.toISOString() };
}

interface RelayBreakdownData {
  breakdown: RelayBreakdown;
  sensors: DashboardSensor[];
}

async function fetchRelayBreakdown(): Promise<RelayBreakdownData> {
  const [breakdown, esp8266, ds18b20] = await Promise.all([
    relaysApi.breakdown(alignedBreakdownWindow()),
    sensorsDashboardApi.getEsp8266(),
    sensorsDashboardApi.getDs18b20(),
  ]);
  return { breakdown, sensors: [...esp8266.sensors, ...ds18b20.sensors] };
}

export function RelayBreakdownPage() {
  const [selectedTypes, setSelectedTypes] = useState<RelayType[]>(["SERVO"]);
  const { data, loading, error } = usePollingData(fetchRelayBreakdown, "Failed to load relay breakdown");
  const timestamps = data?.breakdown.timestamps ?? [];
  const interval = data?.breakdown.interval ?? 0;

  const sensorOrder = new Map<string, number>();
  for (const [index, sensor] of (data?.sensors ?? []).entries()) {
    if (sensor.relay && !sensorOrder.has(sensor.relay.relay_id)) {
      sensorOrder.set(sensor.relay.relay_id, index);
    }
  }
  const relays = (data?.breakdown.relays ?? [])
    .filter((relay) => sensorOrder.has(relay.relay_id))
    .sort((a, b) => (sensorOrder.get(a.relay_id) ?? 0) - (sensorOrder.get(b.relay_id) ?? 0));

  const toggleType = useCallback((type: RelayType) => {
    setSelectedTypes((current) =>
      current.includes(type) ? current.filter((item) => item !== type) : [...current, type],
    );
  }, []);

  return (
    <section>
      <h2>Relays</h2>

      <fieldset className="relay-filter">
        <legend className="relay-filter__legend">Relay type</legend>
        {TYPE_ORDER.map((type) => (
          <label className="relay-filter__option" key={type}>
            <input
              type="checkbox"
              checked={selectedTypes.includes(type)}
              onChange={() => toggleType(type)}
              value={type}
            />
            <span>{TYPE_FILTER_LABELS[type]}</span>
          </label>
        ))}
      </fieldset>

      <div className="relay-legend" aria-label="Relay state colors">
        <span className="relay-legend__item">
          <span className="relay-legend__swatch relay-legend__swatch--red" />
          Off (On for pumps)
        </span>
        <span className="relay-legend__item">
          <span className="relay-legend__swatch relay-legend__swatch--navy" />
          On (Off for pumps)
        </span>
        <span className="relay-legend__item">
          <span className="relay-legend__swatch relay-legend__swatch--cycle" />
          Cycle
        </span>
        <span className="relay-legend__item">
          <span className="relay-legend__swatch relay-legend__swatch--antifreeze" />
          Antifreeze
        </span>
      </div>

      {loading && data === null && <p className="tile__loading">Loading...</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!loading && data !== null && relays.length === 0 && <p className="tile__empty">No Data</p>}
      {data !== null && relays.length > 0 && selectedTypes.length === 0 && (
        <p className="tile__empty">Select at least one relay type</p>
      )}

      {data !== null && relays.length > 0 && selectedTypes.length > 0 && (
        <div className="relay-breakdown">
          {TYPE_ORDER.filter((type) => selectedTypes.includes(type)).map((type) => {
            const group = relays.filter((relay) => relay.type === type);
            if (group.length === 0) {
              return null;
            }
            return (
              <section className="relay-breakdown__group" key={type} data-relay-type={type}>
                <h3>{TYPE_TITLES[type]}</h3>
                {group.map((relay) => (
                  <article className="relay-breakdown__relay" key={relay.relay_id}>
                    <h4 className="relay-breakdown__name">{relay.name}</h4>
                    <RelayBreakdownGrid relay={relay} timestamps={timestamps} interval={interval} />
                  </article>
                ))}
              </section>
            );
          })}
        </div>
      )}
    </section>
  );
}
