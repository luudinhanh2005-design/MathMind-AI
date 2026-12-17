import { useEffect, useRef, useState } from "react";
import { ScanLine, Send, Keyboard } from "lucide-react";
import katex from "katex";
import "katex/dist/katex.min.css";
import { useAPI } from "../context/APIContext";
import { useNavigate } from "react-router-dom";
import { Button, Card, PageHeader } from "../components/ui";
import { toast } from "../components/Toast";
import MathKeyboard from "../components/math/MathKeyboard";
import type { MathKey } from "../components/math/mathKeyboard.config";
import { calculateWithEngine } from "../lib/calculatorApi";

type SolveResult = {
  answer: string;
  finalAnswer: string;
  approximation: string;
  method: string;
  exact: boolean;
  steps: string[];
  elapsedMs: number | null;
};

function LatexPreview({ latex }: { latex: string }) {
  if (!latex.trim()) return null;
  try {
    const html = katex.renderToString(latex, {
      throwOnError: false,
      displayMode: false,
    });
    return <span dangerouslySetInnerHTML={{ __html: html }} />;
  } catch {
    return (
      <span className="text-slate-500 text-sm">
        Không hiển thị được LaTeX
      </span>
    );
  }
}

function pickText(value: unknown): string {
  if (typeof value === "string") return value;
  if (value == null) return "";
  if (typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

const MATH_TOKENS = new Set([
  "sqrt", "frac", "root", "sin", "cos", "tan", "cot", "log", "ln", "lim",
  "int", "sum", "prod", "pi", "infty", "left", "right", "cdot", "times",
  "div", "pm", "mp", "le", "ge", "neq", "approx", "vec", "overline",
  "begin", "end", "matrix", "pmatrix", "bmatrix", "array", "cases",
  "aligned", "text", "mathrm", "mathbf",
]);

/** Chỉ coi là công thức thuần khi không có câu chữ tiếng Việt. */
function looksLikeFormula(text: string): boolean {
  const trimmed = text.trim();
  if (!trimmed || trimmed.length > 160 || trimmed.includes("\n")) return false;
  const words = trimmed.match(/[A-Za-zÀ-ỹĐđ]{2,}/g) ?? [];
  return words.every((word) => MATH_TOKENS.has(word.toLowerCase()));
}

export default function VisionOCR() {
  const { baseUrl, token } = useAPI();
  const navigate = useNavigate();
  const [latex, setLatex] = useState("");
  const [history, setHistory] = useState<string[]>([""]);
  const [historyIndex, setHistoryIndex] = useState(0);
  const [error, setError] = useState("");
  const [solving, setSolving] = useState(false);
  const [solveResult, setSolveResult] = useState<SolveResult | null>(null);
  const latexInputRef = useRef<HTMLTextAreaElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => () => abortRef.current?.abort(), []);

  useEffect(() => {
    latexInputRef.current?.focus();
  }, []);

  const commitLatex = (
    next: string,
    select?: { start: number; end: number }
  ) => {
    setLatex(next);
    setError("");
    setSolveResult(null);
    setHistory((prev) => {
      const base = prev.slice(0, historyIndex + 1);
      const updated = [...base, next].slice(-100);
      setHistoryIndex(updated.length - 1);
      return updated;
    });
    if (select) {
      requestAnimationFrame(() => {
        const el = latexInputRef.current;
        if (!el) return;
        el.focus();
        el.setSelectionRange(select.start, select.end);
      });
    }
  };

  const applyHistory = (nextIndex: number) => {
    const next = history[nextIndex];
    if (typeof next !== "string") return;
    setHistoryIndex(nextIndex);
    setLatex(next);
    setError("");
    setSolveResult(null);
    requestAnimationFrame(() => latexInputRef.current?.focus());
  };

  const insertKey = (key: MathKey) => {
    const el = latexInputRef.current;
    const start = el?.selectionStart ?? latex.length;
    const end = el?.selectionEnd ?? latex.length;
    const next = latex.slice(0, start) + key.insert + latex.slice(end);

    let select: { start: number; end: number } | undefined;
    if (key.select) {
      const pos = key.insert.indexOf(key.select);
      if (pos >= 0) {
        const selStart = start + pos;
        select = { start: selStart, end: selStart + key.select.length };
      }
    }
    if (!select) {
      const cursor = start + key.insert.length;
      select = { start: cursor, end: cursor };
    }
    commitLatex(next, select);
  };

  const handleBackspace = () => {
    const el = latexInputRef.current;
    const start = el?.selectionStart ?? latex.length;
    const end = el?.selectionEnd ?? latex.length;
    if (start === 0 && end === 0) return;
    let next = "";
    let cursor = 0;
    if (start !== end) {
      next = latex.slice(0, start) + latex.slice(end);
      cursor = start;
    } else {
      next = latex.slice(0, start - 1) + latex.slice(end);
      cursor = start - 1;
    }
    commitLatex(next, { start: cursor, end: cursor });
  };

  const sendToTutor = () => {
    const question = latex.trim();
    if (!question) return;
    navigate("/solve", { state: { initialQuestion: question } });
  };

  const solveQuestion = async () => {
    const question = latex.trim();
    if (!question) return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setSolving(true);
    setError("");
    setSolveResult(null);
    try {
      const data = await calculateWithEngine({
        question,
        baseUrl,
        token,
        signal: controller.signal,
      });
      if (abortRef.current !== controller) return;
      if (data.status !== "ok") {
        const fallback =
          data.status === "timeout"
            ? "Phép tính quá phức tạp hoặc vượt quá thời gian cho phép."
            : "Máy tính chưa hỗ trợ dạng này. Bạn có thể mở trang Giải toán để dùng AI.";
        const message =
          typeof data.reason === "string" && data.reason.trim()
            ? data.reason.trim()
            : fallback;
        setError(message);
        toast(message, data.status === "timeout" ? "error" : "info");
        return;
      }

      const answer = pickText(data.answer) || pickText(data.final_answer);
      const finalAnswer = pickText(data.final_answer) || answer;
      if (!answer && !finalAnswer) {
        throw new Error("Không nhận được kết quả tính toán.");
      }

      const steps = Array.isArray(data.steps)
        ? data.steps.filter((step): step is string => typeof step === "string" && step.trim().length > 0)
        : [];
      const totalMs = Number((data.timings as any)?.total_ms);
      setSolveResult({
        answer,
        finalAnswer,
        approximation: pickText(data.approximation),
        method: pickText(data.method),
        exact: data.exact !== false,
        steps,
        elapsedMs: Number.isFinite(totalMs) ? totalMs : null,
      });
    } catch (err: any) {
      if (err?.name === "AbortError" || abortRef.current !== controller) return;
      const message = err?.message || "Lỗi khi tính toán";
      setError(message);
      toast(message, "error");
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
        setSolving(false);
      }
    }
  };

  return (
    <div className="max-w-3xl mx-auto">
      <PageHeader
        title="Máy tính"
        subtitle="Nhập công thức bằng bàn phím toán học"
      />

      <Card className="p-6">
        <div className="flex items-center gap-2 mb-3">
          <Keyboard className="w-4 h-4 text-primary-600" />
          <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200">
            Bàn phím toán học (LaTeX)
          </h3>
        </div>

        <MathKeyboard
          onInsert={insertKey}
          onBackspace={handleBackspace}
          onUndo={() => applyHistory(historyIndex - 1)}
          onRedo={() => applyHistory(historyIndex + 1)}
          onCopy={() => {
            navigator.clipboard.writeText(latex);
            toast("Đã copy LaTeX", "success");
          }}
          onClear={() => {
            commitLatex("", { start: 0, end: 0 });
            setSolveResult(null);
          }}
          canUndo={historyIndex > 0}
          canRedo={historyIndex < history.length - 1}
        />

        <div className="mt-4">
          <label className="block text-sm font-medium text-slate-700 dark:text-slate-200 mb-2">
            Câu hỏi / biểu thức
          </label>
          <textarea
            ref={latexInputRef}
            value={latex}
            onChange={(e) => commitLatex(e.target.value)}
            onKeyDown={(e) => {
              if (
                e.key === "Enter" &&
                !e.shiftKey &&
                !e.nativeEvent.isComposing
              ) {
                e.preventDefault();
                if (!solving && latex.trim()) void solveQuestion();
              }
            }}
            rows={4}
            placeholder="Nhập câu hỏi toán hoặc dùng bàn phím phía trên... Ví dụ: Giải phương trình x^2 - 5x + 6 = 0"
            className="w-full rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 px-3 py-2 text-sm font-mono text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-primary-500"
          />
        </div>

        {latex.trim() &&
          (looksLikeFormula(latex) || latex.includes("\\\\")) && (
            <div className="mt-3 p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700">
              <div className="text-xs text-slate-500 dark:text-slate-400 mb-1">
                Xem trước công thức
              </div>
              <div className="text-slate-900 dark:text-slate-100 overflow-x-auto">
                <LatexPreview latex={latex} />
              </div>
            </div>
          )}

        <div className="mt-4 flex gap-2">
          <Button
            onClick={solveQuestion}
            disabled={solving || !latex.trim()}
            isLoading={solving}
            className="flex-1"
          >
            <ScanLine className="w-4 h-4" />
            {solving ? "Đang tính..." : "Giải bài"}
          </Button>
          <Button
            variant="secondary"
            onClick={sendToTutor}
            disabled={!latex.trim()}
          >
            <Send className="w-4 h-4" /> Mở trang Giải toán
          </Button>
        </div>

        {error && (
          <div className="mt-4 p-3 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
            {error}
          </div>
        )}

        {solveResult && (
          <div className="mt-4 p-4 rounded-lg border border-green-200 dark:border-green-800 bg-green-50 dark:bg-green-900/20">
            <div className="flex items-center justify-between gap-2">
              <div className="font-semibold text-green-800 dark:text-green-200">
                Đáp án
              </div>
              <button
                onClick={() => setSolveResult(null)}
                className="text-xs underline opacity-80 hover:opacity-100"
              >
                Ẩn
              </button>
            </div>
            <div className="mt-2 text-base text-green-900 dark:text-green-100 font-mono break-words">
              {solveResult.finalAnswer || solveResult.answer}
            </div>
            {solveResult.approximation &&
              solveResult.approximation !==
                (solveResult.finalAnswer || solveResult.answer) && (
                <div className="mt-1 text-sm text-green-800 dark:text-green-200 break-words">
                  ≈ {solveResult.approximation}
                </div>
              )}
            {solveResult.steps.length > 0 && (
              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-green-800 dark:text-green-200">
                {solveResult.steps.map((step, index) => (
                  <li key={index}>{step}</li>
                ))}
              </ul>
            )}
            <div className="mt-2 text-[11px] text-green-700/80 dark:text-green-300/80">
              {solveResult.exact
                ? "Kết quả tính trực tiếp bằng SymPy · Không dùng AI/RAG"
                : "Kết quả tính toán trực tiếp · Không dùng AI/RAG"}
              {solveResult.elapsedMs !== null
                ? ` · Tính trong ${Math.round(solveResult.elapsedMs)} ms`
                : ""}
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
