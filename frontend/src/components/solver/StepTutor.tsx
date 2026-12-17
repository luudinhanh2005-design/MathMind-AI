import { useEffect, useRef, useState } from "react";
import {
  Bot,
  Lightbulb,
  Loader2,
  Send,
  Sparkles,
  User,
  Wand2,
  Zap,
} from "lucide-react";
import { MathText } from "../MathExpr";
import type { SolutionStep, SolverTutorMessage } from "../../types/solution";

interface Props {
  step: SolutionStep | null;
  messages: SolverTutorMessage[];
  loading: boolean;
  shortcuts?: string[];
  onAsk: (text: string) => void;
  /** Người dùng tự mô tả ví dụ tương tự mình muốn. */
  onSimilar: (prompt: string) => Promise<void> | void;
  /** Tăng số này để mở popover "Chọn ví dụ tương tự" từ bên ngoài. */
  similarRequest?: number;
}

const DEFAULT_PROMPTS = [
  "Giải thích bước này",
  "Tại sao lại làm vậy?",
  "Kiểm tra giúp mình bước này",
];

const SIMILAR_HINTS = [
  "có hai nghiệm nguyên",
  "có nghiệm kép",
  "hệ số a = 1",
  "nghiệm là phân số",
  "hai nghiệm trái dấu",
  "phương trình vô nghiệm",
];

function questionsFor(step: SolutionStep | null): string[] {
  if (!step) return [];
  const list: string[] = [];
  const term = step.emphasis?.[0];
  if (term) list.push(`Vì sao ${term} phải bọc trong ngoặc?`);
  if (/Δ|biệt thức/i.test(step.title)) list.push("Nếu Δ = 0 thì sao?");
  if (step.kind === "conclusion") list.push("Kiểm tra lại kết quả giúp mình");
  for (const prompt of DEFAULT_PROMPTS) {
    if (list.length >= 4) break;
    if (!list.includes(prompt)) list.push(prompt);
  }
  return list.slice(0, 4);
}

