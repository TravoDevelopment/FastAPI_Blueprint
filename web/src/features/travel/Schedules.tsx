import {
  CalendarClock,
  History,
  Play,
  Plus,
  Power,
  RefreshCw,
  X,
} from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Pagination } from "../../components/common/Pagination";
import { EmptyState } from "../../components/Empty";
import {
  useCreateScrapingSchedule,
  useDisableScrapingSchedule,
  useEnableScrapingSchedule,
  useRunScrapingScheduleNow,
  useStartManualExecution,
} from "../../hooks/mutations/travel";
import {
  useGnSuggestions,
  useParentExecutions,
  useScrapingSchedules,
} from "../../hooks/queries/travel";
import { useUser } from "../../hooks/queries/user";
import { useDebounce } from "../../hooks/shared/useDebounce";
import { problemMessage } from "../../lib/problem";
import type {
  ParentExecution,
  ParentExecutionStatus,
  ScrapingSchedule,
} from "../../models/travel";
import { formatDate } from "../../utils/helper";

const RECENT_RUN_LIMIT = 5;
const PAGE_SIZE = 5;

const scheduleStatusStyles = {
  enabled: "bg-green-100 text-green-700",
  disabled: "bg-gray-100 text-gray-700",
  deleted: "bg-red-100 text-red-700",
} as const;

const executionStatusStyles: Record<ParentExecutionStatus, string> = {
  discovering: "bg-brand-400/10 text-brand-400",
  running: "bg-brand-400/10 text-brand-400",
  succeeded: "bg-green-100 text-green-700",
  partial_failed: "bg-orange-100 text-orange-700",
  failed: "bg-red-100 text-red-700",
  cancelled: "bg-gray-100 text-gray-700",
};

function ScheduleStatusBadge({ schedule }: { schedule: ScrapingSchedule }) {
  const status = schedule.isDeleted
    ? "deleted"
    : schedule.isEnabled
      ? "enabled"
      : "disabled";

  return (
    <span
      className={`text-xs font-bold uppercase tracking-wider px-2.5 py-1 rounded-full ${scheduleStatusStyles[status]}`}
    >
      {status}
    </span>
  );
}

function ExecutionStatusBadge({ status }: { status: ParentExecutionStatus }) {
  return (
    <span
      className={`text-xs font-bold uppercase tracking-wider px-2.5 py-1 rounded-full ${executionStatusStyles[status]}`}
    >
      {status.replace("_", " ")}
    </span>
  );
}

function formatFrequency(schedule: ScrapingSchedule) {
  return `Every ${schedule.intervalDays} day${schedule.intervalDays === 1 ? "" : "s"}`;
}

