import { CheckCircle2, RotateCcw, Sparkles, Target, XCircle } from "lucide-react";
import { MathText } from "../MathExpr";
import { Badge, Button, Card } from "../ui";
import { formatDuration, withMath } from "./math";
import { TYPE_LABEL, type PracticeSession } from "../../types/practice";

interface Props {
  session: PracticeSession;
  onReviewWrong: () => void;
  onRestart: () => void;
  onExit: () => void;
}

export function SessionSummary({ session, onReviewWrong, onRestart, onExit }: Props) {
  const total = session.items.length;
  const correct = session.items.filter((item) => item.result.is_correct).length;
  const accuracy = total ? Math.round((correct / total) * 100) : 0;
  const totalMs = session.items.reduce((sum, item) => sum + item.timeSpentMs, 0);
  const wrong = total - correct;

  const verdict =
    accuracy >= 80 ? "Rất tốt, giữ phong độ nhé!" : accuracy >= 50 ? "Khá ổn, còn vài chỗ cần ôn lại." : "Đừng nản — xem lời giải rồi luyện lại các câu sai.";

  return (
    <Card className="p-6">
      <div className="flex items-center gap-2 mb-1">
        <Target className="w-5 h-5 text-primary-600" />
        <h2 className="text-lg font-semibold text-slate-800 dark:text-slate-100">Tổng kết phiên luyện</h2>
        {session.mode === "review" && <Badge variant="info">Luyện lại câu sai</Badge>}
      </div>
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-5">{verdict}</p>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-5">
        {[
          { label: "Đúng", value: `${correct}/${total}`, tone: "text-green-600" },
          { label: "Độ chính xác", value: `${accuracy}%`, tone: "text-primary-600" },
          { label: "Thời gian", value: formatDuration(totalMs), tone: "text-slate-800 dark:text-slate-100" },
          { label: "Loại câu", value: TYPE_LABEL[session.config.questionType] ?? "Tự luận", tone: "text-slate-800 dark:text-slate-100" },
        ].map((item) => (
          <div key={item.label} className="rounded-lg border border-slate-200 dark:border-slate-700 p-3">
            <div className="text-[11px] uppercase tracking-wide text-slate-400">{item.label}</div>
            <div className={`text-lg font-semibold ${item.tone}`}>{item.value}</div>
          </div>
        ))}
      </div>

      <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
        {session.items.map((item, index) => (
          <details
            key={`${item.question.question_id}_${index}`}
            className="rounded-lg border border-slate-200 dark:border-slate-700"
          >
            <summary className="cursor-pointer list-none px-3 py-2.5 flex items-center gap-2 text-sm select-none">
              {item.result.is_correct ? (
                <CheckCircle2 className="w-4 h-4 text-green-600 shrink-0" />
              ) : (
                <XCircle className="w-4 h-4 text-amber-600 shrink-0" />
              )}
              <span className="text-slate-500 dark:text-slate-400 shrink-0">Câu {index + 1}.</span>
              <span className="truncate text-slate-700 dark:text-slate-200">
                {item.question.question.replace(/\$[^$]*\$/g, "").slice(0, 90)}
              </span>
              <span className="ml-auto text-[11px] text-slate-400 shrink-0">{formatDuration(item.timeSpentMs)}</span>
            </summary>
            <div className="px-3 pb-3 pt-1 text-sm space-y-2 border-t border-slate-100 dark:border-slate-700/60">
              <div className="text-slate-700 dark:text-slate-200">
                <span className="text-[11px] uppercase tracking-wide text-slate-400 block mb-1">Đề</span>
                <MathText text={withMath(item.question.question)} />
              </div>
              <div className="text-slate-700 dark:text-slate-200">
                <span className="text-[11px] uppercase tracking-wide text-slate-400 block mb-1">Bài làm</span>
                <MathText text={withMath(item.userAnswer)} />
              </div>
              <div className="text-slate-700 dark:text-slate-200">
                <span className="text-[11px] uppercase tracking-wide text-slate-400 block mb-1">Đáp án</span>
                <MathText text={withMath(item.result.correct_answer)} />
              </div>
              {item.result.solution && (
                <div className="text-slate-600 dark:text-slate-300">
                  <span className="text-[11px] uppercase tracking-wide text-slate-400 block mb-1">Lời giải</span>
                  <MathText text={withMath(item.result.solution)} />
                </div>
              )}
            </div>
          </details>
        ))}
      </div>

      <div className="flex flex-col sm:flex-row gap-2 mt-5">
        {wrong > 0 && (
          <Button onClick={onReviewWrong} className="flex-1">
            <RotateCcw className="w-4 h-4" /> Luyện lại {wrong} câu sai
          </Button>
        )}
        <Button variant="secondary" onClick={onRestart} className="flex-1">
          <Sparkles className="w-4 h-4" /> Phiên mới
        </Button>
        <Button variant="ghost" onClick={onExit}>
          Về thiết lập
        </Button>
      </div>
    </Card>
  );
}
