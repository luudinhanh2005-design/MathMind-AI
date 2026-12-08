import { describe, expect, it } from "vitest";
import {
  MAX_STORED_MESSAGES,
  SOLVER_STATE_VERSION,
  clearSolverState,
  loadSolverState,
  parseStoredState,
  sanitizeMessagesForStorage,
  saveSolverState,
  solverStorageKey,
} from "./solverSession";

function memoryStorage(seed: Record<string, string> = {}) {
  const data = new Map(Object.entries(seed));
  return {
    data,
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => {
      data.set(key, value);
    },
    removeItem: (key: string) => {
      data.delete(key);
    },
  };
}

describe("solverSession", () => {
  it("dùng khóa riêng cho từng token", () => {
    expect(solverStorageKey("abc")).not.toBe(solverStorageKey("xyz"));
    expect(solverStorageKey(null)).toContain("anon");
    expect(solverStorageKey("abc")).toContain("abc");
  });

  it("giữ nguyên khóa khi JWT đổi nhưng cùng username (sub)", () => {
    const jwt = (sub: string) => {
      const payload = btoa(JSON.stringify({ sub }))
        .replace(/=/g, "")
        .replace(/\+/g, "-")
        .replace(/\//g, "_");
      return `header.${payload}.signature`;
    };
    expect(solverStorageKey(jwt("alice"))).toBe(solverStorageKey(jwt("alice")));
    expect(solverStorageKey(jwt("alice"))).not.toBe(solverStorageKey(jwt("bob")));
  });

  it("bỏ placeholder assistant rỗng và trạng thái streaming", () => {
    const cleaned = sanitizeMessagesForStorage([
      { id: 1, role: "user", content: "Giải x+1=2" },
      { id: 2, role: "assistant", content: "", streaming: true },
      { id: 3, role: "assistant", content: "x = 1", streaming: true },
    ]);
    expect(cleaned).toHaveLength(2);
    expect(cleaned[0].content).toBe("Giải x+1=2");
    expect(cleaned[1]).toMatchObject({ id: 3, content: "x = 1" });
    expect("streaming" in cleaned[1]).toBe(false);
  });

  it("bỏ preview blob URL nhưng giữ tên ảnh", () => {
    const [message] = sanitizeMessagesForStorage([
      {
        id: 1,
        role: "user",
        content: "đề trong ảnh",
        attach: { preview: "blob:http://localhost/abc", name: "de.png" },
      },
    ]);
    expect(message.attach).toEqual({ preview: "", name: "de.png" });
  });

  it("giữ preview data URL", () => {
    const [message] = sanitizeMessagesForStorage([
      {
        id: 1,
        role: "user",
        content: "đề",
        attach: { preview: "data:image/png;base64,AAA", name: "de.png" },
      },
    ]);
    expect(message.attach?.preview).toBe("data:image/png;base64,AAA");
  });

  it("giới hạn số tin nhắn đã lưu", () => {
    const messages = Array.from({ length: MAX_STORED_MESSAGES + 10 }, (_, i) => ({
      id: i,
      role: "user" as const,
      content: `câu ${i}`,
    }));
    const cleaned = sanitizeMessagesForStorage(messages);
    expect(cleaned).toHaveLength(MAX_STORED_MESSAGES);
    expect(cleaned[0].content).toBe("câu 10");
  });

  it("lưu và khôi phục đúng nội dung", () => {
    const storage = memoryStorage();
    const saved = saveSolverState(storage, "token-a", {
      messages: [
        {
          id: 1,
          role: "assistant",
          content: "Lời giải",
          finalAnswer: "x=1",
          verification: { status: "verified" },
          streaming: false,
        },
      ],
      input: "nháp",
      mode: "hint",
    });
    expect(saved).toBe(true);

    const state = loadSolverState(storage, "token-a");
    expect(state?.messages).toHaveLength(1);
    expect(state?.messages[0].finalAnswer).toBe("x=1");
    expect(state?.messages[0].verification?.status).toBe("verified");
    expect(state?.input).toBe("nháp");
    expect(state?.mode).toBe("hint");
  });

  it("giữ scopeIntent để ẩn badge/nút vẽ hình sau khi khôi phục", () => {
    const storage = memoryStorage();
    saveSolverState(storage, "token-a", {
      messages: [
        {
          id: 1,
          role: "assistant",
          content: "Mình chỉ hỗ trợ câu hỏi toán học.",
          scopeIntent: "non_math",
        },
      ],
      input: "",
      mode: "solve",
    });
    const state = loadSolverState(storage, "token-a");
    expect(state?.messages[0].scopeIntent).toBe("non_math");
  });

  it("không trả dữ liệu của token khác", () => {
    const storage = memoryStorage();
    saveSolverState(storage, "token-a", {
      messages: [{ id: 1, role: "user", content: "A" }],
      input: "",
      mode: "solve",
    });
    expect(loadSolverState(storage, "token-b")).toBeNull();
  });

  it("xóa phiên đã lưu", () => {
    const storage = memoryStorage();
    saveSolverState(storage, "token-a", {
      messages: [{ id: 1, role: "user", content: "A" }],
      input: "",
      mode: "solve",
    });
    clearSolverState(storage, "token-a");
    expect(loadSolverState(storage, "token-a")).toBeNull();
  });

  it("bỏ qua JSON hỏng hoặc sai phiên bản", () => {
    expect(parseStoredState("{not json")).toBeNull();
    expect(
      parseStoredState(
        JSON.stringify({ version: SOLVER_STATE_VERSION + 1, messages: [] })
      )
    ).toBeNull();
    expect(parseStoredState(null)).toBeNull();
  });

  it("lọc tin nhắn sai cấu trúc", () => {
    const state = parseStoredState(
      JSON.stringify({
        version: SOLVER_STATE_VERSION,
        messages: [
          { id: 1, role: "user", content: "hợp lệ" },
          { id: "x", role: "user", content: "sai id" },
          { role: "assistant", content: "thiếu id" },
        ],
        input: 5,
        mode: 7,
        updatedAt: "bad",
      })
    );
    expect(state?.messages).toHaveLength(1);
    expect(state?.input).toBe("");
    expect(state?.mode).toBe("solve");
    expect(state?.updatedAt).toBe(0);
  });
});
