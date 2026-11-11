export type GraphKind = "explicit" | "parametric" | "polar" | "inequality";
export type InequalityOperator = ">" | ">=" | "<" | "<=";

export interface GraphExpression {
  id: string;
  kind: GraphKind;
  expression: string;
  xExpression: string;
  yExpression: string;
  tMin: number;
  tMax: number;
  thetaMin: number;
  thetaMax: number;
  domainMin: string;
  domainMax: string;
  inequality: InequalityOperator;
  color: string;
  visible: boolean;
  weight: number;
}

export interface GraphSettings {
  showGrid: boolean;
  showAxes: boolean;
  showDerivative: boolean;
  integralEnabled: boolean;
  integralFrom: number;
  integralTo: number;
}

export interface GraphDocument {
  expressions: GraphExpression[];
  parameters: Record<string, number>;
  settings: GraphSettings;
}

export type GeometryTool =
  | "select"
  | "point"
  | "segment"
  | "line"
  | "ray"
  | "circle"
  | "polygon"
  | "angle"
  | "vector"
  | "label"
  | "erase";

export interface GeoPoint {
  id: string;
  x: number;
  y: number;
  label: string;
  color: string;
}

export type GeometryElementType =
  | "segment"
  | "line"
  | "ray"
  | "circle"
  | "polygon"
  | "angle"
  | "vector"
  | "label";

export interface GeoElement {
  id: string;
  type: GeometryElementType;
  pointIds: string[];
  text?: string;
  x?: number;
  y?: number;
  color: string;
  weight: number;
  fillOpacity: number;
}

export interface GeometryDocument {
  points: GeoPoint[];
  elements: GeoElement[];
  snap: boolean;
  showGrid: boolean;
}

export interface ViewportRange {
  x: [number, number];
  y: [number, number];
}

export const GRAPH_STORAGE_KEY = "mathmind.studio.graph.v1";
export const GEOMETRY_STORAGE_KEY = "mathmind.studio.geometry.v1";

export const GRAPH_COLORS = [
  "#4f46e5",
  "#ef4444",
  "#10b981",
  "#f59e0b",
  "#8b5cf6",
  "#ec4899",
  "#0ea5e9",
  "#f97316",
];

export const DEFAULT_GRAPH_SETTINGS: GraphSettings = {
  showGrid: true,
  showAxes: true,
  showDerivative: false,
  integralEnabled: false,
  integralFrom: 0,
  integralTo: 1,
};

export function createEmptyExpression(id: string, color: string): GraphExpression {
  return {
    id,
    kind: "explicit",
    expression: "x^2",
    xExpression: "cos(t)",
    yExpression: "sin(t)",
    tMin: 0,
    tMax: 6.283185307179586,
    thetaMin: 0,
    thetaMax: 6.283185307179586,
    domainMin: "",
    domainMax: "",
    inequality: ">=",
    color,
    visible: true,
    weight: 3,
  };
}

export function defaultGraphDocument(): GraphDocument {
  return {
    expressions: [createEmptyExpression("default", GRAPH_COLORS[0])],
    parameters: {},
    settings: { ...DEFAULT_GRAPH_SETTINGS },
  };
}

export function defaultGeometryDocument(): GeometryDocument {
  return {
    points: [
      { id: "demo-a", x: -3, y: -1.5, label: "A", color: GRAPH_COLORS[0] },
      { id: "demo-b", x: 3, y: -1.5, label: "B", color: GRAPH_COLORS[1] },
      { id: "demo-c", x: 0, y: 2.5, label: "C", color: GRAPH_COLORS[2] },
    ],
    elements: [
      {
        id: "demo-triangle",
        type: "polygon",
        pointIds: ["demo-a", "demo-b", "demo-c"],
        color: GRAPH_COLORS[0],
        weight: 2.5,
        fillOpacity: 0.15,
      },
    ],
    snap: true,
    showGrid: true,
  };
}
