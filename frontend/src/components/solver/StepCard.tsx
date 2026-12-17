import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  HelpCircle,
  Lightbulb,
  Loader2,
} from "lucide-react";
import { MathText } from "../MathExpr";
import { MathBlock } from "./MathBlock";
import type { SolutionStep } from "../../types/solution";

interface Props {
  step: SolutionStep;
  active: boolean;
  understood: boolean;
  /** Gia sư đang trả lời đúng bước này. */
  busy?: boolean;
  onSelect: () => void;
  onToggleUnderstood: () => void;
}

export function StepCard({
  step,
  active,
  understood,
  busy = false,
  onSelect,
  onToggleUnderstood,
}: Props) {
  const [showHints, setShowHints] = useState(false);
  const hints = step.hints ?? [];
  const emphasis = step.emphasis ?? [];
  const title = (step.title ?? "").trim();
  const heading = title ? `Bước ${step.order}: ${title}` : `Bước ${step.order}`;

  const status = busy ? (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-100 px-2.5 py-1 text-[11px] font-medium text-amber-700 dark:bg-amber-900/30 dark:text-amber-300">
      <Loader2 className="h-3 w-3 animate-spin" />
      Đang trả lời…
    </span>
  ) : active ? (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-primary-100 px-2.5 py-1 text-[11px] font-medium text-primary-700 dark:bg-primary-900/40 dark:text-primary-300">
      Đang xem
    </span>
  ) : understood ? (
    <button
      type="button"
      onClick={(event) => {
        event.stopPropagation();
        onToggleUnderstood();
      }}
      title="Bỏ đánh dấu đã hiểu"
      className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-2.5 py-1 text-[11px] font-medium text-emerald-700 hover:bg-emerald-200 dark:bg-emerald-900/30 dark:text-emerald-300"
    >
      <CheckCircle2 className="h-3 w-3" />
      Đã hiểu
    </button>
  ) : (
    <button
      type="button"
      onClick={(event) => {
        event.stopPropagation();
        onSelect();
      }}
      className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-500 hover:bg-primary-100 hover:text-primary-700 dark:bg-slate-700 dark:text-slate-300 dark:hover:bg-primary-900/40 dark:hover:text-primary-300"
    >
      Nhấn để hỏi AI
    </button>
  );

  return (
    <section
      aria-label={heading}
      aria-current={active ? "step" : undefined}
      tabIndex={0}
      onClick={onSelect}
      onKeyDown={(event) => {
        if (event.target !== event.currentTarget) return;
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onSelect();
        }
      }}
      className={`cursor-pointer rounded-xl border bg-white p-4 transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 dark:bg-slate-800 ${
        active
          ? "border-primary-500 shadow-sm ring-1 ring-primary-200 dark:border-primary-500 dark:ring-primary-900/60"
          : "border-slate-200 hover:border-primary-300 dark:border-slate-700"
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-3">
          <span
            className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${
              active
                ? "bg-primary-600 text-white"
                : "bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-200"
            }`}
          >
            {step.order}
          </span>
          <h4 className="font-semibold leading-7 text-slate-900 dark:text-slate-100">
            {heading}
          </h4>
        </div>
        <div className="shrink-0">{status}</div>
      </div>

      {step.warning ? (
        <div className="mt-2 flex items-start gap-1.5 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-xs text-amber-800 dark:border-amber-800 dark:bg-amber-900/20 dark:text-amber-200">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>{step.warning}</span>
        </div>
      ) : null}
      {step.concept ? (
        <p className="mt-2 text-xs text-primary-600 dark:text-primary-400">
          {step.concept}
        </p>
      ) : null}
      {step.body ? (
        <div className="mt-2 text-sm leading-relaxed text-slate-700 dark:text-slate-200">
          <MathText text={step.body} />
        </div>
      ) : null}
      <MathBlock lines={step.math ?? []} emphasis={emphasis} className="mt-3" />

      <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-2.5 dark:border-slate-700">
        <button
          type="button"
          onClick={(event) => {
            event.stopPropagation();
            onSelect();
          }}
          className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-primary-600 dark:text-slate-400"
        >
          <HelpCircle className="h-3.5 w-3.5" />
          Hỏi gia sư về bước này
        </button>
        <button
          type="button"
          onClick={(event) => {
            event.stopPropagation();
            onToggleUnderstood();
          }}
          aria-pressed={understood}
          className={`inline-flex items-center gap-1 text-xs font-medium ${
            understood
              ? "text-emerald-600 dark:text-emerald-400"
              : "text-slate-500 hover:text-emerald-600 dark:text-slate-400"
          }`}
        >
          <CheckCircle2 className="h-3.5 w-3.5" />
          {understood ? "Đã hiểu" : "Đánh dấu đã hiểu"}
        </button>
        {hints.length > 0 ? (
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              setShowHints((value) => !value);
            }}
            aria-expanded={showHints}
            className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-amber-600 dark:text-slate-400"
          >
            <Lightbulb className="h-3.5 w-3.5" />
            Gợi ý
            {showHints ? (
              <ChevronUp className="h-3 w-3" />
            ) : (
              <ChevronDown className="h-3 w-3" />
            )}
          </button>
        ) : null}
      </div>
      {showHints && hints.length > 0 ? (
        <ul className="mt-2 space-y-1 rounded-lg bg-amber-50 p-3 text-xs text-amber-800 dark:bg-amber-900/20 dark:text-amber-200">
          {hints.map((hint) => (
            <li key={hint} className="flex gap-1.5">
              <span aria-hidden="true">•</span>
              <span>{hint}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
