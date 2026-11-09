import axios, { AxiosInstance } from "axios";

let apiClient: AxiosInstance | null = null;

export function getApiClient(baseUrl: string, token: string | null): AxiosInstance {
  if (!apiClient) {
    apiClient = axios.create({
      baseURL: baseUrl,
      headers: {
        "Content-Type": "application/json",
      },
    });
    apiClient.interceptors.request.use((config) => {
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
      return config;
    });
  }
  return apiClient;
}
