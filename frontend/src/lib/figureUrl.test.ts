import { describe, expect, it } from "vitest";
import { resolveFigureUrl } from "./figureUrl";

describe("resolveFigureUrl", () => {
  it("giữ nguyên URL tuyệt đối", () => {
    expect(resolveFigureUrl("/api", "https://cdn.example.com/a.png")).toBe(
      "https://cdn.example.com/a.png"
    );
  });

  it("ghép origin backend khi chạy local", () => {
    expect(resolveFigureUrl("http://127.0.0.1:8000", "/figures/geo_1.png")).toBe(
      "http://127.0.0.1:8000/figures/geo_1.png"
    );
  });

  it("dùng root-relative khi chạy Docker với baseUrl=/api", () => {
    expect(resolveFigureUrl("/api", "/figures/geo_1.png")).toBe(
      "/figures/geo_1.png"
    );
  });

  it("trả rỗng khi không có url", () => {
    expect(resolveFigureUrl("http://127.0.0.1:8000", "")).toBe("");
  });
});
