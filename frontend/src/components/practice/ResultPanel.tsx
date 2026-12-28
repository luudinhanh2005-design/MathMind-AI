import { ArrowRight, CheckCircle2, Sparkles, XCircle } from "lucide-react";
import { MathText } from "../MathExpr";
import { VisualizationCard } from "../visualization/VisualizationCard";
import { Badge, Button, Card } from "../ui";
import { withMath } from "./math";
import type { GeneratedQuestion, GradeResult } from "../../types/practice";

interface Props {
  question: GeneratedQuestion;
  result: GradeResult;
  isLast: boolean;
  onNext: () => void;
}

export function ResultPanel({ question, result, isLast, onNext }: Props) {
  const correct = result.is_correct;

  return (
    <Card
      className={`p-5 md:p-6 border-l-4 ${
        correct ? "border-l-green-500" : "border-l-amber-500"
      }`}
    >
      <div className="flex flex-wrap items-center gap-3 mb-3">
        {correct ? (
          <CheckCircle2 className="w-6 h-6 text-green-600" />
        ) : (
          <XCircle className="w-6 h-6 text-amber-600" />
        )}
        <h3 className={`font-semibold ${correct ? "text-green-700 dark:text-green-400" : "text-amber-700 dark:text-amber-400"}`}>
          {correct ? "Chính xác!" : "Cần xem lại"}
        </h3>
        <Badge variant={correct ? "success" : "warning"}>{result.score.toFixed(0)}/10 điểm</Badge>
        {result.xp_awarded > 0 && (
          <span className="inline-flex items-center gap-1 text-xs font-medium text-primary-600">
            <Sparkles className="w-3.5 h-3.5" /> +{result.xp_awarded} XP
          </span>
        )}
        {result.source === "llm" && <Badge variant="info">AI chấm</Badge>}
        {result.source === "unclear" && <Badge variant="default">Chưa xác định</Badge>}
      </div>

      {result.reason && (
        <p className="text-sm text-slate-700 dark:text-slate-200 mb-3">{result.reason}</p>
      )}

      <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 p-3 mb-3">
        <div className="text-[11px] uppercase tracking-wide text-slate-400 mb-1">Đáp án đúng</div>
        <div className="text-sm text-slate-800 dark:text-slate-100">
          {question.question_type === "dung_sai" ? (
            <span className="font-medium">
              {result.correct_answer === "true" ? "Đúng" : "Sai"}
            </span>
          ) : question.question_type === "trac_nghiem" ? (
            <span className="font-medium">
              {result.correct_answer}
              {question.options.find((option) => option.id === result.correct_answer) && (
                <>
                  {" — "}
                  <MathText
                    text={withMath(
                      question.options.find((option) => option.id === result.correct_answer)?.text ?? ""
                    )}
                  />
                </>
              )}
            </span>
          ) : (
            <MathText text={withMath(result.correct_answer)} />
          )}
        </div>
      </div>

      {result.solution ? (
        <details className="group rounded-lg border border-slate-200 dark:border-slate-700 p-3" open={!correct}>
          <summary className="cursor-pointer text-sm font-medium text-slate-700 dark:text-slate-200 select-none">
            Lời giải chi tiết
          </summary>
          <div className="mt-2 text-sm text-slate-700 dark:text-slate-200 leading-relaxed">
            <MathText text={withMath(result.solution)} />
          </div>
        </details>
      ) : (
        <p className="text-xs text-slate-400">Chưa có lời giải chi tiết cho câu này.</p>
      )}

      {result.visualizations && result.visualizations.length > 0 ? (
        <div className="mt-4 space-y-3" data-testid="practice-visualizations">
          {result.visualizations.map((spec, index) => (
            <VisualizationCard
              key={`${spec.title || "practice-viz"}-${index}`}
              spec={spec}
              title={spec.title || "Đồ thị minh hoạ"}
              source="practice"
              hideSave
              compact
              height={260}
            />
          ))}
        </div>
      ) : null}

      <Button onClick={onNext} className="w-full mt-4">
        {isLast ? "Xem tổng kết" : "Câu tiếp theo"} <ArrowRight className="w-4 h-4" />
      </Button>
    </Card>
  );
}
