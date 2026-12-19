/**
 * Chuẩn hoá ảnh phía client trước khi gửi OCR:
 * - ảnh điện thoại thường rất lớn (12MP+) hoặc ở định dạng HEIC
 * - backend chỉ nhận PNG/JPG/WEBP tối đa 8MB
 */

export const MAX_IMAGE_BYTES = 8 * 1024 * 1024;
export const DEFAULT_MAX_SIDE = 2048;

export interface JpegAttempt {
  maxSide: number;
  quality: number;
}

/** Các mức nén thử lần lượt cho tới khi ảnh nằm dưới giới hạn 8MB. */
export const JPEG_ATTEMPTS: readonly JpegAttempt[] = [
  { maxSide: 2048, quality: 0.9 },
  { maxSide: 1600, quality: 0.82 },
  { maxSide: 1280, quality: 0.75 },
];

export type ImageErrorReason =
  | "not_image"
  | "unsupported_format"
  | "encode_failed"
  | "too_large";

export class ImageNormalizeError extends Error {
  reason: ImageErrorReason;

  constructor(reason: ImageErrorReason) {
    super(reason);
    this.name = "ImageNormalizeError";
    this.reason = reason;
  }
}

export function imageErrorMessage(error: unknown): string {
  const reason =
    error instanceof ImageNormalizeError ? error.reason : "unsupported_format";
  switch (reason) {
    case "not_image":
      return "Tệp đã chọn không phải là ảnh. Hãy chọn ảnh JPG, PNG hoặc WEBP.";
    case "too_large":
      return "Ảnh quá lớn. Hãy chụp lại hoặc chọn ảnh nhỏ hơn 8MB.";
    case "encode_failed":
      return "Không xử lý được ảnh này. Hãy chụp lại hoặc chọn ảnh khác.";
    default:
      return "Ảnh có định dạng chưa hỗ trợ. Hãy chụp lại hoặc chọn ảnh JPG, PNG, WEBP.";
  }
}

export interface TargetSize {
  width: number;
  height: number;
}

/** Tính kích thước đích giữ nguyên tỉ lệ, không phóng to ảnh nhỏ. */
export function computeTargetSize(
  width: number,
  height: number,
  maxSide: number = DEFAULT_MAX_SIDE
): TargetSize | null {
  if (
    !Number.isFinite(width) ||
    !Number.isFinite(height) ||
    width <= 0 ||
    height <= 0 ||
    !Number.isFinite(maxSide) ||
    maxSide <= 0
  ) {
    return null;
  }
  const scale = Math.min(1, maxSide / Math.max(width, height));
  return {
    width: Math.max(1, Math.round(width * scale)),
    height: Math.max(1, Math.round(height * scale)),
  };
}

interface DecodedImage {
  source: CanvasImageSource;
  width: number;
  height: number;
  release: () => void;
}

function loadImageElement(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("image-decode-failed"));
    img.src = url;
  });
}

async function decodeImage(file: Blob): Promise<DecodedImage> {
  if (typeof createImageBitmap === "function") {
    try {
      const bitmap = await createImageBitmap(file, {
        imageOrientation: "from-image",
      });
      return {
        source: bitmap,
        width: bitmap.width,
        height: bitmap.height,
        release: () => bitmap.close(),
      };
    } catch {
      // Thử fallback bằng thẻ <img> (một số trình duyệt cũ/HEIC).
    }
  }
  const url = URL.createObjectURL(file);
  try {
    const img = await loadImageElement(url);
    return {
      source: img,
      width: img.naturalWidth,
      height: img.naturalHeight,
      release: () => URL.revokeObjectURL(url),
    };
  } catch (error) {
    URL.revokeObjectURL(url);
    throw error;
  }
}

function encodeCanvasToJpeg(
  canvas: HTMLCanvasElement,
  quality: number
): Promise<Blob> {
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => {
        if (blob) resolve(blob);
        else reject(new ImageNormalizeError("encode_failed"));
      },
      "image/jpeg",
      quality
    );
  });
}

function drawToCanvas(
  source: CanvasImageSource,
  width: number,
  height: number
): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new ImageNormalizeError("encode_failed");
  // Ảnh PNG trong suốt sẽ thành nền trắng khi xuất JPEG.
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, width, height);
  ctx.drawImage(source, 0, 0, width, height);
  return canvas;
}

export interface NormalizeImageOptions {
  maxSide?: number;
  quality?: number;
  maxBytes?: number;
}

/**
 * Chuyển ảnh bất kỳ trình duyệt giải mã được thành JPEG:
 * cạnh dài tối đa 2048px, tự hạ chất lượng nếu vẫn quá 8MB.
 */
export async function normalizeImageToJpeg(
  file: File,
  options: NormalizeImageOptions = {}
): Promise<File> {
  if (!file || (file.type && !file.type.startsWith("image/"))) {
    throw new ImageNormalizeError("not_image");
  }

  let decoded: DecodedImage;
  try {
    decoded = await decodeImage(file);
  } catch {
    throw new ImageNormalizeError("unsupported_format");
  }

  const maxBytes = options.maxBytes ?? MAX_IMAGE_BYTES;
  const customAttempts =
    options.maxSide !== undefined || options.quality !== undefined
      ? [{ maxSide: options.maxSide ?? DEFAULT_MAX_SIDE, quality: options.quality ?? 0.9 }]
      : JPEG_ATTEMPTS;

  try {
    for (const attempt of customAttempts) {
      const size = computeTargetSize(decoded.width, decoded.height, attempt.maxSide);
      if (!size) throw new ImageNormalizeError("unsupported_format");
      const canvas = drawToCanvas(decoded.source, size.width, size.height);
      const blob = await encodeCanvasToJpeg(canvas, attempt.quality);
      if (blob.size <= maxBytes) {
        const originalName = file.name || "camera";
        const base = originalName.replace(/\.[^.]+$/, "") || "camera";
        const name = /\.jpe?g$/i.test(originalName) ? originalName : `${base}.jpg`;
        return new File([blob], name, {
          type: "image/jpeg",
          lastModified: Date.now(),
        });
      }
    }
    throw new ImageNormalizeError("too_large");
  } finally {
    decoded.release();
  }
}
