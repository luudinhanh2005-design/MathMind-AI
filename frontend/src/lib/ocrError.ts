/** Chuyển lỗi OCR kỹ thuật thành thông báo dễ hiểu cho học sinh. */
export function friendlyOcrError(raw?: string): string {
  const message = (raw || "").trim();
  if (!message) return "Không đọc được ảnh — hãy nhập đề bằng tay.";
  if (/does not support image|cannot read|clipboard|vision/i.test(message)) {
    return "Model hiện tại chưa hỗ trợ đọc ảnh trực tiếp. Hãy nhập đề bằng văn bản.";
  }
  if (/quá lớn|too large|413/i.test(message)) {
    return "Ảnh quá lớn. Hãy chọn ảnh nhỏ hơn 8MB.";
  }
  if (/định dạng|format|415/i.test(message)) {
    return "Định dạng ảnh chưa hỗ trợ. Hãy dùng PNG, JPG hoặc WEBP.";
  }
  return "Không đọc được ảnh — hãy chụp rõ hơn hoặc nhập đề bằng tay.";
}
