import { createRef } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { SolveBar } from "./SolveBar";

describe("SolveBar", () => {
  it("có nút chụp camera, chọn ảnh thư viện và input capture cho điện thoại", () => {
    const html = renderToStaticMarkup(
      <SolveBar
        value=""
        onChange={() => undefined}
        onSubmit={() => undefined}
        onOpenCamera={() => undefined}
        onPickImage={() => undefined}
        onFileChange={() => undefined}
        fileInputRef={createRef<HTMLInputElement>()}
        captureInputRef={createRef<HTMLInputElement>()}
        loading={false}
      />
    );

    expect(html).toContain('aria-label="Chụp ảnh đề bài"');
    expect(html).toContain('aria-label="Chọn ảnh từ thư viện"');
    expect(html).toContain('capture="environment"');
    expect(html).toContain('accept="image/*"');
  });
});
