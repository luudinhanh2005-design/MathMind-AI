import { describe, expect, it } from "vitest";
import {
  ImageNormalizeError,
  computeTargetSize,
  imageErrorMessage,
} from "./image";

describe("computeTargetSize", () => {
  it("giữ tỉ lệ ảnh ngang và thu về cạnh dài tối đa", () => {
    expect(computeTargetSize(4000, 3000, 2048)).toEqual({
      width: 2048,
      height: 1536,
    });
  });

  it("giữ tỉ lệ ảnh dọc", () => {
    expect(computeTargetSize(3000, 4000, 2048)).toEqual({
      width: 1536,
      height: 2048,
    });
  });

  it("không phóng to ảnh nhỏ hơn giới hạn", () => {
    expect(computeTargetSize(800, 600, 2048)).toEqual({
      width: 800,
      height: 600,
    });
  });

  it("trả null với kích thước không hợp lệ", () => {
    expect(computeTargetSize(0, 100)).toBeNull();
    expect(computeTargetSize(100, -1)).toBeNull();
    expect(computeTargetSize(100, 100, 0)).toBeNull();
    expect(computeTargetSize(Number.NaN, 100)).toBeNull();
  });
});

describe("imageErrorMessage", () => {
  it("báo lỗi thân thiện theo từng nguyên nhân", () => {
    expect(imageErrorMessage(new ImageNormalizeError("not_image"))).toContain(
      "không phải là ảnh"
    );
    expect(imageErrorMessage(new ImageNormalizeError("too_large"))).toContain(
      "8MB"
    );
    expect(
      imageErrorMessage(new ImageNormalizeError("unsupported_format"))
    ).toContain("chưa hỗ trợ");
    expect(imageErrorMessage(new Error("random"))).toContain("chưa hỗ trợ");
  });
});
