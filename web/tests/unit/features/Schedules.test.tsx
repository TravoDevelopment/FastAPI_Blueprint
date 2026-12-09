import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ParentExecution, ScrapingSchedule } from "@/models/travel";

const mocks = vi.hoisted(() => ({
  useUser: vi.fn(),
  useScrapingSchedules: vi.fn(),
  useParentExecutions: vi.fn(),
  runNow: vi.fn(),
  enableSchedule: vi.fn(),
  disableSchedule: vi.fn(),
  createSchedule: vi.fn(),
  startManual: vi.fn(),
  toastSuccess: vi.fn(),
  toastError: vi.fn(),
}));

vi.mock("@/hooks/queries/user", () => ({ useUser: mocks.useUser }));
vi.mock("@/hooks/queries/travel", () => ({
  useScrapingSchedules: mocks.useScrapingSchedules,
  useParentExecutions: mocks.useParentExecutions,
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
  useStartManualExecution: () => ({
    mutateAsync: mocks.startManual,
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
    mocks.runNow.mockResolvedValue(parentExecution);
    mocks.enableSchedule.mockResolvedValue(schedule);
    mocks.disableSchedule.mockResolvedValue(schedule);
    mocks.createSchedule.mockResolvedValue(schedule);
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

  it("disables Run now for deleted schedules", () => {
    mocks.useScrapingSchedules.mockReturnValue(
      schedulesQuery([{ ...schedule, isDeleted: true }]),
    );

    render(<Schedules />);

    expect(
      screen.getByRole("button", { name: "Run Weekly facilities now" }),
    ).toBeDisabled();
    expect(screen.getByText("deleted")).toBeInTheDocument();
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
});
