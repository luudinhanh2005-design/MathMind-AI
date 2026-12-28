import { ArrowRight, BookOpen, CheckCircle2, Lightbulb, Play } from "lucide-react";
import { Link } from "react-router-dom";
import { MathText } from "../MathExpr";
import { Badge, Button, Card, Skeleton } from "../ui";
import { withMath } from "./math";
import type { GeneratedQuestion, PracticeToday } from "../../types/practice";

interface Props {
  today: PracticeToday | null;
  loading: boolean;
  onPracticeTopic: (topic: string, difficulty: string) => void;
  onPracticeQuestion: (question: GeneratedQuestion, topic: string, difficulty: string) => void;
}

export function TodaySuggestions({ today, loading, onPracticeTopic, onPracticeQuestion }: Props) {
  if (loading && !today) {
    return (
      <Card className="p-5 mb-6 space-y-3">
        <Skeleton className="h-4 w-32" />
        <Skeleton className="h-6 w-2/3" />
        <Skeleton className="h-20 w-full" />
      </Card>
    );
  }
  if (!today) return null;

  return (
    <Card className="p-5 mb-6" data-testid="today-suggestions">
      <div className="flex items-center gap-2 mb-3">
        <Lightbulb className="w-4 h-4 text-amber-500" />
        <h2 className="text-sm font-semibold text-slate-700 dark:text-slate-200">Gợi ý hôm nay</h2>
        {today.weakest_topic && (
          <Badge variant="warning">
            Chủ đề yếu nhất: {today.weakest_topic.label} · {today.weakest_topic.accuracy}%
          </Badge>
        )}
      </div>

      <div className="rounded-lg bg-amber-50/60 dark:bg-amber-900/10 border border-amber-200/70 dark:border-amber-800/50 p-3 mb-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-slate-700 dark:text-slate-200">
            Ôn lại: {today.focus_topic}{" "}
            <span className="text-slate-400 font-normal">· độ khó {today.suggested_difficulty}</span>
          </p>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{today.reason}</p>
        </div>
        <Button
          size="sm"
          className="shrink-0"
          onClick={() => onPracticeTopic(today.focus_topic, today.suggested_difficulty)}
        >
          <Play className="w-3.5 h-3.5" /> Luyện chủ đề này
        </Button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {today.questions.length > 0 && (
          <div>
            <h3 className="text-xs font-medium uppercase tracking-wide text-slate-400 mb-2">
              Bài luyện đề xuất
            </h3>
            <ul className="space-y-2">
              {today.questions.map((question) => (
                <li
                  key={question.question_id}
                  className="rounded-lg border border-slate-200 dark:border-slate-700 p-3 flex items-start justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="text-sm text-slate-700 dark:text-slate-200 line-clamp-2">
                      <MathText text={withMath(question.question)} />
                    </div>
                    <div className="text-[11px] text-slate-400 mt-1">
                      {question.topic} · {question.difficulty}
                    </div>
                  </div>
                  <Button
                    size="sm"
                    variant="secondary"
                    className="shrink-0"
                    onClick={() => onPracticeQuestion(question, today.focus_topic, today.suggested_difficulty)}
                  >
                    Làm ngay
                  </Button>
                </li>
              ))}
            </ul>
          </div>
        )}

        {today.lessons.length > 0 && (
          <div>
            <h3 className="text-xs font-medium uppercase tracking-wide text-slate-400 mb-2">
              Bài học liên quan
            </h3>
            <ul className="space-y-2">
              {today.lessons.map((lesson) => (
                <li key={lesson.lesson_id}>
                  <Link
                    to={`/courses/${lesson.course_slug}/lessons/${lesson.slug}`}
                    className="rounded-lg border border-slate-200 dark:border-slate-700 p-3 flex items-center justify-between gap-3 hover:border-primary-400 transition"
                  >
                    <div className="min-w-0">
                      <div className="text-sm font-medium text-slate-700 dark:text-slate-200 truncate">
                        {lesson.title}
                      </div>
                      <div className="text-[11px] text-slate-400 mt-0.5 flex items-center gap-1.5">
                        <BookOpen className="w-3 h-3" />
                        <span className="truncate">{lesson.course_title}</span>
                        {lesson.estimated_minutes ? <span>· {lesson.estimated_minutes} phút</span> : null}
                      </div>
                    </div>
                    {lesson.is_completed ? (
                      <CheckCircle2 className="w-4 h-4 text-green-500 shrink-0" aria-label="Đã hoàn thành" />
                    ) : (
                      <ArrowRight className="w-4 h-4 text-slate-400 shrink-0" />
                    )}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </Card>
  );
}
