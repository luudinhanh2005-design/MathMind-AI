import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Sigma, ArrowRight, Check, Brain, LineChart, ShieldCheck, Sparkles, Loader2, ClipboardCheck, type LucideIcon } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { GUEST_FLAG_KEY, TOKEN_KEY } from "../services/api";

const features: { icon: LucideIcon; title: string; desc: string; to?: string }[] = [
  {
    icon: Brain,
    title: "Giải toán",
    desc: "Gia sư AI 24/7, giải thích từng bước, tùy chỉnh theo trình độ của bạn.",
  },
  {
    icon: LineChart,
    title: "Trực quan hóa",
    desc: "Vẽ đồ thị, hình học 2D tương tác, giúp bạn 'thấy' được bản chất toán học.",
  },
  {
    icon: ShieldCheck,
    title: "Kiểm chứng SymPy",
    desc: "Mọi đáp án đều được SymPy xác minh tự động trước khi hiển thị.",
  },
  {
    icon: ClipboardCheck,
    title: "Chấm bài & Bắt bẫy mất điểm",
    desc: "Chụp ảnh bài làm, chấm thang 10 và chỉ rõ lỗi mất 0,25đ kèm bằng chứng SymPy.",
    to: "/error-check",
  },
  {
    icon: Sparkles,
    title: "Cá nhân hóa",
    desc: "Lộ trình học tập, bài tập phù hợp với điểm mạnh và điểm yếu của bạn.",
  },
];

const steps = [
  { n: "01", title: "Nhập đề bài", desc: "Gõ hoặc upload ảnh đề toán." },
  { n: "02", title: "AI phân tích", desc: "Nhận diện dạng toán, tìm bài tương tự." },
  { n: "03", title: "Giải từng bước", desc: "Lời giải chi tiết, giải thích lý do." },
  { n: "04", title: "Kiểm chứng", desc: "SymPy xác minh đáp án tự động." },
];

