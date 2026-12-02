import { useState } from "react";
import { Search as SearchIcon, Check, X } from "lucide-react";
import { Search } from "../../components/Search";
import { EmptyState } from "../../components/Empty";
import { Button } from "../../components/common/Button";

const seedPlaces = [
  {
    id: "PL-001",
    name: "Pidurangala Rock",
    division: "Sigiriya",
    category: "Hiking, Viewpoint",
    status: "Pending",
    location: "7.9672, 80.7603",
  },
  {
    id: "PL-002",
    name: "Minneriya National Park",
    division: "Habarana",
    category: "Wildlife, Nature",
    status: "Approved",
    location: "8.0385, 80.8833",
  },
  {
    id: "PL-003",
    name: "Dambulla Cave Temple",
    division: "Dambulla",
    category: "Culture, Heritage",
    status: "Pending",
    location: "7.8567, 80.6492",
  },
];

function StatusBadge({ value }: { value: string }) {
  const styles: Record<string, string> = {
    Approved: "bg-green-100 text-green-700",
    Pending: "bg-orange-100 text-orange-700",
    Rejected: "bg-red-100 text-red-700",
  };
  return (
    <span
      className={`text-xs font-bold uppercase tracking-wider px-2.5 py-1 rounded-full ${styles[value] ?? "bg-gray-100 text-gray-700"}`}
    >
      {value}
    </span>
  );
}

export function Places() {
  const [items, setItems] = useState(seedPlaces);
  const [q, setQ] = useState("");
  const [division, setDivision] = useState("All divisions");

  const filtered = items.filter(
    (x) =>
      (x.name.toLowerCase().includes(q.toLowerCase()) ||
        x.category.toLowerCase().includes(q.toLowerCase())) &&
      (division === "All divisions" || x.division === division),
  );

  const update = (id: string, status: string) => {
    setItems(items.map((x) => (x.id === id ? { ...x, status } : x)));
  };

  return (
    <main className="max-w-5xl w-full mx-auto px-6 pb-16 flex flex-col gap-8">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-brand-600">
            Place Collection
          </h1>
          <p className="text-gray-700 mt-1">
            Collect and review destinations by Grama Niladhari division.
          </p>
        </div>
        <Button
          onClick={() =>
            alert("Demo: place collection request submitted.")
          }
        >
          ＋ Start collection
        </Button>
      </div>

      <div className="bg-white rounded-xl shadow border border-brand-200/50 p-6 flex flex-col gap-4">
        <div className="flex flex-col md:flex-row gap-4 items-start md:items-center">
          <div className="w-full md:w-auto flex-1">
            <Search
              placeholder="Search places or categories..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>
          <select
            value={division}
            onChange={(e) => setDivision(e.target.value)}
            className="w-full md:w-auto border border-brand-200 rounded-lg px-3 py-2 bg-white text-sm text-gray-700 focus:border-brand-400 outline-none"
          >
            <option>All divisions</option>
            <option>Sigiriya</option>
            <option>Habarana</option>
            <option>Dambulla</option>
          </select>
          <Button variant="outline" onClick={() => {}}>
            <SearchIcon className="w-4 h-4 mr-2" /> Filters
          </Button>
        </div>

        <div className="bg-white rounded-xl shadow border border-brand-200/50 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-brand-100/50">
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    PLACE
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    GN DIVISION
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    CATEGORIES
                  </th>
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    GIS LOCATION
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
                {filtered.map((x) => (
                  <tr
                    key={x.id}
                    className="border-b border-brand-100/50 hover:bg-brand-50 transition-colors"
                  >
                    <td className="px-4 py-3">
                      <div>
                        <p className="text-sm font-bold text-brand-600">
                          {x.name}
                        </p>
                        <p className="text-xs text-gray-500">{x.id}</p>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-gray-700">
                      {x.division}
                    </td>
                    <td className="px-4 py-3 text-gray-700">
                      {x.category}
                    </td>
                    <td className="px-4 py-3 text-gray-700 font-mono text-xs">
                      {x.location}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={x.status} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex gap-2">
                        <button
                          onClick={() => update(x.id, "Approved")}
                          className="w-8 h-8 rounded-lg bg-green-100 text-green-600 flex items-center justify-center hover:bg-green-200 transition-colors"
                          title="Approve"
                        >
                          <Check className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => update(x.id, "Rejected")}
                          className="w-8 h-8 rounded-lg bg-red-100 text-red-600 flex items-center justify-center hover:bg-red-200 transition-colors"
                          title="Reject"
                        >
                          <X className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
                {filtered.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-4 py-12 text-center">
                      <EmptyState
                        message="No places match your search."
                        subMessage="Try adjusting your search or filter criteria."
                      />
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          {filtered.length > 0 && (
            <div className="px-4 py-3 border-t border-brand-100/50 flex items-center justify-between">
              <span className="text-xs font-bold text-gray-500">
                {filtered.length} place(s)
              </span>
              <span className="text-xs font-bold uppercase tracking-wider text-brand-400 bg-brand-400/10 px-2.5 py-1 rounded-full">
                {filtered.length}
              </span>
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
