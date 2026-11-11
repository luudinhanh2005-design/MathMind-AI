export interface FormulaVariable {
  symbol: string;
  meaning: string;
}

export interface FormulaLesson {
  slug: string;
  title: string;
  course_slug: string | null;
}

export interface Formula {
  id: number;
  slug: string | null;
  name: string;
  latex: string;
  category: string | null;
  description: string | null;
  grade: number | null;
  stage: string | null;
  variables: FormulaVariable[];
  tags: string[];
  lesson: FormulaLesson | null;
}

/** Thứ tự hiển thị cố định của các nhóm chủ đề. */
export const FORMULA_CATEGORIES = [
  "Số học",
  "Đo lường",
  "Hình học",
  "Đại số",
  "Lượng giác",
  "Giải tích",
  "Mũ & Logarit",
  "Tổ hợp & Xác suất",
  "Thống kê",
];

export const FAVORITES_KEY = "mathmind.formulas.favorites.v1";
