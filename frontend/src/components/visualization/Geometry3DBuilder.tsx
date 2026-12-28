import { Plus, Trash2 } from "lucide-react";
import {
  ELEMENT_COLORS,
  emptyElementInput,
  emptyPointInput,
  isPointElementType,
  type GeoElementInput,
  type GeoElementType,
  type GeoPointInput,
} from "../../lib/visualizationGeometry3d";

interface Props {
  points: GeoPointInput[];
  elements: GeoElementInput[];
  onPointsChange: (points: GeoPointInput[]) => void;
  onElementsChange: (elements: GeoElementInput[]) => void;
}

const ELEMENT_TYPE_OPTIONS: { value: GeoElementType; label: string }[] = [
  { value: "segment", label: "Đoạn thẳng" },
  { value: "line", label: "Đường thẳng" },
  { value: "ray", label: "Tia" },
  { value: "vector", label: "Vector" },
  { value: "polygon", label: "Đa giác" },
  { value: "polyhedron", label: "Khối đa diện" },
  { value: "sphere", label: "Mặt cầu" },
  { value: "cylinder", label: "Hình trụ" },
  { value: "cone", label: "Hình nón" },
  { value: "box", label: "Hình hộp" },
  { value: "label", label: "Nhãn" },
];

const INPUT_CLASS = "input-base mt-0.5 w-full text-xs";

/**
 * Form nhập hình khối 3D: danh sách điểm (mã, nhãn, x/y/z) và danh sách
 * phần tử (đoạn, vector, đa giác, khối đa diện, mặt cầu, trụ, nón, hộp, nhãn).
 */
