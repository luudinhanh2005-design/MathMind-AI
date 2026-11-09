import { useState, useEffect } from "react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

export default function Courses() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [courses, setCourses] = useState<any[]>([]);
  const [selectedCourse, setSelectedCourse] = useState<any>(null);
  const [selectedLesson, setSelectedLesson] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const load = async () => {
      try {
        const res = await api.get("/api/courses");
        setCourses(res.data || []);
      } catch (err) {
        setError("Không tải được khóa học");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const loadCourseDetail = async (courseId: number) => {
    try {
      const res = await api.get(`/api/courses/${courseId}`);
      setSelectedCourse(res.data);
      setSelectedLesson(null);
    } catch (err) {
      setError("Không tải được chi tiết khóa học");
    }
  };

  const loadLesson = async (lessonId: number) => {
    try {
      const res = await api.get(`/api/courses/lessons/${lessonId}`);
      setSelectedLesson(res.data);
    } catch (err) {
      setError("Không tải được bài học");
    }
  };

  if (loading) return <div className="py-10 text-center text-gray-500">Đang tải...</div>;

  return (
    <div className="max-w-6xl mx-auto py-6">
      <h2 className="text-2xl font-bold text-gray-900 mb-6">Khóa học & Thư viện</h2>
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 p-4 rounded mb-4">
          {error}
        </div>
      )}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Course list */}
        <div className="bg-white p-4 rounded-lg shadow border border-gray-200 lg:col-span-1">
          <h3 className="text-sm font-semibold text-gray-700 mb-3">Danh sách khóa học</h3>
          <div className="space-y-2">
            {courses.map((c) => (
              <button
                key={c.id}
                onClick={() => loadCourseDetail(c.id)}
                className={`w-full text-left p-3 rounded border transition ${
                  selectedCourse?.id === c.id
                    ? "bg-indigo-50 border-indigo-200 text-indigo-700"
                    : "bg-gray-50 border-gray-100 hover:bg-gray-100"
                }`}
              >
                <p className="text-sm font-medium">{c.title}</p>
                <p className="text-xs text-gray-500 mt-1">{c.level}</p>
              </button>
            ))}
            {courses.length === 0 && (
              <p className="text-sm text-gray-500">Chưa có khóa học</p>
            )}
          </div>
        </div>

        {/* Course detail / lesson view */}
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200 lg:col-span-3">
          {selectedLesson ? (
            <div>
              <button
                onClick={() => setSelectedLesson(null)}
                className="text-sm text-indigo-600 hover:underline mb-4"
              >
                ← Quay lại
              </button>
              <h3 className="text-xl font-bold text-gray-900 mb-4">
                {selectedLesson.title}
              </h3>
              <div className="prose prose-sm max-w-none text-gray-800 whitespace-pre-wrap">
                {selectedLesson.content}
              </div>
            </div>
          ) : selectedCourse ? (
            <div>
              <h3 className="text-xl font-bold text-gray-900 mb-2">
                {selectedCourse.title}
              </h3>
              <p className="text-sm text-gray-600 mb-6">{selectedCourse.description}</p>
              <div className="space-y-4">
                {selectedCourse.chapters?.map((ch: any) => (
                  <div key={ch.id}>
                    <h4 className="text-sm font-semibold text-gray-700 mb-2">
                      {ch.title}
                    </h4>
                    <div className="space-y-2 ml-4">
                      {ch.lessons?.map((lesson: any) => (
                        <button
                          key={lesson.id}
                          onClick={() => loadLesson(lesson.id)}
                          className="block w-full text-left p-2 text-sm text-gray-700 hover:bg-gray-50 rounded border border-gray-100"
                        >
                          {lesson.title}
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="text-center text-gray-500 py-10">
              <p>Chọn một khóa học để xem nội dung</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
