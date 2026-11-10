import { useState, useEffect } from "react";
import { BookOpen, ChevronRight, ArrowLeft } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Card, PageHeader, EmptyState, Badge, LoadingCard } from "../components/ui";

export default function Courses() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [courses, setCourses] = useState<any[]>([]);
  const [selectedCourse, setSelectedCourse] = useState<any>(null);
  const [selectedLesson, setSelectedLesson] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get("/api/courses").then((r) => setCourses(r.data || [])).catch(() => {}).finally(() => setLoading(false));
  }, []);

  const loadCourseDetail = async (id: number) => {
    try {
      const res = await api.get(`/api/courses/${id}`);
      setSelectedCourse(res.data);
      setSelectedLesson(null);
    } catch {}
  };

  const loadLesson = async (id: number) => {
    try {
      const res = await api.get(`/api/courses/lessons/${id}`);
      setSelectedLesson(res.data);
    } catch {}
  };

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <LoadingCard key={i} className="h-48" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto">
      <PageHeader title="Khóa học" subtitle="Học toán theo lộ trình có cấu trúc" />

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Sidebar courses */}
        <Card className="p-4 h-fit">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3 px-1">Danh sách</h3>
          <div className="space-y-2">
            {courses.length === 0 && <p className="text-sm text-slate-500 px-2">Chưa có khóa học</p>}
            {courses.map((c) => (
              <button key={c.id} onClick={() => loadCourseDetail(c.id)} className={`w-full text-left p-3 rounded-lg transition ${selectedCourse?.id === c.id ? "bg-primary-50 dark:bg-primary-900/30 text-primary-700 dark:text-primary-300" : "hover:bg-slate-50 dark:hover:bg-slate-800"}`}>
                <p className="text-sm font-semibold">{c.title}</p>
                <p className="text-xs text-slate-500 mt-0.5">{c.level}</p>
              </button>
            ))}
          </div>
        </Card>

        {/* Content */}
        <div className="lg:col-span-3">
          {selectedLesson ? (
            <Card className="p-6">
              <button onClick={() => setSelectedLesson(null)} className="text-sm text-primary-600 hover:underline mb-4 flex items-center gap-1"><ArrowLeft className="w-4 h-4" /> Quay lại</button>
              <h3 className="text-2xl font-bold text-slate-900 dark:text-white mb-4">{selectedLesson.title}</h3>
              <div className="prose prose-slate dark:prose-invert max-w-none text-slate-700 dark:text-slate-200 whitespace-pre-wrap">{selectedLesson.content}</div>
            </Card>
          ) : selectedCourse ? (
            <Card className="p-6">
              <div className="flex items-center gap-3 mb-2">
                <div className="w-12 h-12 rounded-xl bg-primary-100 dark:bg-primary-900/40 flex items-center justify-center"><BookOpen className="w-6 h-6 text-primary-600" /></div>
                <div>
                  <h3 className="text-2xl font-bold text-slate-900 dark:text-white">{selectedCourse.title}</h3>
                  <Badge variant="info" className="mt-1">{selectedCourse.level}</Badge>
                </div>
              </div>
              <p className="text-slate-600 dark:text-slate-300 mb-6">{selectedCourse.description}</p>
              <div className="space-y-4">
                {selectedCourse.chapters?.map((ch: any) => (
                  <div key={ch.id}>
                    <h4 className="text-sm font-semibold text-slate-500 uppercase tracking-wide mb-2">{ch.title}</h4>
                    <div className="space-y-2">
                      {ch.lessons?.map((lesson: any) => (
                        <button key={lesson.id} onClick={() => loadLesson(lesson.id)} className="w-full text-left flex items-center justify-between p-3 rounded-lg border border-slate-200 dark:border-slate-700 hover:border-primary-300 dark:hover:border-primary-700 transition">
                          <span className="text-sm text-slate-800 dark:text-slate-100">{lesson.title}</span>
                          <ChevronRight className="w-4 h-4 text-slate-400" />
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          ) : (
            <EmptyState icon={<BookOpen className="w-12 h-12" />} title="Chọn một khóa học" description="Duyệt danh sách bên trái để bắt đầu học" />
          )}
        </div>
      </div>
    </div>
  );
}
