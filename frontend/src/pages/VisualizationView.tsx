import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Loader2, Lock, Sparkles } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { VisualizationCard } from "../components/visualization/VisualizationCard";
import { getVisualization } from "../lib/visualizationApi";
import type { SavedVisualization } from "../types/visualization";

/** Trang mở hình đã lưu qua link `/visualization/:id` (unlisted/public/private owner). */
export default function VisualizationView() {
  const { id } = useParams();
  const { baseUrl, token } = useAPI();
  const [item, setItem] = useState<SavedVisualization | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [viewer, setViewer] = useState<{ id: number; is_superuser?: boolean } | null>(null);

  // Chủ hình (hoặc admin) mở trang chia sẻ vẫn được đổi quyền ngay tại đây.
  useEffect(() => {
    if (!token) {
      setViewer(null);
      return;
    }
    const controller = new AbortController();
    fetch(`${baseUrl}/api/me`, {
      headers: { Authorization: `Bearer ${token}` },
      signal: controller.signal,
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!controller.signal.aborted && data && typeof data.id === "number") {
          setViewer({ id: data.id, is_superuser: Boolean(data.is_superuser) });
        }
      })
      .catch(() => {});
    return () => controller.abort();
  }, [baseUrl, token]);

  useEffect(() => {
    const controller = new AbortController();
    if (!id) {
      setLoading(false);
      setError("Thiếu mã hình cần mở.");
      return () => controller.abort();
    }
    setLoading(true);
    setError("");
    getVisualization({ baseUrl, token, signal: controller.signal }, id)
      .then((data) => setItem(data))
      .catch((err) => {
        if ((err as { name?: string })?.name === "AbortError") return;
        setItem(null);
        setError(
          err instanceof Error
            ? err.message
            : "Không mở được hình này. Link có thể sai hoặc hình đang ở chế độ riêng tư."
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [baseUrl, token, id]);

  return (
    <div className="mx-auto max-w-4xl">
      <div className="mb-4 flex items-center justify-between gap-2">
        <Link
          to="/explore"
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:border-primary-400 hover:text-primary-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Khám phá hình toán
        </Link>
        {item ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
            {item.visibility === "private" ? (
              <>
                <Lock className="h-3 w-3" /> Riêng tư
              </>
            ) : item.visibility === "public" ? (
              "Công khai"
            ) : (
              "Chỉ người có link"
            )}
          </span>
        ) : null}
      </div>

      {loading ? (
        <div className="flex min-h-[320px] items-center justify-center rounded-2xl border border-slate-200 bg-white text-sm text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400">
          <Loader2 className="mr-2 h-5 w-5 animate-spin" /> Đang tải hình...
        </div>
      ) : error ? (
        <div
          role="alert"
          className="rounded-2xl border border-red-200 bg-red-50 p-6 text-sm text-red-700 dark:border-red-800 dark:bg-red-950/30 dark:text-red-300"
        >
          <p className="font-semibold">Không mở được hình</p>
          <p className="mt-1">{error}</p>
          <p className="mt-3 text-xs text-red-600/80 dark:text-red-300/80">
            Hình riêng tư chỉ chủ tài khoản (hoặc quản trị viên) mở được. Hãy nhờ
            chủ hình đổi sang “Chỉ người có link” hoặc “Công khai”.
          </p>
        </div>
      ) : item ? (
        <div className="space-y-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800">
            <p className="flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wide text-primary-600 dark:text-primary-300">
              <Sparkles className="h-3.5 w-3.5" /> Hình toán học tương tác
            </p>
            <h1 className="mt-1 text-xl font-bold text-slate-900 dark:text-white">
              {item.title}
            </h1>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Kéo thanh trượt tham số để xem nghiệm, đỉnh và đồ thị thay đổi.
            </p>
          </div>
          <VisualizationCard
            spec={item.spec}
            title={item.title}
            savedId={item.id}
            savedVisibility={item.visibility}
            problemHash={item.problem_hash ?? null}
            source={item.source}
            hideSave={!(viewer && (item.owner_id === viewer.id || viewer.is_superuser))}
            height={380}
          />
        </div>
      ) : null}
    </div>
  );
}
