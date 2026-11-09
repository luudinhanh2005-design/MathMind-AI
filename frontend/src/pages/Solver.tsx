import { useState } from "react";
import { KaTeX } from "react-katex";
import "katex/dist/katex.min.css";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

function renderMath(text: string): React.ReactNode {
  // Tách văn bản thành các phần: text thông thường và công thức toán học ($...$ hoặc $$...$$)
  const parts = text.split(/(\$\$?[^$]+\$\$?)/);
  return (
    <div className="whitespace-pre-wrap break-words text-gray-800 leading-relaxed">
      {parts.map((part, i) => {
        if (part.startsWith("$") && part.endsWith("$")) {
          const formula = part.replace(/^\$\$?|\$\$?$/g, "");
          const isBlock = part.startsWith("$$");
          return (
            <div
              key={i}
              className={`${isBlock ? "my-2 text-center" : "inline"}`}
            >
              <KaTeX
                displayMode={isBlock}
                throwOnError={false}
                output="html"
              >
                {formula}
              </KaTeX>
            </div>
          );
        }
        return <span key={i}>{part}</span>;
      })}
    </div>
  );
}

function VerificationBadge({ status }: { status?: string }) {
  if (!status) return null;
  const config: Record<string, { color: string; bg: string; label: string }> = {
    verified: { color: "text-green-700", bg: "bg-green-100", label: "✓ Đã kiểm chứng" },
    unverified: { color: "text-amber-700", bg: "bg-amber-100", label: "? Chưa kiểm chứng" },
    failed: { color: "text-red-700", bg: "bg-red-100", label: "✗ Kiểm chứng thất bại" },
  };
  const c = config[status] || config.unverified;
  return (
    <span className={`inline-flex items-center gap-1 px-3 py-1 rounded-full text-xs font-medium ${c.bg} ${c.color}`}>
      {c.label}
    </span>
  );
}

export default function Solver() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [finalAnswer, setFinalAnswer] = useState("");
  const [sources, setSources] = useState<any[]>([]);
  const [verification, setVerification] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [mode, setMode] = useState<string>("solve");

  const modes = [
    { id: "learn", label: "Học", desc: "Giải thích kiến thức nền" },
    { id: "solve", label: "Giải", desc: "Giải chi tiết từng bước" },
    { id: "hint", label: "Gợi ý", desc: "Chỉ đưa gợi ý, không giải" },
    { id: "practice", label: "Tự giải", desc: "Bạn tự giải, AI kiểm tra" },
    { id: "check", label: "Kiểm tra", desc: "Kiểm tra lời giải của bạn" },
    { id: "challenge", label: "Thử thách", desc: "Bài nâng cao, nhiều cách giải" },
  ];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await api.post("/api/math/solve", {
        question,
        no_llm: false,
        use_rag: true,
        draw: true,
        explain: true,
        mode,
      });
      setAnswer(res.data.answer || "");
      setFinalAnswer(res.data.final_answer || "");
      setSources(res.data.sources || []);
      setVerification(res.data.verification || null);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Lỗi khi gọi API");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto py-6">
      <div className="flex justify-between items-start mb-6">
        <h2 className="text-2xl font-bold text-gray-900">Giải toán</h2>
        {verification && <VerificationBadge status={verification.status} />}
      </div>
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 p-4 rounded mb-4">
          {error}
        </div>
      )}
      <form onSubmit={handleSubmit} className="bg-white p-6 rounded-lg shadow border border-gray-200 mb-6">
        <div className="mb-4">
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Đề bài toán
          </label>
          <textarea
            className="w-full p-3 border border-gray-300 rounded-md focus:ring-indigo-500 focus:border-indigo-500"
            rows={5}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ví dụ: Giải phương trình x^2 - 5x + 6 = 0"
          ></textarea>
        </div>
        {/* Mode selector */}
        <div className="mb-4">
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Chế độ học tập
          </label>
          <div className="flex flex-wrap gap-2">
            {modes.map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setMode(m.id)}
                title={m.desc}
                className={`px-3 py-2 text-xs font-medium rounded border transition ${
                  mode === m.id
                    ? "bg-indigo-600 text-white border-indigo-600"
                    : "bg-gray-50 text-gray-700 border-gray-300 hover:bg-gray-100"
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>
        </div>
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="bg-indigo-600 text-white px-6 py-3 rounded-lg font-medium hover:bg-indigo-700 disabled:opacity-50 w-full"
        >
          {loading ? "Đang xử lý..." : "Gửi câu hỏi"}
        </button>
      </form>

      {finalAnswer && (
        <div className="bg-green-50 border border-green-200 p-4 rounded mb-6">
          <h4 className="text-sm font-semibold text-green-800 mb-2">Đáp án cuối cùng:</h4>
          <div className="font-mono text-green-900">{finalAnswer}</div>
        </div>
      )}

      {answer && (
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200 mb-6">
          <h3 className="text-lg font-semibold mb-3">Lời giải chi tiết</h3>
          {renderMath(answer)}
        </div>
      )}

      {verification && verification.status === "failed" && (
        <div className="bg-red-50 border border-red-200 p-4 rounded mb-6">
          <h4 className="text-sm font-semibold text-red-800 mb-2">Lưu ý kiểm chứng:</h4>
          <p className="text-red-700 text-sm">{verification.detail || "Đáp án không passed kiểm chứng tự động."}</p>
        </div>
      )}

      {sources.length > 0 && (
        <div className="bg-gray-50 p-4 rounded-lg border border-gray-200">
          <h3 className="text-lg font-semibold mb-3">Nguồn tham khảo</h3>
          <div className="space-y-2">
            {sources.map((src: any, i: number) => (
              <div key={i} className="p-3 bg-white rounded border border-gray-100">
                <div className="flex justify-between items-start mb-1">
                  <span className="text-xs font-medium text-indigo-600">[{i + 1}]</span>
                  <span className="text-xs text-gray-500">
                    {src.subject || ""} / {src.type || ""} / {src.level || ""}
                  </span>
                </div>
                <p className="text-sm text-gray-700 mb-1">{src.problem}</p>
                <p className="text-xs text-gray-500">{src.solution_excerpt}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
