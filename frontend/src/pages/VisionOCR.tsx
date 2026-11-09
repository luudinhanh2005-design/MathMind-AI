import { useState } from "react";

export default function VisionOCR() {
  const [file, setFile] = useState<File | null>(null);
  const [extractedText, setExtractedText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files?.[0]) setFile(e.target.files[0]);
  };

  const handleUpload = async () => {
    if (!file) return;
    setLoading(true);
    setError("");
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch("http://127.0.0.1:8000/api/vision/extract", {
        method: "POST",
        body: formData,
      });
      if (!res.ok) throw new Error("Không đọc được ảnh");
      const data = await res.json();
      setExtractedText(data.text || "");
    } catch (err: any) {
      setError(err.message || "Lỗi khi đọc ảnh");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto py-6">
      <h2 className="text-2xl font-bold mb-6">Vision OCR - Đọc đề từ ảnh</h2>
      <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
        <div className="mb-6">
          <label className="block text-sm font-medium text-gray-700 mb-3">
            Chọn ảnh đề toán
          </label>
          <div className="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center hover:border-indigo-300 hover:bg-indigo-50 cursor-pointer transition" onClick={() => (document.getElementById("file-input") as HTMLInputElement).click()}>
            <input
              id="file-input"
              type="file"
              accept="image/*"
              className="hidden"
              onChange={handleFileChange}
            />
            {file ? (
              <p className="text-sm text-gray-600">Đã chọn: {file.name}</p>
            ) : (
              <>
                <p className="text-gray-500">Kéo thả hoặc nhấn để chọn ảnh</p>
                <p className="text-xs text-gray-400 mt-1">Hỗ trợ PNG, JPG, WEBP</p>
              </>
            )}
          </div>
        </div>
        <button
          onClick={handleUpload}
          disabled={loading || !file}
          className="bg-indigo-600 text-white px-6 py-3 rounded-lg font-medium hover:bg-indigo-700 disabled:opacity-50 w-full mb-6"
        >
          {loading ? "Đang đọc ảnh..." : "Đọc nội dung ảnh"}
        </button>
        {error && (
          <div className="bg-red-50 border border-red-200 text-red-700 p-3 rounded text-sm mb-4">
            {error}
          </div>
        )}
        {extractedText && (
          <div className="bg-white p-4 rounded border border-gray-200">
            <h4 className="text-sm font-semibold text-gray-700 mb-2">Nội dung nhận diện:</h4>
            <div className="whitespace-pre-wrap break-words text-gray-800 text-sm">
              {extractedText}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
