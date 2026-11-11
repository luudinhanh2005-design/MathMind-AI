import { Link } from "react-router-dom";
import { CheckCircle2, Circle, Clock3 } from "lucide-react";
import type { CourseDetail } from "../../types/course";

interface Props {
  course: CourseDetail;
  activeLessonSlug?: string | null;
  compact?: boolean;
}

/** Danh sách chương/bài của một khóa học, có đánh dấu bài đã hoàn thành. */
export function CourseOutline({ course, activeLessonSlug, compact = false }: Props) {
  return (
    <div className={compact ? "space-y-4" : "space-y-5"}>
      {course.chapters.map((chapter, chapterIndex) => (
        <section key={chapter.id}>
          <div className="flex items-center justify-between gap-2 mb-2">
            <h3
              className={`font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide ${
                compact ? "text-[11px]" : "text-xs"
              }`}
            >
              Chương {chapterIndex + 1}. {chapter.title}
            </h3>
            <span className="text-[11px] text-slate-400 shrink-0">
              {chapter.lessons.filter((lesson) => lesson.is_completed).length}/
              {chapter.lessons.length}
            </span>
          </div>
          <ol className="space-y-1.5">
            {chapter.lessons.map((lesson) => {
              const slug = lesson.slug ?? String(lesson.id);
              const active = activeLessonSlug === lesson.slug;
              return (
                <li key={lesson.id}>
                  <Link
                    to={`/courses/${course.slug}/lessons/${slug}`}
                    aria-current={active ? "page" : undefined}
                    className={`group flex items-start gap-2.5 rounded-lg border px-3 py-2.5 transition ${
                      active
                        ? "border-primary-300 bg-primary-50 dark:border-primary-700 dark:bg-primary-900/30"
                        : "border-transparent hover:border-slate-200 hover:bg-slate-50 dark:hover:border-slate-700 dark:hover:bg-slate-800/60"
                    }`}
                  >
                    {lesson.is_completed ? (
                      <CheckCircle2 className="w-4 h-4 mt-0.5 shrink-0 text-green-600 dark:text-green-400" />
                    ) : (
                      <Circle className="w-4 h-4 mt-0.5 shrink-0 text-slate-300 dark:text-slate-600" />
                    )}
                    <span className="min-w-0 flex-1">
                      <span
                        className={`block text-sm leading-snug ${
                          active
                            ? "font-semibold text-primary-700 dark:text-primary-300"
                            : "text-slate-700 dark:text-slate-200"
                        }`}
                      >
                        {lesson.title}
                      </span>
                      {!compact && (
                        <span className="mt-0.5 flex items-center gap-1 text-[11px] text-slate-400">
                          <Clock3 className="w-3 h-3" />
                          {lesson.estimated_minutes ?? 10} phút
                        </span>
                      )}
                    </span>
                  </Link>
                </li>
              );
            })}
          </ol>
        </section>
      ))}
    </div>
  );
}
