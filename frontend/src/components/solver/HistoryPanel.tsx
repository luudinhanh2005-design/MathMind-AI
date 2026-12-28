import { History, Trash2, X } from "lucide-react";
import type { SolverHistoryItem } from "../../lib/solverSession";
import { MathText } from "../MathExpr";

interface Props {
  items: SolverHistoryItem[];
  onSelect: (item: SolverHistoryItem) => void;
  onClear: () => void;
  onClose: () => void;
}

function formatTime(savedAt: number) {
  try {
    return new Date(savedAt).toLocaleString("vi-VN");
  } catch {
    return "";
  }
}

/** Danh sách các bài đã giải, bấm vào để xem lại lời giải. */
export function HistoryPanel({ items, onSelect, onClear, onClose }: Props) {
  return (
    <div className="mx-auto mt-3 max-w-4xl rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-700 dark:bg-slate-800">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
          <History className="h-4 w-4 text-primary-600" /> Lịch sử bài đã giải
        </h3>
        <div className="flex items-center gap-1">
          {items.length > 0 ? (
            <button
              type="button"
              onClick={onClear}
              className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-900/20"
            >
              <Trash2 className="h-3.5 w-3.5" /> Xoá lịch sử
            </button>
          ) : null}
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-700 dark:hover:text-slate-200"
            aria-label="Đóng lịch sử"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      {items.length === 0 ? (
        <p className="py-4 text-center text-sm text-slate-500 dark:text-slate-400">
          Chưa có bài nào. Hãy giải một bài để lưu vào lịch sử.
        </p>
      ) : (
        <ul className="max-h-72 space-y-2 overflow-y-auto">
          {items.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                onClick={() => onSelect(item)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-left transition hover:border-primary-400 hover:bg-primary-50/50 dark:border-slate-700 dark:hover:border-primary-500 dark:hover:bg-primary-900/20"
              >
                <MathText
                  text={item.question}
                  className="text-sm text-slate-800 dark:text-slate-100 [&_p]:line-clamp-2"
                />
                <span className="mt-1 block text-xs text-slate-400">
                  {formatTime(item.savedAt)}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
