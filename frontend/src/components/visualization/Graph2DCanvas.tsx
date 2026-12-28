import { memo, useEffect, useId, useMemo, useRef, useState } from "react";
import { Coordinates, Mafs, Plot, Point, Polyline, Text } from "mafs";
import "mafs/core.css";
import type {
  VizMarker,
  VizSegments,
  VisualizationSpec,
} from "../../types/visualization";
import { makeFunction } from "../../lib/graphing";
import {
  parameterScope,
  type ParameterValues,
} from "../../lib/visualizationCore";

interface Props {
  spec: VisualizationSpec;
  samples: Record<string, VizSegments>;
  markers: VizMarker[];
  scope?: ParameterValues;
  highlightKinds?: Set<string> | null;
  height?: number;
}

/** Lưới trục toạ độ tĩnh: không vẽ lại mỗi khi kéo thanh trượt tham số. */
const StaticCartesianGrid = memo(function StaticCartesianGrid() {
  return <Coordinates.Cartesian subdivisions={2} />;
});

function niceTicks(min: number, max: number, target = 6) {
  const span = max - min;
  if (!(span > 0) || !Number.isFinite(span)) {
    return { step: 0, ticks: [] as number[] };
  }
  const raw = span / target;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const normalized = raw / magnitude;
  const nice =
    normalized < 1.5 ? 1 : normalized < 3 ? 2 : normalized < 7 ? 5 : 10;
  const step = nice * magnitude;
  const ticks: number[] = [];
  const first = Math.ceil((min - step * 1e-9) / step) * step;
  for (let value = first; value <= max + step * 1e-9; value += step) {
    ticks.push(Number(value.toFixed(10)));
    if (ticks.length > 40) break;
  }
  return { step, ticks };
}

function formatTick(value: number, step: number): string {
  const decimals =
    step >= 1 ? 0 : Math.min(4, Math.max(0, Math.ceil(-Math.log10(step))));
  const rounded = Number(value.toFixed(decimals));
  return String(Object.is(rounded, -0) ? 0 : rounded);
}

/**
 * Renderer SVG nhẹ cho đồ thị tham số có mốc phát sáng (Phần 3).
 *
 * Mafs tính lại toàn bộ lưới + nhãn trục mỗi lần đổi tham số (đo được ~15 ms
 * mỗi lần kéo), còn renderer này chỉ vẽ lại vài đường cong, điểm và mốc nên
 * thanh trượt mượt hơn nhiều trên điện thoại.
 */
