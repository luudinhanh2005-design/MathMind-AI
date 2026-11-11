import { Check, X } from "lucide-react";
import { MathText } from "../MathExpr";
import { Textarea } from "../ui";
import { withMath } from "./math";
import type { PracticeOption, QuestionType } from "../../types/practice";

interface Props {
  type: QuestionType;
  options: PracticeOption[];
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  onAutoSubmit: () => void;
}

/** Ô trả lời đúng theo loại câu: trắc nghiệm (A/B/C/D), đúng/sai, tự luận. */
export function AnswerInput({ type, options, value, onChange, disabled, onAutoSubmit }: Props) {
  if (type === "trac_nghiem") {
    return (
      <div role="radiogroup" aria-label="Phương án trả lời" className="space-y-2">
        {options.map((option, index) => {
          const selected = value === option.id;
          return (
            <button
              key={option.id}
              type="button"
              role="radio"
              aria-checked={selected}
              disabled={disabled}
              onClick={() => onChange(option.id)}
              onDoubleClick={onAutoSubmit}
              className={`w-full flex items-start gap-3 text-left px-4 py-3 rounded-xl border transition disabled:opacity-60 ${
                selected
                  ? "border-primary-500 bg-primary-50 dark:bg-primary-900/30 ring-1 ring-primary-400"
                  : "border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800/40 hover:border-primary-300 hover:bg-slate-50 dark:hover:bg-slate-800"
              }`}
            >
              <span
                className={`shrink-0 w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold ${
                  selected
                    ? "bg-primary-600 text-white"
                    : "bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300"
                }`}
              >
                {option.id}
              </span>
              <span className="text-sm text-slate-800 dark:text-slate-100 pt-0.5">
                <MathText text={withMath(option.text)} />
              </span>
              <span className="ml-auto text-[10px] text-slate-400 pt-1">{index + 1}</span>
            </button>
          );
        })}
        <p className="text-xs text-slate-400 pt-1">
          Chọn bằng chuột hoặc phím <kbd className="kbd">1</kbd>–<kbd className="kbd">4</kbd>. Nhấn Enter để nộp.
        </p>
      </div>
    );
  }

  if (type === "dung_sai") {
    return (
      <div role="radiogroup" aria-label="Chọn Đúng hoặc Sai" className="grid grid-cols-2 gap-3">
        {[
          { id: "true", label: "Đúng", icon: Check, tone: "green" },
          { id: "false", label: "Sai", icon: X, tone: "red" },
        ].map((choice) => {
          const selected = value === choice.id;
          const Icon = choice.icon;
          const tone =
            choice.tone === "green"
              ? "border-green-500 bg-green-50 dark:bg-green-900/30 text-green-700 dark:text-green-300"
              : "border-red-500 bg-red-50 dark:bg-red-900/30 text-red-700 dark:text-red-300";
          return (
            <button
              key={choice.id}
              type="button"
              role="radio"
              aria-checked={selected}
              disabled={disabled}
              onClick={() => onChange(choice.id)}
              onDoubleClick={onAutoSubmit}
              className={`flex items-center justify-center gap-2 px-4 py-4 rounded-xl border text-sm font-semibold transition disabled:opacity-60 ${
                selected ? tone : "border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800/40 text-slate-700 dark:text-slate-200 hover:border-slate-300"
              }`}
            >
              <Icon className="w-5 h-5" />
              {choice.label}
            </button>
          );
        })}
      </div>
    );
  }

  const hasMath = value.includes("$");
  return (
    <div>
      <Textarea
        rows={5}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        disabled={disabled}
        placeholder="Nhập lời giải hoặc đáp án cuối cùng. Công thức đặt trong $...$ , ví dụ $x = 2$."
      />
      {hasMath && (
        <div className="mt-2 p-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50 text-sm">
          <div className="text-[11px] uppercase tracking-wide text-slate-400 mb-1">Xem trước</div>
          <MathText text={value} />
        </div>
      )}
      <p className="text-xs text-slate-400 mt-2">
        Mẹo: <kbd className="kbd">Ctrl</kbd> + <kbd className="kbd">Enter</kbd> để nộp nhanh.
      </p>
    </div>
  );
}
