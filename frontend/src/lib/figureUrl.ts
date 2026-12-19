/**
 * Dựng URL ảnh hình vẽ từ `image_url` backend trả về.
 *
 * - Local dev / điện thoại LAN / Docker: `baseUrl = ""` → ảnh nằm ở `/figures/...`
 *   và được Vite/nginx proxy về backend trên cùng origin.
 * - Khi trỏ API sang domain khác: `baseUrl = "https://api.example.com"` → ghép origin đó.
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
