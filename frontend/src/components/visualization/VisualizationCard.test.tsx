import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { APIProvider } from "../../context/APIContext";
import { VisualizationCard } from "./VisualizationCard";
import {
  emptyVisualizationSpec,
  markerColorFor,
  normalizeVizExpression,
} from "../../types/visualization";
import type { VisualizationSpec } from "../../types/visualization";

function makeSpec(overrides: Partial<VisualizationSpec> = {}): VisualizationSpec {
  return {
    ...emptyVisualizationSpec(),
    title: "Parabol y = ax² − 2x − 3",
    caption: "Kéo a để xem parabol thay đổi.",
    expressions: [
      normalizeVizExpression({
        id: "f1",
        kind: "explicit",
        expression: "a*x^2 - 2*x - 3",
      }),
    ],
    parameters: [{ name: "a", value: 1, min: -5, max: 5, step: 0.1, label: "Hệ số a" }],
    viewport: { x: [-5, 5], y: [-6, 10] },
    markers: [
      { x: -1, y: 0, label: "Nghiệm", kind: "root", color: markerColorFor("root") },
      { x: 3, y: 0, label: "Nghiệm", kind: "root", color: markerColorFor("root") },
      { x: 1, y: -4, label: "Đỉnh", kind: "vertex", color: markerColorFor("vertex") },
    ],
    analysis: { verified_by: "sympy", derivative: "2*a*x - 2" },
    source: "solver",
    ...overrides,
  };
}

function renderCard(spec: VisualizationSpec, props: Record<string, unknown> = {}) {
  return renderToStaticMarkup(
    <APIProvider>
      <VisualizationCard spec={spec} {...props} />
    </APIProvider>
  );
}

describe("VisualizationCard", () => {
  it("hiện slider tham số, chip marker, caption và nhãn kiểm chứng SymPy", () => {
    const html = renderCard(makeSpec());

    // Thanh trượt tham số.
    expect(html).toContain("Khám phá tham số (what-if)");
    expect(html).toContain('aria-label="Tham số a"');
    expect(html).toContain("Hệ số a");
    expect(html).toContain("Đặt lại");

    // Marker từ spec (fallback khi evaluator cục bộ chưa nạp).
    expect(html).toContain("Nghiệm x = -1");
    expect(html).toContain("Nghiệm x = 3");
    expect(html).toContain("Đỉnh (1; -4)");

    // Caption + phân tích + nhãn tin cậy.
    expect(html).toContain("Kéo a để xem parabol thay đổi.");
    expect(html).toContain("Đã kiểm chứng bằng SymPy");
    expect(html).toContain("f&#x27;(x) = 2*a*x - 2");

    // Nút lưu (chưa lưu thì mời lưu).
    expect(html).toContain("Lưu hình");
    expect(html).not.toContain("Chép link chia sẻ");
  });

  it("ẩn toàn bộ phần lưu/chia sẻ khi hideSave và chưa có id", () => {
    const html = renderCard(makeSpec(), { hideSave: true });
    expect(html).not.toContain("Lưu hình");
    expect(html).not.toContain("Chia sẻ:");
  });

  it("hiện quyền chia sẻ và link cho hình đã lưu (hideSave như trang /visualization/:id)", () => {
    const html = renderCard(makeSpec(), {
      hideSave: true,
      savedId: 7,
      savedVisibility: "unlisted",
    });
    expect(html).not.toContain("Lưu hình");
    expect(html).toContain("Chép link chia sẻ");
    // Chọn quyền hiển thị đúng trạng thái đang lưu (unlisted).
    expect(html).toContain("Ai có link");
    expect(html).not.toContain('<option value="unlisted"></option>');
  });

  it("hiện trạng thái công khai cho hình đã đặt public", () => {
    const html = renderCard(makeSpec(), {
      hideSave: true,
      savedId: 9,
      savedVisibility: "public",
    });
    expect(html).toContain("Công khai");
  });

  it("không có slider tham số và chip marker cho hình geometry2d", () => {
    const spec = makeSpec({
      kind: "geometry2d",
      title: "Tam giác ABC",
      expressions: [],
      parameters: [],
      markers: [],
      geometry: {
        points: [
          { id: "A", x: 0, y: 0, label: "A" },
          { id: "B", x: 4, y: 0, label: "B" },
          { id: "C", x: 2, y: 3, label: "C" },
        ],
      },
      caption: "",
      analysis: {},
    });
    const html = renderCard(spec);
    expect(html).toContain("Tam giác ABC");
    expect(html).not.toContain("Khám phá tham số");
    expect(html).not.toContain("Các điểm đáng chú ý");
  });
});
