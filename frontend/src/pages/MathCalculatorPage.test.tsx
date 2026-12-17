import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { APIProvider } from "../context/APIContext";
import VisionOCR from "./VisionOCR";

function renderPage() {
  return renderToStaticMarkup(
    <MemoryRouter initialEntries={["/vision"]}>
      <APIProvider>
        <VisionOCR />
      </APIProvider>
    </MemoryRouter>
  );
}

describe("Trang Máy tính", () => {
  it("chỉ còn bàn phím nhập công thức, không còn giao diện OCR", () => {
    const html = renderPage();

    expect(html).toContain("Máy tính");
    expect(html).toContain("Nhập công thức bằng bàn phím toán học");
    expect(html).toContain("Bàn phím toán học (LaTeX)");
    expect(html).toContain("<textarea");
    expect(html).toContain("Giải bài");
    expect(html).toContain("Mở trang Giải toán");

    expect(html).not.toContain('type="file"');
    for (const removedText of [
      "Vision OCR",
      "Chụp ảnh đề toán",
      "Nhận diện từ ảnh",
      "Đọc nội dung ảnh",
    ]) {
      expect(html).not.toContain(removedText);
    }
  });
});
