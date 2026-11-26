import { useEffect, useState } from "react";
import { getHealth } from "./api";

export default function App() {
  const [status, setStatus] = useState("checking backend…");

  useEffect(() => {
    getHealth()
      .then((h) => setStatus(`backend ${h.status} (v${h.version})`))
      .catch(() => setStatus("backend unreachable"));
  }, []);

  return (
    <main style={{ fontFamily: "system-ui", padding: 24 }}>
      <h1>Postflight</h1>
      <p>{status}</p>
    </main>
  );
}
