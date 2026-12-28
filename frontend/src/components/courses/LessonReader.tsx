import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Clock3,
  GraduationCap,
  Lightbulb,
  ListChecks,
  LogIn,
  Sigma,
  Sparkles,
  Target,
} from "lucide-react";
import { useAPI } from "../../context/APIContext";
import { getApiClient } from "../../services/api";
import { toast } from "../Toast";
import { Badge, Button, Card } from "../ui";
import { MathText, MathExpr } from "../MathExpr";
import { LessonPractice } from "./LessonPractice";
import type { LessonCompleteResult, LessonDetail } from "../../types/course";

interface Props {
  lesson: LessonDetail;
  onCompleted: () => void;
}

/** Nội dung bài học: mục tiêu, lý thuyết, công thức, ví dụ, luyện tập và XP. */
export function LessonReader({ lesson, onCompleted }: Props) {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const navigate = useNavigate();
  const [completing, setCompleting] = useState(false);

  const lessonXp = lesson.grade !== null && lesson.grade <= 5 ? 10 : 15;

  const complete = async () => {
    if (!token) {
      toast("Đăng nhập để lưu tiến độ và nhận XP", "info");
      navigate("/login");
      return;
    }
    setCompleting(true);
    try {
      const response = await api.post<LessonCompleteResult>(
        `/api/courses/lessons/${lesson.id}/complete`
      );
      const data = response.data;
      if (data.xp_awarded > 0) {
        toast(`Hoàn thành bài học · +${data.xp_awarded} XP`, "success");
      } else {
        toast("Bài học này đã được tính XP trước đó", "info");
      }
      onCompleted();
    } catch (err: any) {
      toast(err?.response?.data?.detail || "Không lưu được tiến độ. Thử lại giúp mình nhé.", "error");
    } finally {
      setCompleting(false);
    }
  };

  return (
    <div className="space-y-5">
      <Card className="p-5 md:p-7">
        <div className="flex flex-wrap items-center gap-2 mb-3 text-xs text-slate-500 dark:text-slate-400">
          <Link to="/courses" className="hover:text-primary-600 inline-flex items-center gap-1">
            <BookOpen className="w-3.5 h-3.5" /> Khóa học
          </Link>
          <span>/</span>
          <Link
            to={`/courses/${lesson.course_slug}`}
            className="hover:text-primary-600 truncate max-w-[180px]"
          >
            {lesson.course_title}
          </Link>
          <span>/</span>
          <span className="text-slate-400 dark:text-slate-500">Chương: {lesson.chapter_title}</span>
        </div>

        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h1 className="text-2xl md:text-3xl font-bold text-slate-900 dark:text-white leading-tight">
              {lesson.title}
            </h1>
            <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
              {lesson.grade !== null && (
                <Badge variant="info">
                  <GraduationCap className="w-3.5 h-3.5 mr-1" />
                  {lesson.grade === 0 ? "Mầm non" : `Lớp ${lesson.grade}`}
                </Badge>
              )}
              <span className="inline-flex items-center gap-1 text-slate-500 dark:text-slate-400">
                <Clock3 className="w-3.5 h-3.5" /> {lesson.estimated_minutes ?? 10} phút
              </span>
              {lesson.is_completed && (
                <Badge variant="success">
                  <CheckCircle2 className="w-3.5 h-3.5 mr-1" /> Đã hoàn thành
                </Badge>
              )}
            </div>
          </div>
        </div>

        {lesson.summary && (
          <div className="mt-5 rounded-xl bg-primary-50 dark:bg-primary-900/20 border border-primary-100 dark:border-primary-900/40 p-4 text-sm text-primary-900 dark:text-primary-200">
            <MathText text={lesson.summary} />
          </div>
        )}

        {lesson.objectives.length > 0 && (
          <div className="mt-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-700 dark:text-slate-200 mb-2">
              <Target className="w-4 h-4 text-primary-600 dark:text-primary-300" /> Mục tiêu bài học
            </div>
            <ul className="grid gap-1.5 sm:grid-cols-2">
              {lesson.objectives.map((objective, index) => (
                <li
                  key={index}
                  className="flex items-start gap-2 text-sm text-slate-600 dark:text-slate-300"
                >
                  <CheckCircle2 className="w-4 h-4 mt-0.5 shrink-0 text-green-500" />
                  <span>{objective}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="mt-6 text-[15px] text-slate-700 dark:text-slate-200">
          <MathText text={lesson.content} className="space-y-1.5" />
        </div>
      </Card>

      {lesson.formulas.length > 0 && (
        <Card className="p-5 md:p-6">
          <div className="flex items-center gap-2 mb-4">
            <div className="w-9 h-9 rounded-lg bg-violet-100 dark:bg-violet-900/30 flex items-center justify-center">
              <Sigma className="w-5 h-5 text-violet-600 dark:text-violet-300" />
            </div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              Công thức cần nhớ
            </h2>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {lesson.formulas.map((formula, index) => (
              <div
                key={index}
                className="rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50/60 dark:bg-slate-800/40 p-4"
              >
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400 mb-2">
                  {formula.name}
                </p>
                <div className="overflow-x-auto text-slate-900 dark:text-slate-100">
                  <MathExpr expr={formula.latex} displayMode />
                </div>
                {formula.note && (
                  <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">{formula.note}</p>
                )}
              </div>
            ))}
          </div>
        </Card>
      )}

      {lesson.examples.length > 0 && (
        <Card className="p-5 md:p-6">
          <div className="flex items-center gap-2 mb-4">
            <div className="w-9 h-9 rounded-lg bg-amber-100 dark:bg-amber-900/30 flex items-center justify-center">
              <Lightbulb className="w-5 h-5 text-amber-600 dark:text-amber-300" />
            </div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">Ví dụ minh họa</h2>
          </div>
          <div className="space-y-3">
            {lesson.examples.map((example, index) => (
              <div
                key={index}
                className="rounded-xl border border-slate-200 dark:border-slate-700 p-4"
              >
                <div className="flex items-start gap-2">
                  <span className="shrink-0 w-6 h-6 rounded-full bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300 text-xs font-bold flex items-center justify-center">
                    {index + 1}
                  </span>
                  <div className="text-sm text-slate-800 dark:text-slate-100 font-medium">
                    <MathText text={example.prompt} />
                  </div>
                </div>
                <details className="mt-2 pl-8">
                  <summary className="cursor-pointer text-sm text-primary-600 dark:text-primary-300 select-none">
                    Xem lời giải
                  </summary>
                  <div className="mt-2 text-sm text-slate-600 dark:text-slate-300 space-y-1">
                    <MathText text={example.solution} />
                    {example.answer && (
                      <div className="flex flex-wrap items-baseline gap-1 font-medium text-slate-800 dark:text-slate-100">
                        <span>Đáp án:</span>
                        <MathText text={example.answer} />
                      </div>
                    )}
                  </div>
                </details>
              </div>
            ))}
          </div>
        </Card>
      )}

      <LessonPractice lesson={lesson} onComplete={() => void complete()} completing={completing} />

      <Card className="p-5 md:p-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="flex items-start gap-3">
            <div
              className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${
                lesson.is_completed
                  ? "bg-green-100 dark:bg-green-900/30"
                  : "bg-primary-100 dark:bg-primary-900/40"
              }`}
            >
              {lesson.is_completed ? (
                <CheckCircle2 className="w-5 h-5 text-green-600 dark:text-green-400" />
              ) : (
                <ListChecks className="w-5 h-5 text-primary-600 dark:text-primary-300" />
              )}
            </div>
            <div>
              <p className="font-semibold text-slate-900 dark:text-white">
                {lesson.is_completed ? "Bạn đã hoàn thành bài này" : "Xong bài rồi? Đánh dấu để nhận XP"}
              </p>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
                {lesson.is_completed
                  ? "Tiến độ đã được lưu vào tài khoản của bạn."
                  : `Hoàn thành bài học được cộng ${lessonXp} XP (chỉ tính lần đầu).`}
              </p>
            </div>
          </div>

          {lesson.is_completed ? (
            lesson.next_lesson ? (
              <Link to={`/courses/${lesson.course_slug}/lessons/${lesson.next_lesson.slug}`}>
                <Button>
                  Bài tiếp theo <ArrowRight className="w-4 h-4" />
                </Button>
              </Link>
            ) : (
              <Link to={`/courses/${lesson.course_slug}`}>
                <Button variant="secondary">Về khóa học</Button>
              </Link>
            )
          ) : token ? (
            <Button onClick={() => void complete()} isLoading={completing}>
              <Sparkles className="w-4 h-4" /> Hoàn thành bài học
            </Button>
          ) : (
            <Link to="/login">
              <Button>
                <LogIn className="w-4 h-4" /> Đăng nhập để nhận XP
              </Button>
            </Link>
          )}
        </div>
      </Card>

      <div className="flex items-center justify-between gap-3 pb-4">
        {lesson.prev_lesson ? (
          <Link
            to={`/courses/${lesson.course_slug}/lessons/${lesson.prev_lesson.slug}`}
            className="group inline-flex items-center gap-2 text-sm text-slate-500 hover:text-primary-600 dark:text-slate-400"
          >
            <ArrowLeft className="w-4 h-4 transition group-hover:-translate-x-0.5" />
            <span className="min-w-0">
              <span className="block text-[11px] uppercase tracking-wide text-slate-400">Bài trước</span>
              <span className="block truncate max-w-[200px]">{lesson.prev_lesson.title}</span>
            </span>
          </Link>
        ) : (
          <span />
        )}
        {lesson.next_lesson && (
          <Link
            to={`/courses/${lesson.course_slug}/lessons/${lesson.next_lesson.slug}`}
            className="group inline-flex items-center gap-2 text-right text-sm text-slate-500 hover:text-primary-600 dark:text-slate-400"
          >
            <span className="min-w-0">
              <span className="block text-[11px] uppercase tracking-wide text-slate-400">Bài sau</span>
              <span className="block truncate max-w-[200px]">{lesson.next_lesson.title}</span>
            </span>
            <ArrowRight className="w-4 h-4 transition group-hover:translate-x-0.5" />
          </Link>
        )}
      </div>
    </div>
  );
}