function MilestoneGraphCanvas({
  spec,
  samples,
  markers,
  highlightKinds = null,
  height = 360,
  ariaLabel,
}: Props & { ariaLabel: string }) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [width, setWidth] = useState(640);
  const clipId = `milestone-clip-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;

  useEffect(() => {
    const element = containerRef.current;
    if (!element) return;
    const update = () => {
      const next = Math.round(element.clientWidth || 640);
      if (next > 0) setWidth(Math.max(240, next));
    };
    update();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const pad = { left: 44, right: 16, top: 16, bottom: 30 };
  const plotWidth = Math.max(1, width - pad.left - pad.right);
  const plotHeight = Math.max(1, height - pad.top - pad.bottom);
  const [xmin, xmax] = spec.viewport.x;
  const [ymin, ymax] = spec.viewport.y;
  const xspan = xmax - xmin || 1;
  const yspan = ymax - ymin || 1;
  const xToPx = (x: number) =>
    pad.left + ((x - xmin) / xspan) * plotWidth;
  const yToPx = (y: number) =>
    pad.top + ((ymax - y) / yspan) * plotHeight;

  const xAxis = niceTicks(xmin, xmax);
  const yAxis = niceTicks(ymin, ymax);
  const expressions = spec.expressions ?? [];

  const curves = useMemo(() => {
    const result: {
      id: string;
      d: string;
      color: string;
      weight: number;
    }[] = [];
    const lowLimit = ymin - yspan;
    const highLimit = ymax + yspan;
    for (const expression of expressions) {
      if (!expression.visible || expression.kind !== "explicit") continue;
      const segments = samples[expression.id] ?? [];
      const path = segments
        .map((segment) => {
          let started = false;
          const parts: string[] = [];
          for (const [x, y] of segment) {
            if (!Number.isFinite(x) || !Number.isFinite(y)) continue;
            const clampedY = Math.max(lowLimit, Math.min(highLimit, y));
            const px = xToPx(x);
            const py = yToPx(clampedY);
            if (!Number.isFinite(px) || !Number.isFinite(py)) continue;
            parts.push(`${started ? "L" : "M"}${px.toFixed(2)} ${py.toFixed(2)}`);
            started = true;
          }
          return parts.join(" ");
        })
        .filter(Boolean)
        .join(" ");
      if (path) {
        result.push({
          id: expression.id,
          d: path,
          color: expression.color || "#4f46e5",
          weight: expression.weight || 2.5,
        });
      }
    }
    return result;
  }, [expressions, samples, xToPx, yToPx, ymin, ymax, yspan]);

  return (
    <div
      ref={containerRef}
      className="math-canvas relative w-full overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900"
      role="img"
      aria-label={ariaLabel}
    >
      <svg
        width="100%"
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        className="block touch-none select-none"
        aria-hidden="true"
      >
        <defs>
          <clipPath id={clipId}>
            <rect
              x={pad.left}
              y={pad.top}
              width={plotWidth}
              height={plotHeight}
            />
          </clipPath>
        </defs>
        <rect
          x={pad.left}
          y={pad.top}
          width={plotWidth}
          height={plotHeight}
          fill="#ffffff"
          className="dark:fill-slate-900"
        />
        {xAxis.ticks.map((tick) => {
          const px = xToPx(tick);
          return (
            <g key={`vx-${tick}`}>
              <line
                x1={px}
                y1={pad.top}
                x2={px}
                y2={pad.top + plotHeight}
                stroke="#e2e8f0"
                strokeWidth={1}
                className="dark:stroke-slate-700"
              />
              <text
                x={px}
                y={height - 9}
                textAnchor="middle"
                fontSize={10}
                fill="#64748b"
              >
                {formatTick(tick, xAxis.step)}
              </text>
            </g>
          );
        })}
        {yAxis.ticks.map((tick) => {
          const py = yToPx(tick);
          return (
            <g key={`hy-${tick}`}>
              <line
                x1={pad.left}
                y1={py}
                x2={pad.left + plotWidth}
                y2={py}
                stroke="#e2e8f0"
                strokeWidth={1}
                className="dark:stroke-slate-700"
              />
              <text
                x={pad.left - 7}
                y={py + 3}
                textAnchor="end"
                fontSize={10}
                fill="#64748b"
              >
                {formatTick(tick, yAxis.step)}
              </text>
            </g>
          );
        })}
        {ymin <= 0 && ymax >= 0 ? (
          <line
            x1={pad.left}
            y1={yToPx(0)}
            x2={pad.left + plotWidth}
            y2={yToPx(0)}
            stroke="#94a3b8"
            strokeWidth={1.5}
          />
        ) : null}
        {xmin <= 0 && xmax >= 0 ? (
          <line
            x1={xToPx(0)}
            y1={pad.top}
            x2={xToPx(0)}
            y2={pad.top + plotHeight}
            stroke="#94a3b8"
            strokeWidth={1.5}
          />
        ) : null}

        <g clipPath={`url(#${clipId})`}>
          {curves.map((curve) => (
            <path
              key={curve.id}
              d={curve.d}
              fill="none"
              stroke={curve.color}
              strokeWidth={curve.weight}
              strokeLinecap="round"
              strokeLinejoin="round"
              vectorEffect="non-scaling-stroke"
            />
          ))}
        </g>

        {markers.map((marker, index) => {
          if (!Number.isFinite(marker.x) || !Number.isFinite(marker.y)) {
            return null;
          }
          const px = xToPx(marker.x);
          const py = yToPx(marker.y);
          if (
            px < pad.left - 8 ||
            px > pad.left + plotWidth + 8 ||
            py < pad.top - 8 ||
            py > pad.top + plotHeight + 8
          ) {
            return null;
          }
          const isMilestone = Boolean(
            marker.highlight || marker.kind === "milestone"
          );
          const highlighted =
            isMilestone ||
            !highlightKinds ||
            highlightKinds.size === 0 ||
            highlightKinds.has(marker.kind);
          const dimmed =
            !isMilestone &&
            Boolean(highlightKinds && highlightKinds.size > 0 && !highlighted);
          const labelX = Math.max(
            pad.left + 24,
            Math.min(width - pad.right - 24, px)
          );
          const labelY = py < pad.top + 16 ? py + 20 : py - 10;
          return (
            <g key={`marker-${marker.kind}-${marker.x}-${marker.y}-${index}`}>
              {marker.highlight ? (
                <circle
                  cx={px}
                  cy={py}
                  r={10}
                  className="viz-milestone-halo"
                />
              ) : null}
              <circle
                cx={px}
                cy={py}
                r={isMilestone ? 6 : highlighted && highlightKinds ? 5 : 3.5}
                fill={marker.color || "#dc2626"}
                opacity={dimmed ? 0.25 : 1}
              />
              <text
                x={labelX}
                y={labelY}
                textAnchor="middle"
                fontSize={isMilestone ? 12 : 11}
                fontWeight={isMilestone ? 700 : 500}
                fill={marker.color || "#334155"}
                opacity={dimmed ? 0.3 : 1}
              >
                {marker.label}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

/**
 * Renderer 2D dùng chung. Đồ thị thường dùng Mafs (có kéo/zoom); đồ thị tham
 * số có mốc phát sáng dùng SVG nhẹ để kéo thanh trượt mượt trên điện thoại.
 */
export default function Graph2DCanvas({
  spec,
  samples,
  markers,
  scope,
  highlightKinds = null,
  height = 360,
}: Props) {
  const params = useMemo(() => scope ?? parameterScope(spec), [scope, spec]);
  const viewBox = useMemo(
    () => ({ x: spec.viewport.x, y: spec.viewport.y }),
    [spec.viewport.x, spec.viewport.y]
  );
  const expressions = spec.expressions ?? [];
  const ariaLabel = spec.title || "Đồ thị toán học tương tác";
  const lightweight =
    (spec.parameter_milestones?.length ?? 0) > 0 &&
    expressions.length > 0 &&
    expressions.every((expression) => expression.kind === "explicit");

  if (lightweight) {
    return (
      <MilestoneGraphCanvas
        spec={spec}
        samples={samples}
        markers={markers}
        scope={scope}
        highlightKinds={highlightKinds}
        height={height}
        ariaLabel={ariaLabel}
      />
    );
  }

  return (
    <div
      className="math-canvas relative w-full overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900"
      role="img"
      aria-label={ariaLabel}
    >
      <Mafs
        width="auto"
        height={height}
        viewBox={viewBox}
        preserveAspectRatio={false}
        pan
        zoom={{ min: 0.05, max: 40 }}
      >
        <StaticCartesianGrid />
        {expressions.map((expression) => {
          if (!expression.visible) return null;
          const color = expression.color || "#4f46e5";
          const weight = expression.weight || 2.5;
          if (expression.kind === "inequality") {
            const fn = makeFunction(expression.expression, params, "x");
            if (!fn) return null;
            const boundary = ((x: number) => fn(x) ?? NaN) as (x: number) => number;
            const inequality = { [expression.inequality]: boundary } as {
              ">"?: (x: number) => number;
              ">="?: (x: number) => number;
              "<"?: (x: number) => number;
              "<="?: (x: number) => number;
            };
            return (
              <Plot.Inequality
                key={expression.id}
                y={inequality}
                color={color}
                weight={weight}
                fillOpacity={0.16}
              />
            );
          }
          const segments = samples[expression.id] ?? [];
          return segments.map((segment, index) =>
            segment.length > 1 ? (
              <Polyline
                key={`${expression.id}-${index}`}
                points={segment as [number, number][]}
                color={color}
                weight={weight}
              />
            ) : null
          );
        })}

        {markers.map((marker, index) =>
          marker.highlight ? (
            <Point
              key={`halo-${marker.kind}-${marker.x}-${marker.y}-${index}`}
              x={marker.x}
              y={marker.y}
              color={marker.color || "#f59e0b"}
              opacity={0.45}
              svgCircleProps={{ r: 9, className: "viz-milestone-halo" }}
            />
          ) : null
        )}
        {markers.map((marker, index) => {
          const isMilestone = Boolean(marker.highlight || marker.kind === "milestone");
          const highlighted =
            isMilestone ||
            !highlightKinds ||
            highlightKinds.size === 0 ||
            highlightKinds.has(marker.kind);
          const dimmed = !isMilestone && Boolean(highlightKinds && highlightKinds.size > 0 && !highlighted);
          return (
            <Point
              key={`marker-${marker.kind}-${marker.x}-${marker.y}-${index}`}
              x={marker.x}
              y={marker.y}
              color={marker.color || "#dc2626"}
              opacity={dimmed ? 0.25 : 1}
              svgCircleProps={{ r: isMilestone ? 6 : highlighted && highlightKinds ? 5 : 3.5 }}
            />
          );
        })}
        {markers.map((marker, index) => {
          const isMilestone = Boolean(marker.highlight || marker.kind === "milestone");
          const highlighted =
            isMilestone ||
            !highlightKinds ||
            highlightKinds.size === 0 ||
            highlightKinds.has(marker.kind);
          const dimmed = !isMilestone && Boolean(highlightKinds && highlightKinds.size > 0 && !highlighted);
          return (
            <Text
              key={`label-${marker.kind}-${marker.x}-${marker.y}-${index}`}
              x={marker.x}
              y={marker.y}
              color={marker.color || "#334155"}
              size={isMilestone ? 13 : 12}
              attach="n"
              attachDistance={12}
              svgTextProps={{ opacity: dimmed ? 0.3 : 1, fontWeight: isMilestone ? 700 : 500 }}
            >
              {marker.label}
            </Text>
          );
        })}
      </Mafs>
    </div>
  );
}
