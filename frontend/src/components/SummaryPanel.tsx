import { countWarningsAndErrors, formatTime } from "../lib";
import type { AnalysisResult } from "../types";

export default function SummaryPanel({ result }: { result: AnalysisResult }) {
  const s = result.summary;
  const { warnings, errors } = countWarningsAndErrors(result.messages);
  const rows: [string, string][] = [
    ["File", s.filename],
    ["Vehicle", s.vehicle_name],
    ["Firmware", s.firmware_version],
    ["Hardware", s.hardware],
    ["Duration", formatTime(s.duration_s)],
    ["Start (UTC)", s.start_time_utc ? new Date(s.start_time_utc).toUTCString() : "unknown"],
    ["Log messages", `${warnings} warning${warnings === 1 ? "" : "s"}, ${errors} error${errors === 1 ? "" : "s"}`],
  ];
  return (
    <section>
      <h2>Summary</h2>
      <dl className="summary">
        {rows.map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
