import { useMemo } from "react";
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

/**
 * Renderer 2D dùng chung (Mafs). Tách khỏi GraphCanvas/GraphTool để lazy-load
 * và tái sử dụng cho Solver, Studio và trang chia sẻ.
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

  return (
    <div
      className="math-canvas relative w-full overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900"
      role="img"
      aria-label={spec.title || "Đồ thị toán học tương tác"}
    >
      <Mafs
        width="auto"
        height={height}
        viewBox={viewBox}
        pan
        zoom={{ min: 0.05, max: 40 }}
      >
        <Coordinates.Cartesian subdivisions={2} />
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
                points={segment}
                color={color}
                weight={weight}
              />
            ) : null
          );
        })}

        {markers.map((marker, index) => {
          const highlighted =
            !highlightKinds || highlightKinds.size === 0 || highlightKinds.has(marker.kind);
          const dimmed = Boolean(highlightKinds && highlightKinds.size > 0 && !highlighted);
          return (
            <Point
              key={`marker-${marker.kind}-${marker.x}-${marker.y}-${index}`}
              x={marker.x}
              y={marker.y}
              color={marker.color || "#dc2626"}
              opacity={dimmed ? 0.25 : 1}
              svgCircleProps={{ r: highlighted && highlightKinds ? 5 : 3.5 }}
            />
          );
        })}
        {markers.map((marker, index) => {
          const highlighted =
            !highlightKinds || highlightKinds.size === 0 || highlightKinds.has(marker.kind);
          const dimmed = Boolean(highlightKinds && highlightKinds.size > 0 && !highlighted);
          return (
            <Text
              key={`label-${marker.kind}-${marker.x}-${marker.y}-${index}`}
              x={marker.x}
              y={marker.y}
              color={marker.color || "#334155"}
              size={12}
              attach="n"
              attachDistance={12}
              svgTextProps={{ opacity: dimmed ? 0.3 : 1 }}
            >
              {marker.label}
            </Text>
          );
        })}
      </Mafs>
    </div>
  );
}
