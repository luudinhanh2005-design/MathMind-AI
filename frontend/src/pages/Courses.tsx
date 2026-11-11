import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Clock3,
  GraduationCap,
  Layers,
  PlayCircle,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Badge, Button, Card, EmptyState, LoadingCard, PageHeader, Skeleton } from "../components/ui";
import { CourseOutline } from "../components/courses/CourseOutline";
import {
  STAGE_LABEL,
  STAGE_ORDER,
  STAGE_STYLE,
  type CourseDetail,
  type CourseSummary,
} from "../types/course";

function stageStyle(stage: string | null) {
  return STAGE_STYLE[stage ?? "tieu_hoc"] ?? STAGE_STYLE.tieu_hoc;
}

function gradeLabel(course: CourseSummary | CourseDetail): string {
  if (course.grade === null) return course.level ?? "Toán";
  return course.grade === 0 ? "Mầm non" : `Lớp ${course.grade}`;
}

function ProgressBar({ percent, className = "" }: { percent: number; className?: string }) {
  return (
    <div className={`h-2 w-full rounded-full bg-slate-100 dark:bg-slate-700 overflow-hidden ${className}`}>
      <div
        className="h-full rounded-full bg-gradient-to-r from-primary-500 to-primary-600 transition-all"
        style={{ width: `${Math.min(100, Math.max(0, percent))}%` }}
      />
    </div>
  );
}

function CourseCard({ course }: { course: CourseSummary }) {
  const style = stageStyle(course.stage);
  const done = course.progress_percent >= 100;

  return (
    <Link
      to={`/courses/${course.slug}`}
      className="card group p-0 overflow-hidden hover:shadow-lg hover:-translate-y-0.5 transition-all duration-200 flex flex-col"
    >
      <div className={`h-1.5 w-full bg-gradient-to-r ${style.ring}`} />
      <div className="p-5 flex flex-col flex-1">
        <div className="flex items-center justify-between gap-2 mb-2">
          <span className={`inline-flex items-center gap-1 text-xs font-medium px-2.5 py-0.5 rounded-full ${style.badge}`}>
            <GraduationCap className="w-3.5 h-3.5" /> {gradeLabel(course)}
          </span>
          <span className="text-[11px] text-slate-400 inline-flex items-center gap-1">
            <Layers className="w-3 h-3" /> {course.lessons_count} bài
          </span>
        </div>

        <h3 className="text-lg font-semibold text-slate-900 dark:text-white group-hover:text-primary-600 dark:group-hover:text-primary-300 transition">
          {course.title}
        </h3>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400 line-clamp-2 min-h-[2.5rem]">
          {course.description}
        </p>

        <div className="mt-4">
          <div className="flex items-center justify-between text-[11px] mb-1.5">
            <span className="text-slate-400">
              {course.completed_lessons}/{course.lessons_count} bài đã học
            </span>
            <span className="font-medium text-slate-500 dark:text-slate-400">
              {Math.round(course.progress_percent)}%
            </span>
          </div>
          <ProgressBar percent={course.progress_percent} />
        </div>

        <div className="mt-4 flex items-center justify-between">
          <span className="inline-flex items-center gap-1 text-xs font-medium text-primary-600 dark:text-primary-300">
            {done ? "Ôn lại" : course.completed_lessons > 0 ? "Học tiếp" : "Bắt đầu"}
            <ArrowRight className="w-3.5 h-3.5 transition group-hover:translate-x-0.5" />
          </span>
          <span className="text-[11px] text-slate-400">
            {done ? "Xem lại khóa học" : "Vào khóa học"}
          </span>
        </div>
      </div>
    </Link>
  );
}

