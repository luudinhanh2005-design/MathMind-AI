import { useEffect, useState } from "react";
import type { ReactElement } from "react";
import { createPortal } from "react-dom";
import { CheckCircle2, XCircle, Info, X } from "lucide-react";

type ToastVariant = "success" | "error" | "info";
interface Toast {
  id: number;
  message: string;
  variant: ToastVariant;
}

const listeners: Array<(toast: Toast) => void> = [];

/** Gọi từ bất kỳ đâu: ``toast("Đã lưu", "success")`` */
export function toast(message: string, variant: ToastVariant = "info") {
  listeners.forEach((fn) =>
    fn({ id: Date.now() + Math.random(), message, variant })
  );
}

const VARIANT_STYLE: Record<ToastVariant, string> = {
  success:
    "border-green-200 dark:border-green-800 text-green-800 dark:text-green-300",
  error: "border-red-200 dark:border-red-800 text-red-800 dark:text-red-300",
  info: "border-blue-200 dark:border-blue-800 text-blue-800 dark:text-blue-300",
};

const VARIANT_ICON: Record<ToastVariant, ReactElement> = {
  success: <CheckCircle2 className="w-4 h-4 text-green-600" />,
  error: <XCircle className="w-4 h-4 text-red-600" />,
  info: <Info className="w-4 h-4 text-blue-600" />,
};

export function ToastHost() {
  const [toasts, setToasts] = useState<Toast[]>([]);

  useEffect(() => {
    const listener = (toastItem: Toast) => {
      setToasts((list) => [...list, toastItem]);
      window.setTimeout(
        () => setToasts((list) => list.filter((item) => item.id !== toastItem.id)),
        4000
      );
    };
    listeners.push(listener);
    return () => {
      const index = listeners.indexOf(listener);
      if (index >= 0) listeners.splice(index, 1);
    };
  }, []);

  if (toasts.length === 0) return null;
  return createPortal(
    <div className="fixed bottom-4 right-4 z-[70] space-y-2 max-w-sm">
      {toasts.map((item) => (
        <div
          key={item.id}
          className={`flex items-center gap-2 bg-white dark:bg-slate-800 border ${VARIANT_STYLE[item.variant]} rounded-xl shadow-lg px-4 py-3 text-sm`}
          role="status"
        >
          {VARIANT_ICON[item.variant]}
          <span className="text-slate-700 dark:text-slate-200">{item.message}</span>
          <button
            onClick={() => setToasts((list) => list.filter((t) => t.id !== item.id))}
            className="ml-auto text-slate-400 hover:text-slate-600"
            aria-label="Đóng"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      ))}
    </div>,
    document.body
  );
}
