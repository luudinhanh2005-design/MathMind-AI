import { MathExpr } from "../MathExpr";
import { hasEmphasis, highlightLatex } from "../../lib/emphasis";

interface Props {
  lines: string[];
  emphasis?: string[];
  className?: string;
}

/** Khối công thức của một bước, render bằng KaTeX và xuống dòng theo từng ý. */
export function MathBlock({ lines, emphasis = [], className = "" }: Props) {
  const cleaned = lines
    .map((line) => line.trim().replace(/^\$\$?|\$\$?$/g, "").trim())
    .filter(Boolean);
  if (cleaned.length === 0) return null;
  return (
    <div className={`space-y-1.5 ${className}`}>
      {cleaned.map((line, index) => {
        const marked = hasEmphasis(line, emphasis);
        return (
          <div
            key={`${line}-${index}`}
            title={marked ? "Chỗ dễ sai — hỏi gia sư nếu chưa rõ" : undefined}
            className={`overflow-x-auto rounded-lg px-3 py-2 text-slate-900 dark:text-slate-100 ${
              marked
                ? "bg-red-50 ring-1 ring-red-100 dark:bg-red-900/20 dark:ring-red-900/40"
                : "bg-slate-50 dark:bg-slate-900/60"
            }`}
          >
            <MathExpr expr={highlightLatex(line, emphasis)} displayMode />
          </div>
        );
      })}
    </div>
  );
}
