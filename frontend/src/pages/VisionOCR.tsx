import { useState, useRef } from "react";
import { ScanLine, Upload, FileImage, X, Send } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { useNavigate } from "react-router-dom";
import { Button, Card, PageHeader } from "../components/ui";
import { toast } from "../components/Toast";

export default function VisionOCR() {
  const { baseUrl, token } = useAPI();
  const navigate = useNavigate();
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [extractedText, setExtractedText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  const pickFile = (selected: File | null) => {
    if (!selected) return;
    setFile(selected);
    setExtractedText("");
    setError("");
    setPreview((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return URL.createObjectURL(selected);
    });
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) =>
    pickFile(e.target.files?.[0] ?? null);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    pickFile(e.dataTransfer.files?.[0] ?? null);
  };

  const handleUpload = async () => {
    if (!file) return;
    setLoading(true);
    setError("");
    try {
      const formData = new FormData();
      formData.append("file", file);
      const response = await fetch(`${baseUrl}/api/vision/extract`, {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
        body: formData,
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail || "Không đọc được ảnh");
      }
      const data = await response.json();
      setExtractedText(data.text || "");
      toast("Đã nhận diện xong đề bài", "success");
    } catch (err: any) {
      setError(err.message || "Lỗi khi đọc ảnh");
      toast("Không đọc được ảnh", "error");
    } finally {
      setLoading(false);
    }
  };

  const sendToTutor = () => {
    if (!extractedText.trim()) return;
    navigate("/solve", { state: { initialQuestion: extractedText } });
  };

  return (
    <div className="max-w-4xl mx-auto">
      <PageHeader
        title="Vision OCR"
        subtitle="Chụp hoặc tải ảnh đề toán lên, AI sẽ chép lại nội dung đề"
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Upload panel */}
        <Card className="p-6">
          <input
            ref={inputRef}
            type="file"
            accept="image/*"
            className="hidden"
            onChange={handleFileChange}
            aria-label="Chọn ảnh đề toán"
          />

          <div
            role="button"
            tabIndex={0}
            onClick={() => inputRef.current?.click()}
            onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}
            onDrop={handleDrop}
            onDragOver={(e) => e.preventDefault()}
            className="border-2 border-dashed border-slate-300 dark:border-slate-600 rounded-xl p-6 text-center hover:border-primary-400 hover:bg-primary-50 dark:hover:bg-primary-900/20 cursor-pointer transition"
          >
            {preview ? (
              <img
                src={preview}
                alt="Ảnh đề toán đã chọn"
                className="max-h-64 mx-auto rounded-lg"
              />
            ) : (
              <div className="py-6">
                <Upload className="w-10 h-10 mx-auto mb-3 text-slate-400" />
                <p className="text-sm text-slate-600 dark:text-slate-300">
                  Kéo thả ảnh vào đây hoặc nhấn để chọn
                </p>
                <p className="text-xs text-slate-400 mt-1">PNG, JPG, WEBP · tối đa 8 MB</p>
              </div>
            )}
          </div>

          {file && (
            <div className="mt-3 flex items-center justify-between gap-2 text-xs text-slate-500">
              <span className="flex items-center gap-2 truncate">
                <FileImage className="w-4 h-4 shrink-0" /> {file.name}
              </span>
              <button
                onClick={() => { setFile(null); setPreview(null); setExtractedText(""); }}
                className="p-1 hover:text-red-500 transition"
                aria-label="Bỏ ảnh"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}

          <Button
            onClick={handleUpload}
            disabled={loading || !file}
            isLoading={loading}
            className="w-full mt-4"
          >
            <ScanLine className="w-5 h-5" />
            {loading ? "Đang đọc ảnh..." : "Đọc nội dung ảnh"}
          </Button>

          {error && (
            <div className="mt-4 p-3 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
              {error}
            </div>
          )}
        </Card>

        {/* Result panel */}
        <Card className="p-6 flex flex-col">
          <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200 mb-3">
            Nội dung nhận diện
          </h3>
          {extractedText ? (
            <>
              <div className="flex-1 whitespace-pre-wrap break-words text-sm text-slate-800 dark:text-slate-100 bg-slate-50 dark:bg-slate-800/50 rounded-lg border border-slate-200 dark:border-slate-700 p-4">
                {extractedText}
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                <Button onClick={sendToTutor} className="flex-1">
                  <Send className="w-4 h-4" /> Gửi cho Giải toán
                </Button>
                <Button
                  variant="secondary"
                  onClick={() => navigator.clipboard.writeText(extractedText)}
                >
                  Copy
                </Button>
              </div>
            </>
          ) : (
            <div className="flex-1 flex items-center justify-center text-center text-sm text-slate-400 dark:text-slate-500 min-h-[160px]">
              Nội dung đề sẽ hiện ở đây sau khi nhận diện.
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
