import { useState, useEffect } from "react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

export default function Profile() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [game, setGame] = useState<any>(null);
  const [me, setMe] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      try {
        const [gameRes, meRes] = await Promise.all([
          api.get("/api/gamification/me"),
          api.get("/api/user/me"),
        ]);
        setGame(gameRes.data);
        setMe(meRes.data);
      } catch (err) {
        console.error("Load profile error", err);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  if (loading) {
    return <div className="py-10 text-center text-gray-500">Đang tải...</div>;
  }

  const levelProgress = game?.progress_to_next_level ?? 0;

  return (
    <div className="max-w-4xl mx-auto py-6">
      <h2 className="text-2xl font-bold text-gray-900 mb-6">Hồ sơ</h2>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* User card */}
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200 flex flex-col items-center">
          <div className="w-24 h-24 bg-indigo-100 rounded-full flex items-center justify-center text-4xl mb-4">
            👤
          </div>
          <h3 className="text-lg font-bold text-gray-900">{me?.username}</h3>
          <p className="text-sm text-gray-500">{me?.email}</p>
          <p className="text-xs text-gray-400 mt-2">
            {me?.is_superuser ? "Admin" : "Học sinh"}
          </p>
        </div>

        {/* XP / Level card */}
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200 md:col-span-2">
          <h3 className="text-sm font-semibold text-gray-700 mb-4">Cấp độ & XP</h3>
          <div className="flex items-center gap-6">
            <div className="text-center">
              <div className="text-4xl font-bold text-indigo-600">{game?.level ?? 1}</div>
              <p className="text-xs text-gray-500">Level</p>
            </div>
            <div className="flex-1">
              <div className="flex justify-between text-sm mb-1">
                <span>XP</span>
                <span>{game?.xp ?? 0} XP</span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-3">
                <div
                  className="bg-indigo-600 h-3 rounded-full transition-all"
                  style={{ width: `${levelProgress}%` }}
                ></div>
              </div>
              <p className="text-xs text-gray-500 mt-1">
                {levelProgress}/100 XP đến level tiếp theo
              </p>
            </div>
          </div>
          <div className="mt-6 grid grid-cols-2 gap-4">
            <div className="bg-gray-50 rounded p-3 text-center">
              <p className="text-2xl font-bold text-gray-900">{game?.total_solved ?? 0}</p>
              <p className="text-xs text-gray-500">Bài đã giải</p>
            </div>
            <div className="bg-gray-50 rounded p-3 text-center">
              <p className="text-2xl font-bold text-green-600">{game?.total_correct ?? 0}</p>
              <p className="text-xs text-gray-500">Câu đúng</p>
            </div>
          </div>
        </div>
      </div>

      {/* Badges */}
      <div className="bg-white p-6 rounded-lg shadow border border-gray-200 mt-6">
        <h3 className="text-sm font-semibold text-gray-700 mb-4">Huy hiệu đã đạt</h3>
        {game?.badges?.length === 0 ? (
          <p className="text-sm text-gray-500">
            Chưa có huy hiệu. Hãy giải bài để kiếm XP và nhận huy hiệu!
          </p>
        ) : (
          <div className="flex gap-4 flex-wrap">
            {game.badges.map((b: any) => (
              <div
                key={b.id}
                className="flex flex-col items-center p-3 bg-yellow-50 rounded-lg border border-yellow-200 w-24"
                title={b.description}
              >
                <div className="text-3xl mb-1">{b.icon}</div>
                <p className="text-xs text-yellow-800 text-center font-medium">
                  {b.name}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
