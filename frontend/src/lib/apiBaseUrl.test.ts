import { describe, expect, it } from "vitest";
import { resolveApiBaseUrl } from "./apiBaseUrl";

describe("resolveApiBaseUrl", () => {
  it("dùng đường dẫn tương đối khi không cấu hình hoặc cấu hình /api", () => {
    expect(resolveApiBaseUrl()).toBe("");
    expect(resolveApiBaseUrl("")).toBe("");
    expect(resolveApiBaseUrl("/")).toBe("");
    expect(resolveApiBaseUrl("/api")).toBe("");
    expect(resolveApiBaseUrl("/api/")).toBe("");
  });

  it("giữ URL tuyệt đối và bỏ dấu / cuối", () => {
    expect(resolveApiBaseUrl("https://api.example.com/")).toBe(
      "https://api.example.com"
    );
    expect(resolveApiBaseUrl("http://192.168.1.25:8000")).toBe(
      "http://192.168.1.25:8000"
    );
  });

  it("giữ tiền tố tương đối tùy chỉnh", () => {
    expect(resolveApiBaseUrl("/backend/")).toBe("/backend");
  });
});
