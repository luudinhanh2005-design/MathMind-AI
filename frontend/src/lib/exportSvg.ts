const MAFS_EXPORT_CSS = `
.MafsView { --mafs-bg: var(--export-bg, #ffffff); --mafs-fg: #334155;
  --mafs-origin-color: var(--mafs-fg); --mafs-line-color: #e2e8f0;
  --grid-line-subdivision-color: #f1f5f9; --mafs-axis-stroke-width: 1.5px; }
.mafs-shadow { paint-order: stroke; stroke-width: 3px; stroke: var(--mafs-bg);
  stroke-opacity: 0.75; stroke-linejoin: round; }
.MafsView text { fill: var(--mafs-fg); font-variant-numeric: tabular-nums; }
.MafsView path { stroke: var(--mafs-fg); }
`;

function timestamp(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(
    now.getHours()
  )}${pad(now.getMinutes())}`;
}

function prepareSvg(container: HTMLElement | null, background: string): {
  svg: SVGSVGElement;
  xml: string;
  width: number;
  height: number;
} | null {
  const source =
    container?.querySelector<SVGSVGElement>(".MafsView svg") ??
    [...(container?.querySelectorAll<SVGSVGElement>("svg") ?? [])].find(
      (svg) => svg.getBoundingClientRect().width > 200
    ) ??
    null;
  if (!source) return null;

  const rect = source.getBoundingClientRect();
  const width = Math.max(320, Math.round(rect.width));
  const height = Math.max(240, Math.round(rect.height));

  const clone = source.cloneNode(true) as SVGSVGElement;
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  clone.setAttribute("width", String(width));
  clone.setAttribute("height", String(height));
  clone.setAttribute("class", "MafsView");

  const backgroundRect = document.createElementNS(
    "http://www.w3.org/2000/svg",
    "rect"
  );
  backgroundRect.setAttribute("x", "0");
  backgroundRect.setAttribute("y", "0");
  backgroundRect.setAttribute("width", String(width));
  backgroundRect.setAttribute("height", String(height));
  backgroundRect.setAttribute("fill", background);
  clone.insertBefore(backgroundRect, clone.firstChild);

  const style = document.createElementNS("http://www.w3.org/2000/svg", "style");
  style.textContent = MAFS_EXPORT_CSS.replace("var(--export-bg, #ffffff)", background);
  clone.insertBefore(style, clone.firstChild);

  const xml = new XMLSerializer().serializeToString(clone);
  return { svg: clone, xml, width, height };
}

function triggerDownload(url: string, filename: string) {
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
}

/** Tải SVG của canvas hiện tại. */
export function downloadSvg(
  container: HTMLElement | null,
  filenamePrefix: string,
  background = "#ffffff"
): boolean {
  const prepared = prepareSvg(container, background);
  if (!prepared) return false;
  const blob = new Blob([prepared.xml], { type: "image/svg+xml;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  triggerDownload(url, `${filenamePrefix}-${timestamp()}.svg`);
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  return true;
}

/** Tải PNG (mặc định 2x) của canvas hiện tại. */
export async function downloadPng(
  container: HTMLElement | null,
  filenamePrefix: string,
  background = "#ffffff",
  scale = 2
): Promise<boolean> {
  const prepared = prepareSvg(container, background);
  if (!prepared) return false;

  const svgUrl = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(prepared.xml)}`;
  const image = new Image();
  image.crossOrigin = "anonymous";

  const loaded = await new Promise<boolean>((resolve) => {
    image.onload = () => resolve(true);
    image.onerror = () => resolve(false);
    image.src = svgUrl;
  });
  if (!loaded) return false;

  const canvas = document.createElement("canvas");
  canvas.width = prepared.width * scale;
  canvas.height = prepared.height * scale;
  const ctx = canvas.getContext("2d");
  if (!ctx) return false;
  ctx.fillStyle = background;
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(image, 0, 0, canvas.width, canvas.height);

  const blob = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob((value) => resolve(value), "image/png")
  );
  if (!blob) return false;
  const url = URL.createObjectURL(blob);
  triggerDownload(url, `${filenamePrefix}-${timestamp()}.png`);
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  return true;
}
