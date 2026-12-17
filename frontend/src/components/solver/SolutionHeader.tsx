import { FilePlus2, Loader2, Sparkles, Wand2 } from "lucide-react";
import { Badge } from "../ui";
import { MathText } from "../MathExpr";
import type { SolverSolution } from "../../types/solution";

interface Props {
  solution: SolverSolution;
  question?: string;
  onSimilar: () => void;
  onNew?: () => void;
  similarLoading?: boolean;
}

function sourceBadge(source: string) {
  if (source === "sympy") {
    return <Badge variant="success">Tính bởi SymPy</Badge>;
  }
  if (source === "model") {
    return <Badge variant="warning">AI trình bày</Badge>;
  }
  if (source === "mixed") {
    return <Badge variant="info">SymPy + AI</Badge>;
  }
  return null;
}

export function SolutionHeader({
  solution,
  question = "",
  onSimilar,
  onNew,
  similarLoading = false,
}: Props) {
  const stepCount = solution.steps.length;
  return (
    <header className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-800">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1 rounded-full bg-primary-100 px-2.5 py-1 text-xs font-medium text-primary-700 dark:bg-primary-900/40 dark:text-primary-300">
            <Sparkles className="h-3.5 w-3.5" />
            {solution.topic_label || "Lời giải"}
          </span>
          {sourceBadge(solution.source)}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {onNew ? (
            <button
              type="button"
              onClick={onNew}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:border-primary-400 hover:text-primary-600 dark:border-slate-600 dark:text-slate-200"
            >
              <FilePlus2 className="h-3.5 w-3.5" />
              Bài mới
            </button>
          ) : null}
          <button
            type="button"
            onClick={onSimilar}
            disabled={similarLoading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:border-primary-400 hover:text-primary-600 disabled:cursor-not-allowed disabled:opacity-50 dark:border-slate-600 dark:text-slate-200"
          >
            {similarLoading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Wand2 className="h-3.5 w-3.5" />
            )}
            Làm bài tương tự
          </button>
        </div>
      </div>

      <h2 className="mt-3 text-xl font-bold text-slate-900 dark:text-slate-100">
        {solution.title}
      </h2>
      {question ? (
        <div className="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700 dark:bg-slate-900/60 dark:text-slate-200">
          <MathText text={question} />
        </div>
      ) : null}

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 dark:border-slate-700">
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Các bước biến đổi
          <span className="hidden sm:inline">
            {" "}
            (nhấn vào bước để hỏi gia sư)
          </span>
        </p>
        <span className="inline-flex items-center rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-600 dark:bg-slate-700 dark:text-slate-200">
          {stepCount} bước
        </span>
      </div>
    </header>
  );
}
