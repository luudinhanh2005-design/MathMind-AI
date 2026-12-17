/**
 * Dựng URL ảnh hình vẽ từ `image_url` backend trả về.
 *
 * - Local dev: `baseUrl = "http://127.0.0.1:8000"` → ghép thẳng vào origin backend.
 * - Docker/nginx: `baseUrl = "/api"` → ảnh nằm ở `/figures/...` (root-relative),
 *   không được ghép thành `/api/figures/...` vì nginx không proxy đường đó.
 */
export function resolveFigureUrl(baseUrl: string, url: string): string {
  const raw = String(url || "").trim();
  if (!raw) return "";
  if (/^https?:\/\//i.test(raw)) return raw;
  const path = raw.startsWith("/") ? raw : `/${raw}`;
  if (/^https?:\/\//i.test(baseUrl)) {
    return `${baseUrl.replace(/\/+$/, "")}${path}`;
  }
  return path;
}
