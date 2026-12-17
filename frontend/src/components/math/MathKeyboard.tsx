import { useEffect, useMemo, useState } from "react";
import { Copy, Delete, Redo2, Undo2 } from "lucide-react";
import { MATH_KEY_GROUPS, TEMPLATE_KEYS, type MathKey } from "./mathKeyboard.config";

const RECENT_KEY = "mathmind_recent_math_keys";
const MAX_RECENT = 18;

function loadRecent(): string[] {
  try {
    const raw = localStorage.getItem(RECENT_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter((x) => typeof x === "string") : [];
  } catch {
    return [];
  }
}

function saveRecent(items: string[]) {
  try {
    localStorage.setItem(RECENT_KEY, JSON.stringify(items.slice(0, MAX_RECENT)));
  } catch {
    // ignore
  }
}

type Props = {
  onInsert: (key: MathKey) => void;
  onBackspace?: () => void;
  onUndo?: () => void;
  onRedo?: () => void;
  onCopy?: () => void;
  onClear?: () => void;
  canUndo?: boolean;
  canRedo?: boolean;
};

export default function MathKeyboard({
  onInsert,
  onBackspace,
  onUndo,
  onRedo,
  onCopy,
  onClear,
  canUndo,
  canRedo,
}: Props) {
  const [activeGroup, setActiveGroup] = useState(MATH_KEY_GROUPS[0].id);
  const [recentIds, setRecentIds] = useState<string[]>([]);

  useEffect(() => {
    setRecentIds(loadRecent());
  }, []);

  const allKeys = useMemo(() => {
    const map = new Map<string, MathKey>();
    for (const key of TEMPLATE_KEYS) map.set(`${key.label}::${key.insert}`, key);
    for (const group of MATH_KEY_GROUPS) {
      for (const key of group.keys) map.set(`${key.label}::${key.insert}`, key);
    }
    return map;
  }, []);

  const recentKeys = useMemo(
    () => recentIds.map((id) => allKeys.get(id)).filter(Boolean) as MathKey[],
    [recentIds, allKeys]
  );

  const activeKeys =
    MATH_KEY_GROUPS.find((g) => g.id === activeGroup)?.keys || MATH_KEY_GROUPS[0].keys;

  const handleInsert = (key: MathKey) => {
    onInsert(key);
    const id = `${key.label}::${key.insert}`;
    setRecentIds((prev) => {
      const next = [id, ...prev.filter((x) => x !== id)].slice(0, MAX_RECENT);
      saveRecent(next);
      return next;
    });
  };

  const KeyButton = ({ item }: { item: MathKey }) => (
    <button
      type="button"
      onClick={() => handleInsert(item)}
      title={item.title || item.insert}
      className="min-h-9 rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 px-2 py-1.5 text-sm text-slate-700 dark:text-slate-200 hover:bg-primary-50 hover:border-primary-300 dark:hover:bg-slate-700 transition"
    >
      {item.label}
    </button>
  );

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={onUndo}
          disabled={!canUndo}
          className="inline-flex items-center gap-1 rounded-md border border-slate-200 dark:border-slate-700 px-2 py-1.5 text-xs disabled:opacity-40"
          title="Hoàn tác"
        >
          <Undo2 className="w-3.5 h-3.5" /> Undo
        </button>
        <button
          type="button"
          onClick={onRedo}
          disabled={!canRedo}
          className="inline-flex items-center gap-1 rounded-md border border-slate-200 dark:border-slate-700 px-2 py-1.5 text-xs disabled:opacity-40"
          title="Làm lại"
        >
          <Redo2 className="w-3.5 h-3.5" /> Redo
        </button>
        <button
          type="button"
          onClick={onBackspace}
          className="inline-flex items-center gap-1 rounded-md border border-slate-200 dark:border-slate-700 px-2 py-1.5 text-xs"
          title="Xóa"
        >
          <Delete className="w-3.5 h-3.5" /> Xóa
        </button>
        <button
          type="button"
          onClick={onCopy}
          className="inline-flex items-center gap-1 rounded-md border border-slate-200 dark:border-slate-700 px-2 py-1.5 text-xs"
          title="Copy LaTeX"
        >
          <Copy className="w-3.5 h-3.5" /> Copy
        </button>
        <button
          type="button"
          onClick={onClear}
          className="inline-flex items-center gap-1 rounded-md border border-slate-200 dark:border-slate-700 px-2 py-1.5 text-xs"
          title="Xóa hết"
        >
          Clear
        </button>
      </div>

      <div>
        <div className="text-xs font-medium text-slate-500 dark:text-slate-400 mb-2">
          Cấu trúc công thức (ưu tiên)
        </div>
        <div className="grid grid-cols-4 sm:grid-cols-6 gap-2">
          {TEMPLATE_KEYS.map((item) => (
            <KeyButton key={`tpl-${item.label}-${item.insert}`} item={item} />
          ))}
        </div>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {MATH_KEY_GROUPS.map((group) => (
          <button
            key={group.id}
            type="button"
            onClick={() => setActiveGroup(group.id)}
            className={`rounded-full px-3 py-1.5 text-xs font-medium border transition ${
              activeGroup === group.id
                ? "bg-primary-600 text-white border-primary-600"
                : "bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-primary-300"
            }`}
          >
            {group.label}
          </button>
        ))}
        {recentKeys.length > 0 && (
          <button
            type="button"
            onClick={() => setActiveGroup("__recent")}
            className={`rounded-full px-3 py-1.5 text-xs font-medium border transition ${
              activeGroup === "__recent"
                ? "bg-primary-600 text-white border-primary-600"
                : "bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-primary-300"
            }`}
          >
            Gần đây
          </button>
        )}
      </div>

      <div className="grid grid-cols-4 sm:grid-cols-7 gap-2">
        {(activeGroup === "__recent" ? recentKeys : activeKeys).map((item) => (
          <KeyButton key={`${activeGroup}-${item.label}-${item.insert}`} item={item} />
        ))}
      </div>
    </div>
  );
}
