import { useState, useRef, useEffect } from "react";
import { useLocation } from "react-router-dom";
import { KaTeX } from "react-katex";
import "katex/dist/katex.min.css";
import {
  Send,
  Sparkles,
  Copy,
  Check,
  Bot,
  User,
  Loader2,
  PenTool,
  Square,
} from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { toast } from "../components/Toast";
import { Badge } from "../components/ui";

const MODES = [
  { id: "learn", label: "Học", desc: "Giải thích kiến thức" },
  { id: "solve", label: "Giải", desc: "Giải chi tiết từng bước" },
  { id: "hint", label: "Gợi ý", desc: "Chỉ gợi ý, không giải" },
  { id: "practice", label: "Tự giải", desc: "Bạn giải, AI kiểm" },
  { id: "check", label: "Kiểm tra", desc: "Kiểm tra lời giải của bạn" },
  { id: "challenge", label: "Thử thách", desc: "Bài nâng cao" },
];

const PROMPT_SUGGESTIONS = [
  "Giải phương trình bậc hai",
  "Giải thích định lý Pythagoras",
  "Tạo bài tập tương tự",
  "Kiểm tra lời giải của tôi",
];

interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  question?: string;
  streaming?: boolean;
  verification?: { status?: string | null; detail?: string | null } | null;
  finalAnswer?: string;
  figureUrl?: string | null;
  figureLoading?: boolean;
}

function renderMath(text: string) {
  const parts = text.split(/(\$\$[^$]+\$\$|\$[^$]+\$)/g);
  return parts.map((part, i) => {
    if (part.startsWith("$$") && part.endsWith("$$")) {
      return (
        <div key={i} className="math-wrapper my-2 text-center">
          <KaTeX displayMode>{part.slice(2, -2)}</KaTeX>
        </div>
      );
    }
    if (part.startsWith("$") && part.endsWith("$")) {
      return <KaTeX key={i}>{part.slice(1, -1)}</KaTeX>;
    }
    return (
      <span key={i} className="whitespace-pre-wrap">
        {part}
      </span>
    );
  });
}

function VerificationBadge({ status }: { status?: string | null }) {
  if (!status) return null;
  if (status === "verified") return <Badge variant="success">✓ Đã kiểm chứng</Badge>;
  if (status === "unverified") return <Badge variant="warning">? Chưa kiểm chứng</Badge>;
  if (status === "failed") return <Badge variant="error">✗ Lỗi kiểm chứng</Badge>;
  return null;
}

function stageLabel(stage?: string) {
  switch (stage) {
    case "classify":
      return "Đang phân tích đề bài...";
    case "sources":
      return "Đang tìm bài tương tự...";
    case "generate":
      return "Đang giải...";
    case "verify":
      return "Đang kiểm chứng bằng SymPy...";
    default:
      return "Đang suy nghĩ...";
  }
}

