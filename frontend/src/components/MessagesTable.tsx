import { useMemo, useState } from "react";
import { filterByLevel, formatTime, levelsPresent } from "../lib";
import type { LogMessage } from "../types";

interface Props {
  messages: LogMessage[];
  onSelect?: (m: LogMessage) => void;
}

export default function MessagesTable({ messages, onSelect }: Props) {
  const [level, setLevel] = useState("ALL");
  const levels = useMemo(() => levelsPresent(messages), [messages]);
  const rows = useMemo(() => filterByLevel(messages, level), [messages, level]);

  return (
    <section>
      <h2>Log messages</h2>
      {messages.length === 0 ? (
        <p className="note">No log messages in this flight.</p>
      ) : (
        <>
          <label>
            Level{" "}
            <select value={level} onChange={(e) => setLevel(e.target.value)}>
              <option value="ALL">All ({messages.length})</option>
              {levels.map((l) => (
                <option key={l} value={l}>
                  {l}
                </option>
              ))}
            </select>
          </label>
          <table className="messages">
            <thead>
              <tr>
                <th>Time</th>
                <th>Level</th>
                <th>Text</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((m, i) => (
                <tr
                  key={i}
                  className={onSelect ? "clickable" : undefined}
                  onClick={onSelect ? () => onSelect(m) : undefined}
                >
                  <td>{formatTime(m.t_s)}</td>
                  <td>{m.level}</td>
                  <td>{m.text}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}
