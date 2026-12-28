import type { CapacitorConfig } from "@capacitor/cli";

/**
 * Cấu hình đóng gói Android (Capacitor 8).
 *
 * Giai đoạn hiện tại: backend chạy trên máy tính trong LAN (http://<IP-PC>:8000),
 * app trên điện thoại gọi trực tiếp backend đó.
 * - androidScheme: "https" -> trang web trong app có origin https://localhost (secure context,
 *   cần cho camera trực tiếp getUserMedia).
 * - cleartext + allowMixedContent: CHỈ dùng cho giai đoạn chạy LAN HTTP.
 *   Khi đưa backend lên máy chủ có HTTPS, đặt cả hai về false và build lại
 *   (xem docs/ANDROID_BUILD.md).
 */
const config: CapacitorConfig = {
  appId: "com.mathmind.ai",
  appName: "MathMind AI",
  webDir: "dist",
  server: {
    androidScheme: "https",
    cleartext: true,
  },
  android: {
    allowMixedContent: true,
    backgroundColor: "#f8fafc",
  },
};

export default config;
