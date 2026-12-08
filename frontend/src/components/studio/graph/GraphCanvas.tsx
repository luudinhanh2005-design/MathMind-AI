import { useCallback, useMemo, useRef, useState, useEffect } from "react";
import { Mafs, Coordinates, Plot, Point, Polygon } from "mafs";
import "mafs/core.css";
import { Maximize2, ZoomIn, ZoomOut } from "lucide-react";
import { ViewportReporter } from "../MafsViewport";
import {
  formatNumber,
  makeFunction,
  numericalDerivative,
} from "../../../lib/graphing";
import type {
  GraphExpression,
  GraphSettings,
  ViewportRange,
} from "../../../types/studio";

const DEFAULT_VIEWBOX = { x: [-10, 10] as [number, number], y: [-8, 8] as [number, number] };
const DEFAULT_RANGE: ViewportRange = { x: [-10, 10], y: [-8, 8] };

interface Props {
  expressions: GraphExpression[];
  parameters: Record<string, number>;
  settings: GraphSettings;
  selectedId: string | null;
  onRangeChange: (range: ViewportRange) => void;
  canvasRef: React.RefObject<HTMLDivElement | null>;
  /** Điểm cần đánh dấu (nghiệm, đỉnh...) — tuỳ chọn. */
  points?: { x: number; y: number; label?: string }[];
  /** Chiều cao canvas (px). */
  height?: number;
}

