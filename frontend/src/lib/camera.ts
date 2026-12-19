/** Tiện ích mở camera trực tiếp trong trình duyệt (ưu tiên điện thoại). */

import {
  ImageNormalizeError,
  JPEG_ATTEMPTS,
  MAX_IMAGE_BYTES,
  computeTargetSize,
} from "./image";

export type CameraErrorReason =
  | "permission"
  | "not_found"
  | "in_use"
  | "insecure"
  | "unsupported"
  | "unknown";

export type FacingMode = "environment" | "user";

/** Live camera chỉ chạy trên HTTPS/localhost và trình duyệt có getUserMedia. */
export function isLiveCameraSupported(): boolean {
  if (typeof window === "undefined" || typeof navigator === "undefined") {
    return false;
  }
  return (
    window.isSecureContext === true &&
    typeof navigator.mediaDevices?.getUserMedia === "function"
  );
}

export function getCameraErrorReason(error: unknown): CameraErrorReason {
  const name =
    typeof error === "object" && error !== null && "name" in error
      ? String((error as { name?: unknown }).name || "")
      : "";
  if (
    name === "NotAllowedError" ||
    name === "PermissionDeniedError" ||
    name === "SecurityError"
  ) {
    return "permission";
  }
  if (
    name === "NotFoundError" ||
    name === "DevicesNotFoundError" ||
    name === "OverconstrainedError" ||
    name === "ConstraintNotSatisfiedError"
  ) {
    return "not_found";
  }
  if (name === "NotReadableError" || name === "TrackStartError") {
    return "in_use";
  }
  if (name === "InsecureContextError") return "insecure";
  if (name === "NotSupportedError" || name === "TypeError") return "unsupported";
  return "unknown";
}

export function cameraErrorMessage(reason: CameraErrorReason): string {
  switch (reason) {
    case "permission":
      return "Bạn chưa cho phép dùng camera. Hãy bật quyền camera hoặc dùng cách chụp khác.";
    case "not_found":
      return "Không tìm thấy camera trên thiết bị.";
    case "in_use":
      return "Camera đang được ứng dụng khác sử dụng.";
    case "insecure":
      return "Trang chưa chạy HTTPS nên không thể mở camera trực tiếp.";
    case "unsupported":
      return "Trình duyệt không hỗ trợ camera trực tiếp.";
    default:
      return "Không mở được camera. Hãy thử lại hoặc dùng cách chụp khác.";
  }
}

export function buildCameraConstraints(
  deviceId?: string | null,
  facingMode: FacingMode = "environment"
): MediaStreamConstraints {
  if (deviceId) {
    return {
      audio: false,
      video: {
        deviceId: { exact: deviceId },
        width: { ideal: 1920 },
        height: { ideal: 1080 },
      },
    };
  }
  return {
    audio: false,
    video: {
      facingMode: { ideal: facingMode },
      width: { ideal: 1920 },
      height: { ideal: 1080 },
    },
  };
}

export function stopMediaStream(stream: MediaStream | null | undefined): void {
  if (!stream) return;
  stream.getTracks().forEach((track) => {
    try {
      track.stop();
    } catch {
      // bỏ qua lỗi khi track đã dừng
    }
  });
}

/**
 * Chụp một khung hình từ <video> thành File JPEG (đã scale + nén < 8MB).
 * Ảnh lấy đúng chiều thực của khung hình, không lật như preview camera trước.
 */
export async function captureVideoFrame(
  video: HTMLVideoElement,
  options: { maxSide?: number; quality?: number; maxBytes?: number } = {}
): Promise<File> {
  const width = video.videoWidth || 0;
  const height = video.videoHeight || 0;
  if (width <= 0 || height <= 0) {
    throw new ImageNormalizeError("encode_failed");
  }

  const maxBytes = options.maxBytes ?? MAX_IMAGE_BYTES;
  const attempts =
    options.maxSide !== undefined || options.quality !== undefined
      ? [{ maxSide: options.maxSide ?? 2048, quality: options.quality ?? 0.9 }]
      : JPEG_ATTEMPTS;

  for (const attempt of attempts) {
    const size = computeTargetSize(width, height, attempt.maxSide);
    if (!size) throw new ImageNormalizeError("encode_failed");

    const canvas = document.createElement("canvas");
    canvas.width = size.width;
    canvas.height = size.height;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new ImageNormalizeError("encode_failed");
    ctx.drawImage(video, 0, 0, size.width, size.height);

    const blob = await new Promise<Blob | null>((resolve) => {
      canvas.toBlob(resolve, "image/jpeg", attempt.quality);
    });
    if (!blob) throw new ImageNormalizeError("encode_failed");

    if (blob.size <= maxBytes) {
      return new File([blob], `camera-${Date.now()}.jpg`, {
        type: "image/jpeg",
        lastModified: Date.now(),
      });
    }
  }
  throw new ImageNormalizeError("too_large");
}
