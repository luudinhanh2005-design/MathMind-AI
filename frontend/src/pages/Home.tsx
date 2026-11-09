import { Link } from "react-router-dom";

export default function Home() {
  return (
    <div className="max-w-2xl mx-auto py-10">
      <h1 className="text-3xl font-bold text-gray-900 mb-6">
        MathMind AI
      </h1>
      <p className="text-gray-600 mb-8">
        Gia sư toán học AI - Giải toán từng bước, kiểm chứng bằng SymPy, vẽ
        hình học 2D.
      </p>
      <div className="grid md:grid-cols-3 gap-6">
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
          <h3 className="text-lg font-semibold mb-4">1. Nhập đề bài</h3>
          <p className="text-sm text-gray-600">
            Nhập câu hỏi toán bằng tiếng Việt, hệ thống sẽ tìm bài tương tự và
            giải chi tiết.
          </p>
        </div>
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
          <h3 className="text-lg font-semibold mb-4">2. Lời giải chi tiết</h3>
          <p className="text-sm text-gray-600">
            AI giải từng bước, đưa ra đáp án trong \boxed{} và kiểm chứng tự
            động.
          </p>
        </div>
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
          <h3 className="text-lg font-semibold mb-4">
            3. Kiểm chứng &amp; Hình vẽ
          </h3>
          <p className="text-sm text-gray-600">
            SymPy kiểm tra đáp án, vẽ hình học 2D trực quan cho bài toán hình.
          </p>
        </div>
      </div>
      <div className="mt-12 flex justify-center">
        <Link
          to="/solve"
          className="bg-indigo-600 text-white px-8 py-3 rounded-lg font-medium hover:bg-indigo-700 transition"
        >
          Bắt đầu giải toán
        </Link>
      </div>
    </div>
  );
}
