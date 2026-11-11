import { useCallback, useEffect, useState } from "react";
import { BadgeCheck, Clock3, Send } from "lucide-react";
import { MathText } from "../MathExpr";
import { Badge, Button, Card } from "../ui";
import { AnswerInput } from "./AnswerInput";
import { formatDuration, withMath } from "./math";
import type { GeneratedQuestion } from "../../types/practice";
import type { PracticePhase } from "../../hooks/usePracticeSession";

interface Props {
  question: GeneratedQuestion;
  index: number;
  total: number;
  startedAt: number;
  phase: PracticePhase;
  error: string;
  onSubmit: (answer: string) => void;
  onRetry: () => void;
}

export function QuestionCard({ question, index, total, startedAt, phase, error, onSubmit, onRetry }: Props) {
  const [draft, setDraft] = useState("");
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    setDraft("");
  }, [question.question_id]);

  useEffect(() => {
    if (phase !== "answering") return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [phase]);

  const locked = phase !== "answering";

  const handleSubmit = useCallback(() => {
    if (locked) return;
    onSubmit(draft);
  }, [draft, locked, onSubmit]);

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if (phase !== "answering") return;
      const target = event.target as HTMLElement | null;
      const typing = !!target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA");

      if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
        event.preventDefault();
        handleSubmit();
        return;
      }
      if (typing) return;

      if (event.key === "Enter") {
        event.preventDefault();
        handleSubmit();
        return;
      }
      if (question.question_type === "trac_nghiem") {
        const byNumber = Number(event.key) - 1;
        if (!Number.isNaN(byNumber) && byNumber >= 0 && byNumber < question.options.length) {
          setDraft(question.options[byNumber].id);
          return;
        }
        const byLetter = event.key.toUpperCase();
        if (question.options.some((option) => option.id === byLetter)) {
          setDraft(byLetter);
        }
      }
      if (question.question_type === "dung_sai") {
        const key = event.key.toLowerCase();
        if (key === "1" || key === "t") setDraft("true");
        if (key === "2" || key === "f") setDraft("false");
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [handleSubmit, phase, question.options, question.question_type]);

  const elapsed = phase === "answering" ? now - startedAt : 0;

  return (
    <Card className="p-5 md:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
          <span className="font-semibold text-slate-700 dark:text-slate-200">
            Câu {index}/{total}
          </span>
          <span className="hidden sm:inline">•</span>
          <span className="hidden sm:inline">{question.topic}</span>
          <span className="hidden sm:inline">•</span>
          <span className="hidden sm:inline">{question.difficulty}</span>
        </div>
        <div className="flex items-center gap-2">
          {question.verified && (
            <Badge variant="success">
              <BadgeCheck className="w-3.5 h-3.5 mr-1" /> Đã kiểm chứng
            </Badge>
          )}
          {phase === "answering" && (
            <span className="inline-flex items-center gap-1 text-xs text-slate-400">
              <Clock3 className="w-3.5 h-3.5" />
              {formatDuration(elapsed)}
            </span>
          )}
        </div>
      </div>

      <div className="h-1.5 w-full rounded-full bg-slate-100 dark:bg-slate-700 mb-4 overflow-hidden">
        <div
          className="h-full bg-primary-600 transition-all"
          style={{ width: `${Math.min(100, ((index - 1) / Math.max(1, total)) * 100)}%` }}
        />
      </div>

      <div className="text-[15px] leading-relaxed text-slate-800 dark:text-slate-100 mb-4">
        <MathText text={withMath(question.question)} />
      </div>

      <AnswerInput
        type={question.question_type}
        options={question.options}
        value={draft}
        onChange={setDraft}
        disabled={locked}
        onAutoSubmit={handleSubmit}
      />

      {error && phase === "error" && (
        <div className="mt-4 p-3 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300 flex items-center justify-between gap-3">
          <span>{error}</span>
          <Button size="sm" variant="secondary" onClick={onRetry}>
            Thử lại
          </Button>
        </div>
      )}

      <Button onClick={handleSubmit} disabled={locked || !draft.trim()} isLoading={phase === "grading"} className="w-full mt-4">
        {phase === "grading" ? (
          "Đang chấm..."
        ) : (
          <>
            <Send className="w-4 h-4" /> Nộp bài
          </>
        )}
      </Button>
    </Card>
  );
}
