import { formatTime, statusColour } from "../lib";
import type { HealthCheck } from "../types";

interface Props {
  checks: HealthCheck[];
  /** Called with the event's start time when its timestamp is clicked. */
  onJump: (t: number) => void;
}

export default function HealthPanel({ checks, onJump }: Props) {
  if (checks.length === 0) return null;
  return (
    <section>
      <h2>Health checks</h2>
      <ul className="health">
        {checks.map((c) => {
          const colours = statusColour(c.status);
          return (
            <li key={c.id}>
              <div className="health-row">
                <span className="badge" style={{ background: colours.bg, color: colours.fg }}>
                  {c.status}
                </span>
                <strong>{c.name}</strong>
                <span className="health-summary">{c.summary}</span>
              </div>
              {c.events.length > 0 && (
                <ul className="events">
                  {c.events.map((e, i) => (
                    <li key={i}>
                      <button type="button" className="link" onClick={() => onJump(e.t_start_s)}>
                        {formatTime(e.t_start_s)}
                        {e.t_end_s - e.t_start_s >= 0.05 ? ` – ${formatTime(e.t_end_s)}` : ""}
                      </button>{" "}
                      {e.message}
                    </li>
                  ))}
                </ul>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
