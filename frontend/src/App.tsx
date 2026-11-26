import { useCallback, useState } from "react";
import { analyzeLog } from "./api";
import MessagesTable from "./components/MessagesTable";
import SummaryPanel from "./components/SummaryPanel";
import Upload from "./components/Upload";
import type { AnalysisResult } from "./types";
import "./App.css";

export default function App() {
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onFile = useCallback(async (file: File) => {
    setBusy(true);
    setError(null);
    try {
      setResult(await analyzeLog(file));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }, []);

  return (
    <main>
      <h1>Postflight</h1>
      <Upload busy={busy} error={error} onFile={onFile} />
      {result && (
        <>
          <SummaryPanel result={result} />
          <MessagesTable messages={result.messages} />
        </>
      )}
    </main>
  );
}
