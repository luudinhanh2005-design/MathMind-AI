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

  return (
    <APIContext.Provider value={{ baseUrl: "http://127.0.0.1:8000", token, setToken }}>
      {children}
    </APIContext.Provider>
  );
}

export const useAPI = () => {
  const context = useContext(APIContext);
  if (!context) throw new Error("useAPI must be used within APIProvider");
  return context;
};
