import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { User, Award, Target, Flame, KeyRound } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient, GUEST_FLAG_KEY } from "../services/api";
import { Card, PageHeader, Badge, LoadingCard } from "../components/ui";

export default function Profile() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [game, setGame] = useState<any>(null);
  const [me, setMe] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      try {
        const [gameRes, meRes] = await Promise.all([api.get("/api/gamification/me"), api.get("/api/user/me")]);
        setGame(gameRes.data);
        setMe(meRes.data);
      } catch {} finally { setLoading(false); }
    };
    load();
  }, []);

  if (loading) {
    return (
      <div className="max-w-4xl mx-auto space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <LoadingCard className="h-72" />
          <LoadingCard className="h-72 md:col-span-2" />
        </div>
        <LoadingCard className="h-48" />
      </div>
    );
  }

  const xpProgress = game?.progress_to_next_level ?? 0;
  const isGuest = typeof localStorage !== "undefined" && localStorage.getItem(GUEST_FLAG_KEY) === "1";

  return (
    <div className="max-w-4xl mx-auto">
      <PageHeader title="Hồ sơ của tôi" subtitle="Theo dõi tiến độ và thành tích học tập" />

      {isGuest && (
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:border-amber-800 dark:bg-amber-900/30 dark:text-amber-200">
          <span>
            Bạn đang ở <b>chế độ khách</b>. Đăng ký để giữ tiến độ, XP và lịch sử làm bài.
          </span>
          <Link
            to="/register"
            className="rounded-lg bg-amber-600 px-3 py-1.5 font-medium text-white hover:bg-amber-700"
          >
            Đăng ký ngay
          </Link>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-6">
        <Card className="p-6 flex flex-col items-center text-center">
          <div className="w-24 h-24 rounded-full bg-primary-100 dark:bg-primary-900/40 flex items-center justify-center text-4xl mb-4">
            <User className="w-12 h-12 text-primary-600 dark:text-primary-400" />
          </div>
          <h3 className="text-xl font-bold text-slate-900 dark:text-white">{me?.username}</h3>
          <p className="text-sm text-slate-500">{me?.email}</p>
          <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
            {me?.is_superuser ? (
              <Badge variant="info">Admin</Badge>
            ) : (
              <Badge variant="default">
                {{ student: "Học sinh", teacher: "Giáo viên", parent: "Phụ huynh", admin: "Quản trị" }[me?.role as string] || "Học sinh"}
              </Badge>
            )}
            <Link to="/change-password">
              <Badge variant="warning" className="cursor-pointer">
                <KeyRound className="w-3 h-3 mr-1" /> Đổi mật khẩu
              </Badge>
            </Link>
          </div>
        </Card>

        <Card className="p-6 md:col-span-2">
          <h3 className="text-sm font-semibold text-slate-600 dark:text-slate-300 mb-4 flex items-center gap-2"><Target className="w-4 h-4" /> Cấp độ & XP</h3>
          <div className="flex items-end gap-6">
            <div className="text-5xl font-extrabold text-primary-600 dark:text-primary-400">{game?.level ?? 1}</div>
            <div className="flex-1">
              <div className="flex justify-between text-sm mb-1.5">
                <span className="text-slate-500">XP</span>
                <span className="font-semibold text-slate-800 dark:text-slate-100">{game?.xp ?? 0} XP</span>
              </div>
              <div className="h-3 w-full bg-slate-200 dark:bg-slate-700 rounded-full overflow-hidden">
                <div className="h-full bg-primary-600 rounded-full transition-all" style={{ width: `${xpProgress}%` }} />
              </div>
              <p className="text-xs text-slate-400 mt-1.5">{xpProgress}/100 XP đến level tiếp theo</p>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-4 mt-6">
            <div className="bg-slate-50 dark:bg-slate-800/50 rounded-lg p-3 text-center">
              <p className="text-2xl font-bold text-slate-800 dark:text-slate-100">{game?.total_solved ?? 0}</p>
              <p className="text-xs text-slate-500">Bài đã giải</p>
            </div>
            <div className="bg-slate-50 dark:bg-slate-800/50 rounded-lg p-3 text-center">
              <p className="text-2xl font-bold text-green-600">{game?.total_correct ?? 0}</p>
              <p className="text-xs text-slate-500">Câu đúng</p>
            </div>
            <div className="bg-slate-50 dark:bg-slate-800/50 rounded-lg p-3 text-center">
              <p className="text-2xl font-bold text-orange-500 flex items-center justify-center gap-1"><Flame className="w-5 h-5" />{game?.streak_days ?? 0}</p>
              <p className="text-xs text-slate-500">Ngày streak</p>
            </div>
          </div>
        </Card>
      </div>

      <Card className="p-6">
        <h3 className="text-sm font-semibold text-slate-600 dark:text-slate-300 mb-4 flex items-center gap-2"><Award className="w-4 h-4" /> Huy hiệu</h3>
        {game?.badges?.length === 0 ? (
          <p className="text-sm text-slate-500">Chưa có huy hiệu. Hãy giải bài để kiếm XP!</p>
        ) : (
          <div className="flex flex-wrap gap-4">
            {game?.badges?.map((b: any) => (
              <div key={b.id} className="flex flex-col items-center p-4 bg-amber-50 dark:bg-amber-900/20 rounded-xl border border-amber-200 dark:border-amber-800 w-28" title={b.description}>
                <span className="text-3xl mb-1">{b.icon}</span>
                <span className="text-xs text-center font-medium text-amber-800 dark:text-amber-200">{b.name}</span>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
