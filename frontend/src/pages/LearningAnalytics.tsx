import { useState, useEffect } from "react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

export default function LearningAnalytics() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [overview, setOverview] = useState<any>(null);
  const [topics, setTopics] = useState<any[]>([]);
  const [timeline, setTimeline] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const load = async () => {
      try {
        const [ov, tp, tl] = await Promise.all([
          api.get("/api/analytics/overview"),
          api.get("/api/analytics/topics"),
          api.get("/api/analytics/timeline"),
        ]);
        setOverview(ov.data);
        setTopics(tp.data);
        setTimeline(tl.data);
      } catch (err: any) {
        setError("Không tải được dữ liệu. Hãy đăng nhập.");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  if (loading) {
    return (
      <div className="max-w-5xl mx-auto py-10 text-center text-gray-500">
        Đang tải dữ liệu...
      </div>
    );
  }

  if (error) {
    return (
      <div className="max-w-5xl mx-auto py-6">
        <div className="bg-red-50 border border-red-200 text-red-700 p-4 rounded">
          {error}
        </div>
      </div>
    );
  }

  const accuracy = overview?.accuracy_percent ?? 0;
  const accuracyColor = accuracy >= 70 ? "text-green-600" : accuracy >= 40 ? "text-amber-600" : "text-red-600";

  return (
    <div className="max-w-5xl mx-auto py-6">
      <h2 className="text-2xl font-bold text-gray-900 mb-6">Tiến độ học tập</h2>

      {/* Stats cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
        <div className="bg-white p-4 rounded-lg shadow border border-gray-200">
          <p className="text-xs text-gray-500">Tổng số bài</p>
          <p className="text-2xl font-bold text-gray-900">{overview?.total_attempts ?? 0}</p>
        </div>
        <div className="bg-white p-4 rounded-lg shadow border border-gray-200">
          <p className="text-xs text-gray-500">Số câu đúng</p>
          <p className="text-2xl font-bold text-green-600">{overview?.correct_attempts ?? 0}</p>
        </div>
        <div className="bg-white p-4 rounded-lg shadow border border-gray-200">
          <p className="text-xs text-gray-500">Độ chính xác</p>
          <p className={`text-2xl font-bold ${accuracyColor}`}>{accuracy.toFixed(1)}%</p>
        </div>
        <div className="bg-white p-4 rounded-lg shadow border border-gray-200">
          <p className="text-xs text-gray-500">Chuỗi ngày học</p>
          <p className="text-2xl font-bold text-indigo-600">{overview?.streak_days ?? 0} 🔥</p>
        </div>
      </div>

      {/* Topic breakdown */}
      <div className="bg-white p-6 rounded-lg shadow border border-gray-200 mb-8">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Theo chủ đề</h3>
        {topics.length === 0 ? (
          <p className="text-sm text-gray-500">Chưa có dữ liệu</p>
        ) : (
          <div className="space-y-3">
            {topics.map((t) => (
              <div key={t.topic}>
                <div className="flex justify-between items-center mb-1">
                  <span className="text-sm text-gray-700">{t.topic}</span>
                  <span className="text-xs text-gray-500">
                    {t.correct}/{t.total} ({t.accuracy}%)
                  </span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-indigo-600 h-2 rounded-full"
                    style={{ width: `${Math.min(t.accuracy, 100)}%` }}
                  ></div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Timeline 30 days */}
      <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">30 ngày gần nhất</h3>
        {timeline.length === 0 ? (
          <p className="text-sm text-gray-500">Chưa có hoạt động</p>
        ) : (
          <div className="flex items-end gap-1 h-40">
            {timeline.map((d) => {
              const max = Math.max(...timeline.map((x) => x.total), 1);
              const height = (d.total / max) * 100;
              const correctHeight = d.total > 0 ? (d.correct / d.total) * 100 : 0;
              return (
                <div
                  key={d.date}
                  className="flex-1 flex flex-col items-center justify-end"
                  title={`${d.date}: ${d.total} câu hỏi, ${d.correct} đúng`}
                >
                  <div className="w-full bg-gray-200 rounded-t" style={{ height: `${height}%`, minHeight: "4px" }}>
                    <div
                      className="w-full bg-green-500 rounded-t"
                      style={{ height: `${correctHeight}%` }}
                    ></div>
                  </div>
                  <span className="text-[10px] text-gray-500 mt-1 rotate-45 origin-left">
                    {d.date.slice(5)}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
