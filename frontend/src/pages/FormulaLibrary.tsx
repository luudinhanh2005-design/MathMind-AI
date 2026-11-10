import { useState, useEffect } from "react";
import { Search, Copy, Check } from "lucide-react";
import { KaTeX } from "react-katex";
import "katex/dist/katex.min.css";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Card, PageHeader, Badge, LoadingCard } from "../components/ui";
import { toast } from "../components/Toast";

export default function FormulaLibrary() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [formulas, setFormulas] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [copied, setCopied] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get("/api/courses/formulas/list").then((r) => setFormulas(r.data || [])).catch(() => {}).finally(() => setLoading(false));
  }, []);

  const filtered = formulas.filter((f) =>
    !search || [f.name, f.category, f.latex, f.description].some((s) => String(s || "").toLowerCase().includes(search.toLowerCase()))
  );

  const categories = Array.from(new Set(formulas.map((f) => f.category).filter(Boolean)));

  const copy = (f: any) => {
    navigator.clipboard.writeText(f.latex);
    setCopied(f.id);
    toast("Đã copy công thức", "success");
    setTimeout(() => setCopied(null), 1500);
  };

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <LoadingCard key={i} className="h-44" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto">
      <PageHeader title="Thư viện công thức" subtitle="Tổng hợp công thức toán học thường dùng" action={<Badge variant="info">{formulas.length} công thức</Badge>} />

      <div className="relative mb-6">
        <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-400" />
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Tìm công thức..." className="input-base pl-12 h-12 text-base" />
      </div>

      {categories.length > 0 && (
        <div className="flex flex-wrap gap-2 mb-6">
          {categories.map((cat) => (
            <button key={cat} onClick={() => setSearch(cat)} className="px-3 py-1 text-xs bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 rounded-full hover:bg-primary-100 dark:hover:bg-primary-900/40 hover:text-primary-700 transition">{cat}</button>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {filtered.map((f) => (
          <Card key={f.id} hover className="p-5 flex flex-col">
            <div className="flex items-start justify-between mb-3">
              <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100 leading-snug">{f.name}</h3>
              <button onClick={() => copy(f)} className="p-1.5 text-slate-400 hover:text-primary-600 transition" title="Copy LaTeX">
                {copied === f.id ? <Check className="w-4 h-4 text-green-600" /> : <Copy className="w-4 h-4" />}
              </button>
            </div>
            <div className="math-wrapper my-3 py-2 flex justify-center text-slate-800 dark:text-slate-100">
              <KaTeX displayMode throwOnError={false}>{f.latex}</KaTeX>
            </div>
            {f.description && <p className="text-xs text-slate-500 dark:text-slate-400 mt-auto">{f.description}</p>}
            {f.category && <Badge className="mt-3 w-fit" variant="default">{f.category}</Badge>}
          </Card>
        ))}
      </div>

      {filtered.length === 0 && <div className="text-center py-12 text-slate-500">Không tìm thấy công thức.</div>}
    </div>
  );
}
