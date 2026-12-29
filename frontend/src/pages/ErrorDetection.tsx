import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ClipboardCheck,
  ClipboardPaste,
  History,
  Image as ImageIcon,
  Lightbulb,
  Loader2,
  PenLine,
  ScanSearch,
  Sparkles,
  X,
} from "lucide-react";
import { MathText } from "../components/MathExpr";
import { CameraCaptureModal } from "../components/solver/CameraCaptureModal";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Button, Card, PageHeader } from "../components/ui";
import { toast } from "../components/Toast";

interface Deduction {
  code: string;
  label: string;
  points: number;
  evidence: string;
  rule_id?: string | null;
  rule_ids?: string[];
  step_index?: number | null;
  step_excerpt?: string | null;
  fix: string;
  source?: string;
}

interface StepStatus {
  index: number;
  excerpt: string;
  verdict: string;
  note: string;
}

interface GradeResult {
  score: number;
  max_score: number;
  graded?: boolean;
  total_deduction: number;
  deductions: Deduction[];
  step_status: StepStatus[];
  summary: string;
  confidence?: string;
  needs_review: string[];
  question?: string;
  student_solution?: string;
  ocr_text?: string;
  grade?: string;
  saved?: boolean;
  ai_used?: boolean;
  ai_note?: string;
}

interface HistoryItem {
  id: number;
  question: string;
  student_solution: string;
  ocr_text: string;
  grade: string;
  score: number;
  max_score: number;
  total_deduction: number;
  deductions: Deduction[];
  step_status: StepStatus[];
  created_at: string | null;
}

const GRADES = [
  { value: "lop10", label: "Vào 10" },
  { value: "thpt", label: "Tốt nghiệp THPT" },
];

function fmtNumber(value: number): string {
  const rounded = Math.round(Number(value || 0) * 100) / 100;
  return String(rounded).replace(".", ",");
}

function fmtPoints(value: number): string {
  return `-${fmtNumber(value)}đ`;
}

function fmtTime(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso.endsWith("Z") ? iso : `${iso}Z`);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function verdictLabel(verdict: string): string {
  if (verdict === "warning") return "Cần xem lại";
  if (verdict === "unknown") return "Chưa kiểm tra được";
  return "Ổn";
}

function gradeLabel(value: string | undefined): string {
  return GRADES.find((item) => item.value === value)?.label ?? "Vào 10";
}

/** Có ký hiệu LaTeX/`$` để hiện khung xem trước công thức. */
function hasMath(text: string): boolean {
  return /[$\\]/.test(text);
}

function FormulaPreview({ text }: { text: string }) {
  if (!hasMath(text)) return null;
  return (
    <div className="mt-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/40 px-3 py-2">
      <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400 dark:text-slate-500 mb-1">
        Xem trước
      </p>
      <MathText
        text={text}
        className="text-sm text-slate-800 dark:text-slate-100"
      />
    </div>
  );
}

function normalizeResult(raw: any): GradeResult {
  const deductions: Deduction[] = Array.isArray(raw?.deductions) ? raw.deductions : [];
  return {
    score: Number(raw?.score ?? 0),
    max_score: Number(raw?.max_score ?? 10),
    graded: raw?.graded !== false,
    total_deduction:
      raw?.total_deduction !== undefined
        ? Number(raw.total_deduction)
        : deductions.reduce((sum, item) => sum + Number(item.points || 0), 0),
    deductions,
    step_status: Array.isArray(raw?.step_status) ? raw.step_status : [],
    summary: String(
      raw?.summary ||
        (deductions.length
          ? `Có ${deductions.length} lỗi bị trừ điểm.`
          : "Không phát hiện lỗi mất điểm.")
    ),
    confidence: raw?.confidence,
    needs_review: Array.isArray(raw?.needs_review) ? raw.needs_review : [],
    question: raw?.question,
    student_solution: raw?.student_solution,
    ocr_text: raw?.ocr_text,
    grade: raw?.grade,
    saved: raw?.saved,
    ai_used: raw?.ai_used,
    ai_note: raw?.ai_note,
  };
}

