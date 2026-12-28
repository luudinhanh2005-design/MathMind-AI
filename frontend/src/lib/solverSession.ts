/**
 * Lưu phiên Giải toán (Solver) vào localStorage để kết quả giải không bị mất
 * khi người dùng chuyển sang chức năng khác rồi quay lại.
 *
 * Chỉ lưu dữ liệu văn bản. Ảnh đính kèm dạng blob URL sẽ bị bỏ preview
 * (blob URL không còn hợp lệ sau khi tải lại trang) nhưng vẫn giữ tên tệp.
 */

import type { SolverSolution, VerificationChecklistGroup } from "../types/solution";

export type SolverRole = "user" | "assistant";

export interface SolverConstraintResult {
  rule_id: string;
  status: string;
  message: string;
}

export interface SolverVerification {
  status?: string | null;
  detail?: string | null;
  constraint_results?: SolverConstraintResult[];
  checklist?: VerificationChecklistGroup[];
}

export interface SolverAttachment {
  preview: string;
  name: string;
}

export interface SolverMessage {
  id: number;
  role: SolverRole;
  content: string;
  question?: string;
  verification?: SolverVerification | null;
  finalAnswer?: string;
  figureUrl?: string | null;
  attach?: SolverAttachment | null;
  modelSource?: string;
  inferenceDevice?: string;
  fallbackUsed?: boolean;
  evaluationStatus?: string;
  constraintViolations?: string[];
  /** math / non_math / needs_clarification — dùng để ẩn badge và nút vẽ hình. */
  scopeIntent?: string;
  scopeCategory?: string;
  /** Lời giải từng bước (additive); rỗng thì frontend dùng answer. */
  solution?: SolverSolution | null;
}

export interface SolverStoredState {
  version: number;
  messages: SolverMessage[];
  input: string;
  mode: string;
  updatedAt: number;
}

export const SOLVER_STATE_VERSION = 1;
export const SOLVER_STATE_PREFIX = "mathmind_solver_state_v1";
export const SOLVER_HISTORY_PREFIX = "mathmind_solver_history_v1";
export const MAX_STORED_MESSAGES = 60;
export const MAX_HISTORY_ITEMS = 50;

export interface SolverHistoryItem {
  id: number;
  question: string;
  solution: SolverSolution;
  figureUrl: string;
  savedAt: number;
}

/** Khóa lưu theo tài khoản để không lẫn dữ liệu giữa các tài khoản. */
export function solverStorageKey(token?: string | null): string {
  return `${SOLVER_STATE_PREFIX}:${tokenSubject(token)}`;
}

function decodeJwtSubject(token: string): string | null {
  const parts = token.split(".");
  if (parts.length < 2) return null;
  try {
    const base64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64.padEnd(Math.ceil(base64.length / 4) * 4, "=");
    const payload = JSON.parse(atob(padded)) as { sub?: unknown };
    return typeof payload?.sub === "string" && payload.sub ? payload.sub : null;
  } catch {
    return null;
  }
}

/**
 * JWT đổi sau mỗi lần đăng nhập nhưng `sub` (username) ổn định.
 * Dùng `sub` để lịch sử Giải toán còn sau khi đăng xuất/đăng nhập lại.
 */
function tokenSubject(token?: string | null): string {
  if (!token) return "anon";
  const subject = decodeJwtSubject(token);
  if (subject) return subject;
  return `token-${token.slice(-16)}`;
}

type MaybeUiMessage = SolverMessage & {
  streaming?: boolean;
  figureLoading?: boolean;
};

function stripUiFields(message: MaybeUiMessage): SolverMessage {
  const attach = message.attach
    ? {
        name: message.attach.name,
        preview: message.attach.preview.startsWith("blob:") ? "" : message.attach.preview,
      }
    : null;

  return {
    id: message.id,
    role: message.role,
    content: message.content,
    question: message.question,
    verification: message.verification ?? null,
    finalAnswer: message.finalAnswer,
    figureUrl: message.figureUrl ?? null,
    attach,
    modelSource: message.modelSource,
    inferenceDevice: message.inferenceDevice,
    fallbackUsed: message.fallbackUsed,
    evaluationStatus: message.evaluationStatus,
    constraintViolations: message.constraintViolations ?? [],
    scopeIntent: message.scopeIntent,
    scopeCategory: message.scopeCategory,
    solution: message.solution ?? null,
  };
}

/**
 * Chuẩn hóa danh sách tin nhắn trước khi lưu:
 * - bỏ trạng thái streaming/figureLoading (chỉ dùng trong UI),
 * - bỏ bong bóng assistant rỗng (placeholder đang chờ),
 * - bỏ preview blob URL,
 * - giới hạn số tin nhắn gần nhất để không vượt quota localStorage.
 */