export function Geometry3DBuilder({
  points,
  elements,
  onPointsChange,
  onElementsChange,
}: Props) {
  const availableIds = points
    .map((point) => point.id.trim())
    .filter(Boolean);

  const updatePoint = (index: number, patch: Partial<GeoPointInput>) => {
    onPointsChange(
      points.map((point, current) =>
        current === index ? { ...point, ...patch } : point
      )
    );
  };

  const removePoint = (index: number) => {
    onPointsChange(points.filter((_, current) => current !== index));
  };

  const addPoint = () => {
    onPointsChange([...points, emptyPointInput(points.length)]);
  };

  const updateElement = (index: number, patch: Partial<GeoElementInput>) => {
    onElementsChange(
      elements.map((element, current) =>
        current === index ? { ...element, ...patch } : element
      )
    );
  };

  const removeElement = (index: number) => {
    onElementsChange(elements.filter((_, current) => current !== index));
  };

  const addElement = (type: GeoElementType = "segment") => {
    const element = emptyElementInput(type);
    element.color = ELEMENT_COLORS[elements.length % ELEMENT_COLORS.length];
    onElementsChange([...elements, element]);
  };

  const changeElementType = (index: number, type: GeoElementType) => {
    const previous = elements[index];
    const next = emptyElementInput(type);
    next.color = previous?.color || ELEMENT_COLORS[index % ELEMENT_COLORS.length];
    onElementsChange(
      elements.map((element, current) => (current === index ? next : element))
    );
  };

  return (
    <div className="space-y-3" data-testid="geometry3d-builder">
      {/* ------------------------------ Điểm ------------------------------ */}
      <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-2.5 dark:border-slate-600 dark:bg-slate-900/40">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-semibold text-slate-700 dark:text-slate-200">
            Điểm ({points.length})
          </span>
          <button
            type="button"
            onClick={addPoint}
            className="inline-flex items-center gap-1 rounded-lg border border-primary-300 px-2 py-1 text-[11px] font-medium text-primary-700 hover:bg-primary-50 dark:border-primary-700 dark:text-primary-300 dark:hover:bg-primary-900/30"
          >
            <Plus className="h-3 w-3" /> Thêm điểm
          </button>
        </div>
        {points.length === 0 ? (
          <p className="mt-2 text-[11px] text-slate-500 dark:text-slate-400">
            Chưa có điểm. Bấm "Thêm điểm" để nhập toạ độ x, y, z.
          </p>
        ) : (
          <div className="mt-2 space-y-2">
            {points.map((point, index) => {
              const number = index + 1;
              return (
                <div
                  key={index}
                  className="rounded-lg border border-slate-200 bg-white p-2 dark:border-slate-700 dark:bg-slate-800"
                >
                  <div className="flex items-center gap-1.5">
                    <input
                      value={point.id}
                      onChange={(event) =>
                        updatePoint(index, { id: event.target.value })
                      }
                      aria-label={`Mã điểm ${number}`}
                      placeholder="A"
                      className="input-base w-16 font-mono text-xs"
                    />
                    <input
                      value={point.label}
                      onChange={(event) =>
                        updatePoint(index, { label: event.target.value })
                      }
                      aria-label={`Nhãn điểm ${number}`}
                      placeholder="Nhãn"
                      className="input-base min-w-0 flex-1 text-xs"
                    />
                    <input
                      type="color"
                      value={point.color}
                      onChange={(event) =>
                        updatePoint(index, { color: event.target.value })
                      }
                      aria-label={`Màu điểm ${number}`}
                      className="h-7 w-7 shrink-0 cursor-pointer rounded border border-slate-200 bg-transparent p-0.5 dark:border-slate-600"
                    />
                    <button
                      type="button"
                      onClick={() => removePoint(index)}
                      aria-label={`Xoá điểm ${number}`}
                      title="Xoá điểm"
                      className="rounded-md p-1 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <div className="mt-1.5 grid grid-cols-3 gap-1.5">
                    {(["x", "y", "z"] as const).map((axis) => (
                      <label
                        key={axis}
                        className="block text-[10px] font-medium uppercase text-slate-400"
                      >
                        {axis}
                        <input
                          type="number"
                          step="any"
                          value={point[axis]}
                          onChange={(event) =>
                            updatePoint(index, { [axis]: event.target.value })
                          }
                          aria-label={`${axis} điểm ${number}`}
                          className="input-base mt-0.5 w-full text-xs"
                        />
                      </label>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        )}
        {availableIds.length > 0 ? (
          <p className="mt-2 text-[10px] leading-snug text-slate-400">
            Mã điểm hiện có: {availableIds.join(", ")}
          </p>
        ) : null}
      </div>

      {/* ---------------------------- Phần tử ---------------------------- */}
      <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-2.5 dark:border-slate-600 dark:bg-slate-900/40">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-semibold text-slate-700 dark:text-slate-200">
            Phần tử ({elements.length})
          </span>
          <button
            type="button"
            onClick={() => addElement("segment")}
            className="inline-flex items-center gap-1 rounded-lg border border-primary-300 px-2 py-1 text-[11px] font-medium text-primary-700 hover:bg-primary-50 dark:border-primary-700 dark:text-primary-300 dark:hover:bg-primary-900/30"
          >
            <Plus className="h-3 w-3" /> Thêm phần tử
          </button>
        </div>
        {elements.length === 0 ? (
          <p className="mt-2 text-[11px] text-slate-500 dark:text-slate-400">
            Chưa có phần tử. Thêm đoạn thẳng, vector, đa giác, khối đa diện,
            mặt cầu, hình trụ, hình nón hoặc hình hộp.
          </p>
        ) : (
          <div className="mt-2 space-y-2">
            {elements.map((element, index) => {
              const number = index + 1;
              return (
                <div
                  key={element.key}
                  className="rounded-lg border border-slate-200 bg-white p-2 dark:border-slate-700 dark:bg-slate-800"
                >
                  <div className="flex items-center gap-1.5">
                    <select
                      value={element.type}
                      onChange={(event) =>
                        changeElementType(
                          index,
                          event.target.value as GeoElementType
                        )
                      }
                      aria-label={`Loại phần tử ${number}`}
                      className="input-base min-w-0 flex-1 text-xs"
                    >
                      {ELEMENT_TYPE_OPTIONS.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                    <input
                      type="color"
                      value={element.color}
                      onChange={(event) =>
                        updateElement(index, { color: event.target.value })
                      }
                      aria-label={`Màu phần tử ${number}`}
                      className="h-7 w-7 shrink-0 cursor-pointer rounded border border-slate-200 bg-transparent p-0.5 dark:border-slate-600"
                    />
                    <button
                      type="button"
                      onClick={() => removeElement(index)}
                      aria-label={`Xoá phần tử ${number}`}
                      title="Xoá phần tử"
                      className="rounded-md p-1 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>

                  {isPointElementType(element.type) ? (
                    <label className="mt-1.5 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
                      {element.type === "polygon"
                        ? "Các đỉnh (mã điểm, cách nhau dấu phẩy)"
                        : "Hai điểm (mã điểm, cách nhau dấu phẩy)"}
                      <input
                        value={element.points}
                        onChange={(event) =>
                          updateElement(index, { points: event.target.value })
                        }
                        aria-label={`Điểm của phần tử ${number}`}
                        placeholder={
                          element.type === "polygon" ? "A,B,C,D" : "A,B"
                        }
                        className={`${INPUT_CLASS} font-mono`}
                      />
                    </label>
                  ) : null}

                  {element.type === "polyhedron" ? (
                    <label className="mt-1.5 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
                      Các mặt (mỗi dòng một mặt, mã điểm cách nhau dấu phẩy)
                      <textarea
                        value={element.faces}
                        onChange={(event) =>
                          updateElement(index, { faces: event.target.value })
                        }
                        aria-label={`Các mặt của phần tử ${number}`}
                        rows={3}
                        placeholder={"A,B,C,D\nS,A,B"}
                        className={`${INPUT_CLASS} font-mono`}
                      />
                    </label>
                  ) : null}

                  {element.type === "sphere" ||
                  element.type === "cylinder" ||
                  element.type === "cone" ||
                  element.type === "box" ? (
                    <div className="mt-1.5 grid grid-cols-2 gap-1.5">
                      <label className="block text-[11px] font-medium text-slate-500 dark:text-slate-400">
                        Tâm (mã điểm hoặc x,y,z)
                        <input
                          value={element.center}
                          onChange={(event) =>
                            updateElement(index, { center: event.target.value })
                          }
                          aria-label={`Tâm phần tử ${number}`}
                          placeholder="0,0,0"
                          className={`${INPUT_CLASS} font-mono`}
                        />
                      </label>
                      {element.type === "box" ? (
                        <label className="block text-[11px] font-medium text-slate-500 dark:text-slate-400">
                          Kích thước (x,y,z)
                          <input
                            value={element.size}
                            onChange={(event) =>
                              updateElement(index, { size: event.target.value })
                            }
                            aria-label={`Kích thước phần tử ${number}`}
                            placeholder="2,3,4"
                            className={`${INPUT_CLASS} font-mono`}
                          />
                        </label>
                      ) : (
                        <label className="block text-[11px] font-medium text-slate-500 dark:text-slate-400">
                          Bán kính
                          <input
                            type="number"
                            step="any"
                            value={element.radius}
                            onChange={(event) =>
                              updateElement(index, { radius: event.target.value })
                            }
                            aria-label={`Bán kính phần tử ${number}`}
                            className={INPUT_CLASS}
                          />
                        </label>
                      )}
                      {element.type === "cylinder" || element.type === "cone" ? (
                        <label className="block text-[11px] font-medium text-slate-500 dark:text-slate-400">
                          Chiều cao
                          <input
                            type="number"
                            step="any"
                            value={element.height}
                            onChange={(event) =>
                              updateElement(index, { height: event.target.value })
                            }
                            aria-label={`Chiều cao phần tử ${number}`}
                            className={INPUT_CLASS}
                          />
                        </label>
                      ) : null}
                    </div>
                  ) : null}

                  {element.type === "label" ? (
                    <div className="mt-1.5 grid grid-cols-2 gap-1.5">
                      <label className="block text-[11px] font-medium text-slate-500 dark:text-slate-400">
                        Nội dung
                        <input
                          value={element.text}
                          onChange={(event) =>
                            updateElement(index, { text: event.target.value })
                          }
                          aria-label={`Nội dung nhãn ${number}`}
                          placeholder="O"
                          className={INPUT_CLASS}
                        />
                      </label>
                      <label className="block text-[11px] font-medium text-slate-500 dark:text-slate-400">
                        Vị trí (x,y,z)
                        <input
                          value={element.position}
                          onChange={(event) =>
                            updateElement(index, { position: event.target.value })
                          }
                          aria-label={`Vị trí nhãn ${number}`}
                          placeholder="0,0,0"
                          className={`${INPUT_CLASS} font-mono`}
                        />
                      </label>
                    </div>
                  ) : null}
                </div>
              );
            })}
          </div>
        )}
        <p className="mt-2 text-[10px] leading-snug text-slate-400">
          Khối tròn và hình hộp: tâm có thể là mã điểm, hoặc toạ độ dạng
          x,y,z. Mức cơ bản luôn bắt đầu từ z = 0.
        </p>
      </div>
    </div>
  );
}

export default Geometry3DBuilder;
