import { useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { Check, FilePlus2, Image as ImageIcon, Loader2, Pencil, Sparkles, Square, X } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { toast } from "../components/Toast";
import { Button } from "../components/ui";
import { ErrorBoundary } from "../components/ErrorBoundary";
import {
  addSolverHistory,
  clearSolverHistory,
  clearSolverState,
  loadSolverHistory,
  loadSolverState,
  saveSolverState,
  type SolverHistoryItem,
  type SolverMessage,
  type SolverVerification,
} from "../lib/solverSession";
import { friendlyOcrError } from "../lib/ocrError";
import { isLiveCameraSupported } from "../lib/camera";
import { imageErrorMessage, normalizeImageToJpeg } from "../lib/image";
import { resolveFigureUrl } from "../lib/figureUrl";
import { buildSimilarQuadratic } from "../lib/similarProblem";
import { MathText } from "../components/MathExpr";
import {
  SolveBar,
  SolutionHeader,
  StepList,
  StepTutor,
  ConclusionCard,
  HistoryPanel,
  VerificationChecklist,
} from "../components/solver";
import { CameraCaptureModal } from "../components/solver/CameraCaptureModal";
import type {
  SolutionStep,
  SolverTutorMessage,
  SolverSolution,
} from "../types/solution";
import { PRACTICE_TOPIC_BY_SOLUTION, isValidSolution } from "../types/solution";
import { isVisualizationSpec, type VisualizationSpec } from "../types/visualization";
import {
  hasParameterMilestones,
  isQuadraticSpecs,
} from "../lib/visualizationCore";

const SAMPLE_QUESTIONS = [
  "2x² − 5x + 2 = 0",
  "x² − 3x + 2 = 0",
  "Cho tam giác ABC vuông tại A, AB = 3, AC = 4. Tính BC",
  "Tính diện tích hình tròn bán kính 3 cm",
];

interface AttachState {
  file: File;
  preview: string;
  name: string;
}

interface RestoredTurn {
  solution: SolverSolution | null;
  question: string;
  answer: string;
  figureUrl: string;
  verification: SolverVerification | null;
}

function stepKey(step: SolutionStep): string {
  return step.id || String(step.order);
}

function lastTurn(messages: SolverMessage[]): RestoredTurn {
  for (let index = messages.length - 1; index >= 0; index -= 1) {
    const message = messages[index];
    if (message.role !== "assistant") continue;
    const solution =
      message.solution && isValidSolution(message.solution)
        ? message.solution
        : null;
    if (solution) {
      return {
        solution,
        question: message.question || "",
        answer: "",
        figureUrl: message.figureUrl || "",
        verification: message.verification ?? null,
      };
    }
    return {
      solution: null,
      question: message.question || "",
      answer: message.content || "",
      figureUrl: message.figureUrl || "",
      verification: message.verification ?? null,
    };
  }
  return {
    solution: null,
    question: "",
    answer: "",
    figureUrl: "",
    verification: null,
  };
}

function stageLabel(stage?: string) {
  switch (stage) {
    case "classify":
      return "Đang phân tích đề bài...";
    case "guardrail":
      return "Đang kiểm tra phạm vi câu hỏi...";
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
  const location = useLocation();

  // Khôi phục phiên Giải toán đã lưu (kết quả giải không mất khi chuyển trang).
  const [restored] = useState(() =>
    typeof localStorage === "undefined"
      ? null
      : loadSolverState(localStorage, token)
  );
  const [initialTurn] = useState<RestoredTurn>(() =>
    lastTurn(restored?.messages ?? [])
  );

  const [messages, setMessages] = useState<SolverMessage[]>(
    () => restored?.messages ?? []
  );
  const [input, setInput] = useState(
    () => restored?.input || ""
  );
  const [solution, setSolution] = useState<SolverSolution | null>(
    initialTurn.solution
  );
  const [question, setQuestion] = useState(initialTurn.question);
  const [fallbackAnswer, setFallbackAnswer] = useState(initialTurn.answer);
  const [constraintWarnings, setConstraintWarnings] = useState<string[]>([]);
  const [verification, setVerification] = useState<SolverVerification | null>(
    initialTurn.verification
  );
  const [activeStepId, setActiveStepId] = useState<string | null>(() =>
    initialTurn.solution?.steps[0]
      ? stepKey(initialTurn.solution.steps[0])
      : null
  );
  const [understood, setUnderstood] = useState<Set<string>>(new Set());
  const [tutorMessages, setTutorMessages] = useState<SolverTutorMessage[]>([]);
  const [tutorLoading, setTutorLoading] = useState(false);
  const [graphOpen, setGraphOpen] = useState(false);
  const [similarRequest, setSimilarRequest] = useState(0);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [historyItems, setHistoryItems] = useState<SolverHistoryItem[]>(() =>
    typeof localStorage === "undefined"
      ? []
      : loadSolverHistory(localStorage, token)
  );

  const [figureUrl, setFigureUrl] = useState<string>(initialTurn.figureUrl);
  const [figureError, setFigureError] = useState("");
  const [loading, setLoading] = useState(false);
  const [stage, setStage] = useState("");
  const [mobileTab, setMobileTab] = useState<"solution" | "tutor">("solution");

  const abortRef = useRef<AbortController | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const captureRef = useRef<HTMLInputElement>(null);
  const ocrRequestRef = useRef(0);
  const ocrAbortRef = useRef<AbortController | null>(null);
  const [isMobile, setIsMobile] = useState(
    typeof window === "undefined" ? true : window.innerWidth < 1024
  );

  // Token đổi (khách -> đăng nhập) thì nạp lại đúng phiên của tài khoản đó.
  const sessionTokenRef = useRef(token);
  useEffect(() => {
    if (sessionTokenRef.current === token) return;
    sessionTokenRef.current = token;
    const saved = loadSolverState(localStorage, token);
    const turn = lastTurn(saved?.messages ?? []);
    setMessages(saved?.messages ?? []);
    setInput(saved?.input || "");
    setSolution(turn.solution);
    setQuestion(turn.question);
    setFallbackAnswer(turn.answer);
    setVerification(turn.verification);
    setConstraintWarnings([]);
    setActiveStepId(
      turn.solution?.steps[0] ? stepKey(turn.solution.steps[0]) : null
    );
    setTutorMessages([]);
    setUnderstood(new Set());
    setGraphOpen(false);
    setFigureUrl(turn.figureUrl);
    setFigureError("");
    setHistoryItems(loadSolverHistory(localStorage, token));
    setHistoryOpen(false);
  }, [token]);

  useEffect(() => {
    const handler = () => setIsMobile(window.innerWidth < 1024);
    window.addEventListener("resize", handler);
    return () => window.removeEventListener("resize", handler);
  }, []);

  // Lưu phiên bản mới nhất; flush khi unmount để không mất lượt cuối.
  const latestStateRef = useRef({ messages, input });
  useEffect(() => {
    latestStateRef.current = { messages, input };
  }, [messages, input]);
  useEffect(() => {
    const timer = window.setTimeout(() => {
      saveSolverState(localStorage, token, {
        ...latestStateRef.current,
        mode: "solve",
      });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [messages, input, token]);
  useEffect(() => {
    return () => {
      saveSolverState(localStorage, token, {
        ...latestStateRef.current,
        mode: "solve",
      });
      abortRef.current?.abort();
    };
  }, [token]);

  // Vision OCR có thể chuyển nội dung đề qua state: prefill ô nhập.
  useEffect(() => {
    const initial = (location.state as { initialQuestion?: unknown } | null)
      ?.initialQuestion;
    if (typeof initial === "string" && initial.trim()) {
      setInput(initial);
    }
  }, [location.state]);

  // ---------- Đính kèm ảnh đề (OCR) ----------
  const [cameraOpen, setCameraOpen] = useState(false);
  const [attach, setAttach] = useState<AttachState | null>(null);
  const [extractedText, setExtractedText] = useState("");
  const [extracting, setExtracting] = useState(false);
  const [extractError, setExtractError] = useState("");
  const [extractWarning, setExtractWarning] = useState("");
  const [editingOcr, setEditingOcr] = useState(false);

  const clearAttach = (revoke = true) => {
    if (attach && revoke) URL.revokeObjectURL(attach.preview);
    ocrRequestRef.current += 1;
    ocrAbortRef.current?.abort();
    ocrAbortRef.current = null;
    setAttach(null);
    setExtractedText("");
    setExtractError("");
    setExtractWarning("");
    setExtracting(false);
    setEditingOcr(false);
    if (fileRef.current) fileRef.current.value = "";
    if (captureRef.current) captureRef.current.value = "";
  };

  const runOcr = (file: File) => {
    ocrAbortRef.current?.abort();
    const controller = new AbortController();
    ocrAbortRef.current = controller;
    const requestId = ++ocrRequestRef.current;
    setExtracting(true);
    setExtractError("");
    setExtractWarning("");
    const form = new FormData();
    form.append("file", file);
    fetch(`${baseUrl}/api/vision/extract`, {
      method: "POST",
      ...(token ? { headers: { Authorization: `Bearer ${token}` } } : {}),
      body: form,
      signal: controller.signal,
    })
      .then(async (res) => {
        if (!res.ok) {
          let detail = "";
          try {
            const body = await res.json();
            if (typeof body?.detail === "string") detail = body.detail;
          } catch {
            // bỏ qua body không phải JSON
          }
          throw new Error(detail || `Lỗi server (${res.status})`);
        }
        return res.json();
      })
      .then((data) => {
        if (requestId !== ocrRequestRef.current) return;
        setExtractedText(data?.text || "");
        setExtractWarning(
          typeof data?.warning === "string" ? data.warning : ""
        );
        setExtracting(false);
        if (ocrAbortRef.current === controller) ocrAbortRef.current = null;
      })
      .catch((error) => {
        if (
          error?.name === "AbortError" ||
          requestId !== ocrRequestRef.current
        ) {
          return;
        }
        setExtractError(
          friendlyOcrError(error instanceof Error ? error.message : String(error))
        );
        setExtracting(false);
        if (ocrAbortRef.current === controller) ocrAbortRef.current = null;
      });
  };

  const selectImageFile = (file: File) => {
    if (!file.type.startsWith("image/")) return;
    setAttach({ file, preview: URL.createObjectURL(file), name: file.name });
    setExtractedText("");
    setExtractError("");
    setExtractWarning("");
    setEditingOcr(false);
    runOcr(file);
  };

  /** Ảnh từ camera/thư viện được nén về JPEG < 8MB trước khi OCR. */
  const prepareImageFile = async (raw: File) => {
    try {
      const normalized = await normalizeImageToJpeg(raw);
      selectImageFile(normalized);
    } catch (error) {
      toast(imageErrorMessage(error), "error");
    }
  };

  const handleCameraClick = () => {
    if (isLiveCameraSupported()) {
      setCameraOpen(true);
      return;
    }
    // Không hỗ trợ camera trực tiếp (vd: HTTP LAN trên điện thoại) -> camera hệ thống.
    if (captureRef.current) {
      captureRef.current.value = "";
      captureRef.current.click();
    }
  };

  const handlePaste = (event: React.ClipboardEvent<HTMLDivElement>) => {
    const items = Array.from(event.clipboardData.items);
    for (const item of items) {
      if (!item.type.startsWith("image/")) continue;
      const file = item.getAsFile();
      if (!file) return;
      const named = file.name
        ? file
        : new File([file], `paste-${Date.now()}.png`, {
            type: file.type || "image/png",
          });
      void prepareImageFile(named);
      event.preventDefault();
      return;
    }
  };

  // ---------- Gọi gia sư theo bước ----------
  const activeStep = solution
    ? solution.steps.find((step) => stepKey(step) === activeStepId) ??
      solution.steps[0] ??
      null
    : null;

  const selectStep = (stepId: string) => {
    setActiveStepId(stepId);
    if (isMobile) setMobileTab("tutor");
  };

  const toggleUnderstood = (stepId: string) => {
    setUnderstood((prev) => {
      const next = new Set(prev);
      if (next.has(stepId)) next.delete(stepId);
      else next.add(stepId);
      return next;
    });
  };

  const onTutorAsk = async (text: string) => {
    if (!activeStep || !solution || tutorLoading) return;
    const stepId = stepKey(activeStep);
    setTutorMessages((list) => [
      ...list,
      { stepId, role: "user", text },
    ]);
    setTutorLoading(true);
    try {
      const history = tutorMessages
        .filter((message) => message.stepId === stepId)
        .slice(-6)
        .map((message) => ({ role: message.role, text: message.text }));
      const res = await fetch(`${baseUrl}/api/math/step-tutor`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          question: question || solution.title,
          step: activeStep,
          message: text,
          history,
        }),
      });
      if (!res.ok) throw new Error("Lỗi gọi gia sư theo bước");
      const data = await res.json();
      const answer =
        typeof data?.answer === "string" && data.answer.trim()
          ? data.answer
          : "Gia sư chưa có câu trả lời cho câu hỏi này. Bạn thử hỏi cụ thể hơn nhé.";
      setTutorMessages((list) => [
        ...list,
        { stepId, role: "assistant", text: answer },
      ]);
    } catch {
      setTutorMessages((list) => [
        ...list,
        {
          stepId,
          role: "assistant",
          text: "Gia sư hiện không thể trả lời. Bạn hãy thử hỏi cách khác.",
        },
      ]);
    } finally {
      setTutorLoading(false);
    }
  };

  // ---------- Giải đề ----------
  const commitTurn = (
    text: string,
    answer: string,
    solved: SolverSolution | null,
    attachName?: string | null,
    verification?: any,
    constraintViolations?: string[],
    figureUrlValue?: string | null
  ) => {
    const now = Date.now();
    const violations = Array.isArray(constraintViolations) ? constraintViolations : [];
    const verificationResults = Array.isArray(verification?.constraint_results)
      ? verification.constraint_results
      : [];
    const failedConstraints = verificationResults.filter(
      (item: any) => item?.status === "fail"
    );
    const warningLines = [
      ...violations,
      ...failedConstraints.map((item: any) => `[${item.rule_id}] ${item.message}`),
    ].filter(Boolean);
    const uniqueWarnings = [...new Set(warningLines)];
    const base = answer || solved?.conclusion || "";
    const content =
      uniqueWarnings.length > 0
        ? `${base}\n\n⚠️ Cảnh báo ràng buộc:\n${uniqueWarnings
            .map((line) => `- ${line}`)
            .join("\n")}`
        : base;

    setMessages((list) => [
      ...list.slice(-58),
      {
        id: now,
        role: "user",
        content: text,
        attach: attachName ? { preview: "", name: attachName } : null,
      },
      {
        id: now + 1,
        role: "assistant",
        content,
        question: text,
        solution: solved,
        verification: verification ?? null,
        constraintViolations: uniqueWarnings,
        figureUrl: figureUrlValue || null,
      },
    ]);
  };

  const applyResult = (
    text: string,
    answerText: string,
    rawSolution: unknown,
    attachName?: string | null,
    verification?: any,
    constraintViolations?: string[],
    figureUrlValue?: string,
    visualizations?: unknown
  ) => {
    const parsedVisualizations = Array.isArray(visualizations)
      ? (visualizations.filter(isVisualizationSpec) as VisualizationSpec[])
      : [];
    const solved =
      rawSolution && isValidSolution(rawSolution)
        ? parsedVisualizations.length > 0
          ? { ...rawSolution, visualizations: parsedVisualizations }
          : rawSolution
        : null;
    const vResults = Array.isArray(verification?.constraint_results) ? verification.constraint_results : [];
    const vFails = vResults.filter((item: any) => item?.status === "fail").map((item: any) => `[${item.rule_id}] ${item.message}`);
    const warnings = [...new Set([...(constraintViolations || []), ...vFails].filter(Boolean))];
    setConstraintWarnings(warnings);
    setVerification((verification as SolverVerification | null) ?? null);
    setInput("");
    if (solved) {
      setSolution(solved);
      const nextHistory = addSolverHistory(localStorage, token, {
        id: Date.now(),
        question: text,
        solution: solved,
        figureUrl: figureUrlValue || "",
        savedAt: Date.now(),
      });
      setHistoryItems(nextHistory);
      setActiveStepId(
        solved.steps[0] ? stepKey(solved.steps[0]) : null
      );
      setFallbackAnswer("");
      setTutorMessages([]);
      setUnderstood(new Set());
      // Bài parabol (có x²) hoặc có mốc tham số tự mở đồ thị; dạng khác giữ nút bật/tắt.
      setGraphOpen(
        isQuadraticSpecs(parsedVisualizations) ||
          hasParameterMilestones(parsedVisualizations)
      );
      setMobileTab("solution");
    } else {
      setSolution(null);
      setActiveStepId(null);
      setFallbackAnswer(
        answerText || "Không tạo được lời giải từng bước cho đề này."
      );
    }
    commitTurn(
      text,
      answerText,
      solved,
      attachName,
      verification,
      constraintViolations,
      figureUrlValue
    );
  };

  const resetForNewSolve = (text: string) => {
    setSolution(null);
    setFallbackAnswer("");
    setConstraintWarnings([]);
    setVerification(null);
    setQuestion(text);
    setActiveStepId(null);
    setTutorMessages([]);
    setUnderstood(new Set());
    setGraphOpen(false);
    setFigureUrl("");
    setFigureError("");
    setMobileTab("solution");
    setLoading(true);
    setStage("Đang phân tích đề bài...");
  };

  const startNewSolve = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    clearAttach(true);
    setLoading(false);
    setStage("");
    setMessages([]);
    setInput("");
    setSolution(null);
    setQuestion("");
    setFallbackAnswer("");
    setConstraintWarnings([]);
    setVerification(null);
    setActiveStepId(null);
    setTutorMessages([]);
    setTutorLoading(false);
    setUnderstood(new Set());
    setGraphOpen(false);
    setSimilarRequest(0);
    setFigureUrl("");
    setFigureError("");
    setMobileTab("solution");
    setHistoryOpen(false);
    clearSolverState(localStorage, token);
  };

  const selectHistoryItem = (item: SolverHistoryItem) => {
    abortRef.current?.abort();
    abortRef.current = null;
    setLoading(false);
    setStage("");
    const now = Date.now();
    setQuestion(item.question);
    setInput("");
    setSolution(item.solution);
    setFallbackAnswer("");
    setConstraintWarnings([]);
    setVerification(null);
    setActiveStepId(
      item.solution.steps[0] ? stepKey(item.solution.steps[0]) : null
    );
    setTutorMessages([]);
    setTutorLoading(false);
    setUnderstood(new Set());
    setGraphOpen(false);
    setFigureUrl(item.figureUrl || "");
    setFigureError("");
    setMobileTab("solution");
    setHistoryOpen(false);
    setMessages([
      {
        id: now,
        role: "user",
        content: item.question,
        attach: null,
      },
      {
        id: now + 1,
        role: "assistant",
        content: item.solution.conclusion || "",
        question: item.question,
        solution: item.solution,
        figureUrl: item.figureUrl || null,
      },
    ]);
  };

  const clearHistory = () => {
    clearSolverHistory(localStorage, token);
    setHistoryItems([]);
  };

  const sendQuestion = async (
    raw: string,
    attachImage?: AttachState | null
  ) => {
    const text = raw.trim();
    if (!text || loading) return;

    abortRef.current?.abort();
    resetForNewSolve(text);
    const attachName = attachImage?.name ?? null;
    if (attachImage) clearAttach(false);

    const controller = new AbortController();
    abortRef.current = controller;
    let handled = false;
    let figureUrlValue = "";

    try {
      const tokenValue = localStorage.getItem("mathmind_token");
      // Bài hình học phẳng 2D: bắt buộc dựng + kiểm chứng hình trước khi giải.
      setStage("Đang dựng và kiểm chứng hình vẽ...");
      const figureResponse = await fetch(`${baseUrl}/api/math/figure`, {
        method: "POST",
        signal: controller.signal,
        headers: {
          "Content-Type": "application/json",
          ...(tokenValue ? { Authorization: `Bearer ${tokenValue}` } : {}),
        },
        body: JSON.stringify({ question: text }),
      });
      let figureData: any = null;
      try {
        figureData = await figureResponse.json();
      } catch {
        figureData = null;
      }
      if (!figureResponse.ok) {
        const detail =
          typeof figureData?.detail === "string"
            ? figureData.detail
            : `Không dựng được hình chính xác (lỗi ${figureResponse.status}).`;
        setFigureError(detail);
        return;
      }
      if (figureData?.is_geometry) {
        if (!figureData?.verified || !figureData?.image_url) {
          setFigureError("Hình vẽ chưa được kiểm chứng chính xác.");
          return;
        }
        figureUrlValue = resolveFigureUrl(baseUrl, String(figureData.image_url));
        setFigureUrl(figureUrlValue);
      }
      setStage("Đang giải từng bước...");

      const response = await fetch(`${baseUrl}/api/math/solve/stream`, {
        method: "POST",
        signal: controller.signal,
        headers: {
          "Content-Type": "application/json",
          ...(tokenValue
            ? { Authorization: `Bearer ${tokenValue}` }
            : {}),
        },
        body: JSON.stringify({
          question: text,
          mode: "solve",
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
      let verification: any = null;
      let constraintViolations: string[] = [];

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
          } else if (data.type === "verification") {
            verification = data.verification ?? verification;
          } else if (data.type === "done") {
            answer = data.answer || answer;
            verification = data.verification ?? verification;
            constraintViolations = data.constraint_violations ?? constraintViolations;
            applyResult(
              text,
              answer,
              data.solution,
              attachName,
              verification,
              constraintViolations,
              figureUrlValue,
              data.visualizations
            );
            handled = true;
          } else if (data.type === "error") {
            throw new Error(data.error || "L?i streaming");
          }
        }
      }
      if (!handled) {
        applyResult(
          text,
          answer,
          null,
          attachName,
          verification,
          constraintViolations,
          figureUrlValue
        );
      }
    } catch (error) {
      const err = error as { name?: string; message?: string };
      if (err?.name === "AbortError") return;
      if (handled) return;
      // Fallback: g?i endpoint blocking n?u stream kh?ng kh? d?ng.
      try {
        const res = await api.post("/api/math/solve", {
          question: text,
          mode: "solve",
          use_rag: true,
          use_cache: true,
          draw: false,
          explain: false,
        });
        applyResult(
          text,
          res.data?.answer || "",
          res.data?.solution ?? null,
          attachName,
          res.data?.verification ?? null,
          res.data?.constraint_violations ?? [],
          figureUrlValue,
          res.data?.visualizations
        );
      } catch {
        const message =
          err?.message?.includes("429") ||
          err?.message?.includes("quá nhiều")
            ? err.message
            : err?.message
              ? err.message
              : "Có lỗi xảy ra khi gọi API. Hãy kiểm tra backend.";
        applyResult(
          text,
          message,
          null,
          attachName,
          undefined,
          undefined,
          figureUrlValue
        );
      }
    } finally {
      setLoading(false);
      setStage("");
      abortRef.current = null;
    }
  };

  const stopGeneration = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setLoading(false);
    setStage("");
  };

  const solveAttached = () => {
    const text = extractedText.trim();
    if (!text) {
      toast("Chưa có nội dung đề", "error");
      return;
    }
    void sendQuestion(text, attach);
  };

  const generateSimilar = async (prompt: string) => {
    if (!solution) {
      toast("Hãy giải một bài trước đã.", "info");
      return;
    }
    // Phương trình bậc hai: sinh đề tất định, tức thì, đúng mô tả.
    if (/bậc hai/i.test(solution.title)) {
      const local = buildSimilarQuadratic(prompt, question);
      if (local) {
        setInput(local);
        await sendQuestion(local, null);
        return;
      }
    }
    const topic = PRACTICE_TOPIC_BY_SOLUTION[solution.topic] || "Đại số";
    try {
      const res = await api.post("/api/practice/generate", null, {
        params: {
          topic,
          difficulty: "Trung bình",
          question_type: "tu_luan",
          prompt,
        },
      });
      const next = String(res.data?.question || "").trim();
      if (!next) throw new Error("empty-question");
      setInput(next);
      await sendQuestion(next, null);
    } catch {
      toast("Không tạo được ví dụ tương tự. Bạn thử mô tả khác nhé.", "error");
      throw new Error("similar-failed");
    }
  };

  const openSimilar = () => {
    if (!solution) return;
    if (isMobile) setMobileTab("tutor");
    setSimilarRequest((value) => value + 1);
  };

  const activeSolutionStep =
    solution?.steps.find((step) => stepKey(step) === activeStepId) ?? solution?.steps[0];
  const activeStepText = activeSolutionStep
    ? `${activeSolutionStep.title} ${activeSolutionStep.body} ${activeSolutionStep.concept}`
    : "";

  return (
    <div
      className="flex h-[calc(100vh-4rem)] flex-col -m-4 bg-slate-50 md:-m-6 dark:bg-slate-900"
      onPaste={handlePaste}
    >
      <div className="border-b border-slate-200 bg-white pb-3 dark:border-slate-800 dark:bg-slate-900">
        <SolveBar
          value={input}
          onChange={setInput}
          onSubmit={() => void sendQuestion(input, null)}
          onOpenCamera={handleCameraClick}
          onPickImage={() => {
            if (fileRef.current) {
              fileRef.current.value = "";
              fileRef.current.click();
            }
          }}
          onToggleHistory={() => setHistoryOpen((value) => !value)}
          historyOpen={historyOpen}
          onFileChange={(file) => void prepareImageFile(file)}
          fileInputRef={fileRef}
          captureInputRef={captureRef}
          loading={loading}
          stage={stage}
        />

        {historyOpen ? (
          <div className="px-4 md:px-6">
            <HistoryPanel
              items={historyItems}
              onSelect={selectHistoryItem}
              onClear={clearHistory}
              onClose={() => setHistoryOpen(false)}
            />
          </div>
        ) : null}

        {attach ? (
          <div className="mx-auto mt-3 max-w-4xl rounded-xl border border-primary-200 bg-primary-50 p-3 dark:border-primary-800 dark:bg-primary-900/20">
            <div className="flex items-start gap-3">
              <img
                src={attach.preview}
                alt={attach.name}
                className="h-24 w-24 shrink-0 rounded-lg border border-primary-200 bg-white object-contain dark:border-primary-800 dark:bg-slate-950"
              />
              <div className="min-w-0 flex-1">
                <div className="mb-1 flex items-center justify-between gap-2">
                  <p className="truncate text-xs font-semibold text-primary-700 dark:text-primary-300">
                    {attach.name}
                  </p>
                  <button
                    type="button"
                    onClick={() => clearAttach(true)}
                    className="p-1 text-slate-400 transition hover:text-red-500"
                    aria-label="Bỏ ảnh"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
                {extracting ? (
                  <div className="flex items-center gap-2 py-4 text-xs text-slate-500 dark:text-slate-400">
                    <Loader2 className="h-4 w-4 animate-spin" /> Đang đọc ảnh...
                  </div>
                ) : extractError ? (
                  <div className="rounded-lg bg-red-50 p-2 text-xs text-red-600 dark:bg-red-900/30 dark:text-red-300">
                    <p>{extractError}</p>
                    <button
                      type="button"
                      onClick={() => runOcr(attach.file)}
                      className="mt-1.5 underline hover:text-red-800 dark:hover:text-red-200"
                    >
                      Thử lại
                    </button>
                  </div>
                ) : (
                  <>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[10px] uppercase tracking-wide text-slate-500 dark:text-slate-400">
                        AI đọc được — xem trước như ảnh:
                      </span>
                      <button
                        type="button"
                        onClick={() => setEditingOcr((value) => !value)}
                        className="inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium text-primary-700 hover:bg-primary-100 dark:text-primary-300 dark:hover:bg-primary-900/40"
                      >
                        {editingOcr ? (
                          <>
                            <Check className="h-3.5 w-3.5" /> Xong
                          </>
                        ) : (
                          <>
                            <Pencil className="h-3.5 w-3.5" /> Sửa
                          </>
                        )}
                      </button>
                    </div>
                    {editingOcr ? (
                      <div className="mt-1 space-y-2">
                        <textarea
                          id="ocr-text"
                          value={extractedText}
                          onChange={(event) => setExtractedText(event.target.value)}
                          className="input-base h-24 font-mono text-xs"
                          placeholder="Nội dung đề..."
                        />
                        {extractedText.trim() ? (
                          <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100">
                            <ErrorBoundary fallbackTitle="Không hiển thị được công thức">
                              <MathText text={extractedText} />
                            </ErrorBoundary>
                          </div>
                        ) : null}
                      </div>
                    ) : (
                      <div
                        id="ocr-preview"
                        className="mt-1 max-h-44 overflow-y-auto rounded-lg border border-primary-200 bg-white px-3 py-2.5 text-sm leading-relaxed text-slate-900 dark:border-primary-800 dark:bg-slate-900 dark:text-slate-100"
                      >
                        {extractedText.trim() ? (
                          <ErrorBoundary fallbackTitle="Không hiển thị được công thức">
                            <MathText text={extractedText} />
                          </ErrorBoundary>
                        ) : (
                          <span className="text-xs text-slate-400">
                            Chưa nhận diện được nội dung. Nhấn &ldquo;Sửa&rdquo; để nhập tay.
                          </span>
                        )}
                      </div>
                    )}
                    {extractWarning.trim() && !editingOcr ? (
                      <p className="mt-1.5 text-[11px] leading-snug text-amber-600 dark:text-amber-400">
                        {extractWarning}
                      </p>
                    ) : null}
                    <div className="mt-2 flex items-center gap-2">
                      <Button
                        size="sm"
                        onClick={solveAttached}
                        className="flex-1"
                      >
                        <Sparkles className="h-4 w-4" /> Giải ngay
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => clearAttach(true)}
                      >
                        Huỷ
                      </Button>
                    </div>
                  </>
                )}
              </div>
            </div>
          </div>
        ) : null}

        {isMobile && solution ? (
          <div className="mx-auto mt-3 flex max-w-4xl rounded-xl bg-slate-100 p-1 dark:bg-slate-800">
            <button
              type="button"
              onClick={() => setMobileTab("solution")}
              aria-pressed={mobileTab === "solution"}
              className={`flex-1 rounded-lg py-1.5 text-xs font-medium transition ${
                mobileTab === "solution"
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                  : "text-slate-500 dark:text-slate-400"
              }`}
            >
              Lời giải
            </button>
            <button
              type="button"
              onClick={() => setMobileTab("tutor")}
              aria-pressed={mobileTab === "tutor"}
              className={`flex-1 rounded-lg py-1.5 text-xs font-medium transition ${
                mobileTab === "tutor"
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                  : "text-slate-500 dark:text-slate-400"
              }`}
            >
              Gia sư
            </button>
          </div>
        ) : null}
      </div>

      <div className="flex min-h-0 flex-1">
        {(!solution || !isMobile || mobileTab === "solution") && (
          <section className="min-w-0 flex-1 overflow-y-auto px-4 py-5 md:px-6">
            <div className="mx-auto max-w-3xl space-y-4">
              {loading && !solution ? (
                <div className="space-y-4">
                  {figureUrl ? (
                    <figure className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800">
                      <figcaption className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
                        <ImageIcon className="h-4 w-4 text-primary-600" /> Hình vẽ
                      </figcaption>
                      <div className="overflow-hidden rounded-lg border border-slate-200 bg-slate-50 dark:border-slate-700 dark:bg-slate-900">
                        <img
                          src={figureUrl}
                          alt="Hình minh họa"
                          className="mx-auto max-h-[420px] w-auto max-w-full object-contain"
                        />
                      </div>
                    </figure>
                  ) : null}
                  <div className="rounded-xl border border-slate-200 bg-white p-8 text-center dark:border-slate-700 dark:bg-slate-800">
                    <Loader2 className="mx-auto h-7 w-7 animate-spin text-primary-600" />
                    <p className="mt-3 text-sm font-medium text-slate-700 dark:text-slate-200">
                      {figureUrl ? "Đã dựng hình, đang giải…" : "Đang giải từng bước…"}
                    </p>
                    <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                      {figureUrl ? "Đang giải từng bước..." : stage || "Đang phân tích đề bài..."}
                    </p>
                    <button
                      type="button"
                      onClick={stopGeneration}
                      className="mt-4 inline-flex items-center gap-1.5 rounded-full border border-slate-200 px-3 py-1.5 text-xs text-slate-500 hover:text-red-600 dark:border-slate-600 dark:text-slate-400"
                    >
                      <Square className="h-3 w-3 fill-current" /> Dừng
                    </button>
                  </div>
                </div>
              ) : solution ? (
                <>
                  {constraintWarnings.length > 0 && (
                    <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900 dark:border-amber-800/60 dark:bg-amber-950/30 dark:text-amber-200">
                      <p className="font-semibold">⚠️ Cảnh báo ràng buộc</p>
                      <ul className="mt-2 list-disc space-y-1 pl-5">
                        {constraintWarnings.map((w, i) => (
                          <li key={i}>{w}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {figureUrl ? (
                    <figure className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800">
                      <figcaption className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
                        <ImageIcon className="h-4 w-4 text-primary-600" /> Hình vẽ
                      </figcaption>
                      <div className="overflow-hidden rounded-lg border border-slate-200 bg-slate-50 dark:border-slate-700 dark:bg-slate-900">
                        <img
                          src={figureUrl}
                          alt="Hình minh họa"
                          className="mx-auto max-h-[420px] w-auto max-w-full object-contain"
                        />
                      </div>
                    </figure>
                  ) : null}
                  <SolutionHeader
                    solution={solution}
                    question={question}
                    onSimilar={openSimilar}
                    onNew={startNewSolve}
                  />
                  <VerificationChecklist verification={verification} />
                  <StepList
                    steps={solution.steps}
                    activeStepId={
                      activeStepId ??
                      (solution.steps[0] ? stepKey(solution.steps[0]) : "")
                    }
                    understood={understood}
                    busyStepId={tutorLoading ? activeStepId : null}
                    onSelect={selectStep}
                    onToggleUnderstood={toggleUnderstood}
                  />
                  <ConclusionCard
                    conclusion={solution.conclusion}
                    graph={solution.graph}
                    visualizations={solution.visualizations}
                    activeStepText={activeStepText}
                    graphOpen={graphOpen}
                    onToggleGraph={() => setGraphOpen((value) => !value)}
                  />
                </>
              ) : figureError ? (
                <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-800 dark:border-red-800/60 dark:bg-red-950/30 dark:text-red-200">
                  <p className="font-semibold">
                    Chưa thể giải vì chưa dựng được hình chính xác
                  </p>
                  <p className="mt-2 whitespace-pre-wrap">{figureError}</p>
                  <Button
                    size="sm"
                    className="mt-3"
                    onClick={() => void sendQuestion(question, null)}
                  >
                    Thử lại
                  </Button>
                </div>
              ) : fallbackAnswer ? (
                <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-800">
                  {constraintWarnings.length > 0 && (
                    <div className="mb-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900 dark:border-amber-800/60 dark:bg-amber-950/30 dark:text-amber-200">
                      <p className="font-semibold">⚠️ Cảnh báo ràng buộc</p>
                      <ul className="mt-1 list-disc space-y-1 pl-5">
                        {constraintWarnings.map((w, i) => (
                          <li key={i}>{w}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
                      <Sparkles className="h-4 w-4 text-primary-600" />
                      Trả lời
                    </div>
                    <button
                      type="button"
                      onClick={startNewSolve}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:border-primary-400 hover:text-primary-600 dark:border-slate-600 dark:text-slate-200"
                    >
                      <FilePlus2 className="h-3.5 w-3.5" />
                      Bài mới
                    </button>
                  </div>
                  <VerificationChecklist
                    verification={verification}
                    className="mt-3"
                  />
                  <div className="mt-3 text-sm leading-relaxed text-slate-700 dark:text-slate-200">
                    <ErrorBoundary fallbackTitle="Không hiển thị được câu trả lời">
                      <MathText text={fallbackAnswer} />
                    </ErrorBoundary>
                  </div>
                </div>
              ) : (
                <div className="pt-6 text-center">
                  <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-primary-100 dark:bg-primary-900/40">
                    <Sparkles className="h-8 w-8 text-primary-600 dark:text-primary-400" />
                  </div>
                  <h2 className="text-2xl font-bold text-slate-900 dark:text-white">
                    Nhập đề, xem lời giải từng bước
                  </h2>
                  <p className="mx-auto mt-2 max-w-md text-sm text-slate-500 dark:text-slate-400">
                    Mỗi bước đều có thể bấm để hỏi gia sư AI. Gõ đề vào ô phía
                    trên hoặc chọn một ví dụ:
                  </p>
                  <div className="mx-auto mt-6 grid max-w-xl grid-cols-1 gap-2 sm:grid-cols-2">
                    {SAMPLE_QUESTIONS.map((sample) => (
                      <button
                        key={sample}
                        type="button"
                        onClick={() => {
                          setInput(sample);
                          void sendQuestion(sample, null);
                        }}
                        className="rounded-xl border border-slate-200 bg-white p-3 text-left text-sm text-slate-700 transition hover:border-primary-400 hover:shadow-sm dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                      >
                        {sample}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </section>
        )}

        {solution && (!isMobile || mobileTab === "tutor") && (
          <aside
            className={`min-h-0 p-3 md:p-4 ${
              isMobile
                ? "w-full"
                : "w-[380px] shrink-0 border-l border-slate-200 dark:border-slate-700"
            }`}
          >
            <StepTutor
              step={activeStep}
              messages={tutorMessages}
              loading={tutorLoading}
              shortcuts={solution.shortcuts ?? []}
              onAsk={onTutorAsk}
              onSimilar={generateSimilar}
              similarRequest={similarRequest}
            />
          </aside>
        )}
      </div>

      <CameraCaptureModal
        open={cameraOpen}
        onClose={() => setCameraOpen(false)}
        onCapture={(file) => void prepareImageFile(file)}
        onPickFromLibrary={() => {
          setCameraOpen(false);
          if (fileRef.current) {
            fileRef.current.value = "";
            fileRef.current.click();
          }
        }}
        onUsePhoneCamera={() => {
          setCameraOpen(false);
          if (captureRef.current) {
            captureRef.current.value = "";
            captureRef.current.click();
          }
        }}
      />
    </div>
  );
}