export function GraphCanvas({
  expressions,
  parameters,
  settings,
  selectedId,
  onRangeChange,
  canvasRef,
  points = [],
  height = 520,
}: Props) {
  const [viewKey, setViewKey] = useState(0);
  const [viewBox, setViewBox] = useState(DEFAULT_VIEWBOX);
  const [range, setRange] = useState<ViewportRange>(DEFAULT_RANGE);
  const [trace, setTrace] = useState<{
    px: number;
    py: number;
    x: number;
    y: number;
    values: { id: string; name: string; color: string; value: number | null }[];
  } | null>(null);
  const rangeRef = useRef(range);
  useEffect(() => {
    rangeRef.current = range;
  }, [range]);

  const handleRangeChange = useCallback(
    (next: ViewportRange) => {
      setRange(next);
      onRangeChange(next);
    },
    [onRangeChange]
  );

  const applyZoom = (factor: number) => {
    const current = rangeRef.current;
    const xCenter = (current.x[0] + current.x[1]) / 2;
    const yCenter = (current.y[0] + current.y[1]) / 2;
    const xHalf = ((current.x[1] - current.x[0]) / 2) * factor;
    const yHalf = ((current.y[1] - current.y[0]) / 2) * factor;
    setViewBox({ x: [xCenter - xHalf, xCenter + xHalf], y: [yCenter - yHalf, yCenter + yHalf] });
    setViewKey((key) => key + 1);
  };

  const resetView = () => {
    setViewBox(DEFAULT_VIEWBOX);
    setViewKey((key) => key + 1);
  };

  const functions = useMemo(() => {
    return expressions.map((expr) => ({
      expr,
      explicit:
        expr.kind === "explicit" || expr.kind === "inequality"
          ? makeFunction(expr.expression, parameters, "x")
          : null,
      paramX: expr.kind === "parametric" ? makeFunction(expr.xExpression, parameters, "t") : null,
      paramY: expr.kind === "parametric" ? makeFunction(expr.yExpression, parameters, "t") : null,
      polar: expr.kind === "polar" ? makeFunction(expr.expression, parameters, "theta") : null,
    }));
  }, [expressions, parameters]);

  const selectedExplicit = functions.find(
    (item) => item.expr.id === selectedId && item.expr.kind === "explicit" && item.explicit
  )?.explicit;

  const integralPoints = useMemo(() => {
    if (!settings.integralEnabled || !selectedExplicit) return null;
    const from = Math.min(settings.integralFrom, settings.integralTo);
    const to = Math.max(settings.integralFrom, settings.integralTo);
    if (!(to > from)) return null;
    const points: [number, number][] = [
      [from, 0],
    ];
    const steps = 160;
    for (let i = 0; i <= steps; i += 1) {
      const x = from + ((to - from) * i) / steps;
      const y = selectedExplicit(x);
      if (y === null || !Number.isFinite(y)) return null;
      points.push([x, y]);
    }
    points.push([to, 0]);
    return points;
  }, [settings.integralEnabled, settings.integralFrom, settings.integralTo, selectedExplicit]);

  const handlePointerMove = (event: React.PointerEvent<HTMLDivElement>) => {
    const container = canvasRef.current;
    if (!container) return;
    const rect = container.getBoundingClientRect();
    const current = rangeRef.current;
    const spanX = current.x[1] - current.x[0];
    const spanY = current.y[1] - current.y[0];
    if (spanX === 0 || spanY === 0) return;

    const x = current.x[0] + ((event.clientX - rect.left) / rect.width) * spanX;
    const y = current.y[0] + ((rect.bottom - event.clientY) / rect.height) * spanY;

    const values = functions
      .filter((item) => item.expr.visible)
      .map((item) => ({
        id: item.expr.id,
        name: item.expr.expression || item.expr.kind,
        color: item.expr.color,
        value:
          item.explicit !== null
            ? item.explicit(x)
            : item.polar !== null
            ? item.polar(x)
            : null,
      }));

    setTrace({ px: event.clientX - rect.left, py: event.clientY - rect.top, x, y, values });
  };

  return (
    <div
      ref={canvasRef}
      className="math-canvas relative w-full overflow-hidden rounded-lg border border-slate-200 dark:border-slate-700"
      onPointerMove={handlePointerMove}
      onPointerLeave={() => setTrace(null)}
    >
      <div className="absolute right-2 top-2 z-10 flex items-center gap-1 rounded-lg border border-slate-200 bg-white/90 p-1 shadow-sm backdrop-blur dark:border-slate-700 dark:bg-slate-900/90">
        <button
          type="button"
          onClick={() => applyZoom(0.8)}
          className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700 dark:text-slate-400 dark:hover:bg-slate-800"
          aria-label="Phóng to"
          title="Phóng to"
        >
          <ZoomIn className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={() => applyZoom(1.25)}
          className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700 dark:text-slate-400 dark:hover:bg-slate-800"
          aria-label="Thu nhỏ"
          title="Thu nhỏ"
        >
          <ZoomOut className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={resetView}
          className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700 dark:text-slate-400 dark:hover:bg-slate-800"
          aria-label="Về mặc định"
          title="Về mặc định"
        >
          <Maximize2 className="h-4 w-4" />
        </button>
      </div>

      <Mafs
        key={viewKey}
        width="auto"
        height={height}
        viewBox={viewBox}
        pan
        zoom={{ min: 0.05, max: 40 }}
      >
        <ViewportReporter onChange={handleRangeChange} />
        <Coordinates.Cartesian
          subdivisions={settings.showGrid ? 2 : false}
          xAxis={
            settings.showAxes
              ? { lines: settings.showGrid ? undefined : false }
              : false
          }
          yAxis={
            settings.showAxes
              ? { lines: settings.showGrid ? undefined : false }
              : false
          }
        />

        {integralPoints && (
          <Polygon points={integralPoints} color="#4f46e5" weight={0} fillOpacity={0.18} />
        )}

        {points
          .filter(
            (point) => Number.isFinite(point.x) && Number.isFinite(point.y)
          )
          .map((point, index) => (
            <Point
              key={`marked-${point.label || "p"}-${point.x}-${point.y}-${index}`}
              x={point.x}
              y={point.y}
              color="#dc2626"
            />
          ))}

        {functions.map(({ expr, explicit, paramX, paramY, polar }) => {
          if (!expr.visible) return null;
          const domain =
            expr.domainMin !== "" && expr.domainMax !== ""
              ? ([Number(expr.domainMin), Number(expr.domainMax)] as [number, number])
              : undefined;

          if (expr.kind === "explicit" && explicit) {
            return (
              <Plot.OfX
                key={expr.id}
                y={(x) => explicit(x) ?? NaN}
                domain={domain}
                color={expr.color}
                weight={expr.weight}
              />
            );
          }
          if (expr.kind === "inequality" && explicit) {
            const fn = ((x: number) => explicit(x) ?? NaN) as (x: number) => number;
            const inequality = { [expr.inequality]: fn } as {
              ">"?: (x: number) => number;
              ">="?: (x: number) => number;
              "<"?: (x: number) => number;
              "<="?: (x: number) => number;
            };
            return (
              <Plot.Inequality
                key={expr.id}
                y={inequality}
                color={expr.color}
                weight={expr.weight}
                fillOpacity={0.16}
              />
            );
          }
          if (expr.kind === "parametric" && paramX && paramY) {
            return (
              <Plot.Parametric
                key={expr.id}
                xy={(t) => {
                  const x = paramX(t);
                  const y = paramY(t);
                  return [x ?? NaN, y ?? NaN];
                }}
                domain={[expr.tMin, expr.tMax]}
                color={expr.color}
                weight={expr.weight}
              />
            );
          }
          if (expr.kind === "polar" && polar) {
            return (
              <Plot.Parametric
                key={expr.id}
                xy={(theta) => {
                  const r = polar(theta);
                  if (r === null) return [NaN, NaN];
                  return [r * Math.cos(theta), r * Math.sin(theta)];
                }}
                domain={[expr.thetaMin, expr.thetaMax]}
                color={expr.color}
                weight={expr.weight}
              />
            );
          }
          return null;
        })}

        {settings.showDerivative && selectedExplicit && (
          <Plot.OfX
            y={(x) => numericalDerivative(selectedExplicit, x) ?? NaN}
            color="#f59e0b"
            weight={2}
            style="dashed"
          />
        )}
      </Mafs>

      {trace && (
        <div
          className="pointer-events-none absolute z-10 rounded-lg border border-slate-200 bg-white/95 px-3 py-2 text-xs shadow-lg backdrop-blur dark:border-slate-700 dark:bg-slate-900/95"
          style={{ left: Math.min(trace.px + 14, 9999), top: trace.py + 14 }}
        >
          <div className="font-semibold text-slate-700 dark:text-slate-200">
            x = {formatNumber(trace.x)} · y = {formatNumber(trace.y)}
          </div>
          <div className="mt-1 space-y-0.5">
            {trace.values.map((item) => (
              <div key={item.id} className="flex items-center gap-2">
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: item.color }}
                />
                <span className="max-w-[180px] truncate font-mono text-slate-500 dark:text-slate-400">
                  {item.name}
                </span>
                <span className="ml-auto font-mono text-slate-800 dark:text-slate-100">
                  {item.value === null ? "—" : formatNumber(item.value)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
