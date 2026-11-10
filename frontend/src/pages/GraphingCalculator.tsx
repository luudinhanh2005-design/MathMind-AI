import { useState, useRef, useCallback } from "react";
import { evaluate } from "mathjs";
import { Card, PageHeader } from "../components/ui";

interface FunctionGraph {
  id: string;
  expression: string;
  color: string;
  visible: boolean;
}

function safeEvaluate(expr: string, x: number): number | null {
  try {
    const scope = { x };
    const result = evaluate(expr, scope);
    const num = typeof result === "number" ? result : Number(result);
    return Number.isFinite(num) ? num : null;
  } catch {
    return null;
  }
}

export default function GraphingCalculator() {
  const [expressions, setExpressions] = useState<FunctionGraph[]>([
    { id: "1", expression: "x^2", color: "#4f46e5", visible: true },
  ]);
  const [inputExpr, setInputExpr] = useState("");
  const [range, setRange] = useState({ xMin: -10, xMax: 10, yMin: -10, yMax: 10 });
  const [dimensions] = useState({ width: 600, height: 400 });
  const svgRef = useRef<SVGSVGElement>(null);
  const [isPanning, setIsPanning] = useState(false);
  const [panStart, setPanStart] = useState({ x: 0, y: 0 });
  const [panStartRange, setPanStartRange] = useState(range);

  const colors = ["#4f46e5", "#ef4444", "#10b981", "#f59e0b", "#8b5cf6", "#ec4899"];
  const addExpression = () => {
    if (!inputExpr.trim()) return;
    const id = Date.now().toString();
    const color = colors[expressions.length % colors.length];
    setExpressions([...expressions, { id, expression: inputExpr.trim(), color, visible: true }]);
    setInputExpr("");
  };

  const removeExpression = (id: string) => {
    setExpressions(expressions.filter((e) => e.id !== id));
  };

  const toggleVisibility = (id: string) => {
    setExpressions(expressions.map((e) => (e.id === id ? { ...e, visible: !e.visible } : e)));
  };

  const generatePath = useCallback(
    (expr: string) => {
      const points: string[] = [];
      const steps = 200;
      const step = (range.xMax - range.xMin) / steps;
      for (let i = 0; i <= steps; i++) {
        const x = range.xMin + i * step;
        const y = safeEvaluate(expr, x);
        if (y === null) continue;
        const sx = ((x - range.xMin) / (range.xMax - range.xMin)) * dimensions.width;
        const sy =
          dimensions.height -
          ((y - range.yMin) / (range.yMax - range.yMin)) * dimensions.height;
        points.push(`${sx},${sy}`);
      }
      return points.join(" ");
    },
    [range, dimensions]
  );

  const handleMouseDown = (e: React.MouseEvent) => {
    setIsPanning(true);
    setPanStart({ x: e.clientX, y: e.clientY });
    setPanStartRange(range);
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isPanning) return;
    const dx = ((e.clientX - panStart.x) / dimensions.width) * (range.xMax - range.xMin);
    const dy = ((e.clientY - panStart.y) / dimensions.height) * (range.yMax - range.yMin);
    setRange({
      xMin: panStartRange.xMin - dx,
      xMax: panStartRange.xMax - dx,
      yMin: panStartRange.yMin + dy,
      yMax: panStartRange.yMax + dy,
    });
  };

  const handleMouseUp = () => {
    setIsPanning(false);
  };

  const zoom = (factor: number) => {
    const xCenter = (range.xMin + range.xMax) / 2;
    const yCenter = (range.yMin + range.yMax) / 2;
    const xHalf = ((range.xMax - range.xMin) / 2) * factor;
    const yHalf = ((range.yMax - range.yMin) / 2) * factor;
    setRange({
      xMin: xCenter - xHalf,
      xMax: xCenter + xHalf,
      yMin: yCenter - yHalf,
      yMax: yCenter + yHalf,
    });
  };

  const gridLines = () => {
    const lines: React.ReactElement[] = [];
    const xStep = niceStep(range.xMin, range.xMax, 10);
    const yStep = niceStep(range.yMin, range.yMax, 10);
    for (let x = Math.ceil(range.xMin / xStep) * xStep; x <= range.xMax; x += xStep) {
      const sx = ((x - range.xMin) / (range.xMax - range.xMin)) * dimensions.width;
      lines.push(
        <line
          key={`x-${x}`}
          x1={sx}
          y1={0}
          x2={sx}
          y2={dimensions.height}
          stroke="#e5e7eb"
          strokeWidth="1"
        />,
        <text
          key={`xt-${x}`}
          x={sx + 2}
          y={dimensions.height - 4}
          fill="#9ca3af"
          fontSize="10"
        >
          {formatNumber(x)}
        </text>
      );
    }
    for (let y = Math.ceil(range.yMin / yStep) * yStep; y <= range.yMax; y += yStep) {
      const sy =
        dimensions.height -
        ((y - range.yMin) / (range.yMax - range.yMin)) * dimensions.height;
      lines.push(
        <line
          key={`y-${y}`}
          x1={0}
          y1={sy}
          x2={dimensions.width}
          y2={sy}
          stroke="#e5e7eb"
          strokeWidth="1"
        />,
        <text
          key={`yt-${y}`}
          x={2}
          y={sy - 2}
          fill="#9ca3af"
          fontSize="10"
        >
          {formatNumber(y)}
        </text>
      );
    }
    // Axes
    if (range.yMin <= 0 && range.yMax >= 0) {
      const sy =
        dimensions.height -
        ((0 - range.yMin) / (range.yMax - range.yMin)) * dimensions.height;
      lines.push(
        <line
          key="axis-x"
          x1={0}
          y1={sy}
          x2={dimensions.width}
          y2={sy}
          stroke="#374151"
          strokeWidth="1.5"
        />
      );
    }
    if (range.xMin <= 0 && range.xMax >= 0) {
      const sx = ((0 - range.xMin) / (range.xMax - range.xMin)) * dimensions.width;
      lines.push(
        <line
          key="axis-y"
          x1={sx}
          y1={0}
          x2={sx}
          y2={dimensions.height}
          stroke="#374151"
          strokeWidth="1.5"
        />
      );
    }
    return lines;
  };

  function niceStep(min: number, max: number, targetSteps: number): number {
    const range = max - min;
    const roughStep = range / targetSteps;
    const pow10 = Math.pow(10, Math.floor(Math.log10(roughStep)));
    const fraction = roughStep / pow10;
    let niceFraction = 1;
    if (fraction <= 1) niceFraction = 1;
    else if (fraction <= 2) niceFraction = 2;
    else if (fraction <= 5) niceFraction = 5;
    else niceFraction = 10;
    return niceFraction * pow10;
  }

  function formatNumber(n: number): string {
    if (Number.isInteger(n)) return n.toString();
    return n.toPrecision(3).replace(/\.?0+$/, "");
  }

  return (
    <div className="max-w-6xl mx-auto">
      <PageHeader title="Graphing Calculator" subtitle="Nhập hàm số và vẽ đồ thị trực quan" />
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Controls */}
        <Card className="p-6 h-fit">
          <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200 mb-3">Thêm hàm số</h3>
          <div className="flex gap-2 mb-4">
            <input
              type="text"
              value={inputExpr}
              onChange={(e) => setInputExpr(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && addExpression()}
              placeholder="Ví dụ: sin(x), x^3 - 2*x + 1"
              className="input-base flex-1 font-mono text-sm h-10"
            />
            <button
              onClick={addExpression}
              className="btn-primary text-sm h-10"
            >
              Thêm
            </button>
          </div>
          <div className="space-y-2 mb-4">
            {expressions.map((e) => (
              <div
                key={e.id}
                className="flex items-center gap-2 p-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              >
                <button
                  onClick={() => toggleVisibility(e.id)}
                  className={`w-4 h-4 rounded ${e.visible ? "bg-indigo-600" : "bg-gray-300"}`}
                  style={{ backgroundColor: e.visible ? e.color : "#d1d5db" }}
                />
                <span className="flex-1 text-sm font-mono text-slate-800 dark:text-slate-100">{e.expression}</span>
                <button
                  onClick={() => removeExpression(e.id)}
                  className="text-red-500 hover:text-red-700 text-xs"
                >
                  ✕
                </button>
              </div>
            ))}
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => zoom(0.8)}
              className="btn-secondary text-xs px-3 py-1.5"
            >
              Phóng to +
            </button>
            <button
              onClick={() => zoom(1.25)}
              className="btn-secondary text-xs px-3 py-1.5"
            >
              Thu nhỏ -
            </button>
            <button
              onClick={() => setRange({ xMin: -10, xMax: 10, yMin: -10, yMax: 10 })}
              className="btn-secondary text-xs px-3 py-1.5"
            >
              Reset
            </button>
          </div>
        </Card>
        {/* Plot */}
        <Card className="lg:col-span-2 p-4 flex flex-col">
          <div className="flex justify-between items-center mb-2">
            <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200">Đồ thị</h3>
            <span className="text-xs text-slate-500 dark:text-slate-400">
              Kéo để di chuyển • Scroll để zoom
            </span>
          </div>
          <div className="border border-slate-200 dark:border-slate-700 rounded-lg overflow-hidden">
            <svg
              ref={svgRef}
              width={dimensions.width}
              height={dimensions.height}
              className="cursor-crosshair bg-white dark:bg-slate-800"
              onMouseDown={handleMouseDown}
              onMouseMove={handleMouseMove}
              onMouseUp={handleMouseUp}
              onMouseLeave={handleMouseUp}
              onWheel={(e) => zoom(e.deltaY > 0 ? 1.1 : 0.9)}
            >
              {gridLines()}
              {expressions.filter((e) => e.visible).map((e) => (
                <polyline
                  key={e.id}
                  points={generatePath(e.expression)}
                  fill="none"
                  stroke={e.color}
                  strokeWidth="2"
                />
              ))}
            </svg>
          </div>
          <div className="mt-2 text-xs text-slate-500 dark:text-slate-400">
            Miền: [{formatNumber(range.xMin)}, {formatNumber(range.xMax)}] × [
            {formatNumber(range.yMin)}, {formatNumber(range.yMax)}]
          </div>
        </Card>
      </div>
    </div>
  );
}
