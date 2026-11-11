import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, BookOpen, Check, Copy, Star, X } from "lucide-react";
import { MathExpr } from "../MathExpr";
import { gradeLabel, stageStyle } from "./FormulaCard";
import type { Formula } from "../../types/formula";

interface Props {
  formula: Formula | null;
  isFavorite: boolean;
  onClose: () => void;
  onToggleFavorite: (formula: Formula) => void;
  onCopy: (formula: Formula) => Promise<void>;
}

export function FormulaDetailModal({ formula, isFavorite, onClose, onToggleFavorite, onCopy }: Props) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setCopied(false);
  }, [formula]);

  useEffect(() => {
    if (!formula) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = previous;
    };
  }, [formula, onClose]);

  if (!formula) return null;

  const style = stageStyle(formula.stage);

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-slate-900/50 backdrop-blur-sm p-0 sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-label={`Chi tiết công thức ${formula.name}`}
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="w-full sm:max-w-2xl max-h-[92vh] sm:max-h-[85vh] overflow-y-auto rounded-t-2xl sm:rounded-2xl bg-white dark:bg-slate-900 shadow-2xl">
        <div className="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-slate-100 dark:border-slate-800 bg-white/95 dark:bg-slate-900/95 backdrop-blur px-5 py-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className={`inline-flex items-center text-[11px] font-medium px-2 py-0.5 rounded-full ${style.badge}`}>
                {gradeLabel(formula)}
              </span>
              {formula.category && (
                <span className="inline-flex items-center text-[11px] font-medium px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                  {formula.category}
                </span>
              )}
            </div>
            <h2 className="mt-1.5 text-lg font-semibold text-slate-900 dark:text-white">
              {formula.name}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng chi tiết"
            className="shrink-0 rounded-full p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="px-5 py-5 space-y-5">
          <div className="overflow-x-auto rounded-xl bg-slate-50 dark:bg-slate-800/60 px-4 py-6">
            <MathExpr
              expr={formula.latex}
              displayMode
              className="text-lg text-slate-900 dark:text-slate-100 text-center min-w-max"
            />
          </div>

          {formula.description && (
            <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-300">
              {formula.description}
            </p>
          )}

          {formula.variables.length > 0 && (
            <section>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                Ký hiệu
              </h3>
              <dl className="divide-y divide-slate-100 dark:divide-slate-800 rounded-lg border border-slate-100 dark:border-slate-800">
                {formula.variables.map((variable) => (
                  <div key={`${variable.symbol}-${variable.meaning}`} className="flex gap-3 px-3 py-2">
                    <dt className="w-24 shrink-0 font-medium text-slate-700 dark:text-slate-200">
                      {variable.symbol}
                    </dt>
                    <dd className="text-sm text-slate-500 dark:text-slate-400">{variable.meaning}</dd>
                  </div>
                ))}
              </dl>
            </section>
          )}

          {formula.tags.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {formula.tags.map((tag) => (
                <span
                  key={tag}
                  className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] text-slate-500 dark:bg-slate-800 dark:text-slate-400"
                >
                  #{tag}
                </span>
              ))}
            </div>
          )}

          {formula.lesson && (
            <Link
              to={
                formula.lesson.course_slug
                  ? `/courses/${formula.lesson.course_slug}/lessons/${formula.lesson.slug}`
                  : "/courses"
              }
              className="flex items-center justify-between gap-3 rounded-xl border border-primary-100 bg-primary-50/60 px-4 py-3 text-sm text-primary-700 transition hover:border-primary-200 hover:bg-primary-50 dark:border-primary-900/50 dark:bg-primary-900/20 dark:text-primary-300"
            >
              <span className="inline-flex items-center gap-2 min-w-0">
                <BookOpen className="w-4 h-4 shrink-0" />
                <span className="truncate">Học lý thuyết: {formula.lesson.title}</span>
              </span>
              <ArrowRight className="w-4 h-4 shrink-0" />
            </Link>
          )}
        </div>

        <div className="sticky bottom-0 flex items-center justify-between gap-2 border-t border-slate-100 dark:border-slate-800 bg-white/95 dark:bg-slate-900/95 backdrop-blur px-5 py-3">
          <button
            type="button"
            onClick={() => onToggleFavorite(formula)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium transition ${
              isFavorite
                ? "text-amber-600 hover:bg-amber-50 dark:text-amber-400 dark:hover:bg-amber-900/20"
                : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            }`}
          >
            <Star className={`w-4 h-4 ${isFavorite ? "fill-current" : ""}`} />
            {isFavorite ? "Đã yêu thích" : "Yêu thích"}
          </button>
          <button
            type="button"
            onClick={() => void onCopy(formula).then(() => setCopied(true))}
            className="inline-flex items-center gap-2 rounded-lg bg-primary-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-primary-700"
          >
            {copied ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
            {copied ? "Đã sao chép" : "Sao chép LaTeX"}
          </button>
        </div>
      </div>
    </div>
  );
}
