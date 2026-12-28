import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, Dumbbell, LogIn, PartyPopper, RotateCcw, Sparkles } from "lucide-react";
import { useAPI } from "../../context/APIContext";
import { getApiClient } from "../../services/api";
import { toast } from "../Toast";
import { Badge, Button, Card, EmptyState, Skeleton } from "../ui";
import { QuestionCard } from "../practice/QuestionCard";
import { ResultPanel } from "../practice/ResultPanel";
import { MathText } from "../MathExpr";
import { withMath } from "../practice/math";
import type { PracticePhase } from "../../hooks/usePracticeSession";
import type { GeneratedQuestion, GradeResult, QuestionType } from "../../types/practice";
import type { LessonDetail } from "../../types/course";

interface Props {
  lesson: LessonDetail;
  onComplete: () => void;
  completing?: boolean;
}

interface AnsweredItem {
  question: GeneratedQuestion;
  result: GradeResult;
}

function newSessionId(lessonId: number): string {
  return `lesson-${lessonId}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

/** Bài luyện ngắn gắn với một bài học, dùng đúng cấu hình luyện tập của bài. */
export function LessonPractice({ lesson, onComplete, completing = false }: Props) {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);

  const total = Math.max(1, lesson.practice.count || 4);
  const questionType: QuestionType =
    lesson.grade !== null && lesson.grade <= 2 ? "trac_nghiem" : "tu_luan";

  const [phase, setPhase] = useState<PracticePhase>("idle");
  const [current, setCurrent] = useState<GeneratedQuestion | null>(null);
  const [result, setResult] = useState<GradeResult | null>(null);
  const [answered, setAnswered] = useState<AnsweredItem[]>([]);
  const [error, setError] = useState("");
  const [startedAt, setStartedAt] = useState(Date.now());
  const sessionRef = useRef("");

  useEffect(() => {
    setPhase("idle");
    setCurrent(null);
    setResult(null);
    setAnswered([]);
    setError("");
  }, [lesson.id]);

  const fetchQuestion = useCallback(
    async (sessionId: string) => {
      setPhase("loading");
      setError("");
      try {
        const response = await api.post<GeneratedQuestion>("/api/practice/generate", null, {
          params: {
            lesson_id: lesson.id,
            question_type: questionType,
            session_id: sessionId,
            topic: lesson.practice.topic ?? undefined,
            difficulty: lesson.practice.difficulty ?? undefined,
          },
        });
        setCurrent(response.data);
        setResult(null);
        setStartedAt(Date.now());
        setPhase("answering");
      } catch (err: any) {
        const message =
          err?.response?.data?.detail || "Không tạo được câu hỏi. Kiểm tra kết nối rồi thử lại.";
        setError(message);
        setPhase("error");
      }
    },
    [api, lesson.id, lesson.practice.difficulty, lesson.practice.topic, questionType]
  );

  const start = useCallback(() => {
    const sessionId = newSessionId(lesson.id);
    sessionRef.current = sessionId;
    setAnswered([]);
    setResult(null);
    setCurrent(null);
    void fetchQuestion(sessionId);
  }, [fetchQuestion, lesson.id]);

  const submit = useCallback(
    async (answer: string) => {
      if (!current) return;
      if (!answer.trim()) {
        toast("Hãy nhập câu trả lời trước khi nộp", "info");
        return;
      }
      setPhase("grading");
      setError("");
      try {
        const response = await api.post<GradeResult>("/api/practice/grade", {
          question_id: current.question_id,
          answer,
          time_spent_ms: Math.max(0, Date.now() - startedAt),
          session_id: sessionRef.current,
        });
        setResult(response.data);
        setAnswered((items) => [...items, { question: current, result: response.data }]);
        setPhase("feedback");
      } catch (err: any) {
        const message = err?.response?.data?.detail || "Không chấm được bài. Thử lại giúp mình nhé.";
        setError(message);
        setPhase("answering");
        toast(message, "error");
      }
    },
    [api, current, startedAt]
  );

  const next = useCallback(() => {
    const done = answered.length;
    if (done >= total) {
      setPhase("summary");
      return;
    }
    void fetchQuestion(sessionRef.current);
  }, [answered.length, fetchQuestion, total]);

  const correctCount = answered.filter((item) => item.result.is_correct).length;
  const earnedXp = answered.reduce((sum, item) => sum + (item.result.xp_awarded || 0), 0);

  if (!token) {
    return (
      <Card className="p-6">
        <EmptyState
          icon={<Dumbbell className="w-10 h-10 mx-auto" />}
          title="Luyện tập bài này"
          description={`${total} câu luyện bám sát nội dung bài học. Đăng nhập để lưu kết quả và nhận XP.`}
          action={
            <Link to="/login">
              <Button>
                <LogIn className="w-4 h-4" /> Đăng nhập để luyện
              </Button>
            </Link>
          }
        />
      </Card>
    );
  }

  return (
    <Card className="p-5 md:p-6" id="luyen-tap">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div className="flex items-center gap-2">
          <div className="w-9 h-9 rounded-lg bg-primary-100 dark:bg-primary-900/40 flex items-center justify-center">
            <Dumbbell className="w-5 h-5 text-primary-600 dark:text-primary-300" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">Luyện tập bài này</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {total} câu · {questionType === "trac_nghiem" ? "Trắc nghiệm" : "Tự luận"} · chấm điểm ngay
            </p>
          </div>
        </div>
        {phase !== "idle" && phase !== "summary" && (
          <Badge variant="info">
            Câu {Math.min(answered.length + 1, total)}/{total}
          </Badge>
        )}
      </div>

      {phase === "idle" && (
        <div className="rounded-xl border border-dashed border-slate-200 dark:border-slate-700 p-5 text-center">
          <p className="text-sm text-slate-600 dark:text-slate-300 mb-3">
            Hoàn thành {total} câu ngắn để kiểm tra mức hiểu bài. Mỗi câu đúng được cộng XP như phần Luyện tập.
          </p>
          <Button onClick={start}>
            <Sparkles className="w-4 h-4" /> Bắt đầu luyện {total} câu
          </Button>
        </div>
      )}

      {phase === "loading" && (
        <div className="space-y-3" aria-label="Đang tạo câu hỏi">
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-6 w-3/4" />
          <Skeleton className="h-24 w-full" />
        </div>
      )}

      {phase === "error" && (
        <div className="rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-4 text-sm text-red-700 dark:text-red-300">
          <p className="mb-2">{error}</p>
          <Button size="sm" variant="secondary" onClick={() => fetchQuestion(sessionRef.current)}>
            Thử lại
          </Button>
        </div>
      )}

      {current && (phase === "answering" || phase === "grading" || phase === "feedback") && (
        <div className="space-y-3">
          <QuestionCard
            question={current}
            index={answered.length + (phase === "feedback" ? 0 : 1)}
            total={total}
            startedAt={startedAt}
            phase={phase}
            error={error}
            onSubmit={submit}
            onRetry={() => fetchQuestion(sessionRef.current)}
          />
          {phase === "feedback" && result && (
            <ResultPanel
              question={current}
              result={result}
              isLast={answered.length >= total}
              onNext={next}
            />
          )}
        </div>
      )}

      {phase === "summary" && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-700 p-6 text-center">
          <div className="w-12 h-12 rounded-full bg-green-100 dark:bg-green-900/30 flex items-center justify-center mx-auto mb-3">
            <PartyPopper className="w-6 h-6 text-green-600 dark:text-green-400" />
          </div>
          <h3 className="text-lg font-semibold text-slate-900 dark:text-white">
            Đã luyện xong {answered.length}/{total} câu
          </h3>
          <p className="text-sm text-slate-600 dark:text-slate-300 mt-1">
            Đúng <b className="text-green-600 dark:text-green-400">{correctCount}</b> câu
            {earnedXp > 0 && (
              <>
                {" · "}
                <span className="inline-flex items-center gap-1 font-medium text-primary-600 dark:text-primary-300">
                  <Sparkles className="w-3.5 h-3.5" /> +{earnedXp} XP
                </span>
              </>
            )}
          </p>

          {answered.some((item) => !item.result.is_correct) && (
            <details className="mt-3 text-left rounded-lg border border-slate-200 dark:border-slate-700 p-3">
              <summary className="cursor-pointer text-sm font-medium text-slate-700 dark:text-slate-200">
                Xem lại câu sai
              </summary>
              <ul className="mt-2 space-y-1.5 text-sm text-slate-600 dark:text-slate-300">
                {answered
                  .filter((item) => !item.result.is_correct)
                  .map((item, index) => (
                    <li key={index}>
                      <span className="font-medium">Câu {answered.indexOf(item) + 1}:</span>{" "}
                      đáp án đúng <b>{item.result.correct_answer ? <MathText text={withMath(item.result.correct_answer)} className="inline-block align-middle" /> : "—"}</b>
                    </li>
                  ))}
              </ul>
            </details>
          )}

          <div className="mt-5 flex flex-col sm:flex-row items-center justify-center gap-2">
            <Button onClick={onComplete} isLoading={completing}>
              <CheckCircle2 className="w-4 h-4" /> Hoàn thành bài học
            </Button>
            <Button variant="secondary" onClick={start}>
              <RotateCcw className="w-4 h-4" /> Luyện lại
            </Button>
          </div>
        </div>
      )}
    </Card>
  );
}
