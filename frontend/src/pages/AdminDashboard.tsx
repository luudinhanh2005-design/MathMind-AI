export default function AdminDashboard() {
  return (
    <div className="max-w-5xl mx-auto py-6">
      <h2 className="text-2xl font-bold mb-6">Admin Dashboard</h2>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
          <p className="text-sm text-gray-500">Tổng người dùng</p>
          <p className="text-3xl font-bold text-gray-900">--</p>
        </div>
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
          <p className="text-sm text-gray-500">Tổng câu đã giải</p>
          <p className="text-3xl font-bold text-gray-900">--</p>
        </div>
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
          <p className="text-sm text-gray-500">Quota hôm nay</p>
          <p className="text-3xl font-bold text-gray-900">--</p>
        </div>
      </div>
      <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
        <h3 className="text-lg font-semibold mb-4">Quản trị hệ thống</h3>
        <p className="text-gray-600 text-sm">
          Tính năng quản trị viên sẽ được triển khai tiếp theo (quản lý user, khóa học, câu hỏi, RAG data...).
        </p>
      </div>
    </div>
  );
}
