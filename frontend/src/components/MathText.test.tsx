import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { MathText } from "./MathExpr";

const SAMPLE = [
  "Đồ thị đi qua ba điểm nên ta có hệ:",
  "\\begin{align*}",
  "2&=a+b+c\\\\",
  "0&=a-b+c\\\\",
  "3&=4a+2b+c",
  "\\end{align*}",
  "Giải hệ ta được $a=2$, $b=1$, $c=-1$.",
].join("\n");

describe("MathText", () => {
  it("render khối align* thành HTML KaTeX, không lộ LaTeX thô", () => {
    const html = renderToStaticMarkup(<MathText text={SAMPLE} />);
    expect(html).toContain("katex");
    // KaTeX nhúng TeX gốc trong <annotation> (MathML) — chỉ kiểm tra phần nhìn thấy
    const visible = html.replace(/<annotation[^>]*>[\s\S]*?<\/annotation>/g, "");
    expect(visible).not.toContain("\\begin{align");
    expect(visible).not.toContain("&amp;=");
    // align của KaTeX sinh bảng nhiều dòng
    expect(visible).toContain("mtable");
    expect(visible).toContain("vlist");
  });

  it("streaming ẩn phần align* còn dở", () => {
    const html = renderToStaticMarkup(
      <MathText text={"Mở đầu\n\\begin{align*}\n2&=a"} streaming />
    );
    expect(html).toContain("Mở đầu");
    expect(html).not.toContain("\\begin{align");
  });
});