function CourseListPage() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [courses, setCourses] = useState<CourseSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [stageFilter, setStageFilter] = useState<string>("all");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const response = await api.get<CourseSummary[]>("/api/courses");
      setCourses(response.data);
      setError("");
    } catch {
      setError("Không tải được danh sách khóa học. Kiểm tra kết nối rồi thử lại.");
    } finally {
      setLoading(false);
    }
  }, [api]);

  useEffect(() => {
    void load();
  }, [load, token]);

  const totalLessons = courses.reduce((sum, course) => sum + course.lessons_count, 0);
  const totalCompleted = courses.reduce((sum, course) => sum + course.completed_lessons, 0);
  const overallPercent = totalLessons ? (totalCompleted / totalLessons) * 100 : 0;

  const filtered =
    stageFilter === "all" ? courses : courses.filter((course) => course.stage === stageFilter);

  return (
    <div className="max-w-6xl mx-auto">
      <PageHeader
        title="Khóa học"
        subtitle="Lộ trình 13 khóa từ mầm non đến lớp 12 — bài học ngắn, có ví dụ và luyện tập ngay"
        action={
          totalLessons > 0 ? (
            <div className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
              <Badge variant="success">
                <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                {totalCompleted}/{totalLessons} bài
              </Badge>
              <span>{Math.round(overallPercent)}% hoàn thành</span>
            </div>
          ) : undefined
        }
      />

      <div className="mb-5 flex flex-wrap items-center gap-2">
        {[
          { id: "all", label: "Tất cả", count: courses.length },
          ...STAGE_ORDER.map((stage) => ({
            id: stage,
            label: STAGE_LABEL[stage],
            count: courses.filter((course) => course.stage === stage).length,
          })),
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setStageFilter(tab.id)}
            aria-pressed={stageFilter === tab.id}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-sm border transition ${
              stageFilter === tab.id
                ? "bg-primary-600 border-primary-600 text-white shadow-sm"
                : "bg-white dark:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:border-primary-300"
            }`}
          >
            {tab.label}
            <span
              className={`text-[11px] ${
                stageFilter === tab.id ? "text-white/80" : "text-slate-400"
              }`}
            >
              {tab.count}
            </span>
          </button>
        ))}
      </div>

      {loading && (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((item) => (
            <LoadingCard key={item} className="h-56" />
          ))}
        </div>
      )}

      {!loading && error && (
        <Card className="p-8">
          <EmptyState
            icon={<AlertTriangle className="w-10 h-10 mx-auto" />}
            title="Chưa tải được khóa học"
            description={error}
            action={
              <Button onClick={() => void load()}>
                <RefreshCw className="w-4 h-4" /> Thử lại
              </Button>
            }
          />
        </Card>
      )}

      {!loading && !error && filtered.length === 0 && (
        <Card className="p-8">
          <EmptyState
            icon={<BookOpen className="w-10 h-10 mx-auto" />}
            title="Chưa có khóa học"
            description="Nội dung đang được cập nhật. Hãy quay lại sau nhé."
          />
        </Card>
      )}

      {!loading && !error && filtered.length > 0 && (
        <div className="space-y-8">
          {STAGE_ORDER.filter((stage) => filtered.some((course) => course.stage === stage)).map(
            (stage) => {
              const group = filtered
                .filter((course) => course.stage === stage)
                .sort((a, b) => a.order_index - b.order_index);
              const style = stageStyle(stage);
              return (
                <section key={stage}>
                  <div className="flex items-center gap-2 mb-3">
                    <span className={`w-2.5 h-2.5 rounded-full bg-gradient-to-r ${style.ring}`} />
                    <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      {STAGE_LABEL[stage]}
                    </h2>
                    <span className="text-xs text-slate-400">({group.length} khóa)</span>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                    {group.map((course) => (
                      <CourseCard key={course.id} course={course} />
                    ))}
                  </div>
                </section>
              );
            }
          )}
        </div>
      )}
    </div>
  );
}

function CourseDetailPage({ slug }: { slug: string }) {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [course, setCourse] = useState<CourseDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const response = await api.get<CourseDetail>(`/api/courses/${slug}`);
      setCourse(response.data);
      setError("");
    } catch (err: any) {
      setError(
        err?.response?.status === 404
          ? "Không tìm thấy khóa học này."
          : "Không tải được khóa học. Kiểm tra kết nối rồi thử lại."
      );
    } finally {
      setLoading(false);
    }
  }, [api, slug]);

  useEffect(() => {
    void load();
  }, [load, token]);

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto space-y-4">
        <Skeleton className="h-4 w-32" />
        <Card className="p-6 space-y-3">
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-8 w-1/2" />
          <Skeleton className="h-4 w-3/4" />
          <Skeleton className="h-2 w-full" />
        </Card>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <LoadingCard className="lg:col-span-2 h-64" />
          <LoadingCard className="h-64" />
        </div>
      </div>
    );
  }

  if (error || !course) {
    return (
      <div className="max-w-2xl mx-auto">
        <Card className="p-8 text-center">
          <AlertTriangle className="w-10 h-10 text-amber-500 mx-auto mb-3" />
          <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
            {error || "Không tìm thấy khóa học"}
          </h2>
          <div className="mt-4 flex items-center justify-center gap-2">
            <Button variant="secondary" onClick={() => void load()}>
              <RefreshCw className="w-4 h-4" /> Thử lại
            </Button>
            <Link to="/courses">
              <Button variant="ghost">
                <ArrowLeft className="w-4 h-4" /> Tất cả khóa học
              </Button>
            </Link>
          </div>
        </Card>
      </div>
    );
  }

  const style = stageStyle(course.stage);
  const totalMinutes = course.chapters.reduce(
    (sum, chapter) =>
      sum + chapter.lessons.reduce((chapterSum, lesson) => chapterSum + (lesson.estimated_minutes ?? 10), 0),
    0
  );
  const firstLesson = course.chapters.flatMap((chapter) => chapter.lessons)[0];
  const targetSlug = course.next_lesson_slug ?? firstLesson?.slug ?? null;
  const done = course.progress_percent >= 100;

  return (
    <div className="max-w-6xl mx-auto">
      <Link
        to="/courses"
        className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-primary-600 dark:text-slate-400 mb-4"
      >
        <ArrowLeft className="w-4 h-4" /> Tất cả khóa học
      </Link>

      <Card className="p-0 overflow-hidden mb-5">
        <div className={`h-2 w-full bg-gradient-to-r ${style.ring}`} />
        <div className="p-6 md:p-7">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="min-w-0">
              <span className={`inline-flex items-center gap-1 text-xs font-medium px-2.5 py-0.5 rounded-full ${style.badge}`}>
                <GraduationCap className="w-3.5 h-3.5" /> {gradeLabel(course)}
              </span>
              <h1 className="mt-3 text-2xl md:text-3xl font-bold text-slate-900 dark:text-white">
                {course.title}
              </h1>
              <p className="mt-2 text-sm text-slate-500 dark:text-slate-400 max-w-2xl">
                {course.description}
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-slate-500 dark:text-slate-400">
                <span className="inline-flex items-center gap-1">
                  <Layers className="w-3.5 h-3.5" /> {course.chapters_count} chương · {course.lessons_count} bài
                </span>
                <span className="inline-flex items-center gap-1">
                  <Clock3 className="w-3.5 h-3.5" /> khoảng {totalMinutes} phút
                </span>
                {course.completed_lessons > 0 && (
                  <span className="inline-flex items-center gap-1 text-green-600 dark:text-green-400">
                    <CheckCircle2 className="w-3.5 h-3.5" /> {course.completed_lessons} bài đã hoàn thành
                  </span>
                )}
              </div>
            </div>

            {targetSlug && (
              <Link to={`/courses/${course.slug}/lessons/${targetSlug}`}>
                <Button size="lg">
                  {done ? <PlayCircle className="w-5 h-5" /> : course.completed_lessons > 0 ? <Sparkles className="w-5 h-5" /> : <PlayCircle className="w-5 h-5" />}
                  {done ? "Học lại từ đầu" : course.completed_lessons > 0 ? "Học tiếp" : "Bắt đầu học"}
                </Button>
              </Link>
            )}
          </div>

          <div className="mt-5">
            <div className="flex items-center justify-between text-xs mb-1.5">
              <span className="text-slate-500 dark:text-slate-400">Tiến độ khóa học</span>
              <span className="font-medium text-slate-600 dark:text-slate-300">
                {course.completed_lessons}/{course.lessons_count} bài · {Math.round(course.progress_percent)}%
              </span>
            </div>
            <ProgressBar percent={course.progress_percent} />
          </div>
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <Card className="p-5 lg:col-span-2">
          <div className="flex items-center gap-2 mb-4">
            <BookOpen className="w-4 h-4 text-primary-600 dark:text-primary-300" />
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">Nội dung khóa học</h2>
          </div>
          <CourseOutline course={course} />
        </Card>

        <div className="space-y-4">
          <Card className="p-5">
            <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200 mb-3">
              Tiến độ của bạn
            </h3>
            <div className="flex items-end justify-between mb-2">
              <span className="text-3xl font-bold text-slate-900 dark:text-white">
                {Math.round(course.progress_percent)}%
              </span>
              <span className="text-xs text-slate-400">{course.lessons_count} bài học</span>
            </div>
            <ProgressBar percent={course.progress_percent} />
            <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
              {done
                ? "Bạn đã hoàn thành toàn bộ khóa học. Ôn lại bất cứ bài nào để củng cố kiến thức."
                : course.completed_lessons > 0
                ? "Tiếp tục lộ trình để giữ nhịp học đều đặn."
                : "Bắt đầu bài đầu tiên, mỗi bài chỉ 10–20 phút."}
            </p>
          </Card>

          <Card className={`p-5 ${style.soft}`}>
            <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200 mb-2">
              Cách học hiệu quả
            </h3>
            <ul className="space-y-2 text-xs text-slate-600 dark:text-slate-300">
              <li className="flex gap-2">
                <span className="text-primary-600">1.</span> Đọc mục tiêu và phần lý thuyết ngắn.
              </li>
              <li className="flex gap-2">
                <span className="text-primary-600">2.</span> Xem ví dụ, tự làm lại trước khi mở lời giải.
              </li>
              <li className="flex gap-2">
                <span className="text-primary-600">3.</span> Luyện 3–4 câu cuối bài và bấm hoàn thành để nhận XP.
              </li>
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}

export default function Courses() {
  const { courseSlug } = useParams<{ courseSlug?: string }>();
  return courseSlug ? <CourseDetailPage slug={courseSlug} /> : <CourseListPage />;
}
