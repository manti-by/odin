import { RelayBreakdownGrid } from "@/components/relay/RelayBreakdownGrid";
import { usePollingData } from "@/hooks/usePollingData";
import type { RelayType } from "@/lib/api/relays";
import { relaysApi } from "@/lib/api/relays";

const TYPE_ORDER: RelayType[] = ["PUMP", "SERVO", "VALVE"];

const TYPE_TITLES: Record<RelayType, string> = {
  PUMP: "Pumps",
  SERVO: "Servos",
  VALVE: "Valves",
};

export function RelayBreakdownPage() {
  const { data, loading, error } = usePollingData(() => relaysApi.breakdown(), "Failed to load relay breakdown");
  const relays = data?.relays ?? [];
  const timestamps = data?.timestamps ?? [];
  const interval = data?.interval ?? 0;

  return (
    <section>
      <h2>Relays</h2>

      {loading && data === null && <p className="tile__loading">Loading...</p>}
      {error && data === null && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!loading && data !== null && relays.length === 0 && <p className="tile__empty">No Data</p>}

      {data !== null && relays.length > 0 && (
        <>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <div className="relay-breakdown">
            {TYPE_ORDER.map((type) => {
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
        </>
      )}
    </section>
  );
}
