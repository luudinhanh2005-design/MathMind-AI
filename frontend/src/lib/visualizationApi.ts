/** Client API cho Interactive Math Visualization (không có endpoint giáo viên). */

import type {
  SavedVisualization,
  VisualizationRenderResult,
  VisualizationSpec,
  VizVisibility,
} from "../types/visualization";

export interface VizRequestOptions {
  baseUrl: string;
  token?: string | null;
  signal?: AbortSignal;
}

function authHeaders(token?: string | null): Record<string, string> {
  return {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

async function parseResponse<T>(response: Response): Promise<T> {
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  if (!response.ok) {
    const detail =
      body && typeof body === "object" && "detail" in body
        ? String((body as { detail?: unknown }).detail ?? "")
        : "";
    throw new Error(detail || `Yêu cầu thất bại (${response.status}).`);
  }
  return body as T;
}

export async function fetchFromExpression(
  options: VizRequestOptions,
  payload: {
    expression: string;
    kind?:
      | "explicit"
      | "parametric"
      | "polar"
      | "inequality"
      | "implicit"
      | "parametric_surface";
    space?: "2d" | "3d";
    x_expression?: string;
    y_expression?: string;
    z_expression?: string;
    inequality?: string;
    t_range?: [number, number];
    u_range?: [number, number];
    v_range?: [number, number];
    z_range?: [number, number];
    title?: string;
    parameters?: Record<string, number>;
    viewport?: { x: [number, number]; y: [number, number] };
    step_ids?: string[];
  }
): Promise<VisualizationRenderResult> {
  const response = await fetch(`${options.baseUrl}/api/visualizations/from-expression`, {
    method: "POST",
    headers: authHeaders(options.token),
    body: JSON.stringify(payload),
    signal: options.signal,
  });
  return parseResponse<VisualizationRenderResult>(response);
}

export async function evaluateVisualizationRemote(
  options: VizRequestOptions,
  spec: VisualizationSpec,
  parameters: Record<string, number>,
  includeSamples = false
): Promise<VisualizationRenderResult> {
  const response = await fetch(`${options.baseUrl}/api/visualizations/evaluate`, {
    method: "POST",
    headers: authHeaders(options.token),
    body: JSON.stringify({ spec, parameters, include_samples: includeSamples }),
    signal: options.signal,
  });
  return parseResponse<VisualizationRenderResult>(response);
}

export async function suggestVisualizationWithAi(
  options: VizRequestOptions,
  payload: {
    expression: string;
    kind?:
      | "explicit"
      | "parametric"
      | "polar"
      | "inequality"
      | "implicit"
      | "parametric_surface";
    space?: "2d" | "3d";
    x_expression?: string;
    y_expression?: string;
    z_expression?: string;
    t_range?: [number, number];
    u_range?: [number, number];
    v_range?: [number, number];
    title?: string;
    prompt?: string;
  }
): Promise<VisualizationRenderResult> {
  const response = await fetch(`${options.baseUrl}/api/visualizations/ai-suggest`, {
    method: "POST",
    headers: authHeaders(options.token),
    body: JSON.stringify(payload),
    signal: options.signal,
  });
  return parseResponse<VisualizationRenderResult>(response);
}

export async function recordVisualizationEvent(
  options: VizRequestOptions,
  payload: {
    event_type: "view" | "save" | "param_change";
    visualization_id?: number | null;
    detail?: string;
  }
): Promise<void> {
  try {
    const response = await fetch(`${options.baseUrl}/api/visualizations/events`, {
      method: "POST",
      headers: authHeaders(options.token),
      body: JSON.stringify(payload),
      signal: options.signal,
    });
    if (!response.ok) return;
  } catch {
    // Ghi nhận thống kê không được làm gián đoạn việc xem hình.
  }
}

export async function saveVisualization(
  options: VizRequestOptions,
  payload: {
    title: string;
    spec: VisualizationSpec;
    visibility?: VizVisibility;
    source?: string;
    problem_hash?: string | null;
  }
): Promise<SavedVisualization> {
  const response = await fetch(`${options.baseUrl}/api/visualizations`, {
    method: "POST",
    headers: authHeaders(options.token),
    body: JSON.stringify(payload),
    signal: options.signal,
  });
  return parseResponse<SavedVisualization>(response);
}

export async function getVisualization(
  options: VizRequestOptions,
  id: number | string
): Promise<SavedVisualization> {
  const response = await fetch(`${options.baseUrl}/api/visualizations/${id}`, {
    method: "GET",
    headers: tokenOnlyHeaders(options.token),
    signal: options.signal,
  });
  return parseResponse<SavedVisualization>(response);
}

export async function updateVisualization(
  options: VizRequestOptions,
  id: number | string,
  payload: {
    title?: string;
    spec?: VisualizationSpec;
    visibility?: VizVisibility;
  }
): Promise<SavedVisualization> {
  const response = await fetch(`${options.baseUrl}/api/visualizations/${id}`, {
    method: "PATCH",
    headers: authHeaders(options.token),
    body: JSON.stringify(payload),
    signal: options.signal,
  });
  return parseResponse<SavedVisualization>(response);
}

export async function listMyVisualizations(
  options: VizRequestOptions
): Promise<{ items: SavedVisualization[]; total: number }> {
  const response = await fetch(`${options.baseUrl}/api/visualizations`, {
    method: "GET",
    headers: tokenOnlyHeaders(options.token),
    signal: options.signal,
  });
  return parseResponse<{ items: SavedVisualization[]; total: number }>(response);
}

export async function listPublicVisualizations(
  options: VizRequestOptions,
  limit = 24,
  offset = 0,
  q = ""
): Promise<{ items: SavedVisualization[]; total: number }> {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  if (q.trim()) params.set("q", q.trim());
  const response = await fetch(
    `${options.baseUrl}/api/visualizations/public?${params.toString()}`,
    {
      method: "GET",
      headers: tokenOnlyHeaders(options.token),
      signal: options.signal,
    }
  );
  return parseResponse<{ items: SavedVisualization[]; total: number }>(response);
}

export async function deleteVisualization(
  options: VizRequestOptions,
  id: number | string
): Promise<void> {
  const response = await fetch(`${options.baseUrl}/api/visualizations/${id}`, {
    method: "DELETE",
    headers: tokenOnlyHeaders(options.token),
    signal: options.signal,
  });
  if (!response.ok && response.status !== 204) {
    await parseResponse(response);
  }
}

function tokenOnlyHeaders(token?: string | null): Record<string, string> {
  return token ? { Authorization: `Bearer ${token}` } : {};
}
