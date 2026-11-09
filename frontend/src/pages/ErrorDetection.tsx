import { useState } from "react";

export default function ErrorDetection() {
  const [question, setQuestion] = useState("");
  const [studentAnswer, setStudentAnswer] = useState("");
  const [analysis, setAnalysis] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleCheck = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim() || !studentAnswer.trim()) return;
    setLoading(true);
    setError("");
    setAnalysis("");
    try {
      const res = await fetch("http://127.0.0.1:8000/api/error-detection/check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, student_answer: studentAnswer }),
      });
      if (!res.ok) throw new Error("Không phân tích được");
      const data = await res.json();
      setAnalysis(data.analysis || "");
    } catch (err: any) {
      setError(err.message || "Lỗi khi phân tích");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto py-6">
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Phát hiện lỗi sai</h2>
      <p className="text-sm text-gray-600 mb-6">
        Nhập đề bài và lời giải của bạn. AI sẽ phân tích từng bước, chỉ ra lỗi sai và cách sửa.
      </p>
      <form onSubmit={handleCheck} className="bg-white p-6 rounded-lg shadow border border-gray-200 space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Đề bài
          </label>
          <textarea
            className="w-full p-3 border border-gray-300 rounded-md"
            rows={3}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ví dụ: Giải phương trình x^2 - 5x + 6 = 0"
          ></textarea>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Lời giải của bạn (từng bước)
          </label>
          <textarea
            className="w-full p-3 border border-gray-300 rounded-md font-mono text-sm"
            rows={8}
            value={studentAnswer}
            onChange={(e) => setStudentAnswer(e.target.value)}
            placeholder="Bước 1: ...&#10;Bước 2: ...&#10;Bước 3: ..."
          ></textarea>
        </div>
        <button
          type="submit"
          disabled={loading || !question.trim() || !studentAnswer.trim()}
          className="bg-indigo-600 text-white px-6 py-3 rounded-lg font-medium hover:bg-indigo-700 disabled:opacity-50 w-full"
        >
          {loading ? "Đang phân tích..." : "Phân tích lời giải"}
        </button>
      </form>
      {error && (
        <div className="mt-4 bg-red-50 border border-red-200 text-red-700 p-4 rounded">
          {error}
        </div>
      )}
      {analysis && (
        <div className="mt-6 bg-white p-6 rounded-lg shadow border border-gray-200">
          <h3 className="text-lg font-semibold mb-3">Kết quả phân tích</h3>
          <div className="whitespace-pre-wrap text-sm text-gray-800 leading-relaxed">
            {analysis}
          </div>
        </div>
      )}
    </div>
  );
}
