/**
 * Xác định base URL cho API.
 *
 * Mặc định dùng đường dẫn tương đối (""):
 * - Dev trên máy tính: request `/api/...` được Vite proxy sang backend `127.0.0.1:8000`.
 * - Dev trên điện thoại cùng Wi-Fi: mở `http://<IP-PC>:5173`, request `/api/...`
 *   vẫn đi qua Vite proxy trên máy tính nên không phụ thuộc `127.0.0.1` của điện thoại.
 * - Docker/nginx: `/api/...` được nginx proxy sang service backend.
 *
 * Chỉ dùng URL tuyệt đối khi triển khai API ở domain khác:
 * `VITE_API_URL=https://api.example.com`
 */
export function resolveApiBaseUrl(configured?: string | null): string {
  const value = String(configured ?? "")
    .trim()
    .replace(/\/+$/, "");
  if (!value || value === "/api") return "";
  return value;
}
