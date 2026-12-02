import { useState } from "react";
import { Search as SearchIcon } from "lucide-react";
import { useNavigate } from "@tanstack/react-router";
import { Search } from "../../components/Search";
import { Button } from "../../components/common/Button";

const schedules = [
  {
    id: "SCH-2026-001",
    name: "Sigiriya facilities collection",
    date: "01 Dec 2026 · 09:30",
    status: "Completed",
    parents: [
      {
        id: "PJ-001",
        name: "Sigiriya — Hotels",
        status: "Completed",
        children: ["CJ-001", "CJ-002"],
      },
      {
        id: "PJ-002",
        name: "Sigiriya — Restaurants",
        status: "Running",
        children: ["CJ-003"],
      },
    ],
  },
  {
    id: "SCH-2026-002",
    name: "Dambulla facilities collection",
    date: "01 Dec 2026 · 10:15",
    status: "Running",
    parents: [
      {
        id: "PJ-003",
        name: "Dambulla — Hotels",
        status: "Running",
        children: ["CJ-004"],
      },
    ],
  },
];

function StatusBadge({ value }: { value: string }) {
  const styles: Record<string, string> = {
    Approved: "bg-green-100 text-green-700",
    Pending: "bg-orange-100 text-orange-700",
    Rejected: "bg-red-100 text-red-700",
    Completed: "bg-green-100 text-green-700",
    Running: "bg-brand-400/10 text-brand-400",
  };
  return (
    <span
      className={`text-xs font-bold uppercase tracking-wider px-2.5 py-1 rounded-full ${styles[value] ?? "bg-gray-100 text-gray-700"}`}
    >
      {value}
    </span>
  );
}

export function Facilities() {
  const [q, setQ] = useState("");
  const [expanded, setExpanded] = useState<string | null>("SCH-2026-001");
  const navigate = useNavigate();

  const list = schedules.filter(
    (s) =>
      s.name.toLowerCase().includes(q.toLowerCase()) ||
      s.id.toLowerCase().includes(q.toLowerCase()),
  );

  return (
    <main className="max-w-5xl w-full mx-auto px-6 pb-16 flex flex-col gap-8">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-brand-600">
            Facilities Collection
          </h1>
          <p className="text-gray-700 mt-1">
            Manage collection schedules, parent jobs and child jobs.
          </p>
        </div>
        <Button
          onClick={() =>
            alert("Demo: a new facilities schedule has been requested.")
          }
        >
          ＋ Start schedule
        </Button>
      </div>

      <div className="bg-white rounded-xl shadow border border-brand-200/50 p-6 flex flex-col gap-4">
        <div className="flex flex-col md:flex-row gap-4 items-start md:items-center">
          <div className="w-full md:w-auto flex-1">
            <Search
              placeholder="Search schedules..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>
          <Button variant="outline" onClick={() => {}}>
            <SearchIcon className="w-4 h-4 mr-2" /> Filters
          </Button>
        </div>

        {list.map((s) => (
          <section
            key={s.id}
            className="bg-white rounded-xl shadow border border-brand-200/50 overflow-hidden"
          >
            <div
              className="flex items-center gap-3 px-6 py-4 border-b border-brand-100/50"
            >
              <button
                onClick={() =>
                  setExpanded(expanded === s.id ? null : s.id)
                }
                className="w-6 h-6 rounded border border-brand-200/50 flex items-center justify-center text-sm font-bold text-gray-600 hover:bg-brand-50 transition-colors"
              >
                {expanded === s.id ? "−" : "+"}
              </button>
              <div className="flex-1">
                <p className="text-sm font-bold text-brand-600">{s.name}</p>
                <p className="text-xs text-gray-600 font-mono">
                  {s.id} · {s.date}
                </p>
              </div>
              <span className="text-xs font-bold uppercase tracking-wider text-brand-400 bg-brand-400/10 px-2 py-1 rounded">
                Manual
              </span>
              <StatusBadge value={s.status} />
            </div>

            {expanded === s.id && (
              <div className="px-6 pb-4">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-gray-500">
                    PARENT JOBS
                  </h4>
                  <span className="text-xs text-gray-500">
                    {s.parents.length} jobs
                  </span>
                </div>
                {s.parents.map((p) => (
                  <div
                    key={p.id}
                    className="border-l-2 border-brand-200/50 pl-4 mb-6"
                  >
                    <div className="flex items-center gap-3 mb-2">
                      <span className="text-yellow-500 text-xl">▣</span>
                      <div className="flex-1">
                        <p className="text-sm font-bold text-brand-600">
                          {p.name}
                        </p>
                        <p className="text-xs text-gray-600 font-mono">
                          {p.id} · {p.children.length} child jobs
                        </p>
                      </div>
                      <StatusBadge value={p.status} />
                    </div>
                    {p.children.map((id) => (
                      <div
                        key={id}
                        className="flex items-center gap-3 px-3 py-2.5 rounded-lg bg-brand-50 border border-brand-100/50 mb-2"
                      >
                        <span className="text-xs text-gray-400">↳</span>
                        <span className="text-gray-400 text-sm">▤</span>
                        <div
                          className="flex-1 cursor-pointer hover:bg-brand-50 rounded p-1"
                          onClick={() => navigate({ to: `/job/${id}` })}
                        >
                          <div className="flex items-center gap-2">
                            <div>
                              <p className="text-sm font-bold text-brand-600">
                                {id}
                              </p>
                              <p className="text-xs text-gray-600">
                                Click to view fetched facility details
                              </p>
                            </div>
                            <StatusBadge
                              value={
                                id === "CJ-002"
                                  ? "Approved"
                                  : id === "CJ-004"
                                    ? "Rejected"
                                    : "Pending"
                              }
                            />
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            )}
          </section>
        ))}
      </div>
    </main>
  );
}