export default function ErrorDetection() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);

  const [question, setQuestion] = useState("");
  const [solution, setSolution] = useState("");
  const [grade, setGrade] = useState("lop10");

  const [imageFile, setImageFile] = useState<File | null>(null);
  const [imageTarget, setImageTarget] = useState<"question" | "solution">("solution");
  const [imagePreview, setImagePreview] = useState("");
  const [ocrText, setOcrText] = useState("");
  const [ocrLoading, setOcrLoading] = useState(false);
  const [ocrWarning, setOcrWarning] = useState("");
  const [cameraOpen, setCameraOpen] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<GradeResult | null>(null);
  const [openFix, setOpenFix] = useState<string | null>(null);
  const [showSteps, setShowSteps] = useState(true);

  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  const fileRef = useRef<HTMLInputElement | null>(null);
  const captureRef = useRef<HTMLInputElement | null>(null);
  const ocrRequestRef = useRef(0);
  const resultRef = useRef<HTMLDivElement | null>(null);

  const loadHistory = () => {
    if (!token) return;
    setHistoryLoading(true);
    api
      .get("/api/exam/history", { params: { limit: 10 } })
      .then((res) => {
        setHistory(Array.isArray(res.data?.items) ? res.data.items : []);
      })
      .catch(() => {
        // chưa đăng nhập / lỗi mạng: giữ danh sách hiện tại
      })
      .finally(() => setHistoryLoading(false));
  };

  useEffect(() => {
    loadHistory();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, baseUrl]);

  useEffect(() => {
    return () => {
      if (imagePreview) URL.revokeObjectURL(imagePreview);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const clearImage = () => {
    ocrRequestRef.current += 1;
    if (imagePreview) URL.revokeObjectURL(imagePreview);
    setImageFile(null);
    setImagePreview("");
    setOcrText("");
    setOcrWarning("");
    setOcrLoading(false);
    if (fileRef.current) fileRef.current.value = "";
    if (captureRef.current) captureRef.current.value = "";
  };

  const runOcr = (file: File, target: "question" | "solution" = "solution") => {
    const requestId = ++ocrRequestRef.current;
    setOcrLoading(true);
    setOcrWarning("");
    setError("");
    const form = new FormData();
    form.append("file", file);
    fetch(`${baseUrl}/api/vision/extract?mode=handwriting`, {
      method: "POST",
      ...(token ? { headers: { Authorization: `Bearer ${token}` } } : {}),
      body: form,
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
        const text = typeof data?.text === "string" ? data.text : "";
        setOcrText(text);
        setOcrWarning(typeof data?.warning === "string" ? data.warning : "");
        if (text.trim()) {
          if (target === "question") {
            setQuestion(text);
          } else {
            setSolution(text);
          }
        }
        setOcrLoading(false);
      })
      .catch((err) => {
        if (requestId !== ocrRequestRef.current) return;
        setOcrWarning(
          err instanceof Error ? err.message : "Không đọc được ảnh bài làm"
        );
        setOcrLoading(false);
      });
  };

  const selectImageFile = (
    file: File,
    target: "question" | "solution" = "solution"
  ) => {
    if (!file.type.startsWith("image/")) return;
    if (imagePreview) URL.revokeObjectURL(imagePreview);
    setImageTarget(target);
    setImageFile(file);
    setImagePreview(URL.createObjectURL(file));
    setOcrText("");
    setResult(null);
    setError("");
    runOcr(file, target);
  };

  const handlePasteImage = (
    e: React.ClipboardEvent<HTMLTextAreaElement>,
    target: "question" | "solution"
  ) => {
    const items = e.clipboardData?.items;
    if (!items) return;
    for (const item of Array.from(items)) {
      if (item.type.startsWith("image/")) {
        const file = item.getAsFile();
        if (file) {
          e.preventDefault();
          selectImageFile(file, target);
          toast("Đã dán ảnh, đang đọc chữ...", "success");
        }
        return;
      }
    }
  };

  const handleGrade = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim() || !solution.trim() || loading) return;
    setLoading(true);
    setError("");
    setOpenFix(null);
    try {
      const res = await api.post("/api/exam/grade", {
        question,
        student_solution: solution,
        grade,
      });
      setResult(normalizeResult(res.data));
      toast("Đã chấm bài", "success");
      loadHistory();
      window.setTimeout(() => {
        resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 60);
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setError(typeof detail === "string" ? detail : "Không chấm được bài, hãy thử lại.");
      toast("Chấm bài thất bại", "error");
    } finally {
      setLoading(false);
    }
  };

  const openHistoryItem = (item: HistoryItem) => {
    setQuestion(item.question);
    setSolution(item.student_solution);
    setGrade(item.grade || "lop10");
    setOcrText(item.ocr_text || "");
    setOpenFix(null);
    setError("");
    setResult(
      normalizeResult({
        score: item.score,
        max_score: item.max_score,
        total_deduction: item.total_deduction,
        deductions: item.deductions,
        step_status: item.step_status,
        question: item.question,
        student_solution: item.student_solution,
        grade: item.grade,
        confidence: "high",
      })
    );
    window.setTimeout(() => {
      resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 60);
  };

  const pasteFromClipboard = async (target: "question" | "solution") => {
    const inputId = target === "question" ? "exam-question" : "exam-solution";
    const focusTarget = () => {
      const el = document.getElementById(inputId) as HTMLTextAreaElement | null;
      el?.focus();
    };
    const withTimeout = <T,>(promise: Promise<T>): Promise<T> =>
      Promise.race([
        promise,
        new Promise<T>((_, reject) =>
          window.setTimeout(() => reject(new Error("timeout")), 4000)
        ),
      ]);
    try {
      if (!navigator.clipboard) {
        throw new Error("Trình duyệt không hỗ trợ đọc bộ nhớ tạm");
      }
      // Ưu tiên ảnh nếu bộ nhớ tạm đang có ảnh (vd: ảnh chụp màn hình).
      if (navigator.clipboard.read) {
        try {
          const clipboardItems = await withTimeout(navigator.clipboard.read());
          for (const item of clipboardItems) {
            const imageType = item.types.find((t) => t.startsWith("image/"));
            if (imageType) {
              const blob = await item.getType(imageType);
              const ext = imageType.split("/")[1] || "png";
              selectImageFile(
                new File([blob], `clipboard.${ext}`, { type: imageType }),
                target
              );
              toast("Đã dán ảnh, đang đọc chữ...", "success");
              return;
            }
          }
        } catch {
          // Không đọc được ảnh: thử đọc chữ bên dưới.
        }
      }
      if (!navigator.clipboard.readText) {
        throw new Error("Trình duyệt không hỗ trợ đọc bộ nhớ tạm");
      }
      // Một số trình duyệt nhúng không hiện hộp thoại cấp quyền clipboard,
      // khiến readText() treo mãi. Chờ tối đa 4 giây rồi chuyển sang Ctrl+V.
      const text = await withTimeout(navigator.clipboard.readText());
      if (!text.trim()) {
        toast("Bộ nhớ tạm đang trống", "error");
        focusTarget();
        return;
      }
      if (target === "question") {
        setQuestion(text);
      } else {
        setSolution(text);
      }
      setResult(null);
      setError("");
      toast("Đã dán nội dung", "success");
      focusTarget();
    } catch {
      focusTarget();
      toast("Ô đã được chọn sẵn. Hãy nhấn Ctrl+V để dán vào ô.", "error");
    }
  };

  const startNew = () => {
    setQuestion("");
    setSolution("");
    setResult(null);
    setError("");
    setOpenFix(null);
    clearImage();
  };

  return (
    <div className="max-w-4xl mx-auto">
      <PageHeader
        title="Chấm bài & Bắt bẫy mất điểm"
        subtitle="Chụp ảnh bài làm hoặc nhập chữ. Máy chấm thang 10, mỗi lỗi trừ 0,25đ và chỉ rõ bằng chứng từ SymPy/math_constraints."
      />

      <form onSubmit={handleGrade} className="space-y-5">
        <Card className="p-6 space-y-5">
          <div>
            <div className="flex items-center justify-between gap-2 mb-1.5">
              <label
                htmlFor="exam-question"
                className="block text-sm font-medium text-slate-700 dark:text-slate-300"
              >
                Đề bài
              </label>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => pasteFromClipboard("question")}
              >
                <ClipboardPaste className="w-3.5 h-3.5" /> Dán
              </Button>
            </div>
            <textarea
              id="exam-question"
              className="input-base font-mono text-sm"
              rows={2}
              value={question}
              spellCheck={false}
              autoCapitalize="off"
              autoCorrect="off"
              onChange={(e) => setQuestion(e.target.value)}
              onPaste={(e) => handlePasteImage(e, "question")}
              placeholder="Ví dụ: Giải phương trình √(2x − 1) = x − 2 (dán được cả ảnh: Ctrl+V)"
            />
            <FormulaPreview text={question} />
          </div>

          <div>
            <p className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
              Ảnh đề bài / bài làm (chữ viết tay hoặc ảnh chụp màn hình)
            </p>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="secondary"
                onClick={() => setCameraOpen(true)}
              >
                <Camera className="w-4 h-4" /> Chụp ảnh bài làm
              </Button>
              <Button
                type="button"
                variant="secondary"
                onClick={() => fileRef.current?.click()}
              >
                <ImageIcon className="w-4 h-4" /> Chọn ảnh
              </Button>
              {imageFile ? (
                <Button type="button" variant="ghost" onClick={clearImage}>
                  <X className="w-4 h-4" /> Xoá ảnh
                </Button>
              ) : null}
            </div>
            <input
              id="exam-file"
              ref={fileRef}
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) selectImageFile(file);
              }}
            />
            <input
              id="exam-capture"
              ref={captureRef}
              type="file"
              accept="image/*"
              capture="environment"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) selectImageFile(file);
              }}
            />

            {imagePreview ? (
              <div className="mt-3 flex flex-col sm:flex-row gap-3 sm:items-start">
                <img
                  src={imagePreview}
                  alt="Ảnh bài làm"
                  className="max-h-48 rounded-lg border border-slate-200 dark:border-slate-700 object-contain bg-slate-50 dark:bg-slate-800"
                />
                <div className="text-xs text-slate-500 dark:text-slate-400 space-y-2 flex-1">
                  {ocrLoading ? (
                    <p className="flex items-center gap-2 text-primary-600 dark:text-primary-400">
                      <Loader2 className="w-4 h-4 animate-spin" /> Đang đọc chữ viết tay...
                    </p>
                  ) : (
                    <p>
                      Kiểm tra lại văn bản đọc được bên dưới. Nếu đọc sai, sửa trực tiếp
                      trước khi chấm.
                    </p>
                  )}
                  {ocrWarning ? (
                    <p className="text-amber-700 dark:text-amber-400 flex items-start gap-1.5">
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{ocrWarning}</span>
                    </p>
                  ) : null}
                </div>
              </div>
            ) : null}

            {imageFile ? (
              <div className="mt-4">
                <label
                  htmlFor="exam-ocr"
                  className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5"
                >
                  <span className="inline-flex items-center gap-1.5">
                    <PenLine className="w-4 h-4" /> Văn bản đọc được từ ảnh
                    {imageTarget === "question" ? " (đề bài)" : " (bài làm)"} (sửa nếu sai)
                  </span>
                </label>
                <textarea
                  id="exam-ocr"
                  className="input-base font-mono text-sm"
                  rows={4}
                  spellCheck={false}
                  value={ocrText}
                  onChange={(e) => {
                    setOcrText(e.target.value);
                    if (imageTarget === "question") {
                      setQuestion(e.target.value);
                    } else {
                      setSolution(e.target.value);
                    }
                  }}
                  placeholder="Văn bản OCR sẽ hiện ở đây..."
                />
              </div>
            ) : null}
          </div>

          <div>
            <div className="flex items-center justify-between gap-2 mb-1.5">
              <label
                htmlFor="exam-solution"
                className="block text-sm font-medium text-slate-700 dark:text-slate-300"
              >
                Bài làm của bạn (từng bước)
              </label>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => pasteFromClipboard("solution")}
              >
                <ClipboardPaste className="w-3.5 h-3.5" /> Dán
              </Button>
            </div>
            <textarea
              id="exam-solution"
              className="input-base font-mono text-sm"
              rows={8}
              value={solution}
              spellCheck={false}
              autoCapitalize="off"
              autoCorrect="off"
              onChange={(e) => setSolution(e.target.value)}
              onPaste={(e) => handlePasteImage(e, "solution")}
              placeholder={"Bước 1: ...\nBước 2: ...\nVậy x = ... (dán được cả ảnh: Ctrl+V)"}
            />
            <FormulaPreview text={solution} />
          </div>

          <div className="flex flex-col sm:flex-row sm:items-end gap-3">
            <div className="sm:w-56">
              <label
                htmlFor="exam-grade"
                className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5"
              >
                Thang chấm
              </label>
              <select
                id="exam-grade"
                className="input-base"
                value={grade}
                onChange={(e) => setGrade(e.target.value)}
              >
                {GRADES.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </div>
            <Button
              type="submit"
              disabled={loading || !question.trim() || !solution.trim()}
              isLoading={loading}
              className="flex-1"
            >
              <ScanSearch className="w-5 h-5" />
              {loading ? "Đang chấm bài..." : "Chấm bài"}
            </Button>
          </div>
        </Card>
      </form>

      {cameraOpen ? (
        <CameraCaptureModal
          open={cameraOpen}
          onClose={() => setCameraOpen(false)}
          onCapture={selectImageFile}
          onPickFromLibrary={() => {
            setCameraOpen(false);
            fileRef.current?.click();
          }}
          onUsePhoneCamera={() => {
            setCameraOpen(false);
            captureRef.current?.click();
          }}
        />
      ) : null}

      {error ? (
        <div className="mt-4 p-4 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
          {error}
        </div>
      ) : null}

      {result ? (
        <div ref={resultRef} className="mt-6 space-y-4">
          <Card className="p-6" data-testid="exam-result">
            <div className="flex flex-col sm:flex-row sm:items-center gap-4">
              <div
                className={`shrink-0 rounded-2xl px-5 py-4 text-center ${
                  result.graded === false
                    ? "bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800"
                    : result.deductions.length === 0
                    ? "bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800"
                    : "bg-primary-50 dark:bg-primary-900/30 border border-primary-200 dark:border-primary-800"
                }`}
              >
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  {result.graded === false ? "Trạng thái" : "Điểm dự kiến"}
                </p>
                {result.graded === false ? (
                  <p className="text-lg font-extrabold leading-tight text-amber-700 dark:text-amber-400 max-w-[9rem]">
                    Chưa chấm được
                  </p>
                ) : (
                  <p
                    className={`text-4xl font-extrabold leading-tight ${
                      result.deductions.length === 0
                        ? "text-green-700 dark:text-green-400"
                        : "text-primary-700 dark:text-primary-300"
                    }`}
                  >
                    {fmtNumber(result.score)}
                    <span className="text-lg font-semibold text-slate-500 dark:text-slate-400">
                      /{fmtNumber(result.max_score)}
                    </span>
                  </p>
                )}
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                  {result.graded === false
                    ? "Cần giáo viên kiểm tra"
                    : result.deductions.length === 0
                    ? "Không mất điểm"
                    : `Trừ ${fmtNumber(result.total_deduction)}đ`}
                </p>
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <h2 className="text-lg font-semibold text-slate-900 dark:text-white flex items-center gap-2">
                    <ClipboardCheck className="w-5 h-5 text-primary-600" /> Kết quả chấm bài
                  </h2>
                  <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300">
                    {gradeLabel(result.grade || grade)}
                  </span>
                  {result.saved ? (
                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-green-50 dark:bg-green-900/30 text-green-700 dark:text-green-400">
                      Đã lưu lịch sử
                    </span>
                  ) : result.saved === false ? (
                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-amber-50 dark:bg-amber-900/30 text-amber-700 dark:text-amber-400">
                      Chưa lưu lịch sử — đăng nhập để lưu lại
                    </span>
                  ) : null}
                </div>
                <MathText
                  text={result.summary}
                  className="mt-1.5 text-sm text-slate-700 dark:text-slate-300"
                />
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  {result.ai_used
                    ? "Điểm do bộ luật SymPy/math_constraints tính; AI chỉ góp ý trình bày có trích dẫn nguyên văn."
                    : "Điểm do bộ luật SymPy/math_constraints tính, không trừ khi thiếu bằng chứng."}
                  {result.ai_note ? ` ${result.ai_note}` : ""}
                </p>
              </div>
              <Button type="button" variant="secondary" size="sm" onClick={startNew}>
                Bài mới
              </Button>
            </div>

            {result.deductions.length > 0 ? (
              <div className="mt-5 space-y-3" data-testid="exam-deductions">
                <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100 flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-red-500" />
                  Bắt bẫy mất điểm ({result.deductions.length} lỗi)
                </h3>
                {result.deductions.map((item) => {
                  const opened = openFix === item.code;
                  return (
                    <div
                      key={item.code}
                      className="rounded-xl border border-red-200 dark:border-red-800 bg-red-50/60 dark:bg-red-900/20 p-4"
                      data-testid={`deduction-${item.code}`}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <p className="font-semibold text-sm text-red-800 dark:text-red-300">
                            {item.label}
                          </p>
                          <p className="mt-1 text-sm text-red-700 dark:text-red-200">
                            <MathText text={item.evidence} />
                          </p>
                        </div>
                        <span className="shrink-0 rounded-lg bg-red-600 text-white px-2.5 py-1 text-sm font-bold">
                          {fmtPoints(item.points)}
                        </span>
                      </div>

                      {item.step_excerpt ? (
                        <div className="mt-2 text-xs text-slate-600 dark:text-slate-300">
                          <span className="font-medium">Đoạn bài làm:</span>{" "}
                          <MathText
                            text={item.step_excerpt}
                            className="inline-block max-w-full align-middle bg-white/70 dark:bg-slate-900/50 rounded px-1.5 py-0.5 text-slate-800 dark:text-slate-200"
                          />
                          {item.step_index ? (
                            <span className="ml-1 text-slate-500 dark:text-slate-400">
                              (bước {item.step_index})
                            </span>
                          ) : null}
                        </div>
                      ) : null}

                      <div className="mt-2 flex items-center gap-2 flex-wrap">
                        {item.rule_id ? (
                          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300">
                            {item.source === "ai"
                              ? `AI gợi ý · ${item.rule_id}`
                              : `Bằng chứng SymPy · ${item.rule_id}`}
                          </span>
                        ) : null}
                        <button
                          type="button"
                          onClick={() => setOpenFix(opened ? null : item.code)}
                          className="inline-flex items-center gap-1 text-xs font-medium text-primary-700 dark:text-primary-300 hover:underline"
                          aria-expanded={opened}
                        >
                          <Lightbulb className="w-3.5 h-3.5" />
                          {opened ? "Ẩn gợi ý sửa" : "Sửa lỗi này"}
                        </button>
                      </div>

                      {opened ? (
                        <div className="mt-2 rounded-lg bg-white dark:bg-slate-900/60 border border-amber-200 dark:border-amber-800 p-3 text-sm text-slate-700 dark:text-slate-200">
                          <p className="font-medium text-amber-800 dark:text-amber-300 mb-1">
                            Cách sửa
                          </p>
                          <MathText text={item.fix} />
                        </div>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="mt-5 rounded-xl border border-green-200 dark:border-green-800 bg-green-50 dark:bg-green-900/20 p-4 flex items-start gap-2 text-sm text-green-800 dark:text-green-300">
                <CheckCircle2 className="w-5 h-5 shrink-0" />
                <p>Không phát hiện lỗi mất điểm. Bạn giữ nguyên số điểm 10 nhé!</p>
              </div>
            )}

            {result.needs_review.length > 0 ? (
              <div className="mt-4 rounded-xl border border-amber-200 dark:border-amber-800 bg-amber-50 dark:bg-amber-900/20 p-4">
                <p className="text-sm font-semibold text-amber-800 dark:text-amber-300 flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4" /> Cần giáo viên xem
                </p>
                <ul className="mt-1.5 list-disc pl-5 text-sm text-amber-800 dark:text-amber-200 space-y-1">
                  {result.needs_review.map((note, index) => (
                    <li key={index}>
                      <MathText text={note} />
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            {result.step_status.length > 0 ? (
              <div className="mt-5">
                <button
                  type="button"
                  onClick={() => setShowSteps((value) => !value)}
                  className="flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-100"
                  aria-expanded={showSteps}
                >
                  <Sparkles className="w-4 h-4 text-primary-600" />
                  Nhận xét từng bước ({result.step_status.length})
                  {showSteps ? (
                    <ChevronUp className="w-4 h-4" />
                  ) : (
                    <ChevronDown className="w-4 h-4" />
                  )}
                </button>
                {showSteps ? (
                  <ul className="mt-3 space-y-2">
                    {result.step_status.map((step) => (
                      <li
                        key={step.index}
                        className={`rounded-lg border p-3 text-sm ${
                          step.verdict === "warning"
                            ? "border-amber-200 dark:border-amber-800 bg-amber-50/60 dark:bg-amber-900/10"
                            : "border-slate-200 dark:border-slate-700 bg-slate-50/60 dark:bg-slate-800/40"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium text-slate-800 dark:text-slate-100">
                            Bước {step.index}
                          </span>
                          <span
                            className={`text-xs font-medium ${
                              step.verdict === "warning"
                                ? "text-amber-700 dark:text-amber-400"
                                : step.verdict === "unknown"
                                  ? "text-slate-500 dark:text-slate-400"
                                  : "text-green-700 dark:text-green-400"
                            }`}
                          >
                            {verdictLabel(step.verdict)}
                          </span>
                        </div>
                        <MathText
                          text={step.excerpt}
                          className="mt-1 text-xs text-slate-600 dark:text-slate-300 break-words"
                        />
                        {step.note ? (
                          <MathText
                            text={step.note}
                            className="mt-1 text-xs text-amber-800 dark:text-amber-300"
                          />
                        ) : null}
                      </li>
                    ))}
                  </ul>
                ) : null}
              </div>
            ) : null}
          </Card>
        </div>
      ) : null}

      <Card className="mt-6 p-5" data-testid="exam-history">
        <div className="flex items-center justify-between mb-3">
          <h3 className="font-semibold text-slate-800 dark:text-slate-100 flex items-center gap-2">
            <History className="w-4 h-4 text-primary-600" /> Lịch sử chấm gần đây
          </h3>
          {historyLoading ? (
            <Loader2 className="w-4 h-4 animate-spin text-slate-400" />
          ) : null}
        </div>
        {history.length === 0 ? (
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Chưa có bài nào được chấm. Kết quả sẽ được lưu tự động sau khi bạn chấm bài.
          </p>
        ) : (
          <ul className="divide-y divide-slate-200 dark:divide-slate-700">
            {history.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => openHistoryItem(item)}
                  className="w-full text-left py-3 flex items-center gap-3 hover:bg-slate-50 dark:hover:bg-slate-800/50 rounded-lg px-2 -mx-2 transition"
                >
                  <span className="shrink-0 w-14 text-center rounded-lg bg-primary-50 dark:bg-primary-900/30 text-primary-700 dark:text-primary-300 font-bold py-1.5">
                    {fmtNumber(item.score)}
                  </span>
                  <div className="flex-1 min-w-0">
                    <MathText
                      text={item.question}
                      className="text-sm text-slate-800 dark:text-slate-100 [&_p]:truncate"
                    />
                    <div className="text-xs text-slate-500 dark:text-slate-400">
                      {fmtTime(item.created_at)} · {gradeLabel(item.grade)} ·{" "}
                      {item.deductions.length === 0
                        ? "không mất điểm"
                        : `${item.deductions.length} lỗi, trừ ${fmtNumber(item.total_deduction)}đ`}
                    </div>
                  </div>
                </button>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