export default function Home() {
  const { baseUrl, setToken } = useAPI();
  const navigate = useNavigate();
  const [starting, setStarting] = useState(false);

  // "Dùng thử miễn phí": tạo phiên khách ẩn danh rồi vào thẳng phần luyện tập,
  // không cần form đăng ký. Nếu backend lỗi thì lùi về trang đăng ký.
  const startGuest = async () => {
    if (starting) return;
    // Đã có phiên (khách hoặc user thật) thì dùng lại, không tạo tài khoản mới
    // — tránh mất tiến độ/XP đang có.
    if (localStorage.getItem(TOKEN_KEY)) {
      navigate("/practice");
      return;
    }
    setStarting(true);
    try {
      const res = await fetch(`${baseUrl}/api/auth/guest`, { method: "POST" });
      if (!res.ok) throw new Error("guest_failed");
      const data = await res.json();
      localStorage.setItem(TOKEN_KEY, data.access_token);
      localStorage.setItem(GUEST_FLAG_KEY, "1");
      setToken(data.access_token);
      navigate("/practice");
    } catch {
      navigate("/register");
    } finally {
      setStarting(false);
    }
  };

  return (
    <div className="min-h-screen bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100">
      {/* Navbar */}
      <header className="absolute top-0 left-0 right-0 z-20">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2 font-bold text-xl text-primary-600 dark:text-primary-400">
            <Sigma className="w-6 h-6" /> MathMind AI
          </Link>
          <div className="flex items-center gap-4">
            <Link to="/login" className="text-sm font-medium text-slate-600 dark:text-slate-300 hover:text-primary-600">Đăng nhập</Link>
            <button
              onClick={startGuest}
              disabled={starting}
              className="text-sm font-medium bg-primary-600 text-white px-4 py-2 rounded-lg hover:bg-primary-700 transition disabled:opacity-70"
            >
              {starting ? "Đang vào..." : "Dùng thử miễn phí"}
            </button>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative pt-24 pb-16 lg:pt-32 lg:pb-24 overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-br from-primary-50 via-white to-secondary-50 dark:from-slate-900 dark:via-slate-900 dark:to-slate-800 -z-10" />
        <div className="max-w-7xl mx-auto px-6 grid lg:grid-cols-2 gap-12 items-center">
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-primary-100 dark:bg-primary-900/40 text-primary-700 dark:text-primary-300 text-xs font-medium mb-6">
              <Sparkles className="w-4 h-4" /> AI-Powered Mathematics
            </div>
            <h1 className="text-4xl lg:text-6xl font-extrabold tracking-tight text-slate-900 dark:text-white leading-[1.1]">
              Master Mathematics with Your Personal{" "}
              <span className="text-primary-600 dark:text-primary-400">Giải toán</span>
            </h1>
            <p className="mt-6 text-lg text-slate-600 dark:text-slate-300 max-w-lg">
              Learn, solve, visualize and understand mathematics with an intelligent AI learning companion.
            </p>
            <div className="mt-8 flex flex-wrap gap-4">
              <button onClick={startGuest} disabled={starting} className="btn-primary text-base px-6 py-3">
                {starting ? <><Loader2 className="w-5 h-5 animate-spin" /> Đang vào...</> : <>Bắt đầu miễn phí <ArrowRight className="w-5 h-5" /></>}
              </button>
              <Link to="/solve" className="btn-secondary text-base px-6 py-3">
                Xem demo
              </Link>
            </div>
            <div className="mt-8 flex items-center gap-6 text-sm text-slate-500 dark:text-slate-400">
              <div className="flex items-center gap-2"><Check className="w-4 h-4 text-success-text" /> Không cần thẻ</div>
              <div className="flex items-center gap-2"><Check className="w-4 h-4 text-success-text" /> SymPy verify</div>
              <div className="flex items-center gap-2"><Check className="w-4 h-4 text-success-text" /> Tiếng Việt</div>
            </div>
          </div>
          <div className="relative">
            <div className="card p-6 rotate-2 hover:rotate-0 transition duration-500 shadow-xl">
              <div className="flex items-center gap-3 border-b border-slate-200 dark:border-slate-700 pb-4 mb-4">
                <div className="w-10 h-10 rounded-full bg-primary-600 flex items-center justify-center text-white font-bold">AI</div>
                <div>
                  <p className="font-semibold">MathMind AI</p>
                  <p className="text-xs text-success-text">Online • Đang kiểm chứng</p>
                </div>
              </div>
              <div className="space-y-3 text-sm">
                <div className="bg-slate-100 dark:bg-slate-800 p-3 rounded-lg rounded-tl-none">
                  Giải phương trình <span className="font-mono">x² − 5x + 6 = 0</span>
                </div>
                <div className="bg-primary-50 dark:bg-primary-900/30 p-3 rounded-lg rounded-tr-none">
                  <p className="font-semibold text-primary-700 dark:text-primary-300">Lời giải:</p>
                  <p>Δ = (−5)² − 4·1·6 = 1</p>
                  <p>x = (5 ± 1) / 2</p>
                  <p className="font-mono text-primary-800 dark:text-primary-200">x = 2, x = 3 ✓</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="py-16 bg-slate-50 dark:bg-slate-800/50">
        <div className="max-w-7xl mx-auto px-6">
          <h2 className="text-3xl font-bold text-center mb-12">Mọi thứ bạn cần để giỏi toán</h2>
          <div className="grid md:grid-cols-2 lg:grid-cols-5 gap-6">
            {features.map((f) => {
              const inner = (
                <>
                  <f.icon className="w-8 h-8 text-primary-600 mb-4" />
                  <h3 className="font-semibold text-lg mb-2">{f.title}</h3>
                  <p className="text-sm text-slate-600 dark:text-slate-300">{f.desc}</p>
                </>
              );
              return f.to ? (
                <Link key={f.title} to={f.to} className="card p-6 hover:shadow-md transition block">
                  {inner}
                </Link>
              ) : (
                <div key={f.title} className="card p-6">
                  {inner}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section className="py-16">
        <div className="max-w-7xl mx-auto px-6">
          <h2 className="text-3xl font-bold text-center mb-12">Cách hoạt động</h2>
          <div className="grid md:grid-cols-4 gap-6">
            {steps.map((s) => (
              <div key={s.n} className="text-center">
                <div className="w-12 h-12 mx-auto mb-4 rounded-full bg-primary-100 dark:bg-primary-900/40 text-primary-700 dark:text-primary-300 flex items-center justify-center font-bold">
                  {s.n}
                </div>
                <h3 className="font-semibold mb-2">{s.title}</h3>
                <p className="text-sm text-slate-600 dark:text-slate-400">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 dark:border-slate-800 py-8">
        <div className="max-w-7xl mx-auto px-6 text-center text-sm text-slate-500 dark:text-slate-400">
          <p className="font-semibold text-slate-700 dark:text-slate-200 mb-2">MathMind AI</p>
          <p>Think Better. Learn Smarter. Master Mathematics.</p>
        </div>
      </footer>
    </div>
  );
}
