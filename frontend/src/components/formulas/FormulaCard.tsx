import { useEffect, useState } from "react";
import { Check, Copy, Maximize2, Star } from "lucide-react";
import { MathExpr } from "../MathExpr";
import { Card } from "../ui";
import { STAGE_STYLE } from "../../types/course";
import type { Formula } from "../../types/formula";

export function gradeLabel(formula: Formula): string {
  if (formula.grade === null || formula.grade === undefined) return "Toán";
  return formula.grade === 0 ? "Mầm non" : `Lớp ${formula.grade}`;
}

export function stageStyle(stage: string | null) {
  return STAGE_STYLE[stage ?? "tieu_hoc"] ?? STAGE_STYLE.tieu_hoc;
}

interface Props {
  formula: Formula;
  isFavorite: boolean;
  onToggleFavorite: (formula: Formula) => void;
  onOpen: (formula: Formula) => void;
  onCopy: (formula: Formula) => Promise<void>;
}

export function FormulaCard({ formula, isFavorite, onToggleFavorite, onOpen, onCopy }: Props) {
  const style = stageStyle(formula.stage);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return;
    const timer = window.setTimeout(() => setCopied(false), 1600);
    return () => window.clearTimeout(timer);
  }, [copied]);

  return (
    <Card className="group relative flex flex-col p-0 overflow-hidden hover:shadow-md hover:-translate-y-0.5 transition-all duration-200">
      <div className={`h-1 w-full bg-gradient-to-r ${style.ring}`} />
      <div className="p-5 flex flex-col flex-1">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <span className={`inline-flex items-center text-[11px] font-medium px-2 py-0.5 rounded-full ${style.badge}`}>
              {gradeLabel(formula)}
            </span>
            <h3 className="mt-2 text-base font-semibold leading-snug text-slate-900 dark:text-white">
              {formula.name}
            </h3>
          </div>
          <button
            type="button"
            onClick={() => onToggleFavorite(formula)}
            aria-label={isFavorite ? "Bỏ khỏi yêu thích" : "Thêm vào yêu thích"}
            aria-pressed={isFavorite}
            className={`shrink-0 rounded-full p-1.5 transition ${
              isFavorite
                ? "text-amber-500 hover:bg-amber-50 dark:hover:bg-amber-900/20"
                : "text-slate-300 hover:text-amber-500 hover:bg-slate-100 dark:text-slate-600 dark:hover:bg-slate-800"
            }`}
          >
            <Star className={`w-4 h-4 ${isFavorite ? "fill-current" : ""}`} />
          </button>
        </div>

        <div className="mt-3 overflow-x-auto rounded-lg bg-slate-50 dark:bg-slate-800/60 px-3 py-4">
          <MathExpr
            expr={formula.latex}
            displayMode
            className="text-slate-900 dark:text-slate-100 text-center min-w-max px-1"
          />
        </div>

        {formula.description && (
          <p className="mt-3 text-sm text-slate-500 dark:text-slate-400 line-clamp-2">
            {formula.description}
          </p>
        )}

        <div className="mt-auto pt-4 flex items-center justify-between gap-2">
          <span className="text-[11px] text-slate-400 truncate">{formula.category}</span>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => void onCopy(formula).then(() => setCopied(true))}
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-700 dark:text-slate-400 dark:hover:bg-slate-800"
              aria-label="Sao chép LaTeX"
            >
              {copied ? <Check className="w-3.5 h-3.5 text-green-600" /> : <Copy className="w-3.5 h-3.5" />}
              {copied ? "Đã chép" : "LaTeX"}
            </button>
            <button
              type="button"
              onClick={() => onOpen(formula)}
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-primary-600 hover:bg-primary-50 dark:text-primary-300 dark:hover:bg-primary-900/30"
            >
              <Maximize2 className="w-3.5 h-3.5" /> Chi tiết
            </button>
          </div>
        </div>
      </div>
    </Card>
  );
}
