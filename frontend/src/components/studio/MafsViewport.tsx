import { useEffect, useRef } from "react";
import { usePaneContext } from "mafs";
import type { ViewportRange } from "../../types/studio";

/** Báo vùng viewport hiện tại (x/y) lên component cha, có chống lặp cập nhật. */
export function ViewportReporter({
  onChange,
}: {
  onChange: (range: ViewportRange) => void;
}) {
  const { xPaneRange, yPaneRange } = usePaneContext();
  const lastKey = useRef("");

  useEffect(() => {
    const x: [number, number] = [xPaneRange[0], xPaneRange[1]];
    const y: [number, number] = [yPaneRange[0], yPaneRange[1]];
    const key = `${x[0]}|${x[1]}|${y[0]}|${y[1]}`;
    if (lastKey.current !== key) {
      lastKey.current = key;
      onChange({ x, y });
    }
  }, [xPaneRange, yPaneRange, onChange]);

  return null;
}
