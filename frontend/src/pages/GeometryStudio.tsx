import { useState, useRef } from "react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

interface Point {
  id: number;
  x: number;
  y: number;
  label: string;
}

export default function GeometryStudio() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [figureUrl, setFigureUrl] = useState<string | null>(null);
  const [error, setError] = useState("");

  // Interactive canvas state
  const [points, setPoints] = useState<Point[]>([
    { id: 1, x: 150, y: 300, label: "A" },
    { id: 2, x: 300, y: 300, label: "B" },
    { id: 3, x: 225, y: 150, label: "C" },
  ]);
  const [dragging, setDragging] = useState<number | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await api.post("/api/math/figure", null, {
        params: { question },
      });
      setFigureUrl(res.data.figure_path || null);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Không tạo được hình");
    } finally {
      setLoading(false);
    }
  };

  const handleMouseDown = (id: number) => {
    setDragging(id);
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (dragging === null || !svgRef.current) return;
    const rect = svgRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    setPoints(points.map((p) => (p.id === dragging ? { ...p, x, y } : p)));
  };

  const handleMouseUp = () => {
    setDragging(null);
  };

  const addPoint = () => {
    const id = Date.now();
    setPoints([...points, { id, x: 200, y: 200, label: `P${points.length + 1}` }]);
  };

  const clearCanvas = () => {
    setPoints([]);
  };

  return (
    <div className="max-w-5xl mx-auto py-6">
      <h2 className="text-2xl font-bold text-gray-900 mb-6">Geometry Studio - Hình học tương tác</h2>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left panel: description + generate */}
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
          <h3 className="text-sm font-semibold text-gray-700 mb-4">Tự động vẽ từ mô tả</h3>
          <form onSubmit={handleGenerate} className="space-y-4">
            <textarea
              className="w-full p-3 border border-gray-300 rounded-md"
              rows={4}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ví dụ: Tam giác ABC vuông tại A, AB=3, AC=4. Vẽ hình."
            ></textarea>
            <button
              type="submit"
              disabled={loading || !question.trim()}
              className="w-full bg-indigo-600 text-white py-2 rounded-md font-medium hover:bg-indigo-700 disabled:opacity-50"
            >
              {loading ? "Đang vẽ..." : "Tạo hình từ mô tả"}
            </button>
          </form>
          {error && (
            <div className="bg-red-50 border border-red-200 text-red-700 p-3 rounded text-sm mt-4">
              {error}
            </div>
          )}
          {figureUrl && (
            <div className="mt-4 border border-gray-200 rounded p-2 bg-white">
              <img
                src={figureUrl}
                alt="Hình vẽ"
                className="max-w-full max-h-[400px] mx-auto"
              />
            </div>
          )}
        </div>

        {/* Right panel: interactive canvas */}
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
          <div className="flex justify-between items-center mb-4">
            <h3 className="text-sm font-semibold text-gray-700">Bảng vẽ tương tác</h3>
            <div className="flex gap-2">
              <button
                onClick={addPoint}
                className="px-3 py-1 text-xs bg-gray-100 rounded hover:bg-gray-200"
              >
                + Thêm điểm
              </button>
              <button
                onClick={clearCanvas}
                className="px-3 py-1 text-xs bg-red-50 text-red-600 rounded hover:bg-red-100"
              >
                Xóa hết
              </button>
            </div>
          </div>
          <div className="border border-gray-300 rounded bg-white">
            <svg
              ref={svgRef}
              width="100%"
              viewBox="0 0 400 400"
              className="cursor-crosshair"
              onMouseMove={handleMouseMove}
              onMouseUp={handleMouseUp}
              onMouseLeave={handleMouseUp}
            >
              {/* Grid */}
              {Array.from({ length: 9 }, (_, i) => (i + 1) * 40).map((v) => (
                <g key={v}>
                  <line x1={v} y1={0} x2={v} y2={400} stroke="#f3f4f6" />
                  <line x1={0} y1={v} x2={400} y2={v} stroke="#f3f4f6" />
                </g>
              ))}
              {/* Axes */}
              <line x1={0} y1={200} x2={400} y2={200} stroke="#d1d5db" strokeWidth="1" />
              <line x1={200} y1={0} x2={200} y2={400} stroke="#d1d5db" strokeWidth="1" />

              {/* Polygon */}
              {points.length >= 3 && (
                <polygon
                  points={points.map((p) => `${p.x},${p.y}`).join(" ")}
                  fill="rgba(99, 102, 241, 0.1)"
                  stroke="#4f46e5"
                  strokeWidth="2"
                />
              )}

              {/* Points */}
              {points.map((p) => (
                <g
                  key={p.id}
                  onMouseDown={() => handleMouseDown(p.id)}
                  className="cursor-pointer"
                >
                  <circle
                    cx={p.x}
                    cy={p.y}
                    r="8"
                    fill="#4f46e5"
                    stroke="white"
                    strokeWidth="2"
                  />
                  <text
                    x={p.x + 12}
                    y={p.y - 8}
                    fill="#374151"
                    fontSize="12"
                    fontWeight="bold"
                  >
                    {p.label}
                  </text>
                </g>
              ))}
            </svg>
          </div>
          <p className="text-xs text-gray-500 mt-2">
            Kéo thả các điểm A, B, C để thay đổi hình. Nhấn "+ Thêm điểm" để thêm điểm mới.
          </p>
        </div>
      </div>
    </div>
  );
}
