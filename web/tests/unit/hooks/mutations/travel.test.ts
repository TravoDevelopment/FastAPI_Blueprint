import { renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { useRunScrapingScheduleNow } from "@/hooks/mutations/travel";

import { server } from "../../../mocks/server";
import { createWrapper } from "../../../test_utils";

const BASE = "http://localhost:8020";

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

describe("useRunScrapingScheduleNow", () => {
  it("posts the run-now request and returns the parent execution", async () => {
    server.use(
      http.post(`${BASE}/v1/scraping-schedules/schedule-1:run-now`, () =>
        HttpResponse.json(parentExecutionPayload, { status: 202 }),
      ),
    );

    const { result } = renderHook(() => useRunScrapingScheduleNow(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("schedule-1");

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true);
    });

    expect(result.current.data?.id).toBe("abcdef1234567890");
    expect(result.current.data?.status).toBe("discovering");
    expect(result.current.data?.triggerType).toBe("manual");
  });

  it("fails when the schedule cannot be run", async () => {
    server.use(
      http.post(`${BASE}/v1/scraping-schedules/schedule-1:run-now`, () =>
        HttpResponse.json(
          {
            type: "about:blank",
            title: "Conflict",
            status: 409,
            detail: "Deleted schedules cannot run.",
            code: "invalid_scraping_schedule_state",
          },
          { status: 409 },
        ),
      ),
    );

    const { result } = renderHook(() => useRunScrapingScheduleNow(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("schedule-1");

    await waitFor(() => {
      expect(result.current.isError).toBe(true);
    });
  });
});
