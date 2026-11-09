import { useState } from "react";

export default function GeometryStudio() {
  const [question, setQuestion] = useState("");
  const [figureUrl, setFigureUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      // Gọi API tạo hình học (sẽ bổ sung backend endpoint)
      const res = await fetch("http://127.0.0.1:8000/api/math/figure", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      if (!res.ok) throw new Error("Không tạo được hình");
      const data = await res.json();
      setFigureUrl(data.figure_path || null);
    } catch (err: any) {
      setError(err.message || "Lỗi khi tạo hình vẽ");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto py-6">
      <h2 className="text-2xl font-bold mb-6">Geometry Studio - Hình học 2D</h2>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
          <form onSubmit={handleGenerate} className="space-y-4">
            <label className="block text-sm font-medium text-gray-700">
              Mô tả hình học
            </label>
            <textarea
              className="w-full p-3 border border-gray-300 rounded-md"
              rows={5}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ví dụ: Tam giác ABC vuông tại A, AB=3, AC=4. Vẽ hình."
            ></textarea>
            <button
              type="submit"
              disabled={loading || !question.trim()}
              className="w-full bg-indigo-600 text-white py-3 rounded-md font-medium hover:bg-indigo-700 disabled:opacity-50"
            >
              {loading ? "Đang vẽ..." : "Tạo hình vẽ"}
            </button>
          </form>
          {error && (
            <div className="bg-red-50 border border-red-200 text-red-700 p-3 rounded text-sm">
              {error}
            </div>
          )}
        </div>
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200 flex flex-col items-center justify-center min-h-[300px]">
          {figureUrl ? (
            <div className="max-w-full max-h-[500px] overflow-auto border border-gray-200 rounded p-2 bg-white shadow-sm">
              <img
                src={figureUrl}
                alt="Hình vẽ"
                className="max-w-full max-h-full"
              />
            </div>
          ) : (
            <div className="text-center text-gray-500">
              <p>Chưa có hình vẽ</p>
              <p className="text-xs mt-2">Hình sẽ hiển thị ở đây sau khi tạo.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
