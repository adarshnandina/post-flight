import { useCallback, useState } from "react";
import { analyzeLog, loadSample } from "./api";
import GpsMap from "./components/GpsMap";
import HealthPanel from "./components/HealthPanel";
import MessagesTable from "./components/MessagesTable";
import SummaryPanel from "./components/SummaryPanel";
import TimePlots from "./components/TimePlots";
import Upload from "./components/Upload";
import { type XRange, zoomRange } from "./lib";
import type { AnalysisResult } from "./types";
import "./App.css";

export default function App() {
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Shared by every plot. null means "whole log".
  const [xRange, setXRange] = useState<XRange | null>(null);
  const [cursorT, setCursorT] = useState<number | null>(null);

  const run = useCallback(async (load: () => Promise<AnalysisResult>) => {
    setBusy(true);
    setError(null);
    try {
      setResult(await load());
      setXRange(null);
      setCursorT(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }, []);

  const onFile = useCallback((file: File) => run(() => analyzeLog(file)), [run]);
  const onSample = useCallback(() => run(() => loadSample()), [run]);

  const duration = result?.summary.duration_s ?? 0;

  const onXRange = useCallback((r: XRange | null) => {
    setXRange((prev) => {
      if (r === null || prev === null) return r;
      return Math.abs(prev[0] - r[0]) < 1e-6 && Math.abs(prev[1] - r[1]) < 1e-6 ? prev : r;
    });
  }, []);

  const onHover = useCallback((t: number) => setCursorT(t), []);

  /** Zoom every plot to +-10 s around t and move the map marker there. */
  const jumpTo = useCallback(
    (t: number) => {
      setXRange(zoomRange(t, duration));
      setCursorT(t);
      document.getElementById("plots")?.scrollIntoView({ behavior: "smooth", block: "start" });
    },
    [duration],
  );

  return (
    <main>
      <h1>Postflight</h1>
      <Upload busy={busy} error={error} onFile={onFile} onSample={onSample} />
      {result && (
        <>
          <SummaryPanel result={result} />
          <HealthPanel checks={result.checks} onJump={jumpTo} />
          <div className="toolbar">
            <button type="button" onClick={() => setXRange(null)} disabled={xRange === null}>
              Reset zoom
            </button>
          </div>
          <TimePlots
            series={result.series}
            messages={result.messages}
            xRange={xRange}
            duration={duration}
            onXRange={onXRange}
            onHover={onHover}
          />
          <GpsMap gps={result.series.gps} cursorT={cursorT} />
          <MessagesTable messages={result.messages} onSelect={(m) => jumpTo(m.t_s)} />
        </>
      )}
    </main>
  );
}
