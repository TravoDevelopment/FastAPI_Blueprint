import { Link } from "@tanstack/react-router";
import {
  Building2,
  CalendarClock,
  Check,
  ChevronRight,
  MapPin,
  Play,
} from "lucide-react";

function StatCard({
  icon: Icon,
  label,
  value,
  note,
  color,
}: {
  icon: React.ComponentType<{ size?: number }>;
  label: string;
  value: string;
  note: string;
  color: "blue" | "green" | "purple" | "orange";
}) {
  const bgColors = {
    blue: "bg-brand-400/10 text-brand-400",
    green: "bg-green-100 text-green-600",
    purple: "bg-purple-100 text-purple-600",
    orange: "bg-orange-100 text-orange-600",
  };
  return (
    <div className="bg-white rounded-xl shadow border border-brand-200/50 p-5">
      <div
        className={`w-10 h-10 rounded-lg flex items-center justify-center mb-3 ${bgColors[color]}`}
      >
        <Icon size={18} />
      </div>
      <p className="text-xs font-bold uppercase tracking-wider text-gray-500 mb-1">
        {label}
      </p>
      <p className="text-2xl font-bold text-brand-600 mb-1">{value}</p>
      <p className="text-xs text-gray-500">{note}</p>
    </div>
  );
}

function StatusBadge({
  value,
  color,
}: {
  value: string;
  color: "green" | "blue" | "orange" | "red";
}) {
  const styles = {
    green: "bg-green-100 text-green-700",
    blue: "bg-brand-400/10 text-brand-400",
    orange: "bg-orange-100 text-orange-700",
    red: "bg-red-100 text-red-700",
  };
  return (
    <span
      className={`text-xs font-bold uppercase tracking-wider px-2.5 py-1 rounded-full ${styles[color]}`}
    >
      {value}
    </span>
  );
}

const activities = [
  {
    title: "Place collection",
    place: "Sigiriya GN Division",
    status: "Completed",
    color: "green" as const,
    time: "09:42 AM",
  },
  {
    title: "Facilities schedule",
    place: "Sigiriya — Hotels",
    status: "Running",
    color: "blue" as const,
    time: "09:30 AM",
  },
  {
    title: "Place approval",
    place: "Minneriya National Park",
    status: "Approved",
    color: "green" as const,
    time: "Yesterday",
  },
];

const quickActions = [
  {
    to: "/places",
    label: "Review places",
    description: "Approve or reject collected places",
    icon: MapPin,
    color: "blue" as const,
  },
  {
    to: "/facilities",
    label: "Manage facilities",
    description: "View schedules and job details",
    icon: Building2,
    color: "purple" as const,
  },
  {
    to: "/schedules",
    label: "Run schedules",
    description: "Review and trigger collection schedules",
    icon: CalendarClock,
    color: "blue" as const,
  },
];

export function Dashboard() {
  return (
    <main className="max-w-5xl w-full mx-auto px-6 pb-16 flex flex-col gap-8">
      <header className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-brand-600">Dashboard</h1>
          <p className="text-gray-700 mt-1">
            Here&apos;s what&apos;s happening across your travel data.
          </p>
        </div>
        <span className="text-xs font-bold uppercase tracking-wider text-brand-400 bg-brand-400/10 px-3 py-1.5 rounded-full">
          Tuesday, 01 December 2026
        </span>
      </header>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <StatCard
          icon={MapPin}
          label="Collected places"
          value="128"
          note="+12 this month"
          color="blue"
        />
        <StatCard
          icon={Check}
          label="Approved places"
          value="96"
          note="75% of total"
          color="green"
        />
        <StatCard
          icon={Building2}
          label="Facilities"
          value="342"
          note="Across 18 categories"
          color="purple"
        />
        <StatCard
          icon={Play}
          label="Active jobs"
          value="3"
          note="2 schedules running"
          color="orange"
        />
      </div>

      <div className="grid gap-6 md:grid-cols-12">
        <section className="md:col-span-7 bg-white rounded-xl shadow border border-brand-200/50 p-6">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h3 className="text-lg font-bold text-brand-600">
                Recent collection activity
              </h3>
              <p className="text-sm text-gray-600">
                Latest updates from your workspace
              </p>
            </div>
            <Link
              to="/places"
              className="text-sm font-bold text-brand-400 hover:underline"
            >
              View all
            </Link>
          </div>
          <div className="space-y-4">
            {activities.map((item, i) => (
              <div
                key={i}
                className="flex items-center gap-4 pt-4 border-t border-brand-100/50 first:pt-0 first:border-0"
              >
                <div className="shrink-0 w-9 h-9 rounded-lg bg-brand-400/10 flex items-center justify-center text-brand-400">
                  <MapPin className="w-5 h-5" />
                </div>
                <div className="flex-1">
                  <p className="text-sm font-bold text-brand-600">
                    {item.title}
                  </p>
                  <p className="text-xs text-gray-600">{item.place}</p>
                </div>
                <StatusBadge value={item.status} color={item.color} />
                <span className="text-xs text-gray-500">{item.time}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="md:col-span-5 bg-white rounded-xl shadow border border-brand-200/50 p-6">
          <h3 className="text-lg font-bold text-brand-600 mb-6">
            Quick actions
          </h3>
          <div className="space-y-3">
            {quickActions.map((action) => (
              <Link key={action.label} to={action.to} className="block">
                <button className="w-full flex items-center gap-3 px-4 py-3.5 text-left rounded-lg border border-brand-200/50 bg-white hover:bg-brand-50 transition-colors">
                  <div
                    className={`w-8 h-8 rounded-lg flex items-center justify-center ${action.color === "blue" ? "bg-brand-400/10 text-brand-400" : "bg-purple-100 text-purple-600"}`}
                  >
                    <action.icon className="w-4 h-4" />
                  </div>
                  <div>
                    <p className="text-sm font-bold text-brand-600">
                      {action.label}
                    </p>
                    <p className="text-xs text-gray-600">
                      {action.description}
                    </p>
                  </div>
                  <ChevronRight className="w-4 h-4 ml-auto text-gray-400" />
                </button>
              </Link>
            ))}
          </div>
        </section>
      </div>
    </main>
  );
}