export function StepTutor({
  step,
  messages,
  loading,
  shortcuts = [],
  onAsk,
  onSimilar,
  similarRequest = 0,
}: Props) {
  const [input, setInput] = useState("");
  const [similarOpen, setSimilarOpen] = useState(false);
  const [similarText, setSimilarText] = useState("");
  const [similarBusy, setSimilarBusy] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);

  const visible = step
    ? messages.filter((message) => message.stepId === step.id)
    : messages;

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight });
  }, [visible.length, loading]);

  useEffect(() => {
    setSimilarOpen(false);
    setShortcutsOpen(false);
    setInput("");
  }, [step?.id]);

  useEffect(() => {
    if (similarRequest > 0) {
      setSimilarOpen(true);
      setShortcutsOpen(false);
    }
  }, [similarRequest]);

  const submit = () => {
    const text = input.trim();
    if (!text || loading || !step) return;
    setInput("");
    onAsk(text);
  };

  const submitSimilar = async () => {
    const text = similarText.trim();
    if (!text || similarBusy) return;
    setSimilarBusy(true);
    try {
      await onSimilar(text);
      setSimilarOpen(false);
      setSimilarText("");
    } catch {
      // Giữ popover mở để người dùng thử mô tả khác.
    } finally {
      setSimilarBusy(false);
    }
  };

  return (
    <aside className="flex h-full min-h-0 flex-col rounded-xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800">
      <div className="flex items-center gap-2 border-b border-slate-100 px-4 py-3 dark:border-slate-700">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary-100 text-primary-600 dark:bg-primary-900/40 dark:text-primary-300">
          <Sparkles className="h-4 w-4" />
        </div>
        <div className="min-w-0">
          <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Gia sư AI
          </p>
          <p className="truncate text-[11px] text-slate-500 dark:text-slate-400">
            {step
              ? `Đang xem: Bước ${step.order}${step.title ? ` · ${step.title}` : ""}`
              : "Chọn một bước để hỏi"}
          </p>
        </div>
      </div>

      <div
        ref={listRef}
        className="min-h-[140px] flex-1 space-y-3 overflow-y-auto px-4 py-3"
        aria-live="polite"
      >
        {visible.length === 0 && !loading ? (
          <div className="rounded-lg bg-slate-50 p-3 text-xs leading-relaxed text-slate-500 dark:bg-slate-900/50 dark:text-slate-400">
            {step
              ? `Bấm một câu hỏi gợi ý bên dưới, hoặc hỏi bất cứ điều gì về bước ${step.order}.`
              : "Chọn một bước bên trái để hỏi về cách làm, công thức hoặc kiểm tra kết quả."}
          </div>
        ) : null}

        {visible.map((message, index) => (
          <div
            key={`${message.stepId}-${message.role}-${index}`}
            className={`flex gap-2 ${
              message.role === "user" ? "justify-end" : "justify-start"
            }`}
          >
            {message.role === "assistant" ? (
              <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary-100 text-primary-600 dark:bg-primary-900/40 dark:text-primary-300">
                <Bot className="h-3.5 w-3.5" />
              </span>
            ) : null}
            <div
              className={`max-w-[88%] rounded-lg px-3 py-2 text-xs leading-relaxed ${
                message.role === "user"
                  ? "bg-primary-600 text-white"
                  : "bg-slate-100 text-slate-800 dark:bg-slate-700 dark:text-slate-100"
              }`}
            >
              {message.role === "assistant" ? (
                <MathText text={message.text} />
              ) : (
                <span className="whitespace-pre-wrap">{message.text}</span>
              )}
            </div>
            {message.role === "user" ? (
              <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300">
                <User className="h-3.5 w-3.5" />
              </span>
            ) : null}
          </div>
        ))}

        {loading ? (
          <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
            Gia sư đang xem lại bước này...
          </div>
        ) : null}

        {step && step.emphasis && step.emphasis.length > 0 ? (
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-[11px] leading-relaxed text-amber-800 dark:border-amber-800/60 dark:bg-amber-900/20 dark:text-amber-200">
            <span className="font-semibold">Mẹo nhỏ:</span> luôn bọc số âm trong dấu
            ngoặc đơn trước khi nâng lên lũy thừa bậc chẵn.
          </div>
        ) : null}
      </div>

      {shortcutsOpen ? (
        <div className="border-t border-slate-100 px-4 py-3 dark:border-slate-700">
          <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-700 dark:text-slate-200">
            <Zap className="h-3.5 w-3.5 text-amber-500" />
            Cách nhẩm nghiệm nhanh
          </p>
          {shortcuts.length > 0 ? (
            <ul className="space-y-1.5">
              {shortcuts.map((item, index) => (
                <li
                  key={`${item}-${index}`}
                  className="rounded-lg bg-slate-50 px-2.5 py-1.5 text-[11px] leading-relaxed text-slate-700 dark:bg-slate-900/50 dark:text-slate-300"
                >
                  <MathText text={item} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Bài này chưa có mẹo nhẩm nghiệm.
            </p>
          )}
        </div>
      ) : null}

      {similarOpen ? (
        <div className="border-t border-slate-100 px-4 py-3 dark:border-slate-700">
          <p className="mb-2 text-xs font-semibold text-slate-700 dark:text-slate-200">
            Bạn muốn ví dụ thế nào?
          </p>
          <div className="mb-2 flex flex-wrap gap-1.5">
            {SIMILAR_HINTS.map((hint) => (
              <button
                key={hint}
                type="button"
                onClick={() => setSimilarText(hint)}
                className="rounded-full border border-slate-200 px-2 py-0.5 text-[10px] text-slate-600 hover:border-primary-400 hover:text-primary-600 dark:border-slate-600 dark:text-slate-300"
              >
                {hint}
              </button>
            ))}
          </div>
          <textarea
            value={similarText}
            onChange={(event) => setSimilarText(event.target.value)}
            rows={2}
            placeholder="Ví dụ: phương trình bậc hai có hai nghiệm nguyên dương..."
            aria-label="Mô tả ví dụ tương tự bạn muốn"
            className="w-full resize-none rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800 placeholder:text-slate-400 focus:border-primary-400 focus:outline-none dark:border-slate-600 dark:bg-slate-900 dark:text-slate-100"
          />
          <div className="mt-2 flex items-center justify-end gap-2">
            <button
              type="button"
              onClick={() => setSimilarOpen(false)}
              className="text-[11px] text-slate-500 hover:text-slate-700 dark:text-slate-400"
            >
              Huỷ
            </button>
            <button
              type="button"
              disabled={!similarText.trim() || similarBusy}
              onClick={() => void submitSimilar()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-primary-600 px-3 py-1.5 text-[11px] font-medium text-white hover:bg-primary-700 disabled:opacity-50"
            >
              {similarBusy ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : (
                <Wand2 className="h-3 w-3" />
              )}
              Tạo đề
            </button>
          </div>
        </div>
      ) : null}

      <div className="border-t border-slate-100 px-3 py-2 dark:border-slate-700">
        <div className="mb-2 flex flex-wrap gap-1.5">
          {questionsFor(step).map((prompt) => (
            <button
              key={prompt}
              type="button"
              disabled={!step || loading}
              onClick={() => onAsk(prompt)}
              className="rounded-full border border-slate-200 px-2.5 py-1 text-[11px] text-slate-600 hover:border-primary-400 hover:text-primary-600 disabled:cursor-not-allowed disabled:opacity-50 dark:border-slate-600 dark:text-slate-300"
            >
              {prompt}
            </button>
          ))}
        </div>
        <div className="mb-2 flex flex-wrap gap-1.5">
          <button
            type="button"
            disabled={!step}
            onClick={() => {
              setShortcutsOpen((value) => !value);
              setSimilarOpen(false);
            }}
            aria-expanded={shortcutsOpen}
            className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-1 text-[11px] font-medium text-amber-700 hover:bg-amber-100 disabled:opacity-50 dark:bg-amber-900/20 dark:text-amber-300"
          >
            <Zap className="h-3 w-3" />
            Cách nhẩm nghiệm nhanh
          </button>
          <button
            type="button"
            disabled={!step}
            onClick={() => {
              setSimilarOpen((value) => !value);
              setShortcutsOpen(false);
            }}
            aria-expanded={similarOpen}
            className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-200 disabled:opacity-50 dark:bg-slate-700 dark:text-slate-200"
          >
            <Wand2 className="h-3 w-3" />
            Chọn ví dụ tương tự
          </button>
        </div>
        <form
          className="flex items-end gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            submit();
          }}
        >
          <textarea
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                submit();
              }
            }}
            rows={2}
            disabled={!step}
            placeholder={
              step ? "Hỏi thêm về bước này..." : "Chọn một bước trước"
            }
            aria-label="Câu hỏi cho gia sư theo bước"
            className="min-h-[44px] flex-1 resize-none rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800 placeholder:text-slate-400 focus:border-primary-400 focus:outline-none disabled:bg-slate-50 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-100"
          />
          <button
            type="submit"
            disabled={!step || !input.trim() || loading}
            aria-label="Gửi câu hỏi cho gia sư"
            className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary-600 text-white hover:bg-primary-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Send className="h-4 w-4" />
            )}
          </button>
        </form>
        <p className="mt-2 flex items-center gap-1 text-[10px] text-slate-400 dark:text-slate-500">
          <Lightbulb className="h-3 w-3" />
          AI có thể mắc lỗi. Hãy kiểm tra kết quả.
        </p>
      </div>
    </aside>
  );
}
