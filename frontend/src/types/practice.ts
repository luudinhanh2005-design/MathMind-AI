export type QuestionType = "tu_luan" | "trac_nghiem" | "dung_sai";

export interface PracticeOption {
  id: string;
  text: string;
}

export interface GeneratedQuestion {
  question_id: string;
  question: string;
  question_type: QuestionType;
  topic: string;
  difficulty: string;
  options: PracticeOption[];
  verified: boolean;
  source: "bank" | "llm" | string;
}

export interface GradeResult {
  attempt_id: number;
  is_correct: boolean;
  score: number;
  reason: string;
  solution: string;
  correct_answer: string;
  source: string;
  xp_awarded: number;
  total_xp: number;
  level: number;
  visualizations?: import("./visualization").VisualizationSpec[];
}

export interface PracticeConfig {
  topic: string;
  difficulty: string;
  questionType: QuestionType;
  goal: number;
}

export interface SessionItem {
  question: GeneratedQuestion;
  userAnswer: string;
  result: GradeResult;
  timeSpentMs: number;
}

export interface PracticeSession {
  id: string;
  config: PracticeConfig;
  difficulty: string;
  mode: "normal" | "review";
  items: SessionItem[];
  queue: GeneratedQuestion[];
  streakCorrect: number;
  streakWrong: number;
  startedAt: number;
  questionStartedAt: number;
}

export interface GroupStat {
  label: string;
  total: number;
  correct: number;
  accuracy: number;
}

export interface DayStat {
  day: string;
  total: number;
  correct: number;
}

export interface PracticeStats {
  total_attempts: number;
  correct_attempts: number;
  accuracy_percent: number;
  streak_days: number;
  by_topic: GroupStat[];
  by_type: GroupStat[];
  last7: DayStat[];
}

export interface PracticeAttempt {
  id: number;
  topic: string;
  difficulty: string;
  question: string;
  user_answer: string | null;
  correct_answer: string | null;
  is_correct: boolean | null;
  explanation: string | null;
  question_type: string | null;
  options_json: string | null;
  score: number | null;
  time_spent_ms: number | null;
  session_id: string | null;
  question_hash: string | null;
  verified: boolean | null;
  source: string | null;
  created_at: string;
}

export interface TopicMeta {
  topics: string[];
  difficulties: string[];
  types: { id: QuestionType; label: string }[];
  bank_size: number;
}

export interface TodayLesson {
  lesson_id: number;
  slug: string;
  title: string;
  course_slug: string | null;
  course_title: string;
  grade: number | null;
  estimated_minutes: number | null;
  is_completed: boolean;
}

export interface PracticeToday {
  weakest_topic: GroupStat | null;
  focus_topic: string;
  reason: string;
  suggested_difficulty: string;
  questions: GeneratedQuestion[];
  lessons: TodayLesson[];
}

export const DEFAULT_CONFIG: PracticeConfig = {
  topic: "Đại số",
  difficulty: "Trung bình",
  questionType: "tu_luan",
  goal: 10,
};

export const DIFFICULTY_ORDER = ["Dễ", "Trung bình", "Khó", "Nâng cao"];

export const GOAL_OPTIONS = [5, 10, 20];

export const TYPE_LABEL: Record<string, string> = {
  tu_luan: "Tự luận",
  trac_nghiem: "Trắc nghiệm",
  dung_sai: "Đúng/Sai",
};
