/**
 * Sinh đề phương trình bậc hai "tương tự" bằng quy tắc tất định.
 *
 * Vì sao không gọi LLM: mô hình 4B hiện hay trả văn bản thay vì JSON, lại mất
 * 20–60 giây. Với dạng bậc hai, chỉ cần vài quy tắc là tạo được đề đúng yêu cầu
 * của học sinh (nghiệm nguyên, nghiệm kép, phân số, vô nghiệm...), tức thì và
 * luôn giải được bằng bộ dựng lời giải từng bước.
 */

function normalizePrompt(prompt: string): string {
  return (prompt || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d")
    .replace(/\s+/g, " ")
    .trim();
}

function pickInt(min: number, max: number): number {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}

function pickNonZero(min = -5, max = 5): number {
  let value = 0;
  while (value === 0) value = pickInt(min, max);
  return value;
}

function formatQuadratic(a: number, b: number, c: number): string {
  const parts: string[] = [];

  const term = (coefficient: number, suffix: string, first: boolean) => {
    if (coefficient === 0) return;
    const abs = Math.abs(coefficient);
    const sign = coefficient < 0 ? " - " : first ? "" : " + ";
    const body = abs === 1 && suffix ? suffix : `${abs}${suffix}`;
    parts.push(`${sign}${body}`);
  };

  term(a, "x²", true);
  term(b, "x", parts.length === 0);
  term(c, "", parts.length === 0);
  if (parts.length === 0) return "";
  return `${parts.join("")} = 0`;
}

const NO_REAL = ["x² + x + 1 = 0", "x² - 2x + 5 = 0", "2x² + 3x + 4 = 0"];
const IRRATIONAL = ["x² - 2 = 0", "x² - 3 = 0", "x² - 5 = 0"];
const FRACTIONS = [
  "2x² - 5x + 2 = 0", // 1/2 và 2
  "6x² - 5x + 1 = 0", // 1/2 và 1/3
  "4x² - 8x + 3 = 0", // 3/2 và 1/2
  "6x² + 5x + 1 = 0", // -1/2 và -1/3
];

const DOUBLE_ROOTS = [
  [1, 1], // (x - 1)²
  [1, 2], // (x - 2)²
  [1, -1], // (x + 1)²
  [2, 1], // 2(x - 1)²
];

const POSITIVE_PAIRS: [number, number][] = [
  [1, 2],
  [1, 3],
  [2, 3],
  [1, 4],
  [2, 5],
];
const NEGATIVE_PAIRS: [number, number][] = [
  [-1, -2],
  [-1, -3],
  [-2, -3],
  [-1, -4],
  [-2, -5],
];
const OPPOSITE_PAIRS: [number, number][] = [
  [1, -2],
  [2, -3],
  [1, -4],
  [3, -1],
  [-2, 3],
];

function gcd(a: number, b: number): number {
  let x = Math.abs(a);
  let y = Math.abs(b);
  while (y) {
    const next = x % y;
    x = y;
    y = next;
  }
  return x || 1;
}

function equationFromRoots(a: number, r1: number, r2: number): string {
  const b = -a * (r1 + r2);
  const c = a * r1 * r2;
  const divisor = gcd(gcd(a, b), c);
  return formatQuadratic(a / divisor, b / divisor, c / divisor);
}

function pickPair(pairs: [number, number][]): [number, number] {
  return pairs[Math.floor(Math.random() * pairs.length)];
}

/**
 * Trả về đề bậc hai mới theo mô tả, hoặc `null` nếu mô tả không đủ rõ để cá
 * nhân hoá (khi đó UI gọi `/practice/generate` như cũ).
 */
export function buildSimilarQuadratic(
  prompt: string,
  currentQuestion = ""
): string | null {
  const text = normalizePrompt(prompt);
  const wantsMonic = /\ba\s*=\s*1\b|\bmonic\b|he so a = 1/.test(text);
  const current = normalizePrompt(currentQuestion);

  const candidates: string[] = [];

  if (/vo nghiem|khong co nghiem|delta < 0|delta am/.test(text)) {
    candidates.push(...NO_REAL);
  } else if (/vo ti|can bac|can 2|can 3|nghiem can/.test(text)) {
    candidates.push(...IRRATIONAL);
  } else if (/nghiem kep|kep|delta = 0|delta bang 0/.test(text)) {
    for (let attempt = 0; attempt < 8; attempt += 1) {
      const [a, root] = DOUBLE_ROOTS[attempt % DOUBLE_ROOTS.length];
      candidates.push(equationFromRoots(a, root, root));
    }
  } else if (/phan so|huu ti|khong nguyen/.test(text)) {
    candidates.push(...FRACTIONS);
  } else if (/trai dau|doi dau|mot am mot duong/.test(text)) {
    for (let attempt = 0; attempt < 8; attempt += 1) {
      const [r1, r2] = pickPair(OPPOSITE_PAIRS);
      candidates.push(equationFromRoots(wantsMonic ? 1 : pickInt(1, 2), r1, r2));
    }
  } else if (/duong|lon hon 0/.test(text)) {
    for (let attempt = 0; attempt < 8; attempt += 1) {
      const [r1, r2] = pickPair(POSITIVE_PAIRS);
      candidates.push(equationFromRoots(wantsMonic ? 1 : pickInt(1, 2), r1, r2));
    }
  } else if (/am|nho hon 0/.test(text)) {
    for (let attempt = 0; attempt < 8; attempt += 1) {
      const [r1, r2] = pickPair(NEGATIVE_PAIRS);
      candidates.push(equationFromRoots(wantsMonic ? 1 : pickInt(1, 2), r1, r2));
    }
  } else if (
    /nghiem nguyen|nguyen|hai nghiem phan biet|hai nghiem|co nghiem/.test(text)
  ) {
    for (let attempt = 0; attempt < 12; attempt += 1) {
      const r1 = pickNonZero(-6, 6);
      let r2 = pickNonZero(-6, 6);
      while (r2 === r1) r2 = pickNonZero(-6, 6);
      candidates.push(equationFromRoots(wantsMonic ? 1 : pickInt(1, 3), r1, r2));
    }
  } else {
    return null;
  }

  const fresh = candidates.find(
    (candidate) => normalizePrompt(candidate) !== current
  );
  return fresh ?? candidates[0] ?? null;
}
