import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Pagination } from "@/components/common/Pagination";

describe("Pagination", () => {
  it("renders nothing when there is only one page", () => {
    const { container } = render(
      <Pagination
        currentPage={1}
        totalCount={5}
        pageSize={10}
        onPageChange={vi.fn()}
      />,
    );
    expect(container.firstChild).toBeNull();
  });

  it("renders nothing when totalCount is exactly one page", () => {
    const { container } = render(
      <Pagination
        currentPage={1}
        totalCount={10}
        pageSize={10}
        onPageChange={vi.fn()}
      />,
    );
    expect(container.firstChild).toBeNull();
  });

  it("renders Previous, numbered page buttons, and Next controls", () => {
    render(
      <Pagination
        currentPage={1}
        totalCount={30}
        pageSize={10}
        onPageChange={vi.fn()}
      />,
    );
    // Prev, pages 1-3, Next
    expect(screen.getAllByRole("button")).toHaveLength(5);
    expect(screen.getByRole("button", { name: "Prev" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "1" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "2" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "3" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next" })).toBeInTheDocument();
  });

  it("calls onPageChange with the correct page number when clicked", () => {
    const onPageChange = vi.fn();
    render(
      <Pagination
        currentPage={1}
        totalCount={30}
        pageSize={10}
        onPageChange={onPageChange}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "2" }));
    expect(onPageChange).toHaveBeenCalledWith(2);
  });

  it("navigates to the previous page when Prev is clicked", () => {
    const onPageChange = vi.fn();
    render(
      <Pagination
        currentPage={2}
        totalCount={30}
        pageSize={10}
        onPageChange={onPageChange}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Prev" }));
    expect(onPageChange).toHaveBeenCalledWith(1);
  });

  it("navigates to the next page when Next is clicked", () => {
    const onPageChange = vi.fn();
    render(
      <Pagination
        currentPage={1}
        totalCount={30}
        pageSize={10}
        onPageChange={onPageChange}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(onPageChange).toHaveBeenCalledWith(2);
  });

  it("disables Previous on the first page", () => {
    render(
      <Pagination
        currentPage={1}
        totalCount={30}
        pageSize={10}
        onPageChange={vi.fn()}
      />,
    );
    expect(screen.getByRole("button", { name: "Prev" })).toBeDisabled();
  });

  it("disables Next on the last page", () => {
    render(
      <Pagination
        currentPage={3}
        totalCount={30}
        pageSize={10}
        onPageChange={vi.fn()}
      />,
    );
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
  });

  it("re-renders when props change", () => {
    const { rerender } = render(
      <Pagination
        currentPage={1}
        totalCount={30}
        pageSize={10}
        onPageChange={vi.fn()}
      />,
    );
    expect(screen.getAllByRole("button")).toHaveLength(5);

    rerender(
      <Pagination
        currentPage={1}
        totalCount={40}
        pageSize={10}
        onPageChange={vi.fn()}
      />,
    );
    expect(screen.getAllByRole("button")).toHaveLength(6);
  });
});