function defaultNextRunLocal() {
  const next = new Date(Date.now() + 24 * 60 * 60 * 1000);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${next.getFullYear()}-${pad(next.getMonth() + 1)}-${pad(next.getDate())}T${pad(next.getHours())}:${pad(next.getMinutes())}`;
}

function formatGnScope(gnIdentifiers: string[]) {
  if (gnIdentifiers.length === 0) {
    return "All GN divisions";
  }
  return gnIdentifiers.join(", ");
}

interface GnDivisionSelectorProps {
  mode: "all" | "selected";
  onModeChange: (mode: "all" | "selected") => void;
  selected: string[];
  onSelectedChange: (next: string[]) => void;
  idPrefix: string;
}

function GnDivisionSelector({
  mode,
  onModeChange,
  selected,
  onSelectedChange,
  idPrefix,
}: GnDivisionSelectorProps) {
  const [gnQuery, setGnQuery] = useState("");
  const [showSuggestions, setShowSuggestions] = useState(false);
  const debouncedGn = useDebounce(gnQuery, 250);
  const gnSuggestionsQuery = useGnSuggestions(debouncedGn);

  const addGn = (code: string) => {
    const cleaned = code.trim();
    if (!cleaned) return;
    if (!selected.includes(cleaned)) {
      onSelectedChange([...selected, cleaned]);
    }
    setGnQuery("");
    setShowSuggestions(false);
  };

  const removeGn = (code: string) => {
    onSelectedChange(selected.filter((item) => item !== code));
  };

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-xs font-bold uppercase tracking-wider text-gray-600">
          GN divisions
        </span>
        <label className="inline-flex items-center gap-1.5 text-xs font-semibold text-gray-700 cursor-pointer">
          <input
            type="radio"
            name={`${idPrefix}-gn-mode`}
            checked={mode === "all"}
            onChange={() => onModeChange("all")}
            className="accent-brand-600"
          />
          All GN divisions
        </label>
        <label className="inline-flex items-center gap-1.5 text-xs font-semibold text-gray-700 cursor-pointer">
          <input
            type="radio"
            name={`${idPrefix}-gn-mode`}
            checked={mode === "selected"}
            onChange={() => onModeChange("selected")}
            className="accent-brand-600"
          />
          Selected GN divisions
        </label>
      </div>

      {mode === "selected" && (
        <div className="flex flex-col gap-2">
          <div className="relative">
            <input
              id={`${idPrefix}-gn-input`}
              type="text"
              autoComplete="off"
              value={gnQuery}
              onFocus={() => setShowSuggestions(true)}
              onBlur={() => setTimeout(() => setShowSuggestions(false), 150)}
              onChange={(e) => {
                setGnQuery(e.target.value);
                setShowSuggestions(true);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" && gnQuery.trim()) {
                  e.preventDefault();
                  addGn(gnQuery);
                }
              }}
              placeholder="Type 2+ letters, e.g. Galle Face or 498A"
              className="w-full px-3 py-2 rounded-lg border border-brand-200 bg-white text-sm text-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-400"
            />
            {showSuggestions &&
              debouncedGn.trim().length >= 2 &&
              (gnSuggestionsQuery.isLoading ||
                (gnSuggestionsQuery.data?.length ?? 0) > 0) && (
                <ul
                  role="listbox"
                  aria-label="GN area suggestions"
                  className="absolute z-20 left-0 right-0 mt-1 max-h-60 overflow-y-auto rounded-lg border border-brand-200 bg-white shadow-lg divide-y divide-brand-100"
                >
                  {gnSuggestionsQuery.isLoading && (
                    <li className="px-3 py-2 text-xs text-gray-500">
                      Searching GN areas...
                    </li>
                  )}
                  {(gnSuggestionsQuery.data ?? []).map((item) => (
                    <li key={`${item.gnIdentifier}-${item.name}-${item.dsd}`}>
                      <button
                        type="button"
                        onMouseDown={(e) => {
                          e.preventDefault();
                          addGn(item.gnIdentifier);
                        }}
                        className="w-full text-left px-3 py-2 text-sm hover:bg-brand-50 transition-colors cursor-pointer flex items-center justify-between gap-2"
                      >
                        <span className="font-semibold text-brand-600">
                          {item.name}
                        </span>
                        <span className="text-xs text-gray-500">
                          {[item.dsd, item.district].filter(Boolean).join(", ")}{" "}
                          ({item.gnIdentifier})
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
          </div>

          {selected.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {selected.map((code) => (
                <span
                  key={code}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-brand-400/10 text-brand-600 text-xs font-bold"
                >
                  {code}
                  <button
                    type="button"
                    onClick={() => removeGn(code)}
                    aria-label={`Remove ${code}`}
                    className="hover:text-red-600 cursor-pointer"
                  >
                    <X className="w-3 h-3" />
                  </button>
                </span>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export function Schedules() {
  const userQuery = useUser();
  const isAdmin = userQuery.data?.role === "admin";
  const schedulesQuery = useScrapingSchedules();
  const executionsQuery = useParentExecutions();
  const runNowMutation = useRunScrapingScheduleNow();
  const createScheduleMutation = useCreateScrapingSchedule();
  const startManualMutation = useStartManualExecution();
  const enableMutation = useEnableScrapingSchedule();
  const disableMutation = useDisableScrapingSchedule();
  const [runningScheduleId, setRunningScheduleId] = useState<string | null>(
    null,
  );
  const [page, setPage] = useState(1);
  const [togglingScheduleId, setTogglingScheduleId] = useState<string | null>(
    null,
  );
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [scheduleName, setScheduleName] = useState("");
  const [nextRunAt, setNextRunAt] = useState(defaultNextRunLocal);
  const [intervalDays, setIntervalDays] = useState(7);
  const [scheduleGnMode, setScheduleGnMode] = useState<"all" | "selected">(
    "all",
  );
  const [scheduleGnIds, setScheduleGnIds] = useState<string[]>([]);

  const [showManualForm, setShowManualForm] = useState(false);
  const [manualGnMode, setManualGnMode] = useState<"all" | "selected">("all");
  const [manualGnIds, setManualGnIds] = useState<string[]>([]);

  const schedules = schedulesQuery.data ?? [];
  const runningExecutions = (executionsQuery.data ?? []).filter(
    (execution) =>
      execution.status === "discovering" || execution.status === "running",
  );
  const runningExecutionScheduleIds = new Set(
    runningExecutions
      .map((execution) => execution.scheduleId)
      .filter((id): id is string => Boolean(id)),
  );
  const displayableSchedules = schedules.filter(
    (schedule) => !runningExecutionScheduleIds.has(schedule.id),
  );
  const totalCount = displayableSchedules.length;
  const totalPages = Math.max(1, Math.ceil(totalCount / PAGE_SIZE));
  const paginatedSchedules = displayableSchedules.slice(
    (page - 1) * PAGE_SIZE,
    page * PAGE_SIZE,
  );

  const handlePageChange = (nextPage: number) => {
    setPage(Math.max(1, Math.min(nextPage, totalPages)));
  };

  const enabledCount = schedules.filter(
    (schedule) => schedule.isEnabled && !schedule.isDeleted,
  ).length;
  const recentExecutions = [...(executionsQuery.data ?? [])]
    .sort((a, b) => (b.createdAt ?? "").localeCompare(a.createdAt ?? ""))
    .slice(0, RECENT_RUN_LIMIT);
  const activeRuns = runningExecutions.length;
  const scheduleNameById = new Map(
    schedules.map((schedule) => [schedule.id, schedule.name]),
  );

  const handleRunNow = async (schedule: ScrapingSchedule) => {
    setRunningScheduleId(schedule.id);
    try {
      const parent = await runNowMutation.mutateAsync(schedule.id);
      toast.success(
        `Queued "${schedule.name}". Execution ${parent.id.slice(0, 8)} is ${parent.status}.`,
      );
    } catch (error) {
      toast.error(problemMessage(error, `Failed to run "${schedule.name}".`));
    } finally {
      setRunningScheduleId(null);
    }
  };

  const handleToggleSchedule = async (schedule: ScrapingSchedule) => {
    setTogglingScheduleId(schedule.id);
    try {
      if (schedule.isEnabled) {
        await disableMutation.mutateAsync(schedule.id);
        toast.success(`Disabled "${schedule.name}".`);
      } else {
        await enableMutation.mutateAsync(schedule.id);
        toast.success(`Enabled "${schedule.name}".`);
      }
    } catch (error) {
      toast.error(
        problemMessage(error, `Failed to update "${schedule.name}".`),
      );
    } finally {
      setTogglingScheduleId(null);
    }
  };

  const handleCreateSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = scheduleName.trim();
    if (trimmed.length < 3 || trimmed.length > 120) {
      toast.error("Schedule name must be between 3 and 120 characters.");
      return;
    }
    const parsedDate = new Date(nextRunAt);
    if (Number.isNaN(parsedDate.getTime())) {
      toast.error("Please choose a valid next run date and time.");
      return;
    }
    if (scheduleGnMode === "selected" && scheduleGnIds.length === 0) {
      toast.error(
        "Select at least one GN division or choose All GN divisions.",
      );
      return;
    }
    try {
      const created = await createScheduleMutation.mutateAsync({
        name: trimmed,
        nextRunAt: parsedDate.toISOString(),
        intervalDays,
        gnIdentifiers: scheduleGnMode === "selected" ? scheduleGnIds : [],
      });
      toast.success(`Created schedule "${created.name}".`);
      setScheduleName("");
      setNextRunAt(defaultNextRunLocal());
      setIntervalDays(7);
      setScheduleGnMode("all");
      setScheduleGnIds([]);
      setShowCreateForm(false);
    } catch (error) {
      toast.error(problemMessage(error, "Failed to create schedule."));
    }
  };

  const handleStartManualJob = async (e: React.FormEvent) => {
    e.preventDefault();
    if (manualGnMode === "selected" && manualGnIds.length === 0) {
      toast.error(
        "Select at least one GN division or choose All GN divisions.",
      );
      return;
    }
    try {
      const parent = await startManualMutation.mutateAsync(
        manualGnMode === "selected" ? manualGnIds : [],
      );
      toast.success(
        `Started manual run #${parent.id.slice(0, 8)} (${parent.status}).`,
      );
      setManualGnMode("all");
      setManualGnIds([]);
      setShowManualForm(false);
    } catch (error) {
      toast.error(problemMessage(error, "Failed to start manual job."));
    }
  };

  return (
    <main className="max-w-5xl w-full mx-auto px-6 pb-16 flex flex-col gap-8">
      <header className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-brand-600">
            Scraping Schedules
          </h1>
          <p className="text-gray-700 mt-1">
            Review automated collection schedules and trigger a run on demand.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-bold uppercase tracking-wider text-brand-400 bg-brand-400/10 px-3 py-1.5 rounded-full">
            {schedules.length} schedule(s)
          </span>
          <span className="text-xs font-bold uppercase tracking-wider text-green-700 bg-green-100 px-3 py-1.5 rounded-full">
            {enabledCount} enabled
          </span>
          {activeRuns > 0 && (
            <span className="text-xs font-bold uppercase tracking-wider text-brand-600 bg-brand-200/50 px-3 py-1.5 rounded-full">
              {activeRuns} running
            </span>
          )}
        </div>
      </header>

      {userQuery.isSuccess && !isAdmin && (
        <div className="rounded-xl border border-brand-300 bg-brand-50 px-5 py-3.5 text-sm text-brand-700">
          Running a schedule now is restricted to administrators. You can still
          review schedules and recent runs.
        </div>
      )}

      <section className="bg-white rounded-xl shadow border border-brand-200/50 p-6 flex flex-col gap-4">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <CalendarClock className="w-5 h-5 text-brand-500" />
            <h2 className="text-lg font-bold text-brand-600">Schedules</h2>
          </div>
          {isAdmin && (
            <button
              type="button"
              onClick={() => setShowCreateForm((prev) => !prev)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-brand-600 text-white text-xs font-bold hover:bg-brand-700 transition-colors cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              {showCreateForm ? "Cancel" : "Create schedule"}
            </button>
          )}
        </div>

        {isAdmin && showCreateForm && (
          <form
            onSubmit={handleCreateSchedule}
            className="rounded-xl border border-brand-200 bg-brand-50/40 p-4 grid grid-cols-1 md:grid-cols-4 gap-3 items-end"
          >
            <div className="md:col-span-2 flex flex-col gap-1">
              <label
                htmlFor="schedule-name"
                className="text-xs font-bold uppercase tracking-wider text-gray-600"
              >
                Schedule name
              </label>
              <input
                id="schedule-name"
                type="text"
                required
                minLength={3}
                maxLength={120}
                value={scheduleName}
                onChange={(e) => setScheduleName(e.target.value)}
                placeholder="Weekly Place Discovery"
                className="px-3 py-2 rounded-lg border border-brand-200 bg-white text-sm text-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-400"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label
                htmlFor="schedule-next-run"
                className="text-xs font-bold uppercase tracking-wider text-gray-600"
              >
                Next run
              </label>
              <input
                id="schedule-next-run"
                type="datetime-local"
                required
                value={nextRunAt}
                onChange={(e) => setNextRunAt(e.target.value)}
                className="px-3 py-2 rounded-lg border border-brand-200 bg-white text-sm text-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-400"
              />
            </div>
            <div className="flex items-end gap-2">
              <div className="flex-1 flex flex-col gap-1">
                <label
                  htmlFor="schedule-interval"
                  className="text-xs font-bold uppercase tracking-wider text-gray-600"
                >
                  Interval (days)
                </label>
                <input
                  id="schedule-interval"
                  type="number"
                  min={1}
                  required
                  value={intervalDays}
                  onChange={(e) =>
                    setIntervalDays(Math.max(1, Number(e.target.value) || 1))
                  }
                  className="w-full px-3 py-2 rounded-lg border border-brand-200 bg-white text-sm text-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-400"
                />
              </div>
              <button
                type="submit"
                disabled={createScheduleMutation.isPending}
                className="px-4 py-2 rounded-lg bg-brand-600 text-white text-xs font-bold hover:bg-brand-700 disabled:opacity-40 transition-colors cursor-pointer"
              >
                {createScheduleMutation.isPending ? "Saving..." : "Save"}
              </button>
            </div>
            <div className="md:col-span-4 pt-1">
              <GnDivisionSelector
                mode={scheduleGnMode}
                onModeChange={setScheduleGnMode}
                selected={scheduleGnIds}
                onSelectedChange={setScheduleGnIds}
                idPrefix="schedule"
              />
            </div>
          </form>
        )}

        <div className="rounded-xl border border-brand-200/50 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-brand-100/50 bg-brand-50/40">
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    SCHEDULE
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    FREQUENCY
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    NEXT RUN
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    STATUS
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    ACTIONS
                  </th>
                </tr>
              </thead>
              <tbody>
                {schedulesQuery.isLoading && (
                  <tr>
                    <td
                      colSpan={5}
                      className="px-4 py-8 text-center text-gray-500"
                    >
                      Loading schedules...
                    </td>
                  </tr>
                )}
                {schedulesQuery.isError && (
                  <tr>
                    <td
                      colSpan={5}
                      className="px-4 py-8 text-center text-red-600"
                    >
                      {problemMessage(
                        schedulesQuery.error,
                        "Failed to load schedules.",
                      )}
                    </td>
                  </tr>
                )}
                {!schedulesQuery.isLoading &&
                  !schedulesQuery.isError &&
                  paginatedSchedules.map((schedule) => {
                    const isRunning = runningScheduleId === schedule.id;
                    return (
                      <tr
                        key={schedule.id}
                        className="border-b border-brand-100/50 hover:bg-brand-50/40 transition-colors"
                      >
                        <td className="px-4 py-3">
                          <p className="text-sm font-bold text-brand-600">
                            {schedule.name}
                          </p>
                          <p className="text-xs text-gray-500">
                            {formatGnScope(schedule.gnIdentifiers)} ·{" "}
                            <span className="font-mono">
                              {schedule.id.slice(0, 8)}
                            </span>
                          </p>
                        </td>
                        <td className="px-4 py-3 text-gray-700">
                          <span className="capitalize">
                            {schedule.frequency}
                          </span>
                          <p className="text-xs text-gray-500">
                            {formatFrequency(schedule)}
                          </p>
                        </td>
                        <td className="px-4 py-3 text-gray-700">
                          {formatDate(schedule.nextRunAt)}
                        </td>
                        <td className="px-4 py-3">
                          <ScheduleStatusBadge schedule={schedule} />
                        </td>
                        <td className="px-4 py-3">
                          {isAdmin ? (
                            <div className="flex items-center gap-2">
                              <button
                                type="button"
                                disabled={
                                  schedule.isDeleted ||
                                  !schedule.isEnabled ||
                                  isRunning
                                }
                                onClick={() => handleRunNow(schedule)}
                                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-brand-400/10 text-brand-500 text-xs font-bold hover:bg-brand-400/20 disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
                                aria-label={`Run ${schedule.name} now`}
                                title={
                                  !schedule.isEnabled
                                    ? "Schedule is disabled. Enable it first."
                                    : "Run this schedule now"
                                }
                              >
                                <Play className="w-3.5 h-3.5" />
                                {isRunning ? "Queueing..." : "Run"}
                              </button>
                              <button
                                type="button"
                                disabled={
                                  schedule.isDeleted ||
                                  togglingScheduleId === schedule.id
                                }
                                onClick={() => handleToggleSchedule(schedule)}
                                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-gray-100 text-gray-600 text-xs font-bold hover:bg-gray-200 disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
                                aria-label={
                                  schedule.isEnabled
                                    ? `Disable ${schedule.name}`
                                    : `Enable ${schedule.name}`
                                }
                                title={
                                  schedule.isEnabled
                                    ? "Disable this schedule"
                                    : "Enable this schedule"
                                }
                              >
                                <Power className="w-3.5 h-3.5" />
                                {togglingScheduleId === schedule.id
                                  ? "Updating..."
                                  : schedule.isEnabled
                                    ? "Disable"
                                    : "Enable"}
                              </button>
                            </div>
                          ) : (
                            <span
                              className="text-xs text-gray-400"
                              title="Only administrators can run schedules"
                            >
                              Admin only
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                {!schedulesQuery.isLoading &&
                  !schedulesQuery.isError &&
                  totalCount === 0 && (
                    <tr>
                      <td colSpan={5} className="px-4 py-12 text-center">
                        <EmptyState
                          message="No scraping schedules found."
                          subMessage="Schedules appear here once they are created."
                        />
                      </td>
                    </tr>
                  )}
              </tbody>
            </table>
          </div>
        </div>
        {totalCount > 0 && (
          <Pagination
            currentPage={page}
            totalCount={totalCount}
            pageSize={PAGE_SIZE}
            onPageChange={handlePageChange}
          />
        )}
      </section>

      <section className="bg-white rounded-xl shadow border border-brand-200/50 p-6 flex flex-col gap-4">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <RefreshCw className="w-5 h-5 text-brand-500" />
            <h2 className="text-lg font-bold text-brand-600">
              Running schedules
            </h2>
          </div>
        </div>

        <div className="rounded-xl border border-brand-200/50 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-brand-100/50 bg-brand-50/40">
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    SCHEDULE
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    STATUS
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    TRIGGER
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    STARTED
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    PROGRESS
                  </th>
                </tr>
              </thead>
              <tbody>
                {executionsQuery.isLoading && (
                  <tr>
                    <td
                      colSpan={5}
                      className="px-4 py-8 text-center text-gray-500"
                    >
                      Loading running schedules...
                    </td>
                  </tr>
                )}
                {executionsQuery.isError && (
                  <tr>
                    <td
                      colSpan={5}
                      className="px-4 py-8 text-center text-red-600"
                    >
                      {problemMessage(
                        executionsQuery.error,
                        "Failed to load running schedules.",
                      )}
                    </td>
                  </tr>
                )}
                {!executionsQuery.isLoading &&
                  !executionsQuery.isError &&
                  runningExecutions.map((execution) => (
                    <tr
                      key={execution.id}
                      className="border-b border-brand-100/50 hover:bg-brand-50/40 transition-colors"
                    >
                      <td className="px-4 py-3 text-gray-700">
                        <p className="text-sm font-bold text-brand-600">
                          {scheduleNameById.get(execution.scheduleId ?? "") ??
                            execution.scheduleId?.slice(0, 8) ??
                            "—"}
                        </p>
                      </td>
                      <td className="px-4 py-3">
                        <ExecutionStatusBadge status={execution.status} />
                      </td>
                      <td className="px-4 py-3 text-gray-700 capitalize">
                        {execution.triggerType}
                      </td>
                      <td className="px-4 py-3 text-gray-700">
                        {execution.startedAt
                          ? formatDate(execution.startedAt)
                          : "—"}
                      </td>
                      <td className="px-4 py-3 text-gray-700">
                        {execution.succeededCount}/{execution.totalCount}
                        {execution.failedCount > 0 && (
                          <span className="text-red-600 ml-1">
                            · {execution.failedCount} failed
                          </span>
                        )}
                        {execution.cancelledCount > 0 && (
                          <span className="text-gray-500 ml-1">
                            · {execution.cancelledCount} cancelled
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                {!executionsQuery.isLoading &&
                  !executionsQuery.isError &&
                  runningExecutions.length === 0 && (
                    <tr>
                      <td colSpan={5} className="px-4 py-12 text-center">
                        <EmptyState
                          message="No running schedules."
                          subMessage="Schedules currently being executed appear here."
                        />
                      </td>
                    </tr>
                  )}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="bg-white rounded-xl shadow border border-brand-200/50 p-6 flex flex-col gap-4">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <History className="w-5 h-5 text-brand-500" />
            <h2 className="text-lg font-bold text-brand-600">Recent runs</h2>
          </div>
          {isAdmin && (
            <button
              type="button"
              onClick={() => setShowManualForm((prev) => !prev)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-brand-400/10 text-brand-500 text-xs font-bold hover:bg-brand-400/20 transition-colors cursor-pointer"
            >
              <Play className="w-3.5 h-3.5" />
              {showManualForm ? "Cancel" : "Create manual job"}
            </button>
          )}
        </div>

        {isAdmin && showManualForm && (
          <form
            onSubmit={handleStartManualJob}
            className="rounded-xl border border-brand-200 bg-brand-50/40 p-4 flex flex-col gap-3"
          >
            <GnDivisionSelector
              mode={manualGnMode}
              onModeChange={setManualGnMode}
              selected={manualGnIds}
              onSelectedChange={setManualGnIds}
              idPrefix="manual"
            />
            <div className="flex justify-end">
              <button
                type="submit"
                disabled={startManualMutation.isPending}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-brand-600 text-white text-xs font-bold hover:bg-brand-700 disabled:opacity-40 transition-colors cursor-pointer"
              >
                <Play className="w-3.5 h-3.5" />
                {startManualMutation.isPending ? "Starting..." : "Start job"}
              </button>
            </div>
          </form>
        )}

        <div className="rounded-xl border border-brand-200/50 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-brand-100/50 bg-brand-50/40">
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    RUN
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    TRIGGER
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    STATUS
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    SCHEDULE
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    JOBS
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    STARTED
                  </th>
                </tr>
              </thead>
              <tbody>
                {executionsQuery.isLoading && (
                  <tr>
                    <td
                      colSpan={6}
                      className="px-4 py-8 text-center text-gray-500"
                    >
                      Loading recent runs...
                    </td>
                  </tr>
                )}
                {!executionsQuery.isLoading &&
                  recentExecutions.map((execution: ParentExecution) => (
                    <tr
                      key={execution.id}
                      className="border-b border-brand-100/50 hover:bg-brand-50/40 transition-colors"
                    >
                      <td className="px-4 py-3 font-mono text-xs text-gray-700">
                        #{execution.id.slice(0, 8)}
                      </td>
                      <td className="px-4 py-3 text-gray-700 capitalize">
                        {execution.triggerType}
                      </td>
                      <td className="px-4 py-3">
                        <ExecutionStatusBadge status={execution.status} />
                      </td>
                      <td className="px-4 py-3 text-gray-700">
                        {execution.scheduleId
                          ? (scheduleNameById.get(execution.scheduleId) ??
                            execution.scheduleId.slice(0, 8))
                          : formatGnScope(execution.gnIdentifiers)}
                      </td>
                      <td className="px-4 py-3 text-gray-700">
                        {execution.succeededCount}/{execution.totalCount}
                        {execution.failedCount > 0 && (
                          <span className="text-red-600">
                            {" "}
                            · {execution.failedCount} failed
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-gray-700">
                        {execution.startedAt || execution.createdAt
                          ? formatDate(
                              execution.startedAt ?? execution.createdAt ?? "",
                            )
                          : "—"}
                      </td>
                    </tr>
                  ))}
                {!executionsQuery.isLoading &&
                  recentExecutions.length === 0 && (
                    <tr>
                      <td colSpan={6} className="px-4 py-12 text-center">
                        <EmptyState
                          message="No runs yet."
                          subMessage="Run a schedule to see its execution history here."
                        />
                      </td>
                    </tr>
                  )}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </main>
  );
}
