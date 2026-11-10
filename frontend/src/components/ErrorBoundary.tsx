import { Component, ReactNode } from "react";
import { RefreshCw, AlertTriangle } from "lucide-react";

interface Props {
  children: ReactNode;
  fallbackTitle?: string;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

/** Bọc vùng có thể ném lỗi render (KaTeX, nội dung từ LLM...) để chỉ 1 vùng
 * bị thay bằng thông báo lỗi thay vì làm sập toàn trang trắng. */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, error: null };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, info: unknown) {
    // Ghi log để hỗ trợ debug; không đẩy lên backend.
    console.error("[ErrorBoundary]", error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="p-6 rounded-xl border border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-900/20 text-red-800 dark:text-red-200">
          <div className="flex items-center gap-2 font-semibold mb-1.5">
            <AlertTriangle className="w-5 h-5" />
            {this.props.fallbackTitle || "Không hiển thị được nội dung"}
          </div>
          <p className="text-sm opacity-80 break-words">
            {this.state.error?.message || "Lỗi không xác định khi hiển thị."}
          </p>
          <button
            className="mt-3 inline-flex items-center gap-2 text-xs font-medium px-3 py-1.5 rounded-lg bg-red-600 text-white hover:bg-red-700 transition"
            onClick={() => window.location.reload()}
          >
            <RefreshCw className="w-4 h-4" /> Tải lại trang
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
