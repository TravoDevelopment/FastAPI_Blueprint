import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Places } from "@/features/travel/Places";

vi.mock("@tanstack/react-router", () => ({
  Link: ({ children, to }: { children: React.ReactNode; to: string }) => (
    <a href={to}>{children}</a>
  ),
}));

describe("Places", () => {
  it("renders the places heading", () => {
    render(<Places />);
    expect(
      screen.getByRole("heading", { name: "Place Collection" }),
    ).toBeInTheDocument();
  });

  it("lists all collected places", () => {
    render(<Places />);
    expect(screen.getByText("Pidurangala Rock")).toBeInTheDocument();
    expect(screen.getByText("Minneriya National Park")).toBeInTheDocument();
    expect(screen.getByText("Dambulla Cave Temple")).toBeInTheDocument();
  });

  it("displays status badges", () => {
    render(<Places />);
    expect(screen.getByText("Approved")).toBeInTheDocument();
    expect(screen.getAllByText("Pending").length).toBeGreaterThan(0);
  });

  it("filters places by search query", () => {
    render(<Places />);
    const input = screen.getByPlaceholderText("Search places or categories...");
    fireEvent.change(input, { target: { value: "Pidurangala" } });
    expect(screen.getByText("Pidurangala Rock")).toBeInTheDocument();
    expect(
      screen.queryByText("Minneriya National Park"),
    ).not.toBeInTheDocument();
  });

  it("shows empty state when no places match search", () => {
    render(<Places />);
    const input = screen.getByPlaceholderText("Search places or categories...");
    fireEvent.change(input, { target: { value: "zzz" } });
    expect(
      screen.getByText("No places match your search."),
    ).toBeInTheDocument();
  });
});
