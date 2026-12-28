import { useNavigate } from "@tanstack/react-router";
import {
  Check,
  ChevronDown,
  ChevronRight,
  Compass,
  Database,
  ExternalLink,
  MapPin,
  Search as SearchIcon,
  X,
} from "lucide-react";
import { Fragment, useState } from "react";
import { toast } from "sonner";

import { Button } from "../../components/common/Button";
import { Input } from "../../components/common/Input";
import { Pagination } from "../../components/common/Pagination";
import { EmptyState } from "../../components/Empty";
import { Search } from "../../components/Search";
import {
  useApproveFacility,
  useDiscoverFacilities,
  useRegisterFacility,
} from "../../hooks/mutations/travel";
import {
  useCategories,
  useDestinationFacilities,
  useDestinations,
  useFacilities,
  useSourceReferences,
} from "../../hooks/queries/travel";
import { useDebounce } from "../../hooks/shared/useDebounce";
import { problemMessage } from "../../lib/problem";
import type { NearbyFacility, RecordStatus } from "../../models/travel";
import { Route } from "../../routes/_authenticated/facilities";
import { formatDate } from "../../utils/helper";

const PAGE_SIZE = 10;

function StatusBadge({ value }: { value: string }) {
  const styles: Record<string, string> = {
    approved: "bg-green-100 text-green-700",
    pending: "bg-orange-100 text-orange-700",
    rejected: "bg-red-100 text-red-700",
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
  const navigate = useNavigate();
  const search = Route.useSearch();

  // --- Discovery form state ---
  const [selectedDestinationId, setSelectedDestinationId] = useState(
    search.destinationId ?? "",
  );
  const [latitude, setLatitude] = useState(
    search.latitude !== undefined ? String(search.latitude) : "",
  );
  const [longitude, setLongitude] = useState(
    search.longitude !== undefined ? String(search.longitude) : "",
  );
  const [radiusMeters, setRadiusMeters] = useState("1000");
  const [selectedCodes, setSelectedCodes] = useState<string[]>([]);
  const [discovered, setDiscovered] = useState<NearbyFacility[]>([]);
  const [savedNames, setSavedNames] = useState<Record<string, boolean>>({});

  // --- Saved list filter & pagination state ---
  const [searchText, setSearchText] = useState("");
  const debouncedSearch = useDebounce(searchText, 300);
  const [statusFilter, setStatusFilter] = useState<RecordStatus | "">("");
  const [page, setPage] = useState(1);
  const [expandedFacilityId, setExpandedFacilityId] = useState<string | null>(
    null,
  );

  const categoriesQuery = useCategories("facility");
  const destinationsQuery = useDestinations({ page: 1, pageSize: 100 });
  const savedDestinations = destinationsQuery.data?.destinations ?? [];
  const selectedDestination = savedDestinations.find(
    (d) => d.id === selectedDestinationId,
  );
  const selectedDestinationName =
    selectedDestination?.name ??
    (selectedDestinationId === search.destinationId
      ? search.destinationName
      : undefined);
  const activeDestinationId = selectedDestinationId || undefined;

  const linkedQuery = useDestinationFacilities(activeDestinationId);
  const facilitiesQuery = useFacilities({
    page,
    pageSize: PAGE_SIZE,
    name: debouncedSearch,
    status: statusFilter,
  });
  const facilitySourcesQuery = useSourceReferences({
    facilityId: expandedFacilityId,
  });

  const discoverMutation = useDiscoverFacilities();
  const registerMutation = useRegisterFacility();
  const approveMutation = useApproveFacility();

  const categories = categoriesQuery.data ?? [];
  const categoryById = new Map(categories.map((c) => [c.id, c.name]));
  const categoryIdByCode = new Map(categories.map((c) => [c.code, c.id]));

  const toggleCategory = (code: string) => {
    setSelectedCodes((prev) =>
      prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code],
    );
  };

  const handleDiscover = async (e: React.FormEvent) => {
    e.preventDefault();
    const lat = Number(latitude);
    const lon = Number(longitude);
    const radius = Number(radiusMeters);
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
      toast.error("Please enter valid latitude and longitude coordinates.");
      return;
    }
    if (!Number.isFinite(radius) || radius < 1 || radius > 50000) {
      toast.error("Radius must be between 1 and 50,000 meters.");
      return;
    }

    try {
      const result = await discoverMutation.mutateAsync({
        latitude: lat,
        longitude: lon,
        radiusMeters: Math.round(radius),
        categoryCodes: selectedCodes,
      });
      setDiscovered(result.facilities);
      setSavedNames({});
      if (result.facilities.length === 0) {
        toast.info("No facilities found within that radius.");
      } else {
        toast.success(`Found ${result.facilities.length} facility(ies).`);
      }
    } catch (error) {
      toast.error(problemMessage(error, "Failed to discover facilities."));
    }
  };

  const handleSaveFacility = async (nearby: NearbyFacility) => {
    const { facility, distanceMeters } = nearby;
    const mappedIds = facility.categoryCodes
      .map((code) => categoryIdByCode.get(code))
      .filter((id): id is string => Boolean(id));
    const fallbackIds =
      mappedIds.length > 0
        ? mappedIds
        : selectedCodes
            .map((code) => categoryIdByCode.get(code))
            .filter((id): id is string => Boolean(id));

    try {
      await registerMutation.mutateAsync({
        name: facility.name,
        latitude: facility.coordinates.latitude,
        longitude: facility.coordinates.longitude,
        categoryIds: fallbackIds,
        details: facility.details ? { summary: facility.details } : {},
        sourceUrls: facility.sourceUrls,
        destinationId: activeDestinationId,
        distanceMeters,
      });
      setSavedNames((prev) => ({ ...prev, [facility.name]: true }));
      toast.success(
        activeDestinationId
          ? `Saved "${facility.name}" and linked to ${selectedDestinationName ?? "destination"}.`
          : `Saved "${facility.name}" to database.`,
      );
    } catch (error) {
      toast.error(problemMessage(error, `Failed to save "${facility.name}".`));
    }
  };

  const handleApprove = async (id: string, name: string) => {
    try {
      await approveMutation.mutateAsync(id);
      toast.success(`Approved "${name}".`);
    } catch (error) {
      toast.error(problemMessage(error, `Failed to approve "${name}".`));
    }
  };

  const facilities = facilitiesQuery.data?.facilities ?? [];
  const totalCount = facilitiesQuery.data?.pageInfo.totalCount ?? 0;
  const linkedFacilities = linkedQuery.data ?? [];

  const handleDestinationChange = (nextId: string) => {
    setSelectedDestinationId(nextId);
    if (!nextId) {
      if (search.destinationId) {
        navigate({ to: "/facilities", search: {} });
      }
      return;
    }
    const found = savedDestinations.find((d) => d.id === nextId);
    if (found) {
      setLatitude(String(found.latitude));
      setLongitude(String(found.longitude));
    }
  };

  return (
    <main className="max-w-5xl w-full mx-auto px-6 pb-16 flex flex-col gap-8">
      <div>
        <h1 className="text-3xl font-bold text-brand-600">
          Facilities Collection
        </h1>
        <p className="text-gray-700 mt-1">
          Discover nearby facilities around a destination or coordinates, save
          them to the database, and approve records.
        </p>
      </div>

      {activeDestinationId && (
        <div className="rounded-xl border border-brand-300 bg-brand-50 px-5 py-3.5 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 text-sm text-brand-700">
            <MapPin className="w-4 h-4 shrink-0" />
            <span>
              Searching facilities for{" "}
              <strong>{selectedDestinationName ?? activeDestinationId}</strong>
            </span>
          </div>
          <button
            type="button"
            onClick={() => {
              setSelectedDestinationId("");
              setLatitude("");
              setLongitude("");
              if (search.destinationId) {
                navigate({ to: "/facilities", search: {} });
              }
            }}
            className="text-xs font-semibold text-gray-600 hover:text-brand-600 inline-flex items-center gap-1 cursor-pointer"
          >
            <X className="w-3.5 h-3.5" />
            Clear
          </button>
        </div>
      )}

      {/* --- Discover Facilities Form --- */}
      <section className="bg-white rounded-xl shadow border border-brand-200/50 p-6 flex flex-col gap-5">
        <div className="flex items-center gap-2">
          <Compass className="w-5 h-5 text-brand-500" />
          <h2 className="text-lg font-bold text-brand-600">
            Discover Nearby Facilities
          </h2>
        </div>

        <form onSubmit={handleDiscover} className="flex flex-col gap-4">
          <div className="flex flex-col md:flex-row gap-4 items-end">
            <div className="flex-1 w-full flex flex-col gap-2 pb-2">
              <label
                htmlFor="facility-place-select"
                className="text-sm font-bold text-gray-700 uppercase tracking-wider"
              >
                Place
              </label>
              <select
                id="facility-place-select"
                value={selectedDestinationId}
                onChange={(e) => handleDestinationChange(e.target.value)}
                className="w-full h-[44px] border-2 border-brand-200 focus:border-brand-400 rounded-lg px-4 py-2 bg-white shadow-sm text-sm font-bold text-brand-600 outline-none transition-all"
              >
                <option value="">Custom coordinates...</option>
                {selectedDestinationId &&
                  !selectedDestination &&
                  selectedDestinationName && (
                    <option value={selectedDestinationId}>
                      {selectedDestinationName}
                    </option>
                  )}
                {savedDestinations.map((dest) => (
                  <option key={dest.id} value={dest.id}>
                    {dest.name} ({dest.gnIdentifier})
                  </option>
                ))}
              </select>
            </div>
            <div className="w-full md:w-44">
              <Input
                label="Radius (meters)"
                type="number"
                min={1}
                max={50000}
                value={radiusMeters}
                onChange={(e) => setRadiusMeters(e.target.value)}
                className="h-[44px]"
              />
            </div>
            <Button
              type="submit"
              disabled={discoverMutation.isPending}
              className="whitespace-nowrap h-[44px] mb-2 shrink-0"
            >
              <SearchIcon className="w-4 h-4 mr-2" />
              {discoverMutation.isPending
                ? "Searching..."
                : "Search Facilities"}
            </Button>
          </div>

          {!selectedDestinationId && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Input
                label="Latitude"
                type="number"
                step="any"
                placeholder="e.g. 6.9240"
                value={latitude}
                onChange={(e) => setLatitude(e.target.value)}
              />
              <Input
                label="Longitude"
                type="number"
                step="any"
                placeholder="e.g. 79.8460"
                value={longitude}
                onChange={(e) => setLongitude(e.target.value)}
              />
            </div>
          )}

          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-gray-500 mb-2">
              Facility Categories (optional)
            </p>
            {categoriesQuery.isLoading ? (
              <p className="text-xs text-gray-500">Loading categories...</p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {categories.map((cat) => {
                  const active = selectedCodes.includes(cat.code);
                  return (
                    <button
                      key={cat.id}
                      type="button"
                      onClick={() => toggleCategory(cat.code)}
                      className={`px-3 py-1.5 rounded-full text-xs font-semibold border transition-colors cursor-pointer ${
                        active
                          ? "bg-brand-400/10 text-brand-600 border-brand-400"
                          : "bg-white text-gray-700 border-brand-200/70 hover:border-brand-400"
                      }`}
                    >
                      {cat.name}
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        </form>

        {/* --- Discovered Facilities Preview --- */}
        {discovered.length > 0 && (
          <div className="border-t border-brand-100 pt-5 flex flex-col gap-3">
            <h3 className="text-sm font-bold text-brand-600">
              Discovered Facilities ({discovered.length})
            </h3>
            <div className="grid grid-cols-1 gap-3">
              {discovered.map((nearby) => {
                const { facility, distanceMeters } = nearby;
                const isSaved = Boolean(savedNames[facility.name]);
                return (
                  <div
                    key={`${facility.name}-${facility.coordinates.latitude}-${facility.coordinates.longitude}`}
                    className="rounded-xl border border-brand-200/60 bg-brand-50/40 p-4 flex flex-col md:flex-row md:items-start md:justify-between gap-4"
                  >
                    <div className="flex-1 flex flex-col gap-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-bold text-brand-600">
                          {facility.name}
                        </p>
                        <span className="text-xs font-semibold text-brand-500 bg-brand-400/10 px-2 py-0.5 rounded-full">
                          {Math.round(distanceMeters)} m away
                        </span>
                        <span className="text-xs font-mono text-gray-500">
                          {facility.coordinates.latitude.toFixed(5)},{" "}
                          {facility.coordinates.longitude.toFixed(5)}
                        </span>
                      </div>
                      {facility.details && (
                        <p className="text-sm text-gray-700">
                          {facility.details}
                        </p>
                      )}
                      {facility.categoryCodes.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 mt-1">
                          {facility.categoryCodes.map((code) => (
                            <span
                              key={code}
                              className="text-xs px-2 py-0.5 rounded bg-white border border-brand-200 text-gray-600"
                            >
                              {code}
                            </span>
                          ))}
                        </div>
                      )}
                      {facility.sourceUrls.length > 0 && (
                        <div className="flex flex-wrap gap-3 mt-1">
                          {facility.sourceUrls.map((url) => (
                            <a
                              key={url}
                              href={url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-xs text-brand-500 hover:underline inline-flex items-center gap-1"
                            >
                              <ExternalLink className="w-3 h-3" />
                              Source
                            </a>
                          ))}
                        </div>
                      )}
                    </div>
                    <Button
                      variant={isSaved ? "outline" : "primary"}
                      disabled={isSaved || registerMutation.isPending}
                      onClick={() => handleSaveFacility(nearby)}
                      className="shrink-0"
                    >
                      <Database className="w-4 h-4 mr-1.5" />
                      {isSaved
                        ? "Saved"
                        : activeDestinationId
                          ? "Save & Link"
                          : "Save to Database"}
                    </Button>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </section>

      {/* --- Linked Facilities for Selected Destination --- */}
      {activeDestinationId && (
        <section className="bg-white rounded-xl shadow border border-brand-200/50 p-6 flex flex-col gap-4">
          <h2 className="text-lg font-bold text-brand-600">
            Linked Facilities for{" "}
            {selectedDestinationName ?? "Selected Destination"}
          </h2>
          {linkedQuery.isLoading ? (
            <p className="text-sm text-gray-500">Loading linked facilities...</p>
          ) : linkedFacilities.length === 0 ? (
            <EmptyState
              message="No facilities linked yet."
              subMessage="Search above and click Save & Link to attach facilities to this destination."
            />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {linkedFacilities.map((item) => (
                <div
                  key={item.facility.id}
                  className="rounded-xl border border-brand-200/50 p-4 flex items-center justify-between gap-3"
                >
                  <div>
                    <p className="font-bold text-brand-600">
                      {item.facility.name}
                    </p>
                    <p className="text-xs text-gray-500 font-mono">
                      {Math.round(item.distanceMeters)} m ·{" "}
                      {item.facility.latitude.toFixed(5)},{" "}
                      {item.facility.longitude.toFixed(5)}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge value={item.facility.status} />
                    <button
                      type="button"
                      disabled={
                        item.facility.status === "approved" ||
                        approveMutation.isPending
                      }
                      onClick={() =>
                        handleApprove(item.facility.id, item.facility.name)
                      }
                      className="w-8 h-8 rounded-lg bg-green-100 text-green-700 flex items-center justify-center hover:bg-green-200 disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
                      aria-label={`Approve ${item.facility.name}`}
                      title="Approve facility"
                    >
                      <Check className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* --- All Saved Facilities --- */}
      <section className="bg-white rounded-xl shadow border border-brand-200/50 p-6 flex flex-col gap-4">
        <div className="flex flex-col md:flex-row gap-4 items-start md:items-center justify-between">
          <h2 className="text-lg font-bold text-brand-600">
            Saved Facilities
          </h2>
          <div className="flex flex-col md:flex-row gap-3 w-full md:w-auto">
            <div className="w-full md:w-64">
              <Search
                placeholder="Search saved facilities..."
                value={searchText}
                onChange={(e) => {
                  setSearchText(e.target.value);
                  setPage(1);
                }}
              />
            </div>
            <label className="sr-only" htmlFor="facility-status-filter">
              Filter by status
            </label>
            <select
              id="facility-status-filter"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value as RecordStatus | "");
                setPage(1);
              }}
              className="border border-brand-200 rounded-lg px-3 py-2 bg-white text-sm text-gray-700 focus:border-brand-400 outline-none"
            >
              <option value="">All statuses</option>
              <option value="pending">Pending</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
            </select>
          </div>
        </div>

        <div className="rounded-xl border border-brand-200/50 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-brand-100/50 bg-brand-50/40">
                  <th className="px-4 py-3 text-xs font-bold uppercase tracking-wider text-gray-500">
                    FACILITY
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
                {facilitiesQuery.isLoading && (
                  <tr>
                    <td
                      colSpan={5}
                      className="px-4 py-8 text-center text-gray-500"
                    >
                      Loading saved facilities...
                    </td>
                  </tr>
                )}
                {!facilitiesQuery.isLoading &&
                  facilities.map((fac) => {
                    const isExpanded = expandedFacilityId === fac.id;
                    const categoryNames =
                      fac.categoryIds
                        .map((id) => categoryById.get(id) ?? id)
                        .join(", ") || "—";
                    const detailEntries = Object.entries(fac.details);
                    return (
                      <Fragment key={fac.id}>
                        <tr
                          onClick={() =>
                            setExpandedFacilityId((prev) =>
                              prev === fac.id ? null : fac.id,
                            )
                          }
                          aria-expanded={isExpanded}
                          className={`border-b border-brand-100/50 hover:bg-brand-50/40 transition-colors cursor-pointer ${
                            isExpanded ? "bg-brand-50/60" : ""
                          }`}
                        >
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-2">
                              {isExpanded ? (
                                <ChevronDown className="w-4 h-4 shrink-0 text-brand-500" />
                              ) : (
                                <ChevronRight className="w-4 h-4 shrink-0 text-gray-400" />
                              )}
                              <p className="text-sm font-bold text-brand-600">
                                {fac.name}
                              </p>
                            </div>
                          </td>
                          <td className="px-4 py-3 text-gray-700">
                            {categoryNames}
                          </td>
                          <td className="px-4 py-3 text-gray-700 font-mono text-xs">
                            {fac.latitude.toFixed(5)},{" "}
                            {fac.longitude.toFixed(5)}
                          </td>
                          <td className="px-4 py-3">
                            <StatusBadge value={fac.status} />
                          </td>
                          <td className="px-4 py-3">
                            <button
                              type="button"
                              disabled={
                                fac.status === "approved" ||
                                approveMutation.isPending
                              }
                              onClick={(e) => {
                                e.stopPropagation();
                                handleApprove(fac.id, fac.name);
                              }}
                              className="w-8 h-8 rounded-lg bg-green-100 text-green-700 flex items-center justify-center hover:bg-green-200 disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
                              aria-label={`Approve ${fac.name}`}
                              title="Approve facility"
                            >
                              <Check className="w-4 h-4" />
                            </button>
                          </td>
                        </tr>
                        {isExpanded && (
                          <tr className="border-b border-brand-100/50 bg-brand-50/30">
                            <td colSpan={5} className="px-6 py-4">
                              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                                <div className="md:col-span-3">
                                  <p className="font-bold uppercase tracking-wider text-gray-500 mb-1">
                                    Details
                                  </p>
                                  {detailEntries.length === 0 ? (
                                    <p className="text-sm text-gray-500">—</p>
                                  ) : (
                                    <dl className="grid grid-cols-1 md:grid-cols-2 gap-2">
                                      {detailEntries.map(([key, val]) => (
                                        <div key={key}>
                                          <dt className="font-semibold text-gray-600 capitalize">
                                            {key.replace(/_/g, " ")}
                                          </dt>
                                          <dd className="text-sm text-gray-700 whitespace-pre-wrap">
                                            {val}
                                          </dd>
                                        </div>
                                      ))}
                                    </dl>
                                  )}
                                </div>
                                <div>
                                  <p className="font-bold uppercase tracking-wider text-gray-500 mb-1">
                                    Facility ID
                                  </p>
                                  <p className="font-mono text-gray-700">
                                    {fac.id}
                                  </p>
                                </div>
                                <div>
                                  <p className="font-bold uppercase tracking-wider text-gray-500 mb-1">
                                    Coordinates
                                  </p>
                                  <p className="font-mono text-gray-700">
                                    {fac.latitude}, {fac.longitude}
                                  </p>
                                </div>
                                <div>
                                  <p className="font-bold uppercase tracking-wider text-gray-500 mb-1">
                                    Categories
                                  </p>
                                  <p className="text-gray-700">
                                    {categoryNames}
                                  </p>
                                </div>
                                <div>
                                  <p className="font-bold uppercase tracking-wider text-gray-500 mb-1">
                                    Created
                                  </p>
                                  <p className="text-gray-700">
                                    {fac.createdAt
                                      ? formatDate(fac.createdAt)
                                      : "—"}
                                  </p>
                                </div>
                                <div>
                                  <p className="font-bold uppercase tracking-wider text-gray-500 mb-1">
                                    Updated
                                  </p>
                                  <p className="text-gray-700">
                                    {fac.updatedAt
                                      ? formatDate(fac.updatedAt)
                                      : "—"}
                                  </p>
                                </div>
                                <div className="md:col-span-3">
                                  <p className="font-bold uppercase tracking-wider text-gray-500 mb-1">
                                    Source References
                                  </p>
                                  {facilitySourcesQuery.isLoading ? (
                                    <p className="text-gray-500">
                                      Loading source references...
                                    </p>
                                  ) : (facilitySourcesQuery.data?.length ??
                                      0) === 0 ? (
                                    <p className="text-gray-500">—</p>
                                  ) : (
                                    <ul className="flex flex-col gap-1">
                                      {facilitySourcesQuery.data?.map((ref) => (
                                        <li
                                          key={ref.id}
                                          className="flex items-center gap-2"
                                        >
                                          <a
                                            href={ref.url}
                                            target="_blank"
                                            rel="noreferrer"
                                            className="inline-flex items-center gap-1 text-brand-500 hover:underline break-all"
                                          >
                                            {ref.url}
                                            <ExternalLink className="w-3 h-3 shrink-0" />
                                          </a>
                                          <span className="text-[11px] uppercase font-semibold text-gray-500">
                                            ({ref.verificationStatus})
                                          </span>
                                        </li>
                                      ))}
                                    </ul>
                                  )}
                                </div>
                              </div>
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    );
                  })}
                {!facilitiesQuery.isLoading && facilities.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-4 py-12 text-center">
                      <EmptyState
                        message="No saved facilities found."
                        subMessage="Discover facilities above and save them to the database."
                      />
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          {totalCount > 0 && (
            <div className="px-4 py-3 border-t border-brand-100/50 flex items-center justify-between">
              <span className="text-xs font-bold text-gray-500">
                {totalCount} facility(ies)
              </span>
            </div>
          )}
        </div>

        <Pagination
          currentPage={page}
          totalCount={totalCount}
          pageSize={PAGE_SIZE}
          onPageChange={setPage}
        />
      </section>
    </main>
  );
}
