import { renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import {
  useParentExecutions,
  useScrapingSchedules,
} from "@/hooks/queries/travel";

import { server } from "../../../mocks/server";
import { createWrapper } from "../../../test_utils";

const BASE = "http://localhost:8020";

const schedulePayload = {
  id: "schedule-1",
  name: "Weekly facilities",
  frequency: "weekly",
  intervalDays: 7,
  nextRunAt: "2026-01-08T10:00:00Z",
  isEnabled: true,
  isDeleted: false,
  createdAt: "2026-01-01T10:00:00Z",
  updatedAt: "2026-01-01T10:00:00Z",
};

const parentExecutionPayload = {
  id: "abcdef1234567890",
  triggerType: "manual",
  status: "discovering",
  scheduleId: "schedule-1",
  occurrenceId: null,
  discoveryCompleted: false,
  createdAt: "2026-01-01T10:00:00Z",
  startedAt: null,
  completedAt: null,
  totalCount: 0,
  succeededCount: 0,
  failedCount: 0,
  cancelledCount: 0,
};

describe("useScrapingSchedules", () => {
  it("fetches and validates scraping schedules", async () => {
    server.use(
      http.get(`${BASE}/v1/scraping-schedules/`, () =>
        HttpResponse.json({ items: [schedulePayload], totalCount: 1 }),
      ),
    );

    const { result } = renderHook(() => useScrapingSchedules(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true);
    });

    expect(result.current.data).toHaveLength(1);
    expect(result.current.data?.[0].name).toBe("Weekly facilities");
    expect(result.current.data?.[0].intervalDays).toBe(7);
  });

  it("fails when the server returns an invalid shape", async () => {
    server.use(
      http.get(`${BASE}/v1/scraping-schedules/`, () =>
        HttpResponse.json({ items: [{ id: "schedule-1" }], totalCount: 1 }),
      ),
    );

    const { result } = renderHook(() => useScrapingSchedules(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => {
      expect(result.current.isError).toBe(true);
    });
  });
});

describe("useParentExecutions", () => {
  it("fetches and validates parent executions", async () => {
    server.use(
      http.get(`${BASE}/v1/parent-executions/`, () =>
        HttpResponse.json({
          items: [parentExecutionPayload],
          totalCount: 1,
        }),
      ),
    );

    const { result } = renderHook(() => useParentExecutions(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true);
    });

    expect(result.current.data).toHaveLength(1);
    expect(result.current.data?.[0].status).toBe("discovering");
    expect(result.current.data?.[0].scheduleId).toBe("schedule-1");
  });
});
