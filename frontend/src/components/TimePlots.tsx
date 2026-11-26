import { memo, useMemo } from "react";
import { isError, isWarning } from "../lib";
import type { LogMessage, Num, SeriesGroup } from "../types";
import type { XRange } from "../lib";
import PlotPanel from "./PlotPanel";

const BLUE = "#2563eb";
const AMBER = "#d97706";
const PURPLE = "#7c3aed";

function line(name: string, x: number[], y: Num[], color: string, dash?: string, yaxis?: string) {
  return {
    type: "scatter",
    mode: "lines",
    name,
    x,
    y,
    yaxis,
    line: { color, width: 1.5, dash },
    connectgaps: false,
  };
}

interface Props {
  series: SeriesGroup;
  messages: LogMessage[];
  /** Current x-range, or null for the whole log. */
  xRange: XRange | null;
  duration: number;
  onXRange: (range: XRange | null) => void;
  onHover: (t: number) => void;
}

function TimePlotsInner({ series, messages, xRange, duration, onXRange, onHover }: Props) {
  const range: XRange = xRange ?? [0, Math.max(duration, 1)];
  const { attitude: a, altitude: alt, battery: b } = series;

  const attitudeData = useMemo(() => {
    const traces = [
      line("roll", a.t_s, a.roll, BLUE),
      line("pitch", a.t_s, a.pitch, AMBER),
      line("yaw", a.t_s, a.yaw, PURPLE),
    ];
    if (a.roll_sp.length) {
      traces.push(
        line("roll target", a.t_s, a.roll_sp, BLUE, "dash"),
        line("pitch target", a.t_s, a.pitch_sp, AMBER, "dash"),
        line("yaw target", a.t_s, a.yaw_sp, PURPLE, "dash"),
      );
    }
    return traces;
  }, [a]);

  const altitudeData = useMemo(() => [line("altitude", alt.t_s, alt.alt_m, BLUE)], [alt]);

  const batteryData = useMemo(
    () => [
      line("voltage (V)", b.t_s, b.voltage_v, BLUE),
      line("current (A)", b.t_s, b.current_a, AMBER, undefined, "y2"),
    ],
    [b],
  );

  const flagged = useMemo(() => messages.filter((m) => isWarning(m.level) || isError(m.level)), [messages]);
  const levels = useMemo(() => {
    const present = new Set(flagged.map((m) => m.level.toUpperCase()));
    // category axis draws the first entry at the bottom, so list least severe first
    return ["WARNING", "ERROR", "CRITICAL", "ALERT", "EMERGENCY"].filter((l) => present.has(l));
  }, [flagged]);
  const messageData = useMemo(
    () => [
      {
        type: "scatter",
        mode: "markers",
        name: "warnings / errors",
        x: flagged.map((m) => m.t_s),
        y: flagged.map((m) => m.level.toUpperCase()),
        text: flagged.map((m) => m.text),
        hovertemplate: "%{y}: %{text}<extra></extra>",
        marker: { color: BLUE, size: 10, symbol: "diamond" },
      },
    ],
    [flagged],
  );

  const common = { xRange: range, onXRange, onHover };
  return (
    <section id="plots">
      <h2>Plots</h2>
      <PlotPanel
        {...common}
        title="Attitude (deg)"
        available={a.available}
        unavailableNote="Attitude: not in this log."
        data={attitudeData}
        yTitle="deg"
      />
      <PlotPanel
        {...common}
        title="Altitude"
        available={alt.available}
        unavailableNote="Altitude: not in this log."
        data={altitudeData}
        yTitle="m"
      />
      <PlotPanel
        {...common}
        title="Battery"
        available={b.available}
        unavailableNote="Battery: not in this log."
        data={batteryData}
        yTitle="V"
        y2Title="A"
      />
      <PlotPanel
        {...common}
        title="Warnings and errors"
        available={flagged.length > 0}
        unavailableNote="No warnings or errors in this log."
        data={messageData}
        yTitle=""
        yCategories={levels}
        height={140}
      />
    </section>
  );
}

export default memo(TimePlotsInner);
