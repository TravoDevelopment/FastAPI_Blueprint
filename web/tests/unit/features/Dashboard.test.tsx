import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Dashboard } from "@/features/travel/Dashboard";

vi.mock("@tanstack/react-router", () => ({
  Link: ({ children, to }: { children: React.ReactNode; to: string }) => (
    <a href={to}>{children}</a>
  ),
}));

describe("Dashboard", () => {
  it("renders the dashboard heading", () => {
    render(<Dashboard />);
    expect(
      screen.getByRole("heading", { name: "Dashboard" }),
    ).toBeInTheDocument();
  });

  it("displays the four stat cards", () => {
    render(<Dashboard />);
    expect(screen.getByText("128")).toBeInTheDocument();
    expect(screen.getByText("96")).toBeInTheDocument();
    expect(screen.getByText("342")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
  });

  it("shows recent collection activity items", () => {
    render(<Dashboard />);
    expect(
      screen.getByRole("heading", { name: "Recent collection activity" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Place collection")).toBeInTheDocument();
    expect(screen.getByText("Completed")).toBeInTheDocument();
  });

  it("renders quick actions", () => {
    render(<Dashboard />);
    expect(
      screen.getByRole("heading", { name: "Quick actions" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Review places")).toBeInTheDocument();
    expect(screen.getByText("Manage facilities")).toBeInTheDocument();
  });
});
