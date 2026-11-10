import { useState } from "react";
import { ScanSearch, Sparkles, Copy, Check } from "lucide-react";
import { KaTeX } from "react-katex";
import "katex/dist/katex.min.css";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Button, Card, PageHeader } from "../components/ui";
import { toast } from "../components/Toast";

function renderMath(text: string) {
  const parts = text.split(/(\$\$[^$]+\$\$|\$[^$]+\$)/g);
  return parts.map((part, i) => {
    if (part.startsWith("$$") && part.endsWith("$$")) {
      return (
        <div key={i} className="math-wrapper my-2 text-center">
          <KaTeX displayMode throwOnError={false}>{part.slice(2, -2)}</KaTeX>
        </div>
      );
    }
    if (part.startsWith("$") && part.endsWith("$")) {
      return <KaTeX key={i} throwOnError={false}>{part.slice(1, -1)}</KaTeX>;
    }
    return <span key={i} className="whitespace-pre-wrap">{part}</span>;
  });
}

export default function ErrorDetection() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [question, setQuestion] = useState("");
  const [studentAnswer, setStudentAnswer] = useState("");
  const [correctAnswer, setCorrectAnswer] = useState("");
  const [analysis, setAnalysis] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);

  const handleCheck = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim() || !studentAnswer.trim()) return;
    setLoading(true);
    setError("");
    setAnalysis("");
    try {
      const res = await api.post("/api/error-detection/check", {
        question,
        student_answer: studentAnswer,
        correct_answer: correctAnswer || undefined,
      });
      setAnalysis(res.data?.analysis || "");
      toast("Phân tích xong", "success");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Không phân tích được lời giải");
      toast("Phân tích thất bại", "error");
    } finally {
      setLoading(false);
    }
  };

  const copy = () => {
    navigator.clipboard.writeText(analysis);
    setCopied(true);
    toast("Đã copy kết quả", "success");
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="max-w-4xl mx-auto">
      <PageHeader
        title="AI Error Detection"
        subtitle="Nhập đề bài và lời giải của bạn. AI sẽ chỉ ra bước sai, nguyên nhân và cách sửa."
      />

      <form onSubmit={handleCheck} className="space-y-5">
        <Card className="p-6 space-y-5">
          <div>
            <label htmlFor="ed-question" className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
              Đề bài
            </label>
            <textarea
              id="ed-question"
              className="input-base"
              rows={2}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ví dụ: Giải phương trình x^2 - 5x + 6 = 0"
            />
          </div>
          <div>
            <label htmlFor="ed-solution" className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
              Lời giải của bạn (từng bước)
            </label>
            <textarea
              id="ed-solution"
              className="input-base font-mono text-sm"
              rows={8}
              value={studentAnswer}
              onChange={(e) => setStudentAnswer(e.target.value)}
              placeholder={"Bước 1: ...\nBước 2: ...\nBước 3: ..."}
            />
          </div>
          <div>
            <label htmlFor="ed-correct" className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
              Đáp án đúng (nếu có — để AI chấm sát hơn)
            </label>
            <input
              id="ed-correct"
              className="input-base"
              value={correctAnswer}
              onChange={(e) => setCorrectAnswer(e.target.value)}
              placeholder="Ví dụ: 2 và 3"
            />
          </div>
          <Button
            type="submit"
            disabled={loading || !question.trim() || !studentAnswer.trim()}
            isLoading={loading}
            className="w-full"
          >
            <ScanSearch className="w-5 h-5" />
            {loading ? "Đang phân tích..." : "Phân tích lời giải"}
          </Button>
        </Card>
      </form>

      {error && (
        <div className="mt-4 p-4 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
          {error}
        </div>
      )}

      {analysis && (
        <Card className="mt-6 p-6">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold text-slate-800 dark:text-slate-100 flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-primary-600" /> Kết quả phân tích
            </h3>
            <Button variant="ghost" size="sm" onClick={copy}>
              {copied ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
              {copied ? "Đã copy" : "Copy"}
            </Button>
          </div>
          <div className="text-sm leading-relaxed text-slate-800 dark:text-slate-100">
            {renderMath(analysis)}
          </div>
        </Card>
      )}
    </div>
  );
}
