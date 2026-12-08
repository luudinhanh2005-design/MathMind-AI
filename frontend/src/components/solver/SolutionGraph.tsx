import { useMemo, useRef } from "react";
import { GraphCanvas } from "../studio/graph/GraphCanvas";
import {
  DEFAULT_GRAPH_SETTINGS,
  GRAPH_COLORS,
  type GraphExpression,
  type GraphSettings,
} from "../../types/studio";
import type { SolutionGraph as SolutionGraphData } from "../../types/solution";

interface Props {
  graph: SolutionGraphData;
}

/** Đồ thị của lời giải dùng lại GraphCanvas (mafs) của Studio. */
export function SolutionGraph({ graph }: Props) {
  const canvasRef = useRef<HTMLDivElement | null>(null);
  const expressions = useMemo<GraphExpression[]>(
    () => [
      {
        id: "solution-graph",
        kind: "explicit",
        expression: graph.expression,
        xExpression: "cos(t)",
        yExpression: "sin(t)",
        tMin: 0,
        tMax: Math.PI * 2,
        thetaMin: 0,
        thetaMax: Math.PI * 2,
        domainMin: "",
        domainMax: "",
        inequality: ">=",
        color: GRAPH_COLORS[0],
        visible: true,
        weight: 1,
      },
    ],
    [graph.expression]
  );
  const settings: GraphSettings = DEFAULT_GRAPH_SETTINGS;

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800">
      <div className="flex items-center justify-between border-b border-slate-100 px-3 py-2 dark:border-slate-700">
        <span className="text-xs font-medium text-slate-600 dark:text-slate-300">
          Đồ thị hàm số
        </span>
        <code className="text-xs text-slate-500 dark:text-slate-400">
          y = {graph.expression}
        </code>
      </div>
      <div className="h-[360px] w-full" ref={canvasRef}>
        <GraphCanvas
          expressions={expressions}
          parameters={{}}
          settings={settings}
          selectedId="solution-graph"
          onRangeChange={() => undefined}
          canvasRef={canvasRef}
          points={graph.points}
          height={360}
        />
      </div>
      {graph.points.length > 0 ? (
        <ul className="flex flex-wrap gap-2 border-t border-slate-100 px-3 py-2 text-[11px] text-slate-500 dark:border-slate-700 dark:text-slate-400">
          {graph.points.slice(0, 6).map((point) => (
            <li key={`${point.label}-${point.x}-${point.y}`}>
              {point.label}: ({point.x}; {point.y})
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
