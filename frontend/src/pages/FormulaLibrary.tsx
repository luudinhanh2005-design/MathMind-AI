import { useState, useEffect } from "react";
import { KaTeX } from "react-katex";
import "katex/dist/katex.min.css";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

export default function FormulaLibrary() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [formulas, setFormulas] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const load = async () => {
      try {
        const res = await api.get("/api/courses/formulas/list");
        setFormulas(res.data || []);
      } catch (err) {
        setError("Không tải được công thức");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const filtered = formulas.filter(
    (f) =>
      search === "" ||
      f.name.toLowerCase().includes(search.toLowerCase()) ||
      f.category?.toLowerCase().includes(search.toLowerCase()) ||
      f.latex.toLowerCase().includes(search.toLowerCase())
  );

  const categories = Array.from(new Set(formulas.map((f) => f.category).filter(Boolean)));

  if (loading) return <div className="py-10 text-center text-gray-500">Đang tải...</div>;

  return (
    <div className="max-w-5xl mx-auto py-6">
      <h2 className="text-2xl font-bold text-gray-900 mb-6">Thư viện công thức</h2>
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 p-4 rounded mb-4">
          {error}
        </div>
      )}
      <div className="relative mb-6">
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Tìm công thức theo tên, danh mục, nội dung..."
          className="w-full p-3 pl-10 border border-gray-300 rounded-lg focus:ring-indigo-500 focus:border-indigo-500"
        />
        <svg
          className="absolute left-3 top-3.5 w-5 h-5 text-gray-400"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
          />
        </svg>
      </div>
      {categories.length > 0 && (
        <div className="flex gap-2 mb-6 flex-wrap">
          {categories.map((cat) => (
            <button
              key={cat}
              onClick={() => setSearch(cat)}
              className="px-3 py-1 text-xs bg-gray-100 text-gray-700 rounded-full hover:bg-indigo-100 hover:text-indigo-700"
            >
              {cat}
            </button>
          ))}
        </div>
      )}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {filtered.map((f) => (
          <div
            key={f.id}
            className="bg-white p-4 rounded-lg shadow border border-gray-200"
          >
            <div className="flex justify-between items-start mb-2">
              <h3 className="text-sm font-semibold text-gray-900">{f.name}</h3>
              {f.category && (
                <span className="text-[10px] px-2 py-0.5 bg-indigo-50 text-indigo-600 rounded">
                  {f.category}
                </span>
              )}
            </div>
            <div className="text-lg text-gray-800 my-2 overflow-x-auto">
              <KaTeX displayMode={false} throwOnError={false} output="html">
                {f.latex}
              </KaTeX>
            </div>
            {f.description && (
              <p className="text-xs text-gray-500">{f.description}</p>
            )}
          </div>
        ))}
      </div>
      {filtered.length === 0 && (
        <p className="text-center text-gray-500 mt-8">
          {search ? "Không tìm thấy công thức phù hợp" : "Chưa có công thức nào"}
        </p>
      )}
    </div>
  );
}
