import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { APIProvider } from "../context/APIContext";
import TeacherDashboard from "./TeacherDashboard";
import ParentDashboard from "./ParentDashboard";
import ParentChildReport from "./ParentChildReport";
import { MemoryRouter } from "react-router-dom";

describe("Teacher/Parent pages smoke render", () => {
  it("TeacherDashboard renders without crash", () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <APIProvider><TeacherDashboard /></APIProvider>
      </MemoryRouter>
    );
    expect(html.length).toBeGreaterThan(0);
  });

  it("ParentDashboard renders without crash", () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <APIProvider><ParentDashboard /></APIProvider>
      </MemoryRouter>
    );
    expect(html.length).toBeGreaterThan(0);
  });

  it("ParentChildReport renders without crash", () => {
    const html = renderToStaticMarkup(
      <MemoryRouter initialEntries={["/parent/children/1"]}>
        <APIProvider><ParentChildReport /></APIProvider>
      </MemoryRouter>
    );
    expect(html.length).toBeGreaterThan(0);
  });
});
