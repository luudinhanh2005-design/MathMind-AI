import { CheckCircle2, XCircle } from "lucide-react";
import { MathText } from "../MathExpr";
import { Badge, Card, EmptyState } from "../ui";
import { formatDuration, withMath } from "./math";
import { TYPE_LABEL, type PracticeAttempt } from "../../types/practice";

interface Props {
  attempts: PracticeAttempt[];
  loading?: boolean;
  onLoadMore?: () => void;
  hasMore?: boolean;
}

function formatDate(value: string): string {
  try {
    return new Date(value.endsWith("Z") ? value : `${value}Z`).toLocaleString("vi-VN", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return value;
  }
}

export function HistoryList({ attempts, loading, onLoadMore, hasMore }: Props) {
  return (
    <Card className="p-5 mt-6">
      <div className="flex items-center justify-between mb-4">
        <h3 className="font-semibold text-slate-800 dark:text-slate-100">Lịch sử làm bài</h3>
        <span className="text-xs text-slate-400">{attempts.length} lần gần nhất</span>
      </div>

      {attempts.length === 0 ? (
        <EmptyState
          title="Chưa có lượt luyện nào"
          description="Bắt đầu một phiên 5–10 câu để hệ thống ghi nhận tiến độ của bạn."
        />
      ) : (
        <div className="space-y-2">
          {attempts.map((item) => (
            <details
              key={item.id}
              className="rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50/60 dark:bg-slate-800/40"
            >
              <summary className="cursor-pointer list-none px-3 py-2.5 flex items-center gap-2 text-sm select-none">
                {item.is_correct ? (
                  <CheckCircle2 className="w-4 h-4 text-green-600 shrink-0" />
                ) : (
                  <XCircle className="w-4 h-4 text-amber-600 shrink-0" />
                )}
                <span className="truncate text-slate-700 dark:text-slate-200">
                  {item.question.replace(/\$[^$]*\$/g, "").slice(0, 110)}
                </span>
                <span className="ml-auto flex items-center gap-2 shrink-0">
                  {item.question_type && (
                    <Badge variant="default">{TYPE_LABEL[item.question_type] ?? item.question_type}</Badge>
                  )}
                  <span className="text-[11px] text-slate-400">{formatDate(item.created_at)}</span>
                </span>
              </summary>
              <div className="px-3 pb-3 pt-1 border-t border-slate-200 dark:border-slate-700 text-sm space-y-2">
                <div>
                  <div className="text-[11px] uppercase tracking-wide text-slate-400 mb-1">Đề</div>
                  <MathText text={withMath(item.question)} />
                </div>
                <div className="grid sm:grid-cols-2 gap-2">
                  <div>
                    <div className="text-[11px] uppercase tracking-wide text-slate-400 mb-1">Bài làm</div>
                    <MathText text={withMath(item.user_answer ?? "—")} />
                  </div>
                  <div>
                    <div className="text-[11px] uppercase tracking-wide text-slate-400 mb-1">Đáp án</div>
                    <MathText text={withMath(item.correct_answer ?? "—")} />
                  </div>
                </div>
                {item.explanation && (
                  <div>
                    <div className="text-[11px] uppercase tracking-wide text-slate-400 mb-1">Lời giải</div>
                    <MathText text={withMath(item.explanation)} />
                  </div>
                )}
                <div className="flex items-center gap-3 text-[11px] text-slate-400">
                  {item.topic && <span>{item.topic}</span>}
                  {item.difficulty && <span>• {item.difficulty}</span>}
                  {item.time_spent_ms ? <span>• {formatDuration(item.time_spent_ms)}</span> : null}
                  {item.source && <span>• {item.source === "bank" ? "ngân hàng" : item.source}</span>}
                </div>
              </div>
            </details>
          ))}

          {hasMore && (
            <button
              onClick={onLoadMore}
              disabled={loading}
              className="w-full text-xs text-primary-600 hover:text-primary-700 py-2 disabled:opacity-50"
            >
              {loading ? "Đang tải..." : "Tải thêm"}
            </button>
          )}
        </div>
      )}
    </Card>
  );
}
