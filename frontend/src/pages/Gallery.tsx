import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ChevronLeft, ChevronRight, Loader2, Search } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { PageHeader, EmptyState } from "../components/ui";
import { VisualizationCard } from "../components/visualization/VisualizationCard";
import { listPublicVisualizations } from "../lib/visualizationApi";
import type { SavedVisualization } from "../types/visualization";

const PAGE_SIZE = 12;

/** Thư viện hình công khai — phân trang, tìm theo tiêu đề, renderer lazy-load. */
export default function Gallery() {
  const { baseUrl, token } = useAPI();
  const [items, setItems] = useState<SavedVisualization[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [keyword, setKeyword] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setPage(0);
      setQuery(keyword.trim());
    }, 300);
    return () => window.clearTimeout(timer);
  }, [keyword]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    listPublicVisualizations(
      { baseUrl, token, signal: controller.signal },
      PAGE_SIZE,
      page * PAGE_SIZE,
      query
    )
      .then((data) => {
        if (controller.signal.aborted) return;
        setItems(data.items);
        setTotal(data.total);
      })
      .catch((err) => {
        if ((err as { name?: string })?.name === "AbortError") return;
        setItems([]);
        setError(err instanceof Error ? err.message : "Chưa tải được thư viện hình.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [baseUrl, token, page, query]);

  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader
        title="Thư viện hình toán"
        subtitle="Hình do học sinh chia sẻ công khai — mở để xoay, kéo tham số và học theo"
      />

      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            value={keyword}
            onChange={(event) => setKeyword(event.target.value)}
            placeholder="Tìm theo tiêu đề hình..."
            aria-label="Tìm hình theo tiêu đề"
            className="input-base w-full pl-9 text-sm"
          />
        </div>
        <span className="text-xs text-slate-500 dark:text-slate-400">
          {total} hình công khai
        </span>
      </div>

      {loading ? (
        <div className="flex min-h-[240px] items-center justify-center text-sm text-slate-500">
          <Loader2 className="mr-2 h-5 w-5 animate-spin" /> Đang tải hình...
        </div>
      ) : error ? (
        <div
          role="alert"
          className="rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-700 dark:border-red-800 dark:bg-red-950/30 dark:text-red-300"
        >
          {error}
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title="Chưa có hình phù hợp"
          description={
            query
              ? "Thử từ khoá khác hoặc xoá ô tìm kiếm."
              : "Hãy lưu và chia sẻ công khai một hình từ phần Giải toán hoặc Math Studio."
          }
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {items.map((item) => (
            <div key={item.id} className="space-y-2">
              <Link
                to={`/visualization/${item.id}`}
                className="flex items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-800 hover:border-primary-400 hover:text-primary-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
              >
                <span className="truncate">{item.title}</span>
                <span className="shrink-0 text-[11px] font-normal text-slate-400">
                  Mở chi tiết
                </span>
              </Link>
              <VisualizationCard
                spec={item.spec}
                title={item.title}
                source="gallery"
                hideSave
                compact
                height={220}
              />
            </div>
          ))}
        </div>
      )}

      {!loading && !error && total > PAGE_SIZE ? (
        <div className="mt-6 flex items-center justify-center gap-3">
          <button
            type="button"
            disabled={page === 0}
            onClick={() => setPage((value) => Math.max(0, value - 1))}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            <ChevronLeft className="h-3.5 w-3.5" /> Trước
          </button>
          <span className="text-xs text-slate-500 dark:text-slate-400">
            Trang {page + 1} / {pages}
          </span>
          <button
            type="button"
            disabled={page + 1 >= pages}
            onClick={() => setPage((value) => value + 1)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            Sau <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      ) : null}
    </div>
  );
}
