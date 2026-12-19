import type { VisualizationSpec } from "../../types/visualization";

interface Props {
  spec: VisualizationSpec;
  height?: number;
}

interface GeoPointLike {
  x: number;
  y: number;
  label?: string;
  color?: string;
  id?: string;
}

function formatTick(value: number): string {
  const rounded = Math.round(value * 100) / 100;
  return String(rounded);
}

/** SVG nhẹ cho geometry2d — không cần thư viện đồ hoạ nặng. */
export function Geometry2DCanvas({ spec, height = 340 }: Props) {
  const viewport = spec.viewport;
  const width = 640;
  const heightPx = height;
  const pad = 26;
  const [xmin, xmax] = viewport.x;
  const [ymin, ymax] = viewport.y;
  const scaleX = (x: number) =>
    pad + ((x - xmin) / (xmax - xmin)) * (width - pad * 2);
  const scaleY = (y: number) =>
    heightPx - pad - ((y - ymin) / (ymax - ymin)) * (heightPx - pad * 2);

  const geometry = spec.geometry || {};
  const rawPoints = Array.isArray(geometry.points) ? geometry.points : [];
  const points = rawPoints.filter(
    (point): point is GeoPointLike =>
      Boolean(point) &&
      typeof point === "object" &&
      Number.isFinite(Number((point as GeoPointLike).x)) &&
      Number.isFinite(Number((point as GeoPointLike).y))
  );
  const pointById = new Map<string, GeoPointLike>();
  points.forEach((point, index) => {
    if (point.id) pointById.set(String(point.id), point);
    pointById.set(String(index), point);
  });
  const rawElements = Array.isArray(geometry.elements) ? geometry.elements : [];
  const elements = rawElements.filter(
    (element): element is Record<string, unknown> =>
      Boolean(element) && typeof element === "object"
  );

  const axisX = scaleY(0);
  const axisY = scaleX(0);

  return (
    <div
      className="w-full overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900"
      role="img"
      aria-label={spec.title || "Hình học phẳng tương tác"}
    >
      <svg viewBox={`0 0 ${width} ${heightPx}`} className="h-auto w-full">
        <rect width={width} height={heightPx} fill="transparent" />
        {[0, 1, 2, 3, 4, 5, 6, 7, 8].map((index) => {
          const gx = xmin + ((xmax - xmin) * index) / 8;
          const gy = ymin + ((ymax - ymin) * index) / 8;
          return (
            <g key={`grid-${index}`}>
              <line
                x1={scaleX(gx)}
                x2={scaleX(gx)}
                y1={pad}
                y2={heightPx - pad}
                stroke="currentColor"
                className="text-slate-100 dark:text-slate-800"
                strokeWidth={1}
              />
              <line
                x1={pad}
                x2={width - pad}
                y1={scaleY(gy)}
                y2={scaleY(gy)}
                stroke="currentColor"
                className="text-slate-100 dark:text-slate-800"
                strokeWidth={1}
              />
            </g>
          );
        })}
        {ymin <= 0 && ymax >= 0 ? (
          <line
            x1={pad}
            x2={width - pad}
            y1={axisX}
            y2={axisX}
            stroke="currentColor"
            className="text-slate-400"
            strokeWidth={1.2}
          />
        ) : null}
        {xmin <= 0 && xmax >= 0 ? (
          <line
            y1={pad}
            y2={heightPx - pad}
            x1={axisY}
            x2={axisY}
            stroke="currentColor"
            className="text-slate-400"
            strokeWidth={1.2}
          />
        ) : null}

        {elements.map((element, index) => {
          const type = String(element.type || "segment");
          const color = String(element.color || "#4f46e5");
          const weight = Number(element.weight) || 2;
          const ids = Array.isArray(element.pointIds) ? element.pointIds : [];
          const coords = ids
            .map((id) => pointById.get(String(id)))
            .filter((point): point is GeoPointLike => Boolean(point));
          if (type === "polygon" && coords.length >= 3) {
            const polygon = coords
              .map((point) => `${scaleX(point.x)},${scaleY(point.y)}`)
              .join(" ");
            return (
              <polygon
                key={`el-${index}`}
                points={polygon}
                fill={color}
                fillOpacity={Number(element.fillOpacity) || 0.15}
                stroke={color}
                strokeWidth={weight}
              />
            );
          }
          if ((type === "segment" || type === "line" || type === "ray" || type === "vector") && coords.length >= 2) {
            const [a, b] = coords;
            return (
              <g key={`el-${index}`}>
                <line
                  x1={scaleX(a.x)}
                  y1={scaleY(a.y)}
                  x2={scaleX(b.x)}
                  y2={scaleY(b.y)}
                  stroke={color}
                  strokeWidth={weight}
                  markerEnd={type === "vector" ? "url(#viz-arrow)" : undefined}
                />
              </g>
            );
          }
          if (type === "circle") {
            const center = coords[0] ?? {
              x: Number(element.x) || 0,
              y: Number(element.y) || 0,
            };
            const radius = Number(element.radius) || 1;
            return (
              <circle
                key={`el-${index}`}
                cx={scaleX(center.x)}
                cy={scaleY(center.y)}
                r={Math.abs(scaleX(center.x + radius) - scaleX(center.x))}
                fill={color}
                fillOpacity={0.08}
                stroke={color}
                strokeWidth={weight}
              />
            );
          }
          if (type === "label") {
            const x = Number(element.x);
            const y = Number(element.y);
            if (!Number.isFinite(x) || !Number.isFinite(y)) return null;
            return (
              <text
                key={`el-${index}`}
                x={scaleX(x)}
                y={scaleY(y)}
                fill={color}
                fontSize={13}
                textAnchor="middle"
              >
                {String(element.text || "")}
              </text>
            );
          }
          return null;
        })}

        <defs>
          <marker
            id="viz-arrow"
            viewBox="0 0 10 10"
            refX="8"
            refY="5"
            markerWidth="6"
            markerHeight="6"
            orient="auto-start-reverse"
          >
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#4f46e5" />
          </marker>
        </defs>

        {points.map((point, index) => (
          <g key={`pt-${index}`}>
            <circle
              cx={scaleX(point.x)}
              cy={scaleY(point.y)}
              r={4.5}
              fill={point.color || "#4f46e5"}
            />
            {point.label ? (
              <text
                x={scaleX(point.x) + 8}
                y={scaleY(point.y) - 8}
                fill="currentColor"
                className="text-slate-700 dark:text-slate-200"
                fontSize={13}
                fontWeight={600}
              >
                {point.label}
              </text>
            ) : null}
          </g>
        ))}
      </svg>
    </div>
  );
}

