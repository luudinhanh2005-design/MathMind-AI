import { BarChart3, CheckCircle2 } from "lucide-react";
import { MathText } from "../MathExpr";
import { SolutionGraph } from "./SolutionGraph";
import type { SolutionGraph as SolutionGraphData } from "../../types/solution";

interface Props {
  conclusion: string;
  graph?: SolutionGraphData | null;
  graphOpen?: boolean;
  onToggleGraph?: () => void;
}

function graphLabel(expression: string): string {
  if (/x\s*\^\s*2|x\*\*2|\^2/.test(expression)) return "Vẽ đồ thị parabol";
  return "Vẽ đồ thị";
}

export function ConclusionCard({
  conclusion,
  graph = null,
  graphOpen = false,
  onToggleGraph,
}: Props) {
  if (!conclusion.trim() && !graph) return null;
  return (
    <div className="space-y-3">
      <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 dark:border-emerald-800 dark:bg-emerald-900/20">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-emerald-700 dark:text-emerald-300">
            <CheckCircle2 className="h-4 w-4" />
            Kết luận tập nghiệm
          </div>
          {graph && onToggleGraph ? (
            <button
              type="button"
              onClick={onToggleGraph}
              aria-expanded={graphOpen}
              className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-300 bg-white px-3 py-1.5 text-xs font-medium text-emerald-700 hover:bg-emerald-50 dark:border-emerald-700 dark:bg-transparent dark:text-emerald-300"
            >
              <BarChart3 className="h-3.5 w-3.5" />
              {graphOpen ? "Ẩn đồ thị" : graphLabel(graph.expression)}
            </button>
          ) : null}
        </div>
        {conclusion.trim() ? (
          <div className="mt-2 text-sm leading-relaxed text-emerald-900 dark:text-emerald-100">
            <MathText text={conclusion} />
          </div>
        ) : null}
      </div>
      {graph && graphOpen ? <SolutionGraph graph={graph} /> : null}
    </div>
  );
}
