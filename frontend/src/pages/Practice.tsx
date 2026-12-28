import { useCallback, useEffect, useState } from "react";
import { Dumbbell, Play, Sparkles, Square, Target } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Badge, Button, Card, EmptyState, PageHeader, Skeleton } from "../components/ui";
import { usePracticeSession } from "../hooks/usePracticeSession";
import { QuestionCard } from "../components/practice/QuestionCard";
import { ResultPanel } from "../components/practice/ResultPanel";
import { SessionSummary } from "../components/practice/SessionSummary";
import { StatsStrip } from "../components/practice/StatsStrip";
import { HistoryList } from "../components/practice/HistoryList";
import { TodaySuggestions } from "../components/practice/TodaySuggestions";
import {
  DIFFICULTY_ORDER,
  GOAL_OPTIONS,
  TYPE_LABEL,
  type PracticeAttempt,
  type PracticeConfig,
  type PracticeStats,
  type PracticeToday,
} from "../types/practice";

export default function Practice() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);

  const [stats, setStats] = useState<PracticeStats | null>(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [me, setMe] = useState<{ xp: number; level: number } | null>(null);
  const [history, setHistory] = useState<PracticeAttempt[]>([]);
  const [historyLimit, setHistoryLimit] = useState(10);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [today, setToday] = useState<PracticeToday | null>(null);
  const [todayLoading, setTodayLoading] = useState(true);

  const loadStats = useCallback(async () => {
    try {
      const [statsResponse, meResponse] = await Promise.all([
        api.get<PracticeStats>("/api/practice/stats"),
        api.get("/api/gamification/me").catch(() => null),
      ]);
      setStats(statsResponse.data);
      if (meResponse) setMe({ xp: meResponse.data.xp, level: meResponse.data.level });
    } catch {
      // Không chặn luyện tập nếu thống kê lỗi.
    } finally {
      setStatsLoading(false);
    }
  }, [api]);

  const loadHistory = useCallback(
    async (limit: number) => {
      setHistoryLoading(true);
      try {
        const response = await api.get<PracticeAttempt[]>("/api/practice/history", { params: { limit } });
        setHistory(response.data);
      } catch {
        // Bỏ qua: lịch sử chỉ là phần phụ.
      } finally {
        setHistoryLoading(false);
      }
    },
    [api]
  );

  const loadToday = useCallback(async () => {
    try {
      const response = await api.get<PracticeToday>("/api/practice/today");
      setToday(response.data);
    } catch {
      // Khối gợi ý chỉ là phần phụ, không chặn luyện tập.
    } finally {
      setTodayLoading(false);
    }
  }, [api]);

  const handleChanged = useCallback(() => {
    void loadStats();
    void loadHistory(historyLimit);
    void loadToday();
  }, [historyLimit, loadHistory, loadStats, loadToday]);

  const {
    config,
    setConfig,
    topicMeta,
    phase,
    session,
    question,
    result,
    error,
    answered,
    goal,
    start,
    startTopic,
    startQuestion,
    submit,
    next,
    retry,
    finish,
    reset,
    reviewWrong,
  } = usePracticeSession(handleChanged);

  useEffect(() => {
    void loadStats();
    void loadHistory(historyLimit);
  }, [loadHistory, loadStats, historyLimit]);

  useEffect(() => {
    void loadToday();
  }, [loadToday]);

  const active = session !== null && phase !== "summary";
  const topics = topicMeta?.topics ?? ["Đại số", "Hình học", "Số học", "Tổ hợp & Xác suất", "Lượng giác & Giải tích"];
  const difficulties = topicMeta?.difficulties ?? DIFFICULTY_ORDER;
  const typeOptions = topicMeta?.types ?? [
    { id: "tu_luan" as const, label: "Tự luận" },
    { id: "trac_nghiem" as const, label: "Trắc nghiệm" },
    { id: "dung_sai" as const, label: "Đúng/Sai" },
  ];

  const setField = <K extends keyof PracticeConfig>(key: K, value: PracticeConfig[K]) => {
    setConfig((current) => ({ ...current, [key]: value }));
  };

  return (
    <div className="max-w-6xl mx-auto">
      <PageHeader
        title="Luyện tập & Quiz"
        subtitle="Câu hỏi lấy từ ngân hàng đã kiểm chứng, chấm điểm tự động, không cần chờ AI"
        action={
          stats ? (
            <div className="flex items-center gap-3 text-sm">
              <Badge variant="success">{stats.accuracy_percent}% chính xác</Badge>
              <span className="text-slate-500 dark:text-slate-400">
                {stats.total_attempts} câu đã làm
              </span>
            </div>
          ) : undefined
        }
      />

      <StatsStrip stats={stats} loading={statsLoading} xp={me?.xp} level={me?.level} />

      {!active && (
        <TodaySuggestions
          today={today}
          loading={todayLoading}
          onPracticeTopic={startTopic}
          onPracticeQuestion={startQuestion}
        />
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="p-5 h-fit lg:sticky lg:top-4">
          <div className="flex items-center gap-2 mb-4">
            <Dumbbell className="w-4 h-4 text-primary-600" />
            <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200">Thiết lập</h3>
          </div>

          <div className="space-y-4">
            <div>
              <label htmlFor="practice-topic" className="block text-xs text-slate-500 mb-1.5">Chủ đề</label>
              <select
                id="practice-topic"
                value={config.topic}
                disabled={active}
                onChange={(event) => setField("topic", event.target.value)}
                className="input-base text-sm disabled:opacity-60"
              >
                {topics.map((topic) => <option key={topic} value={topic}>{topic}</option>)}
              </select>
              {topicMeta && (
                <p className="text-[11px] text-slate-400 mt-1">
                  {topicMeta.bank_size.toLocaleString("vi-VN")} câu có sẵn trong ngân hàng
                </p>
              )}
            </div>

            <div>
              <label htmlFor="practice-difficulty" className="block text-xs text-slate-500 mb-1.5">Độ khó</label>
              <select
                id="practice-difficulty"
                value={config.difficulty}
                disabled={active}
                onChange={(event) => setField("difficulty", event.target.value)}
                className="input-base text-sm disabled:opacity-60"
              >
                {difficulties.map((difficulty) => <option key={difficulty} value={difficulty}>{difficulty}</option>)}
              </select>
              {session && session.difficulty !== config.difficulty && (
                <p className="text-[11px] text-primary-600 mt-1">
                  Tự điều chỉnh: {session.difficulty}
                </p>
              )}
            </div>

            <div>
              <span className="block text-xs text-slate-500 mb-1.5">Loại câu</span>
              <div className="flex flex-wrap gap-2" role="group" aria-label="Loại câu hỏi">
                {typeOptions.map((type) => (
                  <button
                    key={type.id}
                    type="button"
                    aria-pressed={config.questionType === type.id}
                    disabled={active}
                    onClick={() => setField("questionType", type.id)}
                    className={`px-3 py-1.5 text-xs rounded-full border transition disabled:opacity-60 ${
                      config.questionType === type.id
                        ? "bg-primary-600 text-white border-primary-600"
                        : "bg-white dark:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:border-primary-300"
                    }`}
                  >
                    {type.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <span className="block text-xs text-slate-500 mb-1.5">Số câu mỗi phiên</span>
              <div className="grid grid-cols-3 gap-2" role="group" aria-label="Số câu mỗi phiên">
                {GOAL_OPTIONS.map((value) => (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={config.goal === value}
                    disabled={active}
                    onClick={() => setField("goal", value)}
                    className={`py-2 text-sm rounded-lg border transition disabled:opacity-60 ${
                      config.goal === value
                        ? "bg-primary-50 dark:bg-primary-900/30 border-primary-500 text-primary-700 dark:text-primary-300 font-semibold"
                        : "bg-white dark:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300"
                    }`}
                  >
                    {value}
                  </button>
                ))}
              </div>
            </div>

            {active ? (
              <div className="space-y-2">
                <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 p-3 text-xs text-slate-500 dark:text-slate-400">
                  Đang luyện: <b className="text-slate-700 dark:text-slate-200">{session?.config.topic}</b>
                  {" • "}{TYPE_LABEL[session?.config.questionType ?? "tu_luan"]}
                  <div className="mt-1">{answered}/{goal} câu đã nộp</div>
                </div>
                <Button variant="secondary" onClick={finish} className="w-full" disabled={answered === 0}>
                  <Square className="w-3.5 h-3.5" /> Kết thúc phiên
                </Button>
              </div>
            ) : (
              <Button onClick={start} className="w-full">
                <Play className="w-4 h-4" /> Bắt đầu luyện tập
              </Button>
            )}
          </div>
        </Card>

        <div className="lg:col-span-2 space-y-4">
          {phase === "idle" && (
            <Card className="p-8">
              <EmptyState
                icon={<Target className="w-10 h-10 mx-auto" />}
                title="Chọn thiết lập rồi bắt đầu"
                description={`Mỗi phiên gồm ${config.goal} câu ${TYPE_LABEL[config.questionType]} ở độ khó ${config.difficulty}. Hệ thống chấm ngay và tự tăng/giảm độ khó theo phong độ.`}
                action={
                  <Button onClick={start}>
                    <Sparkles className="w-4 h-4" /> Bắt đầu {config.goal} câu
                  </Button>
                }
              />
            </Card>
          )}

          {phase === "loading" && (
            <Card className="p-6 space-y-3">
              <Skeleton className="h-4 w-32" />
              <Skeleton className="h-6 w-3/4" />
              <Skeleton className="h-24 w-full" />
              <Skeleton className="h-10 w-full" />
            </Card>
          )}

          {phase === "error" && (
            <Card className="p-6">
              <EmptyState
                title="Chưa tạo được câu hỏi"
                description={error || "Có lỗi khi kết nối máy chủ."}
                action={<Button onClick={retry}>Thử lại</Button>}
              />
            </Card>
          )}

          {question && (phase === "answering" || phase === "grading" || phase === "feedback") && (
            <QuestionCard
              question={question}
              index={phase === "feedback" ? answered : answered + 1}
              total={goal}
              startedAt={session?.questionStartedAt ?? Date.now()}
              phase={phase}
              error={error}
              onSubmit={submit}
              onRetry={retry}
            />
          )}

          {phase === "feedback" && question && result && (
            <ResultPanel
              question={question}
              result={result}
              isLast={answered >= goal}
              onNext={next}
            />
          )}

          {phase === "summary" && session && (
            <SessionSummary
              session={session}
              onReviewWrong={reviewWrong}
              onRestart={() => {
                reset();
                start();
              }}
              onExit={reset}
            />
          )}
        </div>
      </div>

      <HistoryList
        attempts={history}
        loading={historyLoading}
        hasMore={history.length >= historyLimit}
        onLoadMore={() => setHistoryLimit((current) => current + 10)}
      />
    </div>
  );
}
