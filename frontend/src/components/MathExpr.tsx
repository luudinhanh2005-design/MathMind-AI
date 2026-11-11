import { useMemo, type ReactElement, type ReactNode } from "react";
import katex from "katex";
import "katex/dist/katex.min.css";

interface Props {
  expr: string;
  displayMode?: boolean;
  className?: string;
}

/**
 * Render công thức dưới dạng HTML bằng KaTeX (renderToString).
 * Công thức do LLM/người dùng sinh ra có thể sai cú pháp -> lỗi sẽ hiển thị
 * bằng chữ đỏ (throwOnError=false), không bao giờ ném ra React tree.
 */
export function MathExpr({ expr, displayMode = false, className = "" }: Props) {
  const html = useMemo(() => {
    try {
      return katex.renderToString(expr, {
        throwOnError: false,
        displayMode,
        strict: "ignore",
        trust: false,
      });
    } catch (error) {
      console.warn("KaTeX không render được:", error);
      return null;
    }
  }, [expr, displayMode]);

  if (html === null) {
    return <code className={`math-raw ${className}`}>{expr}</code>;
  }
  const Tag = (displayMode ? "div" : "span") as "div" | "span";
  return <Tag className={className} dangerouslySetInnerHTML={{ __html: html }} />;
}

// 4 kiểu delimiter phổ biến trong đầu ra LLM/OCR:
//   $$ ... $$   (display)
//   \[ ... \]   (display)
//   $ ... $     (inline)
//   \( ... \)   (inline)
const MATH_SPLIT =
  /(\$\$[\s\S]*?\$\$|\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\)|\$[^$\n]*\$|\\begin\{[a-zA-Z*]+\}[\s\S]*?\\end\{[a-zA-Z*]+\})/g;

function isDisplayFormula(part: string): boolean {
  return (part.startsWith("$$") && part.endsWith("$$")) ||
    (part.startsWith("\\[") && part.endsWith("\\]")) ||
    (part.startsWith("\\begin{") && /\\end\{[a-zA-Z*]+\}$/.test(part));
}

/** In đậm markdown đơn giản (**text**) trong phần văn bản thường. */
function renderPlainText(text: string): ReactNode[] {
  return text.split(/(\*\*[^*\n]+\*\*)/g).map((chunk, index) => {
    if (chunk.startsWith("**") && chunk.endsWith("**") && chunk.length > 4) {
      return (
        <strong key={index} className="font-semibold">
          {chunk.slice(2, -2)}
        </strong>
      );
    }
    return chunk;
  });
}

function stripDelimiters(part: string): string {
  if (part.startsWith("$$") && part.endsWith("$$")) return part.slice(2, -2);
  if (part.startsWith("\\[") && part.endsWith("\\]")) return part.slice(2, -2);
  if (part.startsWith("\\(") && part.endsWith("\\)")) return part.slice(2, -2);
  if (part.startsWith("$") && part.endsWith("$")) return part.slice(1, -1);
  return part;
}

function renderParts(text: string): ReactElement[] {
  const parts = text.split(MATH_SPLIT);
  return parts.map((part, i) => {
    const trimmed = part.trim();
    const display = isDisplayFormula(trimmed);
    if (display) {
      return (
        <span key={i} className="math-wrapper block my-2 text-center overflow-x-auto">
          <MathExpr expr={stripDelimiters(trimmed)} displayMode />
        </span>
      );
    }
    if (trimmed.startsWith("$") && trimmed.endsWith("$") && trimmed.length > 2) {
      return (
        <MathExpr key={i} expr={stripDelimiters(trimmed)} />
      );
    }
    if (trimmed.startsWith("\\(") && trimmed.endsWith("\\)") && trimmed.length > 4) {
      return (
        <MathExpr key={i} expr={stripDelimiters(trimmed)} />
      );
    }
    return (
      <span key={i} className="whitespace-pre-wrap">
        {renderPlainText(part)}
      </span>
    );
  });
}

/** Chia một đoạn text thành các mảnh văn bản/công thức và render từng mảnh.
 * Nhận diện cả delimiter LaTeX từ LLM (\\[...\\], \\(...\\)) lẫn $...$ / $$...$$.
 * Các dòng bắt đầu bằng "#### " được hiển thị như tiêu đề. */
export function MathText({ text, className = "" }: { text: string; className?: string }) {
  const lines = text.split("\n");
  return (
    <div className={className}>
      {lines.map((line, i) => {
        const trimmed = line.trim();
        if (/^#{1,4}\s/.test(trimmed)) {
          // Markdown heading đơn giản (#### Bước 1 -> h4)
          const content = trimmed.replace(/^#{1,4}\s+/, "");
          return (
            <h4
              key={i}
              className="font-semibold text-slate-900 dark:text-slate-100 mt-2 first:mt-0"
            >
              {renderParts(content)}
            </h4>
          );
        }
        if (trimmed === "") return <div key={i} className="h-2" />;
        return (
          <p key={i} className="leading-relaxed">
            {renderParts(line)}
          </p>
        );
      })}
    </div>
  );
}
