import { useMemo } from "react";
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

/** Chia một đoạn text thành các mảnh văn bản/công thức và render từng mảnh.
 * Hỗ trợ $$...$$ (display) và $...$ (inline). */
export function MathText({ text, className = "" }: { text: string; className?: string }) {
  const parts = text.split(/(\$\$[^$]+\$\$|\$[^$]+\$)/g);
  return (
    <span className={className}>
      {parts.map((part, i) => {
        if (part.startsWith("$$") && part.endsWith("$$") && part.length > 4) {
          return (
            <span key={i} className="math-wrapper block my-2 text-center overflow-x-auto">
              <MathExpr expr={part.slice(2, -2)} displayMode />
            </span>
          );
        }
        if (part.startsWith("$") && part.endsWith("$") && part.length > 2) {
          return <MathExpr key={i} expr={part.slice(1, -1)} />;
        }
        return (
          <span key={i} className="whitespace-pre-wrap">
            {part}
          </span>
        );
      })}
    </span>
  );
}
