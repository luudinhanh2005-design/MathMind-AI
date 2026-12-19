import type { FormEvent, RefObject } from "react";
import {
  Camera,
  History,
  Image as ImageIcon,
  Loader2,
  Sparkles,
} from "lucide-react";

interface Props {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  onOpenCamera: () => void;
  onPickImage: () => void;
  onToggleHistory?: () => void;
  historyOpen?: boolean;
  onFileChange: (file: File) => void;
  fileInputRef: RefObject<HTMLInputElement | null>;
  captureInputRef: RefObject<HTMLInputElement | null>;
  loading: boolean;
  stage?: string;
}

/**
 * Thanh nhập đề bài phía trên trang Giải toán.
 * Một dòng duy nhất: nút chụp ảnh — ô nhập — nút "Giải từng bước".
 */
export function SolveBar({
  value,
  onChange,
  onSubmit,
  onOpenCamera,
  onPickImage,
  onToggleHistory,
  historyOpen = false,
  onFileChange,
  fileInputRef,
  captureInputRef,
  loading,
  stage = "",
}: Props) {
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!loading && value.trim()) onSubmit();
  };

  return (
    <form onSubmit={submit} className="px-4 pt-4 md:px-6">
      <div className="mx-auto flex max-w-4xl items-center gap-2 rounded-2xl border border-slate-200 bg-white p-2 shadow-sm focus-within:ring-2 focus-within:ring-primary-500 dark:border-slate-700 dark:bg-slate-800">
        <input
          ref={fileInputRef}
          type="file"
          accept="image/*"
          className="hidden"
          onChange={(event) => {
            const file = event.target.files?.[0];
            event.target.value = "";
            if (file) onFileChange(file);
          }}
          aria-label="Chọn ảnh đề toán từ thư viện"
        />
        <input
          ref={captureInputRef}
          type="file"
          accept="image/*"
          capture="environment"
          className="hidden"
          onChange={(event) => {
            const file = event.target.files?.[0];
            event.target.value = "";
            if (file) onFileChange(file);
          }}
          aria-label="Chụp ảnh đề toán bằng camera điện thoại"
        />
        <button
          type="button"
          onClick={onOpenCamera}
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-slate-500 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-700"
          aria-label="Chụp ảnh đề bài"
          title="Chụp ảnh đề bài"
        >
          <Camera className="h-5 w-5" />
        </button>
        <button
          type="button"
          onClick={onPickImage}
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-slate-500 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-700"
          aria-label="Chọn ảnh từ thư viện"
          title="Chọn ảnh từ thư viện"
        >
          <ImageIcon className="h-5 w-5" />
        </button>
        {onToggleHistory ? (
          <button
            type="button"
            onClick={onToggleHistory}
            className={`flex h-11 shrink-0 items-center justify-center gap-1.5 rounded-xl px-3 text-sm font-medium transition ${
              historyOpen
                ? "bg-primary-50 text-primary-700 dark:bg-primary-900/40 dark:text-primary-300"
                : "text-slate-500 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-700"
            }`}
            aria-label="Lịch sử các bài đã giải"
            aria-pressed={historyOpen}
            title="Lịch sử các bài đã giải"
          >
            <History className="h-5 w-5" />
            <span className="hidden sm:inline">Lịch sử</span>
          </button>
        ) : null}
        <input
          value={value}
          onChange={(event) => onChange(event.target.value)}
          placeholder="Nhập đề toán, ví dụ: 2x² − 5x + 2 = 0"
          disabled={loading}
          aria-label="Đề bài cần giải"
          className="h-11 min-w-0 flex-1 bg-transparent text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none disabled:opacity-60 dark:text-slate-100"
        />
        <button
          type="submit"
          disabled={loading || !value.trim()}
          className="inline-flex h-11 shrink-0 items-center justify-center gap-2 rounded-xl bg-primary-600 px-4 text-sm font-semibold text-white transition hover:bg-primary-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Sparkles className="h-4 w-4" />
          )}
          <span className="hidden sm:inline">
            {loading ? "Đang giải…" : "Giải từng bước"}
          </span>
        </button>
      </div>
      {loading && stage ? (
        <p className="mx-auto mt-2 max-w-4xl text-center text-xs text-slate-500 dark:text-slate-400">
          {stage}
        </p>
      ) : null}
    </form>
  );
}
