export type Stage = "mam_non" | "tieu_hoc" | "thcs" | "thpt" | string;

export interface CourseSummary {
  id: number;
  slug: string | null;
  title: string;
  description: string | null;
  subject: string | null;
  level: string | null;
  grade: number | null;
  stage: Stage | null;
  order_index: number;
  chapters_count: number;
  lessons_count: number;
  completed_lessons: number;
  progress_percent: number;
  last_lesson_slug: string | null;
}

export interface LessonBrief {
  id: number;
  slug: string | null;
  title: string;
  order_index: number;
  estimated_minutes: number | null;
  is_completed: boolean;
}

export interface Chapter {
  id: number;
  slug: string | null;
  title: string;
  order_index: number;
  lessons: LessonBrief[];
}

export interface CourseDetail extends CourseSummary {
  chapters: Chapter[];
  next_lesson_slug: string | null;
}

export interface FormulaItem {
  name: string;
  latex: string;
  note?: string | null;
}

export interface ExampleItem {
  prompt: string;
  solution: string;
  answer: string;
}

export interface LessonPracticeConfig {
  mode: "bank" | "generator" | string;
  topic?: string | null;
  difficulty?: string | null;
  grade?: number | null;
  strand?: string | null;
  count: number;
}

export interface NeighborLesson {
  slug: string | null;
  title: string;
}

export interface LessonDetail {
  id: number;
  slug: string | null;
  title: string;
  summary: string | null;
  content: string;
  chapter_id: number;
  chapter_title: string;
  course_id: number;
  course_slug: string | null;
  course_title: string;
  grade: number | null;
  objectives: string[];
  formulas: FormulaItem[];
  examples: ExampleItem[];
  practice: LessonPracticeConfig;
  estimated_minutes: number | null;
  is_completed: boolean;
  prev_lesson: NeighborLesson | null;
  next_lesson: NeighborLesson | null;
}

export interface LessonCompleteResult {
  lesson_id: number;
  is_completed: boolean;
  xp_awarded: number;
  total_xp: number;
  level: number;
  streak_days: number;
}

export const STAGE_LABEL: Record<string, string> = {
  mam_non: "Mầm non",
  tieu_hoc: "Tiểu học",
  thcs: "THCS",
  thpt: "THPT",
};

export const STAGE_ORDER = ["mam_non", "tieu_hoc", "thcs", "thpt"];

/** Màu nhấn theo cấp học, dùng chung cho thẻ khóa học và nhãn. */
export const STAGE_STYLE: Record<
  string,
  { ring: string; badge: string; bar: string; soft: string }
> = {
  mam_non: {
    ring: "from-rose-400 to-orange-400",
    badge: "bg-rose-50 text-rose-700 border border-rose-200 dark:bg-rose-900/30 dark:text-rose-300 dark:border-rose-800",
    bar: "bg-rose-500",
    soft: "bg-rose-50 dark:bg-rose-900/20",
  },
  tieu_hoc: {
    ring: "from-sky-400 to-cyan-400",
    badge: "bg-sky-50 text-sky-700 border border-sky-200 dark:bg-sky-900/30 dark:text-sky-300 dark:border-sky-800",
    bar: "bg-sky-500",
    soft: "bg-sky-50 dark:bg-sky-900/20",
  },
  thcs: {
    ring: "from-violet-400 to-indigo-400",
    badge: "bg-violet-50 text-violet-700 border border-violet-200 dark:bg-violet-900/30 dark:text-violet-300 dark:border-violet-800",
    bar: "bg-violet-500",
    soft: "bg-violet-50 dark:bg-violet-900/20",
  },
  thpt: {
    ring: "from-amber-400 to-yellow-400",
    badge: "bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-900/30 dark:text-amber-300 dark:border-amber-800",
    bar: "bg-amber-500",
    soft: "bg-amber-50 dark:bg-amber-900/20",
  },
};
