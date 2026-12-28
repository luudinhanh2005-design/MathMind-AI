import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { toast } from "../components/Toast";
import {
  DEFAULT_CONFIG,
  DIFFICULTY_ORDER,
  type GeneratedQuestion,
  type GradeResult,
  type PracticeConfig,
  type PracticeSession,
  type QuestionType,
  type SessionItem,
  type TopicMeta,
} from "../types/practice";

export type PracticePhase = "idle" | "loading" | "answering" | "grading" | "feedback" | "summary" | "error";

const STORAGE_KEY = "mathmind.practice.session.v1";
const SESSION_TTL_MS = 6 * 3600 * 1000;

interface Persisted {
  session: PracticeSession;
  question: GeneratedQuestion | null;
  result: GradeResult | null;
  phase: PracticePhase;
}

function newId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `s_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

function stepDifficulty(current: string, delta: number): string {
  const index = DIFFICULTY_ORDER.indexOf(current);
  const next = Math.min(DIFFICULTY_ORDER.length - 1, Math.max(0, (index === -1 ? 1 : index) + delta));
  return DIFFICULTY_ORDER[next];
}

function loadSaved(): Persisted | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const saved = JSON.parse(raw) as Persisted;
    if (!saved?.session) return null;
    if (Date.now() - saved.session.startedAt > SESSION_TTL_MS) {
      localStorage.removeItem(STORAGE_KEY);
      return null;
    }
    return saved;
  } catch {
    return null;
  }
}

export function usePracticeSession(onChanged?: () => void) {
  const { baseUrl, token } = useAPI();
  const api = useMemo(() => getApiClient(baseUrl, token), [baseUrl, token]);

  const saved = useRef<Persisted | null>(loadSaved()).current;

  const [config, setConfig] = useState<PracticeConfig>(saved?.session.config ?? DEFAULT_CONFIG);
  const [topicMeta, setTopicMeta] = useState<TopicMeta | null>(null);
  const [phase, setPhase] = useState<PracticePhase>(() => {
    if (!saved) return "idle";
    if (saved.phase === "loading" || saved.phase === "grading") return "answering";
    return saved.phase;
  });
  const [session, setSession] = useState<PracticeSession | null>(saved?.session ?? null);
  const [question, setQuestion] = useState<GeneratedQuestion | null>(saved?.question ?? null);
  const [result, setResult] = useState<GradeResult | null>(saved?.result ?? null);
  const [error, setError] = useState("");
  const sessionRef = useRef<PracticeSession | null>(session);

  useEffect(() => {
    sessionRef.current = session;
  }, [session]);

  useEffect(() => {
    if (!session) {
      localStorage.removeItem(STORAGE_KEY);
      return;
    }
    const payload: Persisted = { session, question, result, phase };
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
    } catch {
      // Hết dung lượng localStorage: bỏ qua, không làm gián đoạn luyện tập.
    }
  }, [session, question, result, phase]);

  useEffect(() => {
    let alive = true;
    api
      .get<TopicMeta>("/api/practice/topics")
      .then((response) => {
        if (!alive) return;
        setTopicMeta(response.data);
        setConfig((current) => ({
          ...current,
          topic: response.data.topics.includes(current.topic)
            ? current.topic
            : response.data.topics[0] ?? current.topic,
        }));
      })
      .catch(() => {
        if (alive) setTopicMeta(null);
      });
    return () => {
      alive = false;
    };
  }, [api]);

  const fetchQuestion = useCallback(
    async (target: PracticeSession) => {
      if (target.queue.length > 0) {
        const [head, ...rest] = target.queue;
        setSession((prev) => (prev ? { ...prev, queue: rest, questionStartedAt: Date.now() } : prev));
        setQuestion(head);
        setResult(null);
        setPhase("answering");
        setError("");
        return;
      }

      setPhase("loading");
      setError("");
      try {
        const response = await api.post<GeneratedQuestion>("/api/practice/generate", null, {
          params: {
            topic: target.config.topic,
            difficulty: target.difficulty,
            question_type: target.config.questionType,
            session_id: target.id,
          },
        });
        setQuestion(response.data);
        setResult(null);
        setPhase("answering");
        setSession((prev) => (prev ? { ...prev, questionStartedAt: Date.now() } : prev));
      } catch (err: any) {
        const message = err?.response?.data?.detail || "Không tạo được câu hỏi. Kiểm tra kết nối rồi thử lại.";
        setError(message);
        setPhase("error");
        toast(message, "error");
      }
    },
    [api]
  );

  const launch = useCallback(
    (nextConfig: PracticeConfig, difficulty: string, initial?: GeneratedQuestion) => {
      const fresh: PracticeSession = {
        id: newId(),
        config: { ...nextConfig },
        difficulty,
        mode: "normal",
        items: [],
        queue: initial ? [initial] : [],
        streakCorrect: 0,
        streakWrong: 0,
        startedAt: Date.now(),
        questionStartedAt: Date.now(),
      };
      sessionRef.current = fresh;
      setSession(fresh);
      setQuestion(null);
      setResult(null);
      setError("");
      setPhase("loading");
      void fetchQuestion(fresh);
    },
    [fetchQuestion]
  );

  const start = useCallback(() => {
    launch(config, config.difficulty);
  }, [config, launch]);

  const startTopic = useCallback(
    (topic: string, difficulty: string) => {
      const nextConfig: PracticeConfig = { ...config, topic, difficulty };
      setConfig(nextConfig);
      launch(nextConfig, difficulty);
    },
    [config, launch]
  );

  const startQuestion = useCallback(
    (initial: GeneratedQuestion, topic: string, difficulty: string) => {
      const nextConfig: PracticeConfig = {
        ...config,
        topic,
        difficulty,
        questionType: (initial.question_type as QuestionType) || config.questionType,
      };
      setConfig(nextConfig);
      launch(nextConfig, difficulty, initial);
    },
    [config, launch]
  );

  const submit = useCallback(
    async (answer: string) => {
      const current = sessionRef.current;
      const currentQuestion = question;
      if (!current || !currentQuestion) return;
      if (!answer.trim()) {
        toast("Hãy nhập câu trả lời trước khi nộp", "info");
        return;
      }

      setPhase("grading");
      setError("");
      const timeSpentMs = Math.max(0, Date.now() - current.questionStartedAt);

      try {
        const response = await api.post<GradeResult>("/api/practice/grade", {
          question_id: currentQuestion.question_id,
          answer,
          time_spent_ms: timeSpentMs,
          session_id: current.id,
        });
        const graded = response.data;
        setResult(graded);
        setPhase("feedback");
        setSession((prev) => {
          if (!prev) return prev;
          const item: SessionItem = {
            question: currentQuestion,
            userAnswer: answer,
            result: graded,
            timeSpentMs,
          };
          let streakCorrect = graded.is_correct ? prev.streakCorrect + 1 : 0;
          let streakWrong = graded.is_correct ? 0 : prev.streakWrong + 1;
          let difficulty = prev.difficulty;
          if (streakCorrect >= 2) {
            difficulty = stepDifficulty(prev.difficulty, 1);
            streakCorrect = 0;
          } else if (streakWrong >= 2) {
            difficulty = stepDifficulty(prev.difficulty, -1);
            streakWrong = 0;
          }
          return {
            ...prev,
            items: [...prev.items, item],
            streakCorrect,
            streakWrong,
            difficulty,
          };
        });
        onChanged?.();
      } catch (err: any) {
        const message = err?.response?.data?.detail || "Không chấm được bài. Thử lại giúp mình nhé.";
        setError(message);
        setPhase("answering");
        toast(message, "error");
      }
    },
    [api, onChanged, question]
  );

  const next = useCallback(() => {
    const current = sessionRef.current;
    if (!current) return;
    if (current.items.length >= current.config.goal) {
      setPhase("summary");
      return;
    }
    void fetchQuestion(current);
  }, [fetchQuestion]);

  const retry = useCallback(() => {
    const current = sessionRef.current;
    if (current) void fetchQuestion(current);
  }, [fetchQuestion]);

  const finish = useCallback(() => {
    const current = sessionRef.current;
    if (current && current.items.length > 0) setPhase("summary");
  }, []);

  const reset = useCallback(() => {
    localStorage.removeItem(STORAGE_KEY);
    sessionRef.current = null;
    setSession(null);
    setQuestion(null);
    setResult(null);
    setError("");
    setPhase("idle");
  }, []);

  const reviewWrong = useCallback(() => {
    const current = sessionRef.current;
    if (!current) return;
    const wrong = current.items.filter((item) => !item.result.is_correct).map((item) => item.question);
    if (wrong.length === 0) return;
    const review: PracticeSession = {
      id: newId(),
      config: { ...current.config, goal: wrong.length },
      difficulty: current.difficulty,
      mode: "review",
      items: [],
      queue: wrong,
      streakCorrect: 0,
      streakWrong: 0,
      startedAt: Date.now(),
      questionStartedAt: Date.now(),
    };
    sessionRef.current = review;
    setSession(review);
    setQuestion(null);
    setResult(null);
    void fetchQuestion(review);
  }, [fetchQuestion]);

  const answered = session?.items.length ?? 0;
  const goal = session?.config.goal ?? config.goal;

  return {
    api,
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
  };
}
