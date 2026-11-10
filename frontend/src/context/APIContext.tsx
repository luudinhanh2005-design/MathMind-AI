import { createContext, useContext, useState, ReactNode } from "react";

interface APIContextType {
  baseUrl: string;
  token: string | null;
  setToken: (token: string | null) => void;
}

const APIContext = createContext<APIContextType | undefined>(undefined);

export function APIProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(
    typeof localStorage !== "undefined" ? localStorage.getItem("mathmind_token") : null
  );

  // Trong Docker/nginx: VITE_API_URL=/api (nginx proxy vào backend).
  // Mặc định local: trỏ thẳng tới backend dev.
  const isDockerApi =
    typeof import.meta !== "undefined" &&
    (import.meta as any)?.env?.VITE_API_URL === "/api";
  const [baseUrl] = useState<string>(
    isDockerApi ? "/api" : "http://127.0.0.1:8000"
  );

  return (
    <APIContext.Provider value={{ baseUrl, token, setToken }}>
      {children}
    </APIContext.Provider>
  );
}

export const useAPI = () => {
  const context = useContext(APIContext);
  if (!context) throw new Error("useAPI must be used within APIProvider");
  return context;
};
