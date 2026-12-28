import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { APIProvider } from "../context/APIContext";
import ExamGrader from "./ErrorDetection";

function renderPage() {
  return renderToStaticMarkup(
    <MemoryRouter initialEntries={["/error-check"]}>
      <APIProvider>
        <ExamGrader />
      </APIProvider>
    </MemoryRouter>
  );
}

describe("Trang Chấm bài & Bắt bẫy mất điểm", () => {
  it("hiện đủ ô đề bài, nút chụp ảnh, ô bài làm, thang chấm và lịch sử", () => {
    const html = renderPage();

    expect(html).toContain("Chấm bài &amp; Bắt bẫy mất điểm");
    expect(html).toContain("Chụp ảnh bài làm");
    expect(html).toContain("Chọn ảnh");
    expect(html).toContain('id="exam-question"');
    expect(html).toContain('id="exam-solution"');
    expect(html).toContain('id="exam-grade"');
    expect(html).toContain("Vào 10");
    expect(html).toContain("Tốt nghiệp THPT");
    expect(html).toContain("Chấm bài");
    expect(html).toContain("Lịch sử chấm gần đây");
    expect(html).toContain("0,25đ");
  });
});
