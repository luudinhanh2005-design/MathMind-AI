import axios, { AxiosInstance } from "axios";

let apiClient: AxiosInstance | null = null;
let currentToken: string | null = null;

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
  }
  // Token có thể đổi sau khi đăng nhập/xuất: cập nhật cho mọi request kế tiếp.
  currentToken = token;
  apiClient.defaults.baseURL = baseUrl;
  return apiClient;
}
