import { describe, expect, it } from "vitest";
import {
  buildCameraConstraints,
  cameraErrorMessage,
  getCameraErrorReason,
  isLiveCameraSupported,
} from "./camera";

describe("getCameraErrorReason", () => {
  it("phân loại lỗi quyền camera", () => {
    expect(getCameraErrorReason({ name: "NotAllowedError" })).toBe("permission");
    expect(getCameraErrorReason({ name: "SecurityError" })).toBe("permission");
  });

  it("phân loại không có camera / camera bận / không hỗ trợ", () => {
    expect(getCameraErrorReason({ name: "NotFoundError" })).toBe("not_found");
    expect(getCameraErrorReason({ name: "OverconstrainedError" })).toBe(
      "not_found"
    );
    expect(getCameraErrorReason({ name: "NotReadableError" })).toBe("in_use");
    expect(getCameraErrorReason({ name: "TypeError" })).toBe("unsupported");
    expect(getCameraErrorReason({ name: "WeirdError" })).toBe("unknown");
    expect(getCameraErrorReason(null)).toBe("unknown");
  });
});

describe("cameraErrorMessage", () => {
  it("có thông báo tiếng Việt dễ hiểu", () => {
    expect(cameraErrorMessage("permission")).toContain("chưa cho phép");
    expect(cameraErrorMessage("not_found")).toContain("Không tìm thấy camera");
    expect(cameraErrorMessage("in_use")).toContain("ứng dụng khác");
    expect(cameraErrorMessage("insecure")).toContain("HTTPS");
    expect(cameraErrorMessage("unknown")).toContain("thử lại");
  });
});

describe("buildCameraConstraints", () => {
  it("mặc định dùng camera sau và không thu âm", () => {
    const constraints = buildCameraConstraints();
    expect(constraints.audio).toBe(false);
    expect(constraints.video).toMatchObject({
      facingMode: { ideal: "environment" },
    });
  });

  it("ưu tiên deviceId khi đổi camera", () => {
    const constraints = buildCameraConstraints("cam-2");
    expect(constraints.video).toMatchObject({
      deviceId: { exact: "cam-2" },
    });
  });
});

describe("isLiveCameraSupported", () => {
  it("trả false khi không có môi trường trình duyệt", () => {
    expect(isLiveCameraSupported()).toBe(false);
  });
});
