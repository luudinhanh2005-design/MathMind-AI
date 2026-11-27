import axios, { AxiosInstance } from "axios";

let apiClient: AxiosInstance | null = null;
let currentToken: string | null = null;

export const TOKEN_KEY = "mathmind_token";
export const GUEST_FLAG_KEY = "mathmind_guest";
// Bắn ra khi token hết hạn và không thể tự gia hạn -> UI đưa người dùng về trang đăng nhập.
export const UNAUTHORIZED_EVENT = "mathmind:unauthorized";
// Bắn ra khi có token mới (ví dụ tự tạo lại phiên khách) -> APIContext cập nhật state.
export const TOKEN_EVENT = "mathmind:token";

export function isGuestSession(): boolean {
  return typeof localStorage !== "undefined" && localStorage.getItem(GUEST_FLAG_KEY) === "1";
}

export function getApiClient(baseUrl: string, token: string | null): AxiosInstance {
  if (!apiClient) {
    apiClient = axios.create({
      baseURL: baseUrl,
      headers: {
        "Content-Type": "application/json",
      },
    });
    apiClient.interceptors.request.use((config) => {
      if (currentToken) {
        config.headers.Authorization = `Bearer ${currentToken}`;
      }
      return config;
    });

    // 401: phiên khách thì tự tạo phiên mới và chạy lại request (không gián đoạn),
    // user thật thì xoá token và báo UI về trang đăng nhập.
    apiClient.interceptors.response.use(
      (response) => response,
      async (error) => {
        const status = error?.response?.status;
        const config = error?.config;
        if (status === 401 && config && !config._retryHandled) {
          config._retryHandled = true;
          if (isGuestSession()) {
            try {
              const base = apiClient!.defaults.baseURL ?? "";
              const { data } = await axios.post(`${base}/api/auth/guest`);
              currentToken = data.access_token;
              localStorage.setItem(TOKEN_KEY, data.access_token);
              window.dispatchEvent(new CustomEvent(TOKEN_EVENT, { detail: data.access_token }));
              config.headers = config.headers ?? {};
              config.headers.Authorization = `Bearer ${data.access_token}`;
              return apiClient!.request(config);
            } catch {
              // rơi xuống xử lý chung bên dưới
            }
          }
          localStorage.removeItem(TOKEN_KEY);
          localStorage.removeItem(GUEST_FLAG_KEY);
          currentToken = null;
          window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
        }
        return Promise.reject(error);
      }
    );
  }
  // Token có thể đổi sau khi đăng nhập/xuất: cập nhật cho mọi request kế tiếp.
  currentToken = token;
  apiClient.defaults.baseURL = baseUrl;
  return apiClient;
}
