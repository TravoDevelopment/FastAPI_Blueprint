import { useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { ArrowLeft, Building2, MapPinned, ExternalLink, CircleHelp, Check, X } from "lucide-react";
import { Button } from "../../components/common/Button";

const seedFacilities = [
  {
    id: "CJ-001",
    name: "Sigiriya Village Hotel",
    place: "Sigiriya",
    category: "Hotel",
    status: "Pending",
    location: "7.9510, 80.7520",
    description:
      "Accommodation close to the Sigiriya Rock Fortress, with garden surroundings and guest facilities.",
    url: "https://example.com/sigiriya-village",
    phone: "+94 66 228 6000",
    address: "Sigiriya, Central Province, Sri Lanka",
    website: "https://example.com/sigiriya-village",
  },
  {
    id: "CJ-002",
    name: "Hotel Sigiriya",
    place: "Sigiriya",
    category: "Hotel",
    status: "Approved",
    location: "7.9540, 80.7550",
    description:
      "Hotel with views of the Sigiriya Rock Fortress and on-site dining facilities.",
    url: "https://example.com/hotel-sigiriya",
    phone: "+94 66 228 6000",
    address: "Sigiriya, Sri Lanka",
    website: "https://example.com/hotel-sigiriya",
  },
  {
    id: "CJ-003",
    name: "Heritage Restaurant",
    place: "Sigiriya",
    category: "Restaurant",
    status: "Pending",
    location: "7.9560, 80.7590",
    description:
      "Restaurant offering Sri Lankan dishes for visitors to the area.",
    url: "https://example.com/heritage-food",
    phone: "Not provided",
    address: "Sigiriya, Sri Lanka",
    website: "https://example.com/heritage-food",
  },
  {
    id: "CJ-004",
    name: "Dambulla Guest House",
    place: "Dambulla",
    category: "Hotel",
    status: "Rejected",
    location: "7.8610, 80.6500",
    description: "Guest house in the Dambulla area.",
    url: "https://example.com/dambulla-guest",
    phone: "Not provided",
    address: "Dambulla, Sri Lanka",
    website: "https://example.com/dambulla-guest",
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

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white rounded-lg border border-brand-200/50 p-3">
      <p className="text-xs font-bold uppercase tracking-wider text-gray-500 mb-1">
        {label}
      </p>
      <p className="text-sm font-bold text-brand-600">{value}</p>
    </div>
  );
}

interface JobDetailsRouteProps {
  jobId: string;
}

export function JobDetailsRoute({ jobId }: JobDetailsRouteProps) {
  const navigate = useNavigate();
  const item =
    seedFacilities.find((x) => x.id === jobId) ?? seedFacilities[0];
  const [status, setStatus] = useState(item.status);
  const [tab, setTab] = useState("Overview");

  return (
    <main className="max-w-5xl w-full mx-auto px-6 pb-16 flex flex-col gap-6">
      <div className="flex items-center gap-4 mb-2">
        <button
          onClick={() => navigate({ to: "/facilities" })}
          className="flex items-center gap-2 text-sm font-bold text-brand-400 hover:underline"
        >
          <ArrowLeft className="w-4 h-4" /> Back to facilities
        </button>
        <span className="text-xs text-gray-500 font-mono">
          Facilities / Schedule / Child job / {item.id}
        </span>
      </div>

      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h2 className="text-xs font-bold uppercase tracking-wider text-brand-400">
            CHILD JOB DETAILS
          </h2>
          <h1 className="text-2xl font-bold text-brand-600">{item.name}</h1>
          <p className="text-gray-700 text-sm mt-1">
            Review the result returned by the facility collection job ·
            {item.id}
          </p>
        </div>
        <StatusBadge value="Completed" />
      </div>

      <div className="grid grid-cols-4 gap-3 mb-6">
        <div className="col-span-1 bg-white rounded-lg border border-brand-200/50 p-3">
          <p className="text-xs font-bold uppercase tracking-wider text-gray-500 mb-1">
            JOB ID
          </p>
          <p className="text-sm font-bold text-brand-600 font-mono">
            {item.id}
          </p>
        </div>
        <div className="col-span-1 bg-white rounded-lg border border-brand-200/50 p-3">
          <p className="text-xs font-bold uppercase tracking-wider text-gray-500 mb-1">
            PLACE
          </p>
          <p className="text-sm font-bold text-brand-600">{item.place}</p>
        </div>
        <div className="col-span-1 bg-white rounded-lg border border-brand-200/50 p-3">
          <p className="text-xs font-bold uppercase tracking-wider text-gray-500 mb-1">
            CATEGORY
          </p>
          <p className="text-sm font-bold text-brand-600">{item.category}</p>
        </div>
        <div className="col-span-1 bg-white rounded-lg border border-brand-200/50 p-3">
          <p className="text-xs font-bold uppercase tracking-wider text-gray-500 mb-1">
            REVIEW STATUS
          </p>
          <StatusBadge value={status} />
        </div>
      </div>

      <div className="flex gap-4 border-b border-brand-200/50 pb-3 mb-6">
        {["Overview", "Location", "Source"].map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-3 py-2 text-xs font-bold border-b-2 transition-colors ${
              tab === t
                ? "border-brand-400 text-brand-400"
                : "border-transparent text-gray-500 hover:text-brand-600"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "Overview" && (
        <div className="grid lg:grid-cols-12 gap-6">
          <section className="lg:col-span-8 bg-white rounded-xl shadow border border-brand-200/50 p-6">
            <div className="flex items-center justify-between mb-6">
              <div>
                <h3 className="text-lg font-bold text-brand-600">
                  Facility information
                </h3>
                <p className="text-sm text-gray-600">
                  Details fetched for this child job
                </p>
              </div>
              <span className="text-xs font-bold uppercase tracking-wider bg-green-100 text-green-700 px-2.5 py-1 rounded-full">
                Fetch completed
              </span>
            </div>

            <div className="grid lg:grid-cols-2 gap-6 mb-6">
              <div className="h-32 rounded-lg bg-gradient-to-br from-brand-50 to-brand-100 flex flex-col items-center justify-center gap-2">
                <Building2 className="w-10 h-10 text-brand-400 mb-1" />
                <span className="text-xs text-gray-500 uppercase">
                  Facility image preview
                </span>
              </div>
              <div>
                <span className="text-xs font-bold uppercase tracking-wider text-gray-500 block mb-1">
                  {item.category.toUpperCase()}
                </span>
                <h2 className="text-xl font-bold text-brand-600 mb-2">
                  {item.name}
                </h2>
                <p className="text-sm text-gray-700 leading-relaxed mb-3">
                  {item.description}
                </p>
                <StatusBadge value={status} />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <Info label="Facility name" value={item.name} />
              <Info label="Place" value={item.place} />
              <Info label="Category" value={item.category} />
              <Info label="Phone" value={item.phone} />
              <Info label="Address" value={item.address} />
              <Info label="GIS coordinates" value={item.location} />
            </div>

            <div className="mt-6 bg-brand-50 rounded-lg border border-brand-100/50 p-4 flex items-center gap-3">
              <ExternalLink className="w-5 h-5 text-brand-400" />
              <div className="flex-1">
                <p className="text-xs font-bold uppercase tracking-wider text-brand-600 mb-1">
                  Trusted source URL
                </p>
                <a
                  href={item.url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-sm text-brand-400 hover:underline break-all"
                >
                  {item.url}
                </a>
              </div>
              <ExternalLink className="w-4 h-4 text-brand-400" />
            </div>
          </section>

          <aside className="lg:col-span-4 bg-white rounded-xl shadow border border-brand-200/50 p-6">
            <h3 className="text-lg font-bold text-brand-600 mb-1">
              Review decision
            </h3>
            <p className="text-sm text-gray-600 mb-4">
              Check the fetched information and choose an action for this
              facility.
            </p>
            <div className="flex justify-between items-center py-3 border-t border-brand-100/50 mb-4">
              <span className="text-xs text-gray-500">Current status</span>
              <StatusBadge value={status} />
            </div>
            <Button
              onClick={() => setStatus("Approved")}
              className="w-full mb-2"
            >
              <Check className="w-4 h-4 mr-2" /> Approve facility
            </Button>
            <Button
              variant="outline"
              onClick={() => setStatus("Rejected")}
              className="w-full"
            >
              <X className="w-4 h-4 mr-2" /> Reject facility
            </Button>
            <div className="mt-4 flex items-start gap-2 p-3 rounded-lg bg-gray-50 text-xs text-gray-500">
              <CircleHelp className="w-4 h-4 mt-0.5" />
              <span>
                This is a demo UI. Decisions are kept in local page state only.
              </span>
            </div>
          </aside>
        </div>
      )}

      {tab === "Location" && (
        <section className="bg-white rounded-xl shadow border border-brand-200/50 p-6 flex flex-col gap-4">
          <div className="flex items-center gap-4 h-64 rounded-lg bg-gradient-to-br from-green-100 to-green-200 flex items-center justify-center text-green-700">
            <MapPinned className="w-12 h-12" />
            <div>
              <p className="text-sm font-bold">Map preview</p>
              <p className="text-xs text-green-800 font-mono">
                {item.location}
              </p>
              <p className="text-xs text-green-700 mt-1">
                Connect a map provider to display the actual GIS location.
              </p>
            </div>
          </div>
          <Info label="Coordinates" value={item.location} />
          <Info label="Address" value={item.address} />
        </section>
      )}

      {tab === "Source" && (
        <section className="bg-white rounded-xl shadow border border-brand-200/50 p-6 flex flex-col gap-4">
          <h3 className="text-lg font-bold text-brand-600 mb-2">
            Source and verification
          </h3>
          <p className="text-sm text-gray-700 mb-4">
            Review the external source used for this facility record.
          </p>
          <a
            href={item.url}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-2 text-sm text-brand-400 hover:underline mb-6"
          >
            {item.url} <ExternalLink className="w-4 h-4" />
          </a>
          <Info
            label="Source status"
            value="URL supplied by sample data; not independently verified."
          />
        </section>
      )}
    </main>
  );
}
