import { useCallback, useEffect, useRef, useState } from "react";
import {
  CameraOff,
  Check,
  Image as ImageIcon,
  Loader2,
  RotateCcw,
  SwitchCamera,
  VideoOff,
  X,
} from "lucide-react";
import { toast } from "../Toast";
import {
  buildCameraConstraints,
  cameraErrorMessage,
  captureVideoFrame,
  getCameraErrorReason,
  isLiveCameraSupported,
  stopMediaStream,
  type CameraErrorReason,
  type FacingMode,
} from "../../lib/camera";
import { imageErrorMessage } from "../../lib/image";

type ModalStatus = "requesting" | "live" | "captured" | "error" | "paused";

interface CapturedPhoto {
  file: File;
  url: string;
}

interface Props {
  open: boolean;
  onClose: () => void;
  onCapture: (file: File) => void;
  onPickFromLibrary: () => void;
  onUsePhoneCamera?: () => void;
}

/**
 * Modal chụp ảnh đề toán bằng camera trực tiếp (mobile-first).
 * Nếu không mở được camera: hiển thị thông báo + nút dùng camera hệ thống / chọn ảnh khác.
 */
export function CameraCaptureModal({
  open,
  onClose,
  onCapture,
  onPickFromLibrary,
  onUsePhoneCamera,
}: Props) {
  const [status, setStatus] = useState<ModalStatus>("requesting");
  const [errorReason, setErrorReason] = useState<CameraErrorReason>("unknown");
  const [ready, setReady] = useState(false);
  const [capturing, setCapturing] = useState(false);
  const [facing, setFacing] = useState<FacingMode>("environment");
  const [canSwitch, setCanSwitch] = useState(false);
  const [captured, setCaptured] = useState<CapturedPhoto | null>(null);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const attemptRef = useRef(0);
  const openRef = useRef(open);
  const onCloseRef = useRef(onClose);
  const capturedUrlRef = useRef<string | null>(null);
  const facingRef = useRef<FacingMode>("environment");
  const deviceIdRef = useRef<string | null>(null);
  const devicesRef = useRef<MediaDeviceInfo[]>([]);

  useEffect(() => {
    openRef.current = open;
    onCloseRef.current = onClose;
  }, [open, onClose]);

  const resetCaptured = useCallback(() => {
    if (capturedUrlRef.current) {
      URL.revokeObjectURL(capturedUrlRef.current);
      capturedUrlRef.current = null;
    }
    setCaptured(null);
  }, []);

  const stopCamera = useCallback(() => {
    stopMediaStream(streamRef.current);
    streamRef.current = null;
    const video = videoRef.current;
    if (video) {
      video.srcObject = null;
    }
    setReady(false);
  }, []);

  const startCamera = useCallback(
    async (deviceId?: string | null) => {
      attemptRef.current += 1;
      const attempt = attemptRef.current;
      stopCamera();
      resetCaptured();
      setStatus("requesting");
      setErrorReason("unknown");
      setCapturing(false);

      if (!isLiveCameraSupported()) {
        setErrorReason("insecure");
        setStatus("error");
        return;
      }

      try {
        const stream = await navigator.mediaDevices.getUserMedia(
          buildCameraConstraints(deviceId ?? null, facingRef.current)
        );
        if (attempt !== attemptRef.current || !openRef.current) {
          stopMediaStream(stream);
          return;
        }
        streamRef.current = stream;
        const video = videoRef.current;
        if (video) {
          video.srcObject = stream;
          try {
            await video.play();
          } catch {
            // Một số trình duyệt cần người dùng chạm trước; nút chụp bật khi có dữ liệu.
          }
          if (video.readyState >= 2) setReady(true);
        }

        const track = stream.getVideoTracks()[0];
        const settings =
          typeof track?.getSettings === "function" ? track.getSettings() : null;
        if (settings?.deviceId) deviceIdRef.current = settings.deviceId;

        try {
          const devices = (
            await navigator.mediaDevices.enumerateDevices()
          ).filter((device) => device.kind === "videoinput");
          if (attempt === attemptRef.current) {
            devicesRef.current = devices;
            setCanSwitch(devices.length > 1);
          }
        } catch {
          // Không liệt kê được thiết bị vẫn chụp bình thường.
        }

        if (attempt === attemptRef.current) setStatus("live");
      } catch (error) {
        if (attempt !== attemptRef.current) return;
        stopCamera();
        setErrorReason(getCameraErrorReason(error));
        setStatus("error");
      }
    },
    [resetCaptured, stopCamera]
  );

  useEffect(() => {
    if (!open) return;
    const startTimer = window.setTimeout(() => {
      void startCamera();
    }, 0);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onCloseRef.current();
    };
    const handleVisibility = () => {
      if (!document.hidden) return;
      attemptRef.current += 1;
      stopCamera();
      setStatus((previous) =>
        previous === "live" || previous === "requesting" ? "paused" : previous
      );
    };

    window.addEventListener("keydown", handleKeyDown);
    document.addEventListener("visibilitychange", handleVisibility);
    return () => {
      window.clearTimeout(startTimer);
      window.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("visibilitychange", handleVisibility);
      document.body.style.overflow = previousOverflow;
      attemptRef.current += 1;
      stopCamera();
      if (capturedUrlRef.current) {
        URL.revokeObjectURL(capturedUrlRef.current);
        capturedUrlRef.current = null;
      }
      setCaptured(null);
      setReady(false);
    };
  }, [open, startCamera, stopCamera]);

  const handleCapture = async () => {
    const video = videoRef.current;
    if (!video || !ready || capturing) return;
    setCapturing(true);
    try {
      const file = await captureVideoFrame(video);
      stopCamera();
      const nextUrl = URL.createObjectURL(file);
      if (capturedUrlRef.current) URL.revokeObjectURL(capturedUrlRef.current);
      capturedUrlRef.current = nextUrl;
      setCaptured({ file, url: nextUrl });
      setStatus("captured");
    } catch (error) {
      toast(imageErrorMessage(error), "error");
    } finally {
      setCapturing(false);
    }
  };

  const handleSwitch = () => {
    if (status !== "live") return;
    const devices = devicesRef.current;
    if (devices.length > 1) {
      const currentIndex = devices.findIndex(
        (device) => device.deviceId === deviceIdRef.current
      );
      const next = devices[(currentIndex + 1) % devices.length];
      if (next) {
        deviceIdRef.current = next.deviceId;
        void startCamera(next.deviceId);
        return;
      }
    }
    facingRef.current = facingRef.current === "environment" ? "user" : "environment";
    setFacing(facingRef.current);
    deviceIdRef.current = null;
    void startCamera(null);
  };

  const handleUse = () => {
    if (!captured) return;
    const file = captured.file;
    onCapture(file);
    onClose();
  };

  if (!open) return null;

  const showVideo = status !== "captured" && captured === null;

  return (
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-950/85 p-0 sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Chụp ảnh đề toán"
    >
      <div className="relative flex h-[100dvh] w-full flex-col overflow-hidden bg-slate-950 text-white sm:h-auto sm:max-h-[90vh] sm:max-w-lg sm:rounded-2xl sm:border sm:border-white/10 sm:shadow-2xl">
        <div
          className="flex shrink-0 items-center justify-between px-4 pb-3"
          style={{ paddingTop: "max(0.75rem, env(safe-area-inset-top))" }}
        >
          <button
            type="button"
            onClick={onClose}
            className="flex h-10 w-10 items-center justify-center rounded-full bg-white/10 text-white transition hover:bg-white/20"
            aria-label="Đóng camera"
          >
            <X className="h-5 w-5" />
          </button>
          <h2 className="text-sm font-semibold text-white">
            Chụp ảnh đề toán
          </h2>
          <span className="h-10 w-10" aria-hidden="true" />
        </div>

        <div className="relative min-h-0 flex-1 overflow-hidden bg-black">
          {showVideo ? (
            <>
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                onLoadedData={() => setReady(true)}
                onCanPlay={() => setReady(true)}
                className={`h-full w-full object-cover ${
                  status === "live" ? "opacity-100" : "opacity-0"
                } ${facing === "user" ? "-scale-x-100" : ""}`}
              />

              {status === "live" ? (
                <div className="pointer-events-none absolute inset-0">
                  <p className="absolute left-0 right-0 top-3 px-6 text-center text-xs font-medium text-white drop-shadow">
                    Đặt đề toán vào khung, giữ máy ngang, đủ sáng
                  </p>
                  <div className="absolute bottom-6 left-6 right-6 top-12 flex items-center justify-center">
                    <div className="h-full w-full max-w-md rounded-2xl border-2 border-white/80 shadow-[0_0_0_9999px_rgba(2,6,23,0.45)]" />
                  </div>
                </div>
              ) : null}

              {status === "requesting" ? (
                <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-slate-950/70 px-6 text-center">
                  <Loader2 className="h-8 w-8 animate-spin text-white" />
                  <p className="text-sm text-slate-200">Đang mở camera...</p>
                </div>
              ) : null}

              {status === "paused" ? (
                <div className="absolute inset-0 flex flex-col items-center justify-center gap-4 bg-slate-950/80 px-6 text-center">
                  <VideoOff className="h-10 w-10 text-slate-300" />
                  <p className="text-sm text-slate-200">
                    Camera đã tạm dừng khi bạn rời trang.
                  </p>
                  <button
                    type="button"
                    onClick={() => void startCamera(deviceIdRef.current)}
                    className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-primary-600 px-5 text-sm font-semibold text-white transition hover:bg-primary-700"
                  >
                    Tiếp tục camera
                  </button>
                </div>
              ) : null}

              {status === "error" ? (
                <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-slate-950/90 px-6 text-center">
                  <CameraOff className="h-10 w-10 text-slate-300" />
                  <p className="text-sm font-medium text-white">
                    {cameraErrorMessage(errorReason)}
                  </p>
                  <div className="mt-2 flex w-full max-w-xs flex-col gap-2">
                    <button
                      type="button"
                      onClick={() => void startCamera(deviceIdRef.current)}
                      className="inline-flex h-11 items-center justify-center rounded-xl bg-primary-600 px-4 text-sm font-semibold text-white transition hover:bg-primary-700"
                    >
                      Thử lại
                    </button>
                    {onUsePhoneCamera ? (
                      <button
                        type="button"
                        onClick={onUsePhoneCamera}
                        className="inline-flex h-11 items-center justify-center rounded-xl bg-white/10 px-4 text-sm font-medium text-white transition hover:bg-white/20"
                      >
                        Dùng camera điện thoại
                      </button>
                    ) : null}
                    <button
                      type="button"
                      onClick={onPickFromLibrary}
                      className="inline-flex h-11 items-center justify-center rounded-xl bg-white/10 px-4 text-sm font-medium text-white transition hover:bg-white/20"
                    >
                      Chọn ảnh khác
                    </button>
                  </div>
                </div>
              ) : null}
            </>
          ) : captured ? (
            <img
              src={captured.url}
              alt="Ảnh đề vừa chụp"
              className="h-full w-full object-contain"
            />
          ) : null}
        </div>

        <div
          className="shrink-0 bg-slate-950 px-5 pt-4"
          style={{ paddingBottom: "max(1rem, env(safe-area-inset-bottom))" }}
        >
          {status === "captured" ? (
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => void startCamera(deviceIdRef.current)}
                className="flex h-12 flex-1 items-center justify-center gap-2 rounded-xl border border-white/20 bg-white/10 text-sm font-medium text-white transition hover:bg-white/20"
              >
                <RotateCcw className="h-4 w-4" /> Chụp lại
              </button>
              <button
                type="button"
                onClick={handleUse}
                className="flex h-12 flex-1 items-center justify-center gap-2 rounded-xl bg-primary-600 text-sm font-semibold text-white transition hover:bg-primary-700"
              >
                <Check className="h-4 w-4" /> Dùng ảnh
              </button>
            </div>
          ) : status === "live" || status === "requesting" ? (
            <div className="grid grid-cols-3 items-center">
              <button
                type="button"
                onClick={onPickFromLibrary}
                className="flex h-11 w-11 items-center justify-center justify-self-start rounded-full bg-white/10 text-white transition hover:bg-white/20"
                aria-label="Chọn ảnh từ thư viện"
                title="Chọn ảnh từ thư viện"
              >
                <ImageIcon className="h-5 w-5" />
              </button>
              <button
                type="button"
                onClick={() => void handleCapture()}
                disabled={!ready || status !== "live" || capturing}
                className="flex h-[72px] w-[72px] items-center justify-center justify-self-center rounded-full border-4 border-white/90 bg-white/20 transition active:scale-95 disabled:opacity-40"
                aria-label="Chụp ảnh"
              >
                <span className="h-14 w-14 rounded-full bg-white" />
              </button>
              <button
                type="button"
                onClick={handleSwitch}
                disabled={status !== "live"}
                className={`flex h-11 w-11 items-center justify-center justify-self-end rounded-full bg-white/10 text-white transition hover:bg-white/20 disabled:opacity-40 ${
                  canSwitch ? "" : "opacity-70"
                }`}
                aria-label="Đổi camera"
                title="Đổi camera"
              >
                <SwitchCamera className="h-5 w-5" />
              </button>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