export function sanitizeMessagesForStorage(
  messages: MaybeUiMessage[]
): SolverMessage[] {
  const cleaned: SolverMessage[] = [];
  for (const message of messages) {
    if (
      message.role === "assistant" &&
      !message.content.trim() &&
      !message.verification
    ) {
      continue;
    }
    cleaned.push(stripUiFields(message));
  }
  return cleaned.slice(-MAX_STORED_MESSAGES);
}

function isValidMessage(value: unknown): value is SolverMessage {
  if (!value || typeof value !== "object") return false;
  const message = value as Partial<SolverMessage>;
  return (
    typeof message.id === "number" &&
    (message.role === "user" || message.role === "assistant") &&
    typeof message.content === "string"
  );
}

/** Đọc và kiểm tra dữ liệu đã lưu; trả về null nếu hỏng/không tương thích. */
export function parseStoredState(raw: string | null): SolverStoredState | null {
  if (!raw) return null;
  try {
    const data = JSON.parse(raw) as Partial<SolverStoredState>;
    if (!data || data.version !== SOLVER_STATE_VERSION) return null;
    if (!Array.isArray(data.messages)) return null;

    const messages = data.messages
      .filter(isValidMessage)
      .map((message) => stripUiFields(message))
      .slice(-MAX_STORED_MESSAGES);

    return {
      version: SOLVER_STATE_VERSION,
      messages,
      input: typeof data.input === "string" ? data.input : "",
      mode: typeof data.mode === "string" ? data.mode : "solve",
      updatedAt: typeof data.updatedAt === "number" ? data.updatedAt : 0,
    };
  } catch {
    return null;
  }
}

export function loadSolverState(
  storage: Pick<Storage, "getItem">,
  token?: string | null
): SolverStoredState | null {
  try {
    return parseStoredState(storage.getItem(solverStorageKey(token)));
  } catch {
    return null;
  }
}

export function saveSolverState(
  storage: Pick<Storage, "setItem">,
  token: string | null | undefined,
  state: {
    messages: MaybeUiMessage[];
    input: string;
    mode: string;
  }
): boolean {
  try {
    const payload: SolverStoredState = {
      version: SOLVER_STATE_VERSION,
      messages: sanitizeMessagesForStorage(state.messages),
      input: state.input,
      mode: state.mode,
      updatedAt: Date.now(),
    };
    storage.setItem(solverStorageKey(token), JSON.stringify(payload));
    return true;
  } catch {
    // Hết quota hoặc localStorage bị chặn: bỏ qua, không làm hỏng UI.
    return false;
  }
}

export function clearSolverState(
  storage: Pick<Storage, "removeItem">,
  token?: string | null
): void {
  try {
    storage.removeItem(solverStorageKey(token));
  } catch {
    // ignore
  }
}

/** Khóa lưu lịch sử các bài đã giải, theo từng tài khoản. */
export function solverHistoryKey(token?: string | null): string {
  return `${SOLVER_HISTORY_PREFIX}:${tokenSubject(token)}`;
}

function isHistoryItem(value: unknown): value is SolverHistoryItem {
  if (!value || typeof value !== "object") return false;
  const item = value as Partial<SolverHistoryItem>;
  return (
    typeof item.id === "number" &&
    typeof item.question === "string" &&
    typeof item.savedAt === "number" &&
    typeof item.solution === "object" &&
    item.solution !== null
  );
}

export function loadSolverHistory(
  storage: Pick<Storage, "getItem">,
  token?: string | null
): SolverHistoryItem[] {
  try {
    const raw = storage.getItem(solverHistoryKey(token));
    if (!raw) return [];
    const data = JSON.parse(raw) as unknown;
    if (!Array.isArray(data)) return [];
    return data
      .filter(isHistoryItem)
      .map((item) => ({ ...item, figureUrl: item.figureUrl || "" }))
      .slice(0, MAX_HISTORY_ITEMS);
  } catch {
    return [];
  }
}

/** Thêm một bài vào đầu lịch sử; bỏ mục trùng đề cũ và giới hạn số mục. */
export function addSolverHistory(
  storage: Pick<Storage, "getItem" | "setItem">,
  token: string | null | undefined,
  item: SolverHistoryItem
): SolverHistoryItem[] {
  const question = item.question.trim();
  const current = loadSolverHistory(storage, token).filter(
    (entry) => entry.question.trim() !== question
  );
  const next = [{ ...item, question }, ...current].slice(0, MAX_HISTORY_ITEMS);
  try {
    storage.setItem(solverHistoryKey(token), JSON.stringify(next));
  } catch {
    // Hết quota hoặc localStorage bị chặn: bỏ qua.
  }
  return next;
}

export function clearSolverHistory(
  storage: Pick<Storage, "removeItem">,
  token?: string | null
): void {
  try {
    storage.removeItem(solverHistoryKey(token));
  } catch {
    // ignore
  }
}
