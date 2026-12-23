import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ParentExecution, ScrapingSchedule } from "@/models/travel";

const mocks = vi.hoisted(() => ({
  useUser: vi.fn(),
  useScrapingSchedules: vi.fn(),
  useParentExecutions: vi.fn(),
  useParentExecutionJobs: vi.fn(),
  useGnSuggestions: vi.fn(),
  useGnDivisionGroups: vi.fn(() => ({ data: { groups: [], totalDivisions: 0 }, isLoading: false })),
  runNow: vi.fn(),
  enableSchedule: vi.fn(),
  disableSchedule: vi.fn(),
  createSchedule: vi.fn(),
  createBulkSchedules: vi.fn(),
  deleteSchedule: vi.fn(),
  startManual: vi.fn(),
  reconcileExecution: vi.fn(),
  toastSuccess: vi.fn(),
  toastError: vi.fn(),
}));

vi.mock("@/hooks/queries/user", () => ({ useUser: mocks.useUser }));
vi.mock("@/hooks/queries/travel", () => ({
  useScrapingSchedules: mocks.useScrapingSchedules,
  useParentExecutions: mocks.useParentExecutions,
  useParentExecutionJobs: mocks.useParentExecutionJobs,
  useGnSuggestions: mocks.useGnSuggestions,
  useGnDivisionGroups: mocks.useGnDivisionGroups,
}));
vi.mock("@/hooks/mutations/travel", () => ({
  useRunScrapingScheduleNow: () => ({
    mutateAsync: mocks.runNow,
    isPending: false,
  }),
  useEnableScrapingSchedule: () => ({
    mutateAsync: mocks.enableSchedule,
    isPending: false,
  }),
  useDisableScrapingSchedule: () => ({
    mutateAsync: mocks.disableSchedule,
    isPending: false,
  }),
  useCreateScrapingSchedule: () => ({
    mutateAsync: mocks.createSchedule,
    isPending: false,
  }),
  useCreateBulkScrapingSchedules: () => ({
    mutateAsync: mocks.createBulkSchedules,
    isPending: false,
  }),
  useDeleteScrapingSchedule: () => ({
    mutateAsync: mocks.deleteSchedule,
    isPending: false,
  }),
  useStartManualExecution: () => ({
    mutateAsync: mocks.startManual,
    isPending: false,
  }),
  useReconcileParentExecution: () => ({
    mutateAsync: mocks.reconcileExecution,
    isPending: false,
  }),
}));
vi.mock("sonner", () => ({
  toast: { success: mocks.toastSuccess, error: mocks.toastError },
}));

import { Schedules } from "@/features/travel/Schedules";

const schedule: ScrapingSchedule = {
  id: "schedule-1",
  name: "Weekly facilities",
  frequency: "weekly",
  scheduleType: "facility",
  intervalDays: 7,
  nextRunAt: "2026-01-08T10:00:00Z",
  gnIdentifiers: [],
  isEnabled: true,
  isDeleted: false,
  createdAt: "2026-01-01T10:00:00Z",
  updatedAt: "2026-01-01T10:00:00Z",
};

const parentExecution: ParentExecution = {
  id: "abcdef1234567890",
  triggerType: "manual",
  scheduleType: "facility",
  status: "discovering",
  scheduleId: "other-schedule-id",
  occurrenceId: null,
  gnIdentifiers: [],
  discoveryCompleted: false,
  createdAt: "2026-01-01T10:00:00Z",
  startedAt: null,
  completedAt: null,
  totalCount: 0,
  succeededCount: 0,
  failedCount: 0,
  cancelledCount: 0,
};

const schedulesQuery = (data: ScrapingSchedule[] = [schedule]) => ({
  data,
  isLoading: false,
  isError: false,
  error: null,
});

const executionsQuery = (data: ParentExecution[] = [parentExecution]) => ({
  data,
  isLoading: false,
  isError: false,
  error: null,
});

