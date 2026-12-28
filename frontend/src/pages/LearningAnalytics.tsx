import { useState, useEffect } from "react";
import { TrendingUp, CheckCircle2, Target, Flame } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Card, PageHeader, EmptyState, LoadingCard } from "../components/ui";

export default function LearningAnalytics() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [overview, setOverview] = useState<any>(null);
  const [topics, setTopics] = useState<any[]>([]);
  const [timeline, setTimeline] = useState<any[]>([]);
  const [vizStats, setVizStats] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      try {
        const [ov, tp, tl, vz] = await Promise.all([
          api.get("/api/analytics/overview"),
          api.get("/api/analytics/topics"),
          api.get("/api/analytics/timeline"),
          api.get("/api/analytics/visualizations").catch(() => null),
        ]);
        setOverview(ov.data);
        setTopics(tp.data || []);
        setTimeline(tl.data || []);
        setVizStats(vz ? vz.data : null);
      } catch {} finally { setLoading(false); }
    };
    load();
  }, []);

  if (loading) {
    return (
      <div className="max-w-5xl mx-auto space-y-6">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <LoadingCard key={i} className="h-28" />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <LoadingCard className="h-80" />
          <LoadingCard className="h-80" />
        </div>
      </div>
    );
  }

  const accuracy = overview?.accuracy_percent ?? 0;
  const maxTotal = Math.max(...timeline.map((d) => d.total), 1);

  return (
    <div className="max-w-5xl mx-auto">
      <PageHeader title="Tiến độ học tập" subtitle="Phân tích hiệu suất và lộ trình học của bạn" />

      {/* Stats row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        {[
          { label: "Bài đã giải", value: overview?.total_attempts ?? 0, icon: TrendingUp, color: "text-blue-600" },
          { label: "Câu đúng", value: overview?.correct_attempts ?? 0, icon: CheckCircle2, color: "text-green-600" },
          { label: "Độ chính xác", value: `${accuracy.toFixed(1)}%`, icon: Target, color: accuracy >= 70 ? "text-green-600" : accuracy >= 40 ? "text-amber-600" : "text-red-600" },
          { label: "Ngày streak", value: `${overview?.streak_days ?? 0} 🔥`, icon: Flame, color: "text-orange-600" },
        ].map((s) => (
          <Card key={s.label} className="p-4">
            <div className="flex items-center gap-2 text-slate-500 mb-2">
              <s.icon className="w-4 h-4" />
              <span className="text-xs uppercase tracking-wide">{s.label}</span>
            </div>
            <p className={`text-2xl font-bold ${s.color}`}>{s.value}</p>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Topic breakdown */}
        <Card className="p-6">
          <h3 className="font-semibold text-slate-800 dark:text-slate-100 mb-4">Theo chủ đề</h3>
          {topics.length === 0 ? (
            <EmptyState title="Chưa có dữ liệu" description="Làm bài để xem phân tích" />
          ) : (
            <div className="space-y-4">
              {topics.map((t) => (
                <div key={t.topic}>
                  <div className="flex justify-between items-center mb-1">
                    <span className="text-sm text-slate-700 dark:text-slate-200">{t.topic}</span>
                    <span className="text-xs text-slate-500">{t.correct}/{t.total} ({t.accuracy}%)</span>
                  </div>
                  <div className="h-2 w-full bg-slate-200 dark:bg-slate-700 rounded-full overflow-hidden">
                    <div className="h-full bg-primary-600 rounded-full" style={{ width: `${Math.min(t.accuracy, 100)}%` }} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Timeline */}
        <Card className="p-6">
          <h3 className="font-semibold text-slate-800 dark:text-slate-100 mb-4">Hoạt động 30 ngày</h3>
          {timeline.length === 0 ? (
            <EmptyState title="Chưa có hoạt động" description="Làm bài để xem biểu đồ" />
          ) : (
            <div className="flex items-end gap-1 h-48">
              {timeline.map((d) => (
                <div key={d.date} className="flex-1 flex flex-col items-center" title={`${d.date}: ${d.total} câu (${d.correct} đúng)`}>
                  <div className="w-full bg-slate-200 dark:bg-slate-700 rounded-t overflow-hidden" style={{ height: `${(d.total / maxTotal) * 100}%`, minHeight: '4px' }}>
                    <div className="w-full bg-green-500 h-full" style={{ height: `${d.total > 0 ? (d.correct / d.total) * 100 : 0}%` }} />
                  </div>
                  <span className="text-[8px] text-slate-500 mt-1 -rotate-45 origin-top-left">{d.date.slice(5)}</span>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Tương tác với hình toán học */}
      <Card className="p-6 mt-6">
        <h3 className="font-semibold text-slate-800 dark:text-slate-100 mb-4">
          Hoạt động hình toán tương tác
        </h3>
        <div className="grid grid-cols-3 gap-3 mb-4">
          {[
            { label: "Lượt xem hình", value: vizStats?.views ?? 0 },
            { label: "Hình đã lưu", value: vizStats?.saves ?? 0 },
            { label: "Lần kéo tham số", value: vizStats?.param_changes ?? 0 },
          ].map((item) => (
            <div key={item.label} className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-3 text-center">
              <p className="text-2xl font-bold text-primary-600 dark:text-primary-400">{item.value}</p>
              <p className="text-xs text-slate-500 dark:text-slate-400">{item.label}</p>
            </div>
          ))}
        </div>
        {!vizStats || (vizStats.recent?.length ?? 0) === 0 ? (
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Chưa có hoạt động. Hãy mở một đồ thị trong Giải toán hoặc Math Studio để bắt đầu.
          </p>
        ) : (
          <ul className="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
            {vizStats.recent.slice(0, 8).map((event: any) => (
              <li key={event.id} className="flex items-center justify-between gap-3 py-2">
                <span className="min-w-0 truncate text-slate-700 dark:text-slate-200">
                  {event.event_type === "view"
                    ? "Xem hình"
                    : event.event_type === "save"
                      ? "Lưu hình"
                      : "Kéo tham số"}
                  {event.title ? ` — ${event.title}` : event.detail ? ` — ${event.detail}` : ""}
                </span>
                <span className="shrink-0 text-xs text-slate-400">
                  {event.created_at ? String(event.created_at).slice(0, 16).replace("T", " ") : ""}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
