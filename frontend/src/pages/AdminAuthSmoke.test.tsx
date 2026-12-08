import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { APIProvider } from "../context/APIContext";
import AdminUserManagement from "./AdminUserManagement";
import AdminAIConfig from "./AdminAIConfig";
import AdminMonitoring from "./AdminMonitoring";
import AdminClassManagement from "./AdminClassManagement";
import ForgotPassword from "./ForgotPassword";
import ResetPassword from "./ResetPassword";
import ChangePassword from "./ChangePassword";

function render(ui: ReactNode, path = "/") {
  return renderToStaticMarkup(
    <MemoryRouter initialEntries={[path]}>
      <APIProvider>{ui}</APIProvider>
    </MemoryRouter>
  );
}

describe("Admin/Auth pages smoke render", () => {
  it("AdminUserManagement renders", () => {
    expect(render(<AdminUserManagement />, "/admin/users").length).toBeGreaterThan(0);
  });

  it("AdminAIConfig renders", () => {
    expect(render(<AdminAIConfig />, "/admin/ai").length).toBeGreaterThan(0);
  });

  it("AdminMonitoring renders", () => {
    expect(render(<AdminMonitoring />, "/admin/monitoring").length).toBeGreaterThan(0);
  });

  it("AdminClassManagement renders", () => {
    expect(render(<AdminClassManagement />, "/admin/classes").length).toBeGreaterThan(0);
  });

  it("ForgotPassword renders", () => {
    expect(render(<ForgotPassword />, "/forgot-password").length).toBeGreaterThan(0);
  });

  it("ResetPassword renders", () => {
    expect(render(<ResetPassword />, "/reset-password?token=abc").length).toBeGreaterThan(0);
  });

  it("ChangePassword renders", () => {
    expect(render(<ChangePassword />, "/change-password").length).toBeGreaterThan(0);
  });
});
