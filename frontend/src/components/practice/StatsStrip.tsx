import { Award, Flame, Target, TrendingUp } from "lucide-react";
import { Card, Skeleton } from "../ui";
import type { PracticeStats } from "../../types/practice";

interface Props {
  stats: PracticeStats | null;
  xp?: number;
  level?: number;
  loading?: boolean;
}

export function StatsStrip({ stats, xp, level, loading }: Props) {
  if (loading && !stats) {
    return (
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
        {[0, 1, 2, 3].map((index) => (
          <Card key={index} className="p-4">
            <Skeleton className="h-3 w-20 mb-2" />
            <Skeleton className="h-6 w-16" />
          </Card>
        ))}
      </div>
    );
  }

  const items = [
    {
      label: "Tổng câu đã làm",
      value: stats?.total_attempts ?? 0,
      icon: Target,
      tone: "text-primary-600",
    },
    {
      label: "Độ chính xác",
      value: `${stats?.accuracy_percent ?? 0}%`,
      icon: TrendingUp,
      tone: "text-green-600",
    },
    {
      label: "Chuỗi ngày",
      value: `${stats?.streak_days ?? 0} ngày`,
      icon: Flame,
      tone: "text-amber-600",
    },
    {
      label: "Cấp độ",
      value: `${level ?? 1}${xp !== undefined ? ` · ${xp} XP` : ""}`,
      icon: Award,
      tone: "text-indigo-600",
    },
  ];

  const last7 = stats?.last7 ?? [];
  const maxDay = Math.max(1, ...last7.map((day) => day.total));

  return (
    <div className="mb-6">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.label} className="p-4">
              <div className="flex items-center justify-between mb-1">
                <span className="text-[11px] uppercase tracking-wide text-slate-400">{item.label}</span>
                <Icon className={`w-4 h-4 ${item.tone}`} />
              </div>
              <div className={`text-xl font-semibold ${item.tone}`}>{item.value}</div>
            </Card>
          );
        })}
      </div>

      {last7.length > 0 && (
        <Card className="p-4 mt-3">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400">7 ngày gần nhất</span>
            <span className="text-[11px] text-slate-400">
              {last7.reduce((sum, day) => sum + day.total, 0)} câu
            </span>
          </div>
          <div className="flex items-end gap-2 h-16">
            {last7.map((day) => {
              const height = Math.max(4, Math.round((day.total / maxDay) * 64));
              const label = new Date(`${day.day}T00:00:00`).toLocaleDateString("vi-VN", { weekday: "short" });
              return (
                <div key={day.day} className="flex-1 flex flex-col items-center gap-1" title={`${day.day}: ${day.correct}/${day.total} đúng`}>
                  <div className="w-full flex flex-col justify-end h-16">
                    <div
                      className={`w-full rounded-t ${day.total === 0 ? "bg-slate-200 dark:bg-slate-700" : "bg-primary-500"}`}
                      style={{ height: `${height}px` }}
                    />
                  </div>
                  <span className="text-[10px] text-slate-400">{label}</span>
                </div>
              );
            })}
          </div>
        </Card>
      )}
    </div>
  );
}
