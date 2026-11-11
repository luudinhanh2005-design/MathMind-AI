import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertTriangle, ArrowLeft, Loader2 } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Button, Card, Skeleton } from "../components/ui";
import { CourseOutline } from "../components/courses/CourseOutline";
import { LessonReader } from "../components/courses/LessonReader";
import type { CourseDetail, LessonDetail } from "../types/course";

export default function Lesson() {
  const { courseSlug, lessonSlug } = useParams<{ courseSlug: string; lessonSlug: string }>();
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);

  const [course, setCourse] = useState<CourseDetail | null>(null);
  const [lesson, setLesson] = useState<LessonDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!courseSlug || !lessonSlug) return;
    try {
      const [courseResponse, lessonResponse] = await Promise.all([
        api.get<CourseDetail>(`/api/courses/${courseSlug}`),
        api.get<LessonDetail>(`/api/courses/lessons/${lessonSlug}`),
      ]);
      setCourse(courseResponse.data);
      setLesson(lessonResponse.data);
      setError("");
    } catch (err: any) {
      setError(
        err?.response?.status === 404
          ? "Không tìm thấy bài học này. Có thể nội dung đã được cập nhật."
          : "Không tải được bài học. Kiểm tra kết nối rồi thử lại."
      );
    } finally {
      setLoading(false);
    }
  }, [api, courseSlug, lessonSlug]);

  useEffect(() => {
    setLoading(true);
    void load();
  }, [load]);

  const handleCompleted = useCallback(async () => {
    await load();
  }, [load]);

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-4 gap-6">
        <Card className="p-4 h-fit lg:col-span-1 space-y-3">
          <Skeleton className="h-5 w-2/3" />
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
        </Card>
        <div className="lg:col-span-3 space-y-4">
          <Card className="p-6 space-y-3">
            <Skeleton className="h-4 w-40" />
            <Skeleton className="h-8 w-3/4" />
            <Skeleton className="h-4 w-1/2" />
            <Skeleton className="h-40 w-full" />
          </Card>
        </div>
      </div>
    );
  }

  if (error || !lesson) {
    return (
      <div className="max-w-2xl mx-auto">
        <Card className="p-8 text-center">
          <div className="w-12 h-12 rounded-full bg-amber-100 dark:bg-amber-900/30 flex items-center justify-center mx-auto mb-3">
            <AlertTriangle className="w-6 h-6 text-amber-600 dark:text-amber-400" />
          </div>
          <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
            {error || "Không tìm thấy bài học"}
          </h2>
          <div className="mt-4 flex items-center justify-center gap-2">
            <Button variant="secondary" onClick={() => void load()}>
              <Loader2 className="w-4 h-4" /> Thử lại
            </Button>
            <Link to="/courses">
              <Button variant="ghost">
                <ArrowLeft className="w-4 h-4" /> Về khóa học
              </Button>
            </Link>
          </div>
        </Card>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto">
      <div className="lg:hidden mb-4">
        <details className="card p-4">
          <summary className="cursor-pointer text-sm font-semibold text-slate-700 dark:text-slate-200">
            Nội dung khóa học
          </summary>
          <div className="mt-4">
            {course && (
              <CourseOutline course={course} activeLessonSlug={lesson.slug} compact />
            )}
          </div>
        </details>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <aside className="hidden lg:block lg:col-span-1">
          <Card className="p-4 sticky top-4 max-h-[calc(100vh-2rem)] overflow-y-auto">
            <Link
              to={`/courses/${lesson.course_slug}`}
              className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-primary-600 dark:text-slate-400 mb-3"
            >
              <ArrowLeft className="w-3.5 h-3.5" /> {lesson.course_title}
            </Link>
            {course ? (
              <CourseOutline course={course} activeLessonSlug={lesson.slug} compact />
            ) : (
              <p className="text-sm text-slate-400">Đang tải mục lục...</p>
            )}
          </Card>
        </aside>

        <div className="lg:col-span-3">
          <LessonReader lesson={lesson} onCompleted={() => void handleCompleted()} />
        </div>
      </div>
    </div>
  );
}