/** SVG cho trục số (numberline): điểm, khoảng, nhãn. */
export function NumberLineCanvas({ spec, height = 190 }: Props) {
  const geometry = spec.geometry || {};
  const min = Number.isFinite(Number(geometry.min)) ? Number(geometry.min) : spec.viewport.x[0];
  const max = Number.isFinite(Number(geometry.max)) ? Number(geometry.max) : spec.viewport.x[1];
  const span = Math.max(max - min, 1e-6);
  const step = Number(geometry.step) > 0 ? Number(geometry.step) : span / 10;
  const width = 640;
  const pad = 40;
  const y = height / 2 + 10;
  const scale = (value: number) => pad + ((value - min) / span) * (width - pad * 2);

  const ticks: number[] = [];
  const tickCount = Math.min(80, Math.max(2, Math.round(span / step)));
  for (let index = 0; index <= tickCount; index += 1) {
    ticks.push(min + (span * index) / tickCount);
  }
  const rawPoints = Array.isArray(geometry.points) ? geometry.points : [];
  const points = rawPoints.filter(
    (point): point is { value: number; label?: string; color?: string } =>
      Boolean(point) && typeof point === "object" && Number.isFinite(Number((point as { value?: unknown }).value))
  );
  const rawIntervals = Array.isArray(geometry.intervals) ? geometry.intervals : [];
  const intervals = rawIntervals.filter(
    (
      interval
    ): interval is { from: number; to: number; color?: string; label?: string } =>
      Boolean(interval) &&
      typeof interval === "object" &&
      Number.isFinite(Number((interval as { from?: unknown }).from)) &&
      Number.isFinite(Number((interval as { to?: unknown }).to))
  );

  return (
    <div
      className="w-full overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900"
      role="img"
      aria-label={spec.title || "Trục số tương tác"}
    >
      <svg viewBox={`0 0 ${width} ${height}`} className="h-auto w-full">
        <line
          x1={pad}
          x2={width - pad}
          y1={y}
          y2={y}
          stroke="currentColor"
          className="text-slate-500"
          strokeWidth={1.8}
        />
        {ticks.map((value, index) => (
          <g key={`tick-${index}`}>
            <line
              x1={scale(value)}
              x2={scale(value)}
              y1={y - 6}
              y2={y + 6}
              stroke="currentColor"
              className="text-slate-400"
              strokeWidth={1.2}
            />
            <text
              x={scale(value)}
              y={y + 24}
              textAnchor="middle"
              fontSize={11}
              fill="currentColor"
              className="text-slate-500"
            >
              {formatTick(value)}
            </text>
          </g>
        ))}
        {intervals.map((interval, index) => (
          <g key={`interval-${index}`}>
            <line
              x1={scale(Number(interval.from))}
              x2={scale(Number(interval.to))}
              y1={y}
              y2={y}
              stroke={interval.color || "#4f46e5"}
              strokeWidth={7}
              strokeOpacity={0.35}
              strokeLinecap="round"
            />
            {interval.label ? (
              <text
                x={(scale(Number(interval.from)) + scale(Number(interval.to))) / 2}
                y={y - 18}
                textAnchor="middle"
                fontSize={12}
                fill={interval.color || "#4f46e5"}
              >
                {interval.label}
              </text>
            ) : null}
          </g>
        ))}
        {points.map((point, index) => (
          <g key={`point-${index}`}>
            <circle
              cx={scale(Number(point.value))}
              cy={y}
              r={5.5}
              fill={point.color || "#dc2626"}
              stroke="white"
              strokeWidth={1.5}
            />
            {point.label ? (
              <text
                x={scale(Number(point.value))}
                y={y - 18}
                textAnchor="middle"
                fontSize={12}
                fontWeight={600}
                fill={point.color || "#dc2626"}
              >
                {point.label}
              </text>
            ) : null}
          </g>
        ))}
      </svg>
    </div>
  );
}

export default function PlanarCanvas({ spec, height }: Props) {
  if (spec.kind === "numberline") {
    return <NumberLineCanvas spec={spec} height={height} />;
  }
  return <Geometry2DCanvas spec={spec} height={height} />;
}