describe("Schedules", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.useUser.mockReturnValue({
      data: { role: "admin" },
      isSuccess: true,
    });
    mocks.useScrapingSchedules.mockReturnValue(schedulesQuery());
    mocks.useParentExecutions.mockReturnValue(executionsQuery());
    mocks.useGnSuggestions.mockReturnValue({
      data: [{ name: "Galle Face", gnIdentifier: "498A", dsd: "Colombo", district: "Colombo" }],
      isLoading: false,
    });
    mocks.useParentExecutionJobs.mockReturnValue({
      data: {
        items: [
          {
            id: "job-1",
            parentExecutionId: "abcdef1234567890",
            sequence: 1,
            destinationId: "dest-1",
            placeName: "Sigiriya",
            latitude: 7.95,
            longitude: 80.76,
            categoryId: "cat-1",
            categoryCode: "ACCOMMODATION",
            facilityCategoryName: "Hotel",
            radiusMeters: 5000,
            status: "succeeded",
            resultReference: "facilities:3",
            retryPolicy: { maxAttempts: 3, delaySeconds: 60 },
            createdAt: "2026-01-01T10:00:00Z",
            updatedAt: "2026-01-01T10:01:00Z",
          },
        ],
        pageInfo: { page: 1, pageSize: 10, totalCount: 1 },
      },
      isLoading: false,
      isError: false,
      error: null,
    });
    mocks.runNow.mockResolvedValue(parentExecution);
    mocks.enableSchedule.mockResolvedValue(schedule);
    mocks.disableSchedule.mockResolvedValue(schedule);
    mocks.createSchedule.mockResolvedValue(schedule);
    mocks.deleteSchedule.mockResolvedValue(undefined);
    mocks.startManual.mockResolvedValue(parentExecution);
  });

  it("renders the schedules heading and schedule details", () => {
    render(<Schedules />);

    expect(
      screen.getByRole("heading", { name: "Scraping Schedules" }),
    ).toBeInTheDocument();
    expect(screen.getAllByText("Weekly facilities")).toHaveLength(1);
    expect(screen.getByText("enabled")).toBeInTheDocument();
    expect(screen.getByText("Every 7 days")).toBeInTheDocument();
  });

  it("shows the Run now action to administrators", () => {
    render(<Schedules />);

    expect(
      screen.getByRole("button", { name: "Run Weekly facilities now" }),
    ).toBeEnabled();
  });

  it("hides the Run now action from non-administrators", () => {
    mocks.useUser.mockReturnValue({ data: { role: "user" }, isSuccess: true });

    render(<Schedules />);

    expect(
      screen.queryByRole("button", { name: "Run Weekly facilities now" }),
    ).not.toBeInTheDocument();
    expect(screen.getByText("Admin only")).toBeInTheDocument();
    expect(
      screen.getByText(/restricted to administrators/i),
    ).toBeInTheDocument();
  });

  it("runs a schedule now and reports the queued execution", async () => {
    render(<Schedules />);

    fireEvent.click(
      screen.getByRole("button", { name: "Run Weekly facilities now" }),
    );

    await waitFor(() => {
      expect(mocks.runNow).toHaveBeenCalledWith("schedule-1");
    });
    await waitFor(() => {
      expect(mocks.toastSuccess).toHaveBeenCalledWith(
        expect.stringContaining('Queued "Weekly facilities"'),
      );
    });
  });

  it("reports a run failure", async () => {
    mocks.runNow.mockRejectedValueOnce(new Error("boom"));

    render(<Schedules />);

    fireEvent.click(
      screen.getByRole("button", { name: "Run Weekly facilities now" }),
    );

    await waitFor(() => {
      expect(mocks.toastError).toHaveBeenCalledWith(
        'Failed to run "Weekly facilities".',
      );
    });
  });

  it("hides deleted schedules from the list", () => {
    mocks.useScrapingSchedules.mockReturnValue(
      schedulesQuery([{ ...schedule, isDeleted: true }]),
    );

    render(<Schedules />);

    expect(
      screen.queryByRole("button", { name: "Run Weekly facilities now" }),
    ).not.toBeInTheDocument();
    expect(screen.queryByText("deleted")).not.toBeInTheDocument();
  });

  it("deletes a schedule after confirmation", async () => {
    render(<Schedules />);

    fireEvent.click(
      screen.getByRole("button", { name: "Delete Weekly facilities" }),
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Delete", exact: true }),
    );

    await waitFor(() => {
      expect(mocks.deleteSchedule).toHaveBeenCalledWith("schedule-1");
    });
    await waitFor(() => {
      expect(mocks.toastSuccess).toHaveBeenCalledWith(
        'Deleted "Weekly facilities".',
      );
    });
  });

  it("disables Run now for disabled schedules", () => {
    mocks.useScrapingSchedules.mockReturnValue(
      schedulesQuery([{ ...schedule, isEnabled: false }]),
    );

    render(<Schedules />);

    expect(
      screen.getByRole("button", { name: "Run Weekly facilities now" }),
    ).toBeDisabled();
    expect(screen.getByText("disabled")).toBeInTheDocument();
  });

  it("lists recent executions", () => {
    render(<Schedules />);

    expect(
      screen.getByRole("heading", { name: "Recent runs" }),
    ).toBeInTheDocument();
    expect(screen.getByText("#abcdef12")).toBeInTheDocument();
    expect(screen.getAllByText("discovering")).toHaveLength(2);
    expect(screen.getAllByText("manual")).toHaveLength(2);
    expect(screen.getAllByText("0/0")).toHaveLength(2);
  });

  it("drills down into child jobs for a parent execution", () => {
    render(<Schedules />);

    fireEvent.click(screen.getByRole("button", { name: "View jobs" }));

    expect(screen.getByText("Child jobs for run #abcdef12")).toBeInTheDocument();
    expect(screen.getByText("Sigiriya")).toBeInTheDocument();
    expect(screen.getByText("Hotel")).toBeInTheDocument();
    expect(screen.getByText("facilities:3")).toBeInTheDocument();
  });

  it("reconciles a parent execution as administrator", async () => {
    mocks.reconcileExecution.mockResolvedValue({
      ...parentExecution,
      status: "succeeded",
    });
    render(<Schedules />);

    fireEvent.click(screen.getByRole("button", { name: "Reconcile" }));

    await waitFor(() => {
      expect(mocks.reconcileExecution).toHaveBeenCalledWith(
        "abcdef1234567890",
      );
    });
    await waitFor(() => {
      expect(mocks.toastSuccess).toHaveBeenCalledWith(
        "Reconciled run #abcdef12 (succeeded).",
      );
    });
  });

  it("requires at least one GN division and creates a schedule as admin", async () => {
    mocks.createSchedule.mockResolvedValue({
      ...schedule,
      id: "schedule-new",
      name: "Daily Colombo",
      gnIdentifiers: ["498A"],
    });
    render(<Schedules />);

    fireEvent.click(screen.getByRole("button", { name: "Create schedule" }));
    fireEvent.change(screen.getByLabelText("Schedule name"), {
      target: { value: "Daily Colombo" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(mocks.toastError).toHaveBeenCalledWith(
      "Select at least one GN division.",
    );
    expect(mocks.createSchedule).not.toHaveBeenCalled();

    const gnInput = screen.getByLabelText(/GN divisions/i);
    fireEvent.change(gnInput, { target: { value: "498A" } });
    fireEvent.keyDown(gnInput, { key: "Enter" });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => {
      expect(mocks.createSchedule).toHaveBeenCalledWith(
        expect.objectContaining({
          name: "Daily Colombo",
          intervalDays: 7,
          gnIdentifiers: ["498A"],
        }),
      );
    });
  });

  it("validates interval input to at least 1 day", () => {
    render(<Schedules />);

    fireEvent.click(screen.getByRole("button", { name: "Create schedule" }));
    const intervalInput = screen.getByLabelText("Interval (days)") as HTMLInputElement;
    fireEvent.change(intervalInput, { target: { value: "0" } });

    expect(intervalInput.value).toBe("1");
  });

  it("enables and disables a schedule", async () => {
    mocks.disableSchedule.mockResolvedValue({ ...schedule, isEnabled: false });
    mocks.enableSchedule.mockResolvedValue({ ...schedule, isEnabled: true });
    const { rerender } = render(<Schedules />);

    fireEvent.click(
      screen.getByRole("button", { name: "Disable Weekly facilities" }),
    );
    await waitFor(() => {
      expect(mocks.disableSchedule).toHaveBeenCalledWith("schedule-1");
    });

    mocks.useScrapingSchedules.mockReturnValue(
      schedulesQuery([{ ...schedule, isEnabled: false }]),
    );
    rerender(<Schedules />);
    fireEvent.click(
      screen.getByRole("button", { name: "Enable Weekly facilities" }),
    );
    await waitFor(() => {
      expect(mocks.enableSchedule).toHaveBeenCalledWith("schedule-1");
    });
  });

  it("reconciles a stuck running execution", async () => {
    mocks.useParentExecutions.mockReturnValue(
      executionsQuery([{ ...parentExecution, status: "running" }]),
    );
    mocks.reconcileExecution.mockResolvedValue({
      ...parentExecution,
      status: "succeeded",
    });
    render(<Schedules />);

    fireEvent.click(screen.getByRole("button", { name: "Reconcile" }));

    await waitFor(() => {
      expect(mocks.reconcileExecution).toHaveBeenCalledWith(
        "abcdef1234567890",
      );
    });
    await waitFor(() => {
      expect(mocks.toastSuccess).toHaveBeenCalledWith(
        "Reconciled run #abcdef12 (succeeded).",
      );
    });
  });

  it("sorts schedules by running date and name (A-Z / Z-A) and resets pagination", () => {
    const unsortedSchedules: ScrapingSchedule[] = [
      { ...schedule, id: "s-1", name: "Place Discovery - Group 046", nextRunAt: "2026-12-15T18:32:00Z" },
      { ...schedule, id: "s-2", name: "Place Discovery - Group 129", nextRunAt: "2026-12-19T21:25:00Z" },
      { ...schedule, id: "s-3", name: "Place Discovery - Group 004", nextRunAt: "2026-12-13T16:29:00Z" },
      { ...schedule, id: "s-4", name: "Place Discovery - Group 022", nextRunAt: "2026-12-14T13:56:00Z" },
      { ...schedule, id: "s-5", name: "Alpha Schedule", nextRunAt: "2026-12-20T08:00:00Z" },
      { ...schedule, id: "s-6", name: "Zulu Schedule", nextRunAt: "2026-12-12T08:00:00Z" },
    ];
    mocks.useScrapingSchedules.mockReturnValue(schedulesQuery(unsortedSchedules));

    const { container } = render(<Schedules />);
    const schedulesTable = container.querySelector("table")!;
    const scheduleNamesInTable = () =>
      Array.from(schedulesTable.querySelectorAll("tbody tr td:first-child p.font-bold")).map(
        (el) => el.textContent,
      );

    expect(scheduleNamesInTable()).toEqual([
      "Zulu Schedule",
      "Place Discovery - Group 004",
      "Place Discovery - Group 022",
      "Place Discovery - Group 046",
      "Place Discovery - Group 129",
    ]);

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(scheduleNamesInTable()).toEqual(["Alpha Schedule"]);

    fireEvent.change(screen.getByLabelText("Sort schedules"), {
      target: { value: "name:asc" },
    });
    expect(scheduleNamesInTable()).toEqual([
      "Alpha Schedule",
      "Place Discovery - Group 004",
      "Place Discovery - Group 022",
      "Place Discovery - Group 046",
      "Place Discovery - Group 129",
    ]);

    fireEvent.click(screen.getByRole("button", { name: "SCHEDULE" }));
    expect(scheduleNamesInTable()).toEqual([
      "Zulu Schedule",
      "Place Discovery - Group 129",
      "Place Discovery - Group 046",
      "Place Discovery - Group 022",
      "Place Discovery - Group 004",
    ]);

    fireEvent.click(screen.getByRole("button", { name: "NEXT RUN" }));
    expect(scheduleNamesInTable()).toEqual([
      "Zulu Schedule",
      "Place Discovery - Group 004",
      "Place Discovery - Group 022",
      "Place Discovery - Group 046",
      "Place Discovery - Group 129",
    ]);

    fireEvent.click(screen.getByRole("button", { name: "NEXT RUN" }));
    expect(scheduleNamesInTable()).toEqual([
      "Alpha Schedule",
      "Place Discovery - Group 129",
      "Place Discovery - Group 046",
      "Place Discovery - Group 022",
      "Place Discovery - Group 004",
    ]);
  });
});