export default function Solver() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [mode, setMode] = useState("solve");
  const [loading, setLoading] = useState(false);
  const [stage, setStage] = useState<string>("");
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const location = useLocation();

  // Vision OCR có thể chuyển nội dung đề qua state: prefill ô nhập.
  useEffect(() => {
    const initial = (location.state as any)?.initialQuestion;
    if (typeof initial === "string" && initial.trim()) {
      setInput(initial);
    }
  }, [location.state]);

  useEffect(() => {
    scrollRef.current?.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages, loading]);

  const updateLastAssistant = (patch: Partial<ChatMessage>) => {
    setMessages((list) => {
      const copy = [...list];
      const last = copy.length - 1;
      if (last >= 0 && copy[last].role === "assistant") {
        copy[last] = { ...copy[last], ...patch };
      }
      return copy;
    });
  };

  const stopGeneration = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setLoading(false);
    updateLastAssistant({ streaming: false });
  };

  const handleSubmit = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const question = input.trim();
    if (!question || loading) return;

    const userMessage: ChatMessage = {
      id: Date.now(),
      role: "user",
      content: question,
    };
    const assistantMessage: ChatMessage = {
      id: Date.now() + 1,
      role: "assistant",
      content: "",
      question,
      streaming: true,
    };
    setMessages((list) => [...list, userMessage, assistantMessage]);
    setInput("");
    setLoading(true);
    setStage("Đang phân tích đề bài...");

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const tokenValue = localStorage.getItem("mathmind_token");
      const response = await fetch(`${baseUrl}/api/math/solve/stream`, {
        method: "POST",
        signal: controller.signal,
        headers: {
          "Content-Type": "application/json",
          ...(tokenValue ? { Authorization: `Bearer ${tokenValue}` } : {}),
        },
        body: JSON.stringify({
          question,
          mode,
          use_rag: true,
          use_cache: true,
          draw: false,
          explain: false,
        }),
      });

      if (!response.ok || !response.body) {
        const detail = await response.text();
        throw new Error(
          response.status === 429
            ? "Hệ thống đang xử lý quá nhiều yêu cầu. Vui lòng thử lại sau ít giây."
            : `Lỗi server (${response.status}): ${detail.slice(0, 200)}`
        );
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let answer = "";
      let verification: ChatMessage["verification"] = null;
      let finalAnswer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split("\n\n");
        buffer = parts.pop() || "";
        for (const part of parts) {
          const line = part.trim();
          if (!line.startsWith("data:")) continue;
          let data: any;
          try {
            data = JSON.parse(line.slice(5).trim());
          } catch {
            continue;
          }
          if (data.type === "stage") {
            setStage(stageLabel(data.stage));
          } else if (data.type === "delta") {
            answer += data.text || "";
            updateLastAssistant({ content: answer });
          } else if (data.type === "verification") {
            verification = data.verification;
            updateLastAssistant({ verification });
          } else if (data.type === "done") {
            answer = data.answer || answer;
            finalAnswer = data.final_answer || "";
            verification = data.verification || verification;
            setStage("");
            updateLastAssistant({
              content: answer,
              finalAnswer,
              verification,
              streaming: false,
            });
          } else if (data.type === "error") {
            throw new Error(data.error || "Lỗi streaming");
          }
        }
      }
      updateLastAssistant({ streaming: false });
    } catch (error: any) {
      if (error?.name === "AbortError") return;
      // Fallback: gọi endpoint blocking nếu stream không khả dụng.
      try {
        const res = await api.post("/api/math/solve", {
          question,
          mode,
          use_rag: true,
          use_cache: true,
          draw: false,
          explain: false,
        });
        updateLastAssistant({
          content: res.data.answer || "Lỗi không xác định",
          finalAnswer: res.data.final_answer || "",
          verification: res.data.verification || null,
          streaming: false,
        });
      } catch {
        updateLastAssistant({
          content:
            (error?.message?.includes("429") || error?.message?.includes("quá nhiều"))
              ? error.message
              : "Có lỗi xảy ra khi gọi API. Hãy kiểm tra backend.",
          streaming: false,
        });
      }
    } finally {
      setLoading(false);
      setStage("");
      abortRef.current = null;
    }
  };

  const drawFigure = async (messageId: number) => {
    setMessages((list) =>
      list.map((m) =>
        m.id === messageId ? { ...m, figureLoading: true } : m
      )
    );
    try {
      const target = messages.find((m) => m.id === messageId);
      const question = target?.question || "";
      const res = await api.post("/api/math/figure", { question });
      const url: string | null = res.data?.image_url || null;
      const absolute = url ? `${baseUrl}${url}` : null;
      setMessages((list) =>
        list.map((m) =>
          m.id === messageId
            ? { ...m, figureUrl: absolute, figureLoading: false }
            : m
        )
      );
    } catch {
      setMessages((list) =>
        list.map((m) =>
          m.id === messageId ? { ...m, figureLoading: false } : m
        )
      );
      toast("Không tạo được hình vẽ cho đề này", "error");
    }
  };

  const copy = (text: string, i: number) => {
    navigator.clipboard.writeText(text);
    setCopiedIndex(i);
    toast("Đã copy lời giải", "success");
    setTimeout(() => setCopiedIndex(null), 1500);
  };

  return (
    <div className="flex flex-col h-[calc(100vh-4rem)] -m-4 md:-m-6 bg-slate-50 dark:bg-slate-900">
      {/* Header */}
      <div className="flex items-center justify-between px-4 md:px-6 py-3 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-primary-600 flex items-center justify-center text-white">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <h1 className="font-bold text-slate-900 dark:text-white leading-tight">AI Tutor</h1>
            <p className="text-xs text-success-text flex items-center gap-1">
              <span className="w-1.5 h-1.5 rounded-full bg-green-500 inline-block" /> Online • Groq/Llama
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {MODES.map((m) => (
            <button
              key={m.id}
              onClick={() => setMode(m.id)}
              title={m.desc}
              className={`hidden sm:inline-flex px-3 py-1.5 text-xs font-medium rounded-full border transition ${
                mode === m.id
                  ? "bg-primary-600 text-white border-primary-600"
                  : "bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-primary-300"
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>
      </div>

      {/* Chat area */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto px-4 md:px-6 lg:px-24 py-6 space-y-6">
        {messages.length === 0 && !loading && (
          <div className="text-center max-w-2xl mx-auto mt-10">
            <div className="w-20 h-20 mx-auto mb-6 bg-primary-100 dark:bg-primary-900/40 rounded-2xl flex items-center justify-center">
              <Sparkles className="w-10 h-10 text-primary-600 dark:text-primary-400" />
            </div>
            <h2 className="text-3xl font-bold text-slate-900 dark:text-white mb-3">
              Xin chào! Tôi là gia sư toán AI của bạn.
            </h2>
            <p className="text-slate-500 dark:text-slate-400 mb-8">
              Hỏi một câu toán bất kỳ, hoặc chọn gợi ý bên dưới.
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {PROMPT_SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => setInput(s)}
                  className="text-left p-4 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 hover:border-primary-400 hover:shadow-sm transition text-sm text-slate-700 dark:text-slate-200"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <div
            key={msg.id}
            className={`flex gap-3 ${msg.role === "user" ? "justify-end" : "justify-start"}`}
          >
            {msg.role === "assistant" && (
              <div className="w-8 h-8 rounded-lg bg-primary-100 dark:bg-primary-900/40 flex items-center justify-center shrink-0">
                <Bot className="w-5 h-5 text-primary-600 dark:text-primary-400" />
              </div>
            )}
            <div
              className={`max-w-[85%] md:max-w-[75%] ${
                msg.role === "user"
                  ? "bg-primary-600 text-white rounded-2xl rounded-tr-md"
                  : "bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-2xl rounded-tl-md"
              } p-4`}
            >
              {msg.role === "assistant" && msg.verification && (
                <div className="mb-2">
                  <VerificationBadge status={msg.verification.status} />
                </div>
              )}
              <div className="text-sm leading-relaxed text-slate-800 dark:text-slate-100">
                {msg.role === "assistant" && msg.streaming && !msg.content
                  ? <span className="text-slate-400">{stage || "Đang suy nghĩ..."}</span>
                  : renderMath(msg.content)}
              </div>
              {msg.role === "assistant" && !msg.streaming && (
                <div className="mt-3 flex flex-wrap items-center gap-3 pt-3 border-t border-slate-100 dark:border-slate-700">
                  <button
                    onClick={() => copy(msg.content, i)}
                    className="text-xs text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 flex items-center gap-1"
                  >
                    {copiedIndex === i ? <Check className="w-3 h-3" /> : <Copy className="w-3 h-3" />} Copy
                  </button>
                  {msg.finalAnswer && (
                    <span className="text-xs text-primary-600 dark:text-primary-400 font-mono">
                      {msg.finalAnswer}
                    </span>
                  )}
                  <button
                    onClick={() => drawFigure(msg.id)}
                    disabled={msg.figureLoading}
                    className="text-xs text-slate-500 hover:text-primary-600 flex items-center gap-1 disabled:opacity-50"
                    title="Vẽ hình minh hoạ 2D cho đề bài này"
                  >
                    {msg.figureLoading ? (
                      <Loader2 className="w-3 h-3 animate-spin" />
                    ) : (
                      <PenTool className="w-3 h-3" />
                    )}{" "}
                    Vẽ hình
                  </button>
                </div>
              )}
              {msg.figureUrl && (
                <div className="mt-3">
                  <img
                    src={msg.figureUrl}
                    alt="Hình vẽ 2D"
                    className="max-w-full rounded-lg border border-slate-200 dark:border-slate-700"
                  />
                </div>
              )}
            </div>
            {msg.role === "user" && (
              <div className="w-8 h-8 rounded-lg bg-slate-200 dark:bg-slate-700 flex items-center justify-center shrink-0">
                <User className="w-5 h-5 text-slate-600 dark:text-slate-300" />
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div className="flex justify-center">
            <button
              onClick={stopGeneration}
              className="text-xs text-slate-500 hover:text-red-600 flex items-center gap-1.5 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 px-3 py-1.5 rounded-full"
            >
              <Square className="w-3 h-3 fill-current" /> Dừng tạo
            </button>
          </div>
        )}
      </div>

      {/* Input */}
      <div className="px-4 md:px-6 lg:px-24 pb-4 pt-2 bg-slate-50 dark:bg-slate-900 border-t border-slate-200 dark:border-slate-800">
        <form onSubmit={handleSubmit} className="relative max-w-4xl mx-auto">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Hỏi một câu toán..."
            className="w-full h-14 pl-5 pr-14 rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 shadow-sm focus:outline-none focus:ring-2 focus:ring-primary-500 text-slate-900 dark:text-slate-100 placeholder-slate-400"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="absolute right-2 top-2 h-10 w-10 rounded-xl bg-primary-600 text-white flex items-center justify-center hover:bg-primary-700 disabled:opacity-50 transition"
          >
            {loading ? (
              <Loader2 className="w-5 h-5 animate-spin" />
            ) : (
              <Send className="w-5 h-5" />
            )}
          </button>
        </form>
        <p className="text-center text-[10px] text-slate-400 mt-2">
          AI có thể mắc lỗi. Hãy kiểm tra kết quả.
        </p>
      </div>
    </div>
  );
}
