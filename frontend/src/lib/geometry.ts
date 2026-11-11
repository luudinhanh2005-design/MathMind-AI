export interface Vec2 {
  x: number;
  y: number;
}

export function distance(a: Vec2, b: Vec2): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

export function midpoint(a: Vec2, b: Vec2): Vec2 {
  return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
}

export function pointSegmentDistance(p: Vec2, a: Vec2, b: Vec2): number {
  const abx = b.x - a.x;
  const aby = b.y - a.y;
  const lengthSquared = abx * abx + aby * aby;
  if (lengthSquared === 0) return distance(p, a);
  let t = ((p.x - a.x) * abx + (p.y - a.y) * aby) / lengthSquared;
  t = Math.max(0, Math.min(1, t));
  return distance(p, { x: a.x + t * abx, y: a.y + t * aby });
}

/** Giao điểm hai đường thẳng qua (a,b) và (c,d); null nếu song song. */
export function lineIntersection(a: Vec2, b: Vec2, c: Vec2, d: Vec2): Vec2 | null {
  const r = { x: b.x - a.x, y: b.y - a.y };
  const s = { x: d.x - c.x, y: d.y - c.y };
  const cross = r.x * s.y - r.y * s.x;
  if (Math.abs(cross) < 1e-12) return null;
  const t = ((c.x - a.x) * s.y - (c.y - a.y) * s.x) / cross;
  return { x: a.x + t * r.x, y: a.y + t * r.y };
}

/** Góc tại đỉnh b, tính bằng độ (0–180). */
export function angleAt(a: Vec2, b: Vec2, c: Vec2): number {
  const ba = { x: a.x - b.x, y: a.y - b.y };
  const bc = { x: c.x - b.x, y: c.y - b.y };
  const lenA = Math.hypot(ba.x, ba.y);
  const lenC = Math.hypot(bc.x, bc.y);
  if (lenA === 0 || lenC === 0) return 0;
  const cos = (ba.x * bc.x + ba.y * bc.y) / (lenA * lenC);
  const clamped = Math.max(-1, Math.min(1, cos));
  return (Math.acos(clamped) * 180) / Math.PI;
}

export function polygonArea(points: Vec2[]): number {
  if (points.length < 3) return 0;
  let sum = 0;
  for (let i = 0; i < points.length; i += 1) {
    const next = points[(i + 1) % points.length];
    sum += points[i].x * next.y - next.x * points[i].y;
  }
  return Math.abs(sum) / 2;
}

export function polygonPerimeter(points: Vec2[], closed = true): number {
  if (points.length < 2) return 0;
  let total = 0;
  const limit = closed ? points.length : points.length - 1;
  for (let i = 0; i < limit; i += 1) {
    total += distance(points[i], points[(i + 1) % points.length]);
  }
  return total;
}

export function pointInPolygon(point: Vec2, polygon: Vec2[]): boolean {
  if (polygon.length < 3) return false;
  let inside = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i, i += 1) {
    const a = polygon[i];
    const b = polygon[j];
    const intersects =
      a.y > point.y !== b.y > point.y &&
      point.x < ((b.x - a.x) * (point.y - a.y)) / (b.y - a.y) + a.x;
    if (intersects) inside = !inside;
  }
  return inside;
}

export function snapValue(value: number, step: number): number {
  return Math.round(value / step) * step;
}

/**
 * Snap điểm về lưới hoặc điểm gần nhất.
 * Trả về điểm đã snap cùng nhãn nguồn (nếu có).
 */
export function snapPoint(
  point: Vec2,
  options: {
    grid: boolean;
    gridStep?: number;
    points?: GeoPointLike[];
    threshold?: number;
    excludeId?: string;
  }
): { point: Vec2; snappedTo: string | null } {
  const threshold = options.threshold ?? 0.35;
  const gridStep = options.gridStep ?? 0.5;

  let best: GeoPointLike | null = null;
  let bestDistance = Number.POSITIVE_INFINITY;
  for (const candidate of options.points ?? []) {
    if (candidate.id === options.excludeId) continue;
    const d = distance(point, candidate);
    if (d < threshold && d < bestDistance) {
      best = candidate;
      bestDistance = d;
    }
  }
  if (best) {
    return { point: { x: best.x, y: best.y }, snappedTo: best.id };
  }
  if (options.grid) {
    return {
      point: { x: snapValue(point.x, gridStep), y: snapValue(point.y, gridStep) },
      snappedTo: null,
    };
  }
  return { point, snappedTo: null };
}

export interface GeoPointLike extends Vec2 {
  id: string;
}
