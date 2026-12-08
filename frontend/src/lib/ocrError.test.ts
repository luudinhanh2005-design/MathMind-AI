import { describe, expect, it } from "vitest";
import { friendlyOcrError } from "./ocrError";

describe("friendlyOcrError", () => {
  it("không lộ lỗi kỹ thuật về model không hỗ trợ ảnh", () => {
    const message = friendlyOcrError(
      'Cannot read "clipboard" (this model does not support image input)'
    );
    expect(message).toContain("chưa hỗ trợ đọc ảnh");
    expect(message).not.toContain("clipboard");
  });

  it("báo ảnh quá lớn", () => {
    expect(friendlyOcrError("Ảnh quá lớn (9.0 MB)")).toContain("8MB");
    expect(friendlyOcrError("413 Payload Too Large")).toContain("8MB");
  });

  it("báo sai định dạng", () => {
    expect(friendlyOcrError("Định dạng ảnh chưa hỗ trợ: image/gif")).toContain(
      "PNG, JPG hoặc WEBP"
    );
  });

  it("có thông báo mặc định khi lỗi rỗng hoặc lạ", () => {
    expect(friendlyOcrError()).toContain("nhập đề bằng tay");
    expect(friendlyOcrError("Lỗi OCR: timeout")).toContain("chụp rõ hơn");
  });
});
