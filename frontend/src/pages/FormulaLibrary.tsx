import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertTriangle, BookMarked, RefreshCw, Search, Star, X } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Button, Card, EmptyState, LoadingCard, PageHeader } from "../components/ui";
import { FormulaCard } from "../components/formulas/FormulaCard";
import { FormulaDetailModal } from "../components/formulas/FormulaDetailModal";
import { toast } from "../components/Toast";
import { STAGE_LABEL, STAGE_ORDER } from "../types/course";
import {
  FAVORITES_KEY,
  FORMULA_CATEGORIES,
  type Formula,
} from "../types/formula";

function normalizeText(value: string): string {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d")
    .replace(/Đ/g, "D")
    .toLowerCase();
}

function favoriteKey(formula: Formula): string {
  return formula.slug || `id:${formula.id}`;
}

function readFavorites(): string[] {
  try {
    const raw = localStorage.getItem(FAVORITES_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter((item) => typeof item === "string") : [];
  } catch {
    return [];
  }
}

function sortFormulas(items: Formula[]): Formula[] {
  return [...items].sort(
    (a, b) =>
      (a.grade ?? 99) - (b.grade ?? 99) ||
      a.name.localeCompare(b.name, "vi")
  );
}

function FilterChip({
  active,
  onClick,
  children,
  count,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
  count?: number;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-sm transition ${
        active
          ? "border-primary-600 bg-primary-600 text-white shadow-sm"
          : "border-slate-200 bg-white text-slate-600 hover:border-primary-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
      }`}
    >
      {children}
      {count !== undefined && (
        <span className={`text-[11px] ${active ? "text-white/80" : "text-slate-400"}`}>{count}</span>
      )}
    </button>
  );
}

export default function FormulaLibrary() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);

  const [formulas, setFormulas] = useState<Formula[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [stageFilter, setStageFilter] = useState("all");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [favoritesOnly, setFavoritesOnly] = useState(false);
  const [favorites, setFavorites] = useState<string[]>(() => readFavorites());
  const [selected, setSelected] = useState<Formula | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const response = await api.get<Formula[]>("/api/courses/formulas/list");
      setFormulas(Array.isArray(response.data) ? response.data : []);
      setError("");
    } catch {
      setError("Không tải được thư viện công thức. Kiểm tra kết nối rồi thử lại.");
    } finally {
      setLoading(false);
    }
  }, [api]);

  useEffect(() => {
    void load();
  }, [load, token]);

  useEffect(() => {
    try {
      localStorage.setItem(FAVORITES_KEY, JSON.stringify(favorites));
    } catch {
      // Bỏ qua khi trình duyệt chặn localStorage.
    }
  }, [favorites]);

  const toggleFavorite = useCallback((formula: Formula) => {
    const key = favoriteKey(formula);
    setFavorites((current) =>
      current.includes(key) ? current.filter((item) => item !== key) : [...current, key]
    );
    toast(
      favorites.includes(key) ? "Đã bỏ khỏi yêu thích" : "Đã thêm vào yêu thích",
      "success"
    );
  }, [favorites]);

  const copyFormula = useCallback(async (formula: Formula) => {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(formula.latex);
      } else {
        const textarea = document.createElement("textarea");
        textarea.value = formula.latex;
        textarea.style.position = "fixed";
        textarea.style.opacity = "0";
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand("copy");
        document.body.removeChild(textarea);
      }
      toast("Đã sao chép LaTeX", "success");
    } catch {
      toast("Không sao chép được. Hãy chọn công thức và sao chép thủ công.", "error");
    }
  }, []);

  const stageBase = useMemo(
    () =>
      stageFilter === "all"
        ? formulas
        : formulas.filter((formula) => formula.stage === stageFilter),
    [formulas, stageFilter]
  );

  const stageCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const formula of formulas) {
      if (formula.stage) counts[formula.stage] = (counts[formula.stage] ?? 0) + 1;
    }
    return counts;
  }, [formulas]);

  const categoryCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const formula of stageBase) {
      if (formula.category) counts[formula.category] = (counts[formula.category] ?? 0) + 1;
    }
    return counts;
  }, [stageBase]);

  const categoryOrder = useMemo(() => {
    const known = FORMULA_CATEGORIES.filter((category) => categoryCounts[category]);
    const extra = Object.keys(categoryCounts).filter((category) => !FORMULA_CATEGORIES.includes(category));
    return [...known, ...extra.sort((a, b) => a.localeCompare(b, "vi"))];
  }, [categoryCounts]);

  const filtered = useMemo(() => {
    const term = normalizeText(search.trim());
    return sortFormulas(
      stageBase.filter((formula) => {
        if (categoryFilter !== "all" && formula.category !== categoryFilter) return false;
        if (favoritesOnly && !favorites.includes(favoriteKey(formula))) return false;
        if (!term) return true;
        const haystack = normalizeText(
          [
            formula.name,
            formula.category ?? "",
            formula.description ?? "",
            formula.latex,
            ...formula.tags,
            ...formula.variables.map((variable) => `${variable.symbol} ${variable.meaning}`),
          ].join(" ")
        );
        return haystack.includes(term);
      })
    );
  }, [stageBase, categoryFilter, favoritesOnly, favorites, search]);

  const hasFilters =
    search.trim().length > 0 ||
    stageFilter !== "all" ||
    categoryFilter !== "all" ||
    favoritesOnly;

  const clearFilters = () => {
    setSearch("");
    setStageFilter("all");
    setCategoryFilter("all");
    setFavoritesOnly(false);
  };

  const grouped = useMemo(() => {
    if (categoryFilter !== "all") return null;
    const groups = new Map<string, Formula[]>();
    for (const formula of filtered) {
      const category = formula.category ?? "Khác";
      const list = groups.get(category) ?? [];
      list.push(formula);
      groups.set(category, list);
    }
    const order = [...categoryOrder, "Khác"];
    return order
      .filter((category) => groups.has(category))
      .map((category) => ({ category, items: groups.get(category) ?? [] }));
  }, [filtered, categoryFilter, categoryOrder]);

  return (
    <div className="max-w-6xl mx-auto">
      <PageHeader
        title="Thư viện công thức"
        subtitle="Tra cứu nhanh công thức từ mầm non đến lớp 12 — có giải thích ký hiệu và bài học liên quan"
        action={
          !loading && !error ? (
            <div className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
              <BookMarked className="w-4 h-4 text-primary-600 dark:text-primary-300" />
              <span className="font-semibold text-slate-700 dark:text-slate-200">{formulas.length}</span>
              công thức
              <span className="text-slate-300 dark:text-slate-600">·</span>
              <span>{filtered.length} kết quả</span>
            </div>
          ) : undefined
        }
      />

      <Card className="p-4 mb-5">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Tìm theo tên, nội dung, ký hiệu… (không cần dấu)"
            className="input-base w-full pl-9 pr-9"
            aria-label="Tìm kiếm công thức"
          />
          {search && (
            <button
              type="button"
              onClick={() => setSearch("")}
              aria-label="Xoá từ khoá"
              className="absolute right-2 top-1/2 -translate-y-1/2 rounded-full p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        <div className="mt-4 space-y-3">
          <div>
            <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Cấp học
            </p>
            <div className="flex gap-2 overflow-x-auto pb-1">
              <FilterChip
                active={stageFilter === "all"}
                onClick={() => setStageFilter("all")}
                count={formulas.length}
              >
                Tất cả
              </FilterChip>
              {STAGE_ORDER.map((stage) => (
                <FilterChip
                  key={stage}
                  active={stageFilter === stage}
                  onClick={() => setStageFilter(stage)}
                  count={stageCounts[stage] ?? 0}
                >
                  {STAGE_LABEL[stage]}
                </FilterChip>
              ))}
            </div>
          </div>

          <div>
            <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Chủ đề
            </p>
            <div className="flex gap-2 overflow-x-auto pb-1">
              <FilterChip
                active={categoryFilter === "all"}
                onClick={() => setCategoryFilter("all")}
                count={stageBase.length}
              >
                Tất cả
              </FilterChip>
              {categoryOrder.map((category) => (
                <FilterChip
                  key={category}
                  active={categoryFilter === category}
                  onClick={() => setCategoryFilter(category)}
                  count={categoryCounts[category] ?? 0}
                >
                  {category}
                </FilterChip>
              ))}
              <FilterChip
                active={favoritesOnly}
                onClick={() => setFavoritesOnly((current) => !current)}
                count={favorites.length}
              >
                <Star className={`h-3.5 w-3.5 ${favoritesOnly ? "fill-current" : ""}`} />
                Yêu thích
              </FilterChip>
            </div>
          </div>

          {hasFilters && (
            <div className="flex items-center justify-between gap-2 pt-1">
              <span className="text-xs text-slate-400">
                {filtered.length > 0
                  ? `Tìm thấy ${filtered.length} công thức phù hợp`
                  : "Không có công thức phù hợp"}
              </span>
              <button
                type="button"
                onClick={clearFilters}
                className="inline-flex items-center gap-1 text-xs font-medium text-primary-600 hover:underline dark:text-primary-300"
              >
                <X className="h-3.5 w-3.5" /> Xoá bộ lọc
              </button>
            </div>
          )}
        </div>
      </Card>

      {loading && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((item) => (
            <LoadingCard key={item} className="h-56" />
          ))}
        </div>
      )}

      {!loading && error && (
        <Card className="p-8">
          <EmptyState
            icon={<AlertTriangle className="w-10 h-10 mx-auto" />}
            title="Chưa tải được thư viện công thức"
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
            icon={<Search className="w-10 h-10 mx-auto" />}
            title={favoritesOnly ? "Chưa có công thức yêu thích" : "Không tìm thấy công thức"}
            description={
              favoritesOnly
                ? "Bấm ngôi sao trên thẻ công thức để lưu lại những công thức bạn hay dùng."
                : "Thử từ khoá khác hoặc xoá bộ lọc để xem toàn bộ thư viện."
            }
            action={
              hasFilters ? (
                <Button variant="secondary" onClick={clearFilters}>
                  <X className="w-4 h-4" /> Xoá bộ lọc
                </Button>
              ) : undefined
            }
          />
        </Card>
      )}

      {!loading && !error && filtered.length > 0 && grouped && (
        <div className="space-y-8">
          {grouped.map(({ category, items }) => (
            <section key={category}>
              <div className="mb-3 flex items-center gap-2">
                <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  {category}
                </h2>
                <span className="text-xs text-slate-400">({items.length})</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
                {items.map((formula) => (
                  <FormulaCard
                    key={formula.slug ?? formula.id}
                    formula={formula}
                    isFavorite={favorites.includes(favoriteKey(formula))}
                    onToggleFavorite={toggleFavorite}
                    onOpen={setSelected}
                    onCopy={copyFormula}
                  />
                ))}
              </div>
            </section>
          ))}
        </div>
      )}

      {!loading && !error && filtered.length > 0 && !grouped && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
          {filtered.map((formula) => (
            <FormulaCard
              key={formula.slug ?? formula.id}
              formula={formula}
              isFavorite={favorites.includes(favoriteKey(formula))}
              onToggleFavorite={toggleFavorite}
              onOpen={setSelected}
              onCopy={copyFormula}
            />
          ))}
        </div>
      )}

      <FormulaDetailModal
        formula={selected}
        isFavorite={selected ? favorites.includes(favoriteKey(selected)) : false}
        onClose={() => setSelected(null)}
        onToggleFavorite={toggleFavorite}
        onCopy={copyFormula}
      />
    </div>
  );
}
