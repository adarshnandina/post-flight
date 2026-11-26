import createPlotlyComponent from "react-plotly.js/factory";
import Plotly from "plotly.js-basic-dist-min";
import { memo } from "react";
import { parseRelayout, type XRange } from "../lib";

const Plot = createPlotlyComponent(Plotly);

interface Props {
  title: string;
  available: boolean;
  /** Shown instead of the chart when `available` is false. */
  unavailableNote?: string;
  data: unknown[];
  yTitle: string;
  y2Title?: string;
  /** Categorical y values (used by the message strip). */
  yCategories?: string[];
  xRange: XRange;
  height?: number;
  /** Called with a new range, or null when the user resets zoom (double-click). */
  onXRange: (range: XRange | null) => void;
  onHover: (t: number) => void;
}

function PlotPanelInner(props: Props) {
  const { title, available, unavailableNote, data, yTitle, y2Title, yCategories, xRange } = props;
  return (
    <div className="plot-panel">
      <h3>{title}</h3>
      {!available ? (
        <p className="note">{unavailableNote ?? "Not in this log."}</p>
      ) : (
        <Plot
          data={data}
          layout={{
            autosize: true,
            height: props.height ?? 220,
            margin: { l: 64, r: 64, t: 8, b: 36 },
            hovermode: "x",
            dragmode: "zoom",
            showlegend: true,
            legend: { orientation: "h", y: 1.18 },
            // Copy: Plotly mutates the range array it is given, which would silently edit our React state.
            xaxis: { range: [xRange[0], xRange[1]], autorange: false, title: { text: "time (s)" } },
            yaxis: {
              title: { text: yTitle },
              fixedrange: true,
              ...(yCategories ? { type: "category", categoryarray: yCategories } : {}),
            },
            ...(y2Title
              ? { yaxis2: { title: { text: y2Title }, overlaying: "y", side: "right", fixedrange: true } }
              : {}),
          }}
          config={{ displaylogo: false, responsive: true }}
          useResizeHandler
          style={{ width: "100%" }}
          onRelayout={(e: Record<string, unknown>) => {
            const r = parseRelayout(e);
            if (r !== undefined) props.onXRange(r);
          }}
          onHover={(e: { points?: { x?: unknown }[] }) => {
            const x = e.points?.[0]?.x;
            if (typeof x === "number") props.onHover(x);
          }}
        />
      )}
    </div>
  );
}

export default memo(PlotPanelInner);
