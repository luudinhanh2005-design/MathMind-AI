import { useMemo, type ReactNode } from "react";
import katex from "katex";
import "katex/dist/katex.min.css";
import {
  parseMathLines,
  splitPendingMath,
  type MathLine,
  type MathSegment,
} from "../lib/mathText";

interface Props {
  expr: string;
  displayMode?: boolean;
  className?: string;
}

/**
 * Render công thức dưới dạng HTML bằng KaTeX (renderToString).
 *
 * Xử lý trường hợp LLM trả về lệnh LaTeX thô (ví dụ \boxed{(1,9)}) mà
 * không có delimiter $...$ xung quanh: tự bọc vào $...$ để KaTeX render
 * đúng thay vì in chữ thô lên màn hình.
 */
export function MathExpr({ expr, displayMode = false, className = "" }: Props) {
  const html = useMemo(() => {
    const tryRender = (e: string): string | null => {
      try {
        return katex.renderToString(e, {
          throwOnError: false,
          displayMode,
          strict: "ignore",
          trust: false,
        });
      } catch {
        return null;
      }
    };

    // Thử render trực tiếp (expr đã có delimiter $...$ hoặc $$...$$)
    let html = tryRender(expr);

    // Nếu expr là một lệnh LaTeX thô (bắt đầu bằng \) và chưa có delimiter,
    // tự bọc vào $...$ để KaTeX render đúng công thức toán học.
    if (!html && expr.trim().startsWith("\\")) {
      html = tryRender(`$${expr}$`);
    }

    return html;
  }, [expr, displayMode]);

  if (html === null) {
    return <code className={`math-raw ${className}`}>{expr}</code>;
  }
  const Tag = (displayMode ? "div" : "span") as "div" | "span";
  return <Tag className={className} dangerouslySetInnerHTML={{ __html: html }} />;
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

function renderSegments(segments: MathLine, keyPrefix: number): ReactNode[] {
  return segments.map((segment: MathSegment, index: number) => {
    const key = `${keyPrefix}-${index}`;
    if (segment.kind === "display") {
      return (
        <span key={key} className="math-wrapper block my-2 text-center">
          <MathExpr expr={segment.expr} displayMode />
        </span>
      );
    }
    if (segment.kind === "inline") {
      return <MathExpr key={key} expr={segment.expr} />;
    }
    return (
      <span key={key} className="whitespace-pre-wrap">
        {renderPlainText(segment.text)}
      </span>
    );
  });
}

interface MathTextProps {
  text: string;
  className?: string;
  /** Đang stream: ẩn phần LaTeX còn dở để không nhấp nháy chữ thô. */
  streaming?: boolean;
}

/**
 * Render văn bản có LaTeX của LLM.
 *
 * Khối display (`$$...$$`, `\[...\]`, `\begin{align*}...\end{align*}`) được
 * tách TRƯỚC trên toàn văn bản nên công thức nhiều dòng vẫn render đúng;
 * phần chữ còn lại mới tách theo dòng để xử lý heading/paragraph.
 */
export function MathText({ text, className = "", streaming = false }: MathTextProps) {
  const source = streaming ? splitPendingMath(text).settled : text;
  const lines = useMemo(() => parseMathLines(source), [source]);

  return (
    <div className={className}>
      {lines.map((segments, index) => {
        const only = segments.length === 1 ? segments[0] : null;
        if (only !== null && only.kind === "display") {
          return (
            <span key={index} className="math-wrapper block my-2 text-center">
              <MathExpr expr={only.expr} displayMode />
            </span>
          );
        }

        const first = segments[0];
        const heading =
          first !== undefined && first.kind === "text"
            ? /^(#{1,4})\s+/.exec(first.text.trim())
            : null;
        if (heading !== null && first !== undefined && first.kind === "text") {
          const headingSegments: MathLine = [
            { kind: "text", text: first.text.trim().replace(/^#{1,4}\s+/, "") },
            ...segments.slice(1),
          ];
          return (
            <h4
              key={index}
              className="font-semibold text-slate-900 dark:text-slate-100 mt-2 first:mt-0"
            >
              {renderSegments(headingSegments, index)}
            </h4>
          );
        }

        const empty = segments.every(
          (segment) => segment.kind === "text" && segment.text.trim() === ""
        );
        if (empty) return <div key={index} className="h-2" />;

        return (
          <p key={index} className="leading-relaxed">
            {renderSegments(segments, index)}
          </p>
        );
      })}
    </div>
  );
}
