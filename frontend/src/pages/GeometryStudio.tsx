import { useState, useRef } from "react";
import {
  Wand2, Trash2, Plus, MousePointer2,
} from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Button, Card, PageHeader } from "../components/ui";
import { toast } from "../components/Toast";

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
      const res = await api.post("/api/math/figure", { question });
      const image: string | null = res.data?.image_url || null;
      if (!image) {
        setError("Backend không trả về ảnh (đề có thể không phải hình học 2D)");
        setFigureUrl(null);
        return;
      }
      setFigureUrl(`${baseUrl}${image}`);
      toast("Đã tạo hình từ mô tả", "success");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Không tạo được hình");
    } finally {
      setLoading(false);
    }
  };

  const handleMouseDown = (id: number) => setDragging(id);

  const handlePointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    if (dragging === null || !svgRef.current) return;
    const rect = svgRef.current.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * 400;
    const y = ((e.clientY - rect.top) / rect.height) * 400;
    setPoints(points.map((p) => (p.id === dragging ? { ...p, x, y } : p)));
  };

  const handlePointerUp = () => setDragging(null);

  const addPoint = () => {
    const id = Date.now();
    setPoints([...points, { id, x: 200, y: 200, label: `P${points.length + 1}` }]);
  };

  const clearCanvas = () => setPoints([]);

  const removePoint = (id: number) =>
    setPoints(points.filter((p) => p.id !== id));

  return (
    <div className="max-w-6xl mx-auto">
      <PageHeader
        title="Geometry Studio"
        subtitle="Vẽ hình từ mô tả đề bài, hoặc thao tác trực tiếp trên canvas"
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left panel: description + generate */}
        <Card className="p-6">
          <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200 mb-4 flex items-center gap-2">
            <Wand2 className="w-4 h-4 text-primary-600" /> Tự động vẽ từ mô tả
          </h3>
          <form onSubmit={handleGenerate} className="space-y-4">
            <textarea
              className="input-base"
              rows={4}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ví dụ: Tam giác ABC vuông tại A, AB=3, AC=4. Vẽ hình minh hoạ."
            />
            <Button type="submit" disabled={loading || !question.trim()} isLoading={loading} className="w-full">
              {loading ? "Đang vẽ..." : "Tạo hình từ mô tả"}
            </Button>
          </form>
          {error && (
            <div className="mt-4 p-3 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
              {error}
            </div>
          )}
          {figureUrl && (
            <div className="mt-4 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 p-3">
              <img
                src={figureUrl}
                alt="Hình vẽ do AI tạo từ mô tả đề bài"
                className="max-w-full max-h-[400px] mx-auto"
              />
            </div>
          )}
        </Card>

        {/* Right panel: interactive canvas */}
        <Card className="p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200 flex items-center gap-2">
              <MousePointer2 className="w-4 h-4 text-primary-600" /> Bảng vẽ tương tác
            </h3>
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" size="sm" onClick={addPoint}>
                <Plus className="w-4 h-4" /> Điểm
              </Button>
              <Button variant="ghost" size="sm" onClick={clearCanvas}>
                <Trash2 className="w-4 h-4" /> Xóa hết
              </Button>
            </div>
          </div>

          <div className="rounded-xl border border-slate-300 dark:border-slate-700 overflow-hidden touch-none">
            <svg
              ref={svgRef}
              viewBox="0 0 400 400"
              className="w-full h-[380px] md:h-[420px] bg-white dark:bg-slate-800"
              onPointerMove={handlePointerMove}
              onPointerUp={handlePointerUp}
              onPointerLeave={handlePointerUp}
            >
              {/* Grid */}
              {Array.from({ length: 9 }, (_, i) => (i + 1) * 40).map((v) => (
                <g key={v}>
                  <line x1={v} y1={0} x2={v} y2={400} stroke="currentColor" strokeOpacity="0.07" />
                  <line x1={0} y1={v} x2={400} y2={v} stroke="currentColor" strokeOpacity="0.07" />
                </g>
              ))}
              {/* Axes */}
              <line x1={0} y1={200} x2={400} y2={200} stroke="currentColor" strokeOpacity="0.25" />
              <line x1={200} y1={0} x2={200} y2={400} stroke="currentColor" strokeOpacity="0.25" />

              {/* Polygon */}
              {points.length >= 3 && (
                <polygon
                  points={points.map((p) => `${p.x},${p.y}`).join(" ")}
                  fill="rgba(99, 102, 241, 0.15)"
                  stroke="#6366f1"
                  strokeWidth="2"
                />
              )}

              {/* Edges */}
              {points.length >= 2 &&
                points.map((p, i) => {
                  const next = points[(i + 1) % points.length];
                  return (
                    <line
                      key={`e-${p.id}`}
                      x1={p.x}
                      y1={p.y}
                      x2={next.x}
                      y2={next.y}
                      stroke="#818cf8"
                      strokeOpacity="0.5"
                      strokeDasharray="4 4"
                    />
                  );
                })}

              {/* Points */}
              {points.map((p) => (
                <g
                  key={p.id}
                  onPointerDown={(e) => {
                    e.preventDefault();
                    handleMouseDown(p.id);
                  }}
                  className="cursor-pointer"
                >
                  <circle
                    cx={p.x}
                    cy={p.y}
                    r="9"
                    fill="#4f46e5"
                    stroke="#fff"
                    strokeWidth="2"
                  />
                  <text
                    x={p.x + 13}
                    y={p.y - 10}
                    fill="currentColor"
                    className="text-slate-800 dark:text-slate-100"
                    fontSize="13"
                    fontWeight="700"
                  >
                    {p.label}
                  </text>
                </g>
              ))}
            </svg>
          </div>

          {/* Point list */}
          {points.length > 0 && (
            <div className="mt-4 flex flex-wrap gap-2">
              {points.map((p) => (
                <div
                  key={p.id}
                  className="flex items-center gap-2 bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-full pl-3 pr-1 py-1 text-xs text-slate-600 dark:text-slate-300"
                >
                  <span className="font-semibold">{p.label}</span>
                  <span className="text-slate-400 dark:text-slate-500">
                    ({Math.round(p.x)}, {Math.round(p.y)})
                  </span>
                  <button
                    onClick={() => removePoint(p.id)}
                    className="p-1 hover:text-red-500 transition"
                    aria-label={`Xóa ${p.label}`}
                  >
                    ×
                  </button>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
