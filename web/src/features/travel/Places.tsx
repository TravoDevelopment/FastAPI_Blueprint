import { useNavigate } from "@tanstack/react-router";
import {
  Check,
  ChevronDown,
  ChevronRight,
  Compass,
  Database,
  ExternalLink,
  Image as ImageIcon,
  MapPin,
  Search as SearchIcon,
  Video,
} from "lucide-react";
import { Fragment, useState } from "react";
import { toast } from "sonner";

import { Button } from "../../components/common/Button";
import { Input } from "../../components/common/Input";
import { Pagination } from "../../components/common/Pagination";
import { EmptyState } from "../../components/Empty";
import { Search } from "../../components/Search";
import {
  useApproveDestination,
  useDiscoverDestinations,
  useRegisterDestination,
} from "../../hooks/mutations/travel";
import {
  useCategories,
  useDestinations,
  useGnSuggestions,
  useSourceReferences,
} from "../../hooks/queries/travel";
import { useDebounce } from "../../hooks/shared/useDebounce";
import { problemMessage } from "../../lib/problem";
import type {
  DestinationCandidate,
  DestinationDescription,
  RecordStatus,
} from "../../models/travel";
import { formatDate } from "../../utils/helper";

const PAGE_SIZE = 10;

const DESCRIPTION_SECTIONS: readonly (readonly [string, string])[] = [
  ["overview", "Overview"],
  ["location_and_size", "Location & Size"],
  ["history", "History"],
  ["significance", "Significance"],
  ["biodiversity_natural_features", "Biodiversity & Natural Features"],
  ["highlights_and_experiences", "Highlights & Experiences"],
  ["visitor_experience", "Visitor Experience"],
  ["practical_information", "Practical Information"],
  ["tips_and_essentials", "Tips & Essentials"],
  ["fun_facts", "Fun Facts"],
];

function getDescriptionEntries(
  description: DestinationDescription,
): [string, string][] {
  const knownKeys = new Set(DESCRIPTION_SECTIONS.map(([key]) => key));
  const ordered: [string, string][] = [];
  for (const [key, label] of DESCRIPTION_SECTIONS) {
    const val = description[key]?.trim();
    if (val) ordered.push([label, val]);
  }
  for (const [key, value] of Object.entries(description)) {
    if (!knownKeys.has(key) && value.trim()) {
      ordered.push([key.replace(/_/g, " "), value.trim()]);
    }
  }
  return ordered;
}

function getDescriptionPreview(description: DestinationDescription): string {
  if (description.overview?.trim()) return description.overview.trim();
  const entries = getDescriptionEntries(description);
  return entries[0]?.[1] ?? "";
}

function DestinationDescriptionDetails({
  description,
  compact = false,
}: {
  description: DestinationDescription;
  compact?: boolean;
}) {
  const entries = getDescriptionEntries(description);
  if (entries.length === 0) {
    return <p className="text-sm text-gray-500">—</p>;
  }
  return (
    <div
      className={
        compact
          ? "grid grid-cols-1 gap-2 text-xs"
          : "grid grid-cols-1 md:grid-cols-2 gap-3 text-xs"
      }
    >
      {entries.map(([label, text]) => (
        <div
          key={label}
          className="rounded-lg bg-white/80 border border-brand-100 px-3 py-2"
        >
          <p className="font-bold uppercase tracking-wider text-gray-500 mb-0.5">
            {label}
          </p>
          <p className="text-sm text-gray-700 whitespace-pre-wrap">{text}</p>
        </div>
      ))}
    </div>
  );
}

function extractYouTubeId(url: string): string | null {
  try {
    const parsed = new URL(url);
    if (parsed.hostname.includes("youtu.be")) {
      return parsed.pathname.slice(1) || null;
    }
    return parsed.searchParams.get("v");
  } catch {
    return null;
  }
}

function PlaceMediaSection({
  imageUrls,
  youtubeUrls,
  placeName,
}: {
  imageUrls: string[];
  youtubeUrls: string[];
  placeName: string;
}) {
  if (imageUrls.length === 0 && youtubeUrls.length === 0) return null;
  return (
    <div className="flex flex-col gap-3 mt-1">
      {imageUrls.length > 0 && (
        <div>
          <p className="font-bold uppercase tracking-wider text-gray-500 text-xs mb-1.5 flex items-center gap-1.5">
            <ImageIcon className="w-3.5 h-3.5" />
            Images
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
            {imageUrls.map((url) => (
              <a
                key={url}
                href={url}
                target="_blank"
                rel="noreferrer"
                className="group block overflow-hidden rounded-lg border border-brand-100 bg-white aspect-video"
              >
                <img
                  src={url}
                  alt={placeName}
                  loading="lazy"
                  onError={(e) => {
                    e.currentTarget.parentElement!.style.display = "none";
                  }}
                  className="w-full h-full object-cover group-hover:scale-105 transition-transform"
                />
              </a>
            ))}
          </div>
        </div>
      )}
      {youtubeUrls.length > 0 && (
        <div>
          <p className="font-bold uppercase tracking-wider text-gray-500 text-xs mb-1.5 flex items-center gap-1.5">
            <Video className="w-3.5 h-3.5 text-red-600" />
            YouTube Videos
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            {youtubeUrls.map((url) => {
              const videoId = extractYouTubeId(url);
              const thumb = videoId
                ? `https://img.youtube.com/vi/${videoId}/hqdefault.jpg`
                : null;
              return (
                <a
                  key={url}
                  href={url}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-2.5 rounded-lg border border-brand-100 bg-white p-2 hover:border-brand-300 transition-colors"
                >
                  {thumb && (
                    <img
                      src={thumb}
                      alt={`${placeName} video`}
                      loading="lazy"
                      className="w-16 h-10 object-cover rounded shrink-0"
                    />
                  )}
                  <span className="text-xs font-medium text-brand-600 hover:underline inline-flex items-center gap-1 truncate">
                    Watch on YouTube
                    <ExternalLink className="w-3 h-3 shrink-0" />
                  </span>
                </a>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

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

export function Places() {
  const navigate = useNavigate();

  // --- Discovery form state ---
  const [gnIdentifier, setGnIdentifier] = useState("");
  const [showSuggestions, setShowSuggestions] = useState(false);
  const debouncedGn = useDebounce(gnIdentifier, 250);
  const [selectedCodes, setSelectedCodes] = useState<string[]>([]);
  const [discoveredGn, setDiscoveredGn] = useState("");
  const [candidates, setCandidates] = useState<DestinationCandidate[]>([]);
  const [rejectedCount, setRejectedCount] = useState(0);
  const [savedNames, setSavedNames] = useState<Record<string, boolean>>({});

  // --- Saved list filter & pagination state ---
  const [searchText, setSearchText] = useState("");
  const debouncedSearch = useDebounce(searchText, 300);
  const [statusFilter, setStatusFilter] = useState<RecordStatus | "">("");
  const [page, setPage] = useState(1);

  const [expandedDestinationId, setExpandedDestinationId] = useState<
    string | null
  >(null);

  const categoriesQuery = useCategories("destination");
  const gnSuggestionsQuery = useGnSuggestions(debouncedGn);
  const destinationsQuery = useDestinations({
    page,
    pageSize: PAGE_SIZE,
    name: debouncedSearch,
    status: statusFilter,
  });
  const destinationSourcesQuery = useSourceReferences({
    destinationId: expandedDestinationId,
  });

  const discoverMutation = useDiscoverDestinations();
  const registerMutation = useRegisterDestination();
  const approveMutation = useApproveDestination();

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
    if (!gnIdentifier.trim()) {
      toast.error("Please enter a GN area name or code.");
      return;
    }
    try {
      const result = await discoverMutation.mutateAsync({
        gnIdentifier: gnIdentifier.trim(),
        categoryCodes: selectedCodes,
        persist: false,
      });
      setDiscoveredGn(gnIdentifier.trim());
      setCandidates(result.candidates);
      setRejectedCount(result.rejectedCount);
      setSavedNames({});
      if (result.candidates.length === 0) {
        toast.info("No destinations found in that GN area.");
      } else {
        toast.success(`Found ${result.candidates.length} destination(s).`);
      }
    } catch (error) {
      toast.error(problemMessage(error, "Failed to discover destinations."));
    }
  };

  const handleSaveCandidate = async (candidate: DestinationCandidate) => {
    const mappedIds = candidate.categoryCodes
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
        name: candidate.name,
        gnIdentifier: discoveredGn || gnIdentifier.trim(),
        latitude: candidate.coordinates.latitude,
        longitude: candidate.coordinates.longitude,
        categoryIds: fallbackIds,
        description: candidate.description,
        sourceUrls: candidate.sourceUrls,
        youtubeUrls: candidate.youtubeUrls,
        imageUrls: candidate.imageUrls,
      });
      setSavedNames((prev) => ({ ...prev, [candidate.name]: true }));
      toast.success(`Saved "${candidate.name}" to database.`);
    } catch (error) {
      toast.error(
        problemMessage(error, `Failed to save "${candidate.name}".`),
      );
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

  const destinations = destinationsQuery.data?.destinations ?? [];
  const totalCount = destinationsQuery.data?.pageInfo.totalCount ?? 0;

  return (
    <main className="max-w-5xl w-full mx-auto px-6 pb-16 flex flex-col gap-8">
      <div>
        <h1 className="text-3xl font-bold text-brand-600">Place Collection</h1>
        <p className="text-gray-700 mt-1">
          Discover destinations by Grama Niladhari division, save them to the
          database, approve, and search nearby facilities.
        </p>
      </div>

      {/* --- Discover Destinations Form --- */}
      <section className="bg-white rounded-xl shadow border border-brand-200/50 p-6 flex flex-col gap-5">
        <div className="flex items-center gap-2">
          <Compass className="w-5 h-5 text-brand-500" />
          <h2 className="text-lg font-bold text-brand-600">
            Discover Destinations
          </h2>
        </div>

        <form onSubmit={handleDiscover} className="flex flex-col gap-4">
          <div className="flex flex-col md:flex-row gap-4 items-end">
            <div className="flex-1 w-full relative">
              <Input
                label="GN Area (Name or Code)"
                placeholder="Type GN Division Name or Code"
                autoComplete="off"
                value={gnIdentifier}
                onFocus={() => setShowSuggestions(true)}
                onBlur={() => setTimeout(() => setShowSuggestions(false), 150)}
                onChange={(e) => {
                  setGnIdentifier(e.target.value);
                  setShowSuggestions(true);
                }}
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
                            setGnIdentifier(item.gnIdentifier);
                            setShowSuggestions(false);
                          }}
                          className="w-full text-left px-3 py-2 text-sm hover:bg-brand-50 transition-colors cursor-pointer flex items-center justify-between gap-2"
                        >
                          <span className="font-semibold text-brand-600">
                            {item.name}
                          </span>
                          <span className="text-xs text-gray-500">
                            {[item.dsd, item.district]
                              .filter(Boolean)
                              .join(", ")}{" "}
                            ({item.gnIdentifier})
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
            </div>
            <Button
              type="submit"
              disabled={discoverMutation.isPending}
              className="w-full md:w-auto whitespace-nowrap h-[44px] mb-2 shrink-0"
            >
              <SearchIcon className="w-4 h-4 mr-2" />
              {discoverMutation.isPending
                ? "Searching..."
                : "Search Destinations"}
            </Button>
          </div>

          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-gray-500 mb-2">
              Categories (optional)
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

        {/* --- Discovered Preview Results --- */}
        {(candidates.length > 0 || rejectedCount > 0) && (
          <div className="border-t border-brand-100 pt-5 flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-brand-600">
                Discovered Results ({candidates.length})
              </h3>
              {rejectedCount > 0 && (
                <span className="text-xs text-gray-500">
                  {rejectedCount} outside GN boundary filtered out
                </span>
              )}
            </div>

            <div className="grid grid-cols-1 gap-3">
              {candidates.map((candidate) => {
                const isSaved = Boolean(savedNames[candidate.name]);
                return (
                  <div
                    key={`${candidate.name}-${candidate.coordinates.latitude}-${candidate.coordinates.longitude}`}
                    className="rounded-xl border border-brand-200/60 bg-brand-50/40 p-4 flex flex-col md:flex-row md:items-start md:justify-between gap-4"
                  >
                    <div className="flex-1 flex flex-col gap-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-bold text-brand-600">
                          {candidate.name}
                        </p>
                        <span className="text-xs font-mono text-gray-500">
                          {candidate.coordinates.latitude.toFixed(5)},{" "}
                          {candidate.coordinates.longitude.toFixed(5)}
                        </span>
                      </div>
                      {getDescriptionEntries(candidate.description).length > 0 && (
                        <DestinationDescriptionDetails
                          description={candidate.description}
                          compact
                        />
                      )}
                      {candidate.categoryCodes.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 mt-1">
                          {candidate.categoryCodes.map((code) => (
                            <span
                              key={code}
                              className="text-xs px-2 py-0.5 rounded bg-white border border-brand-200 text-gray-600"
                            >
                              {code}
                            </span>
                          ))}
                        </div>
                      )}
                      {(candidate.imageUrls.length > 0 ||
                        candidate.youtubeUrls.length > 0) && (
                        <PlaceMediaSection
                          imageUrls={candidate.imageUrls}
                          youtubeUrls={candidate.youtubeUrls}
                          placeName={candidate.name}
                        />
                      )}
                      {candidate.sourceUrls.length > 0 && (
                        <div className="flex flex-wrap gap-3 mt-1">
                          {candidate.sourceUrls.map((url) => (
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
                      onClick={() => handleSaveCandidate(candidate)}
                      className="shrink-0"
                    >
                      <Database className="w-4 h-4 mr-1.5" />
                      {isSaved ? "Saved" : "Save to Database"}
                    </Button>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </section>

      {/* --- Saved Destinations List --- */}
      <section className="bg-white rounded-xl shadow border border-brand-200/50 p-6 flex flex-col gap-4">
        <div className="flex flex-col md:flex-row gap-4 items-start md:items-center justify-between">
          <h2 className="text-lg font-bold text-brand-600">
            Saved Destinations
          </h2>
          <div className="flex flex-col md:flex-row gap-3 w-full md:w-auto">
            <div className="w-full md:w-64">
              <Search
                placeholder="Search saved destinations..."
                value={searchText}
                onChange={(e) => {
                  setSearchText(e.target.value);
                  setPage(1);
                }}
              />
            </div>
            <label className="sr-only" htmlFor="destination-status-filter">
              Filter by status
            </label>
            <select
              id="destination-status-filter"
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
                {destinationsQuery.isLoading && (
                  <tr>
                    <td
                      colSpan={6}
                      className="px-4 py-8 text-center text-gray-500"
                    >
                      Loading saved destinations...
                    </td>
                  </tr>
                )}
                {!destinationsQuery.isLoading &&
                  destinations.map((dest) => {
                    const isExpanded = expandedDestinationId === dest.id;
                    const categoryNames =
                      dest.categoryIds
                        .map((id) => categoryById.get(id) ?? id)
                        .join(", ") || "—";
                    return (
                      <Fragment key={dest.id}>
                        <tr
                          onClick={() =>
                            setExpandedDestinationId((prev) =>
                              prev === dest.id ? null : dest.id,
                            )
                          }
                          aria-expanded={isExpanded}
                          className={`border-b border-brand-100/50 hover:bg-brand-50/40 transition-colors cursor-pointer ${
                            isExpanded ? "bg-brand-50/60" : ""
                          }`}
                        >
                          <td className="px-4 py-3">
                            <div className="flex items-start gap-2">
                              {isExpanded ? (
                                <ChevronDown className="w-4 h-4 mt-0.5 shrink-0 text-brand-500" />
                              ) : (
                                <ChevronRight className="w-4 h-4 mt-0.5 shrink-0 text-gray-400" />
                              )}
                              <div>
                                <p className="text-sm font-bold text-brand-600">
                                  {dest.name}
                                </p>
                                {getDescriptionPreview(dest.description) &&
                                  !isExpanded && (
                                    <p className="text-xs text-gray-500 line-clamp-1 max-w-xs">
                                      {getDescriptionPreview(dest.description)}
                                    </p>
                                  )}
                              </div>
                            </div>
                          </td>
                          <td className="px-4 py-3 text-gray-700">
                            {dest.gnIdentifier}
                          </td>
                          <td className="px-4 py-3 text-gray-700">
                            {categoryNames}
                          </td>
                          <td className="px-4 py-3 text-gray-700 font-mono text-xs">
                            {dest.latitude.toFixed(5)},{" "}
                            {dest.longitude.toFixed(5)}
                          </td>
                          <td className="px-4 py-3">
                            <StatusBadge value={dest.status} />
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-2">
                              <button
                                type="button"
                                disabled={
                                  dest.status === "approved" ||
                                  approveMutation.isPending
                                }
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleApprove(dest.id, dest.name);
                                }}
                                className="w-8 h-8 rounded-lg bg-green-100 text-green-700 flex items-center justify-center hover:bg-green-200 disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
                                aria-label={`Approve ${dest.name}`}
                                title="Approve destination"
                              >
                                <Check className="w-4 h-4" />
                              </button>
                              <Button
                                variant="outline"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  navigate({
                                    to: "/facilities",
                                    search: {
                                      destinationId: dest.id,
                                      destinationName: dest.name,
                                      latitude: dest.latitude,
                                      longitude: dest.longitude,
                                    },
                                  });
                                }}
                                className="text-xs px-2.5 py-1.5"
                              >
                                <MapPin className="w-3.5 h-3.5 mr-1" />
                                Facilities
                              </Button>
                            </div>
                          </td>
                        </tr>
                        {isExpanded && (
                          <tr className="border-b border-brand-100/50 bg-brand-50/30">
                            <td colSpan={6} className="px-6 py-4">
                              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                                <div className="md:col-span-3">
                                  <p className="font-bold uppercase tracking-wider text-gray-500 mb-2">
                                    Description
                                  </p>
                                  <DestinationDescriptionDetails
                                    description={dest.description}
                                  />
                                </div>
                                {(dest.imageUrls.length > 0 ||
                                  dest.youtubeUrls.length > 0) && (
                                  <div className="md:col-span-3">
                                    <PlaceMediaSection
                                      imageUrls={dest.imageUrls}
                                      youtubeUrls={dest.youtubeUrls}
                                      placeName={dest.name}
                                    />
                                  </div>
                                )}
                                <div>
                                  <p className="font-bold uppercase tracking-wider text-gray-500 mb-1">
                                    Destination ID
                                  </p>
                                  <p className="font-mono text-gray-700">
                                    {dest.id}
                                  </p>
                                </div>
                                <div>
                                  <p className="font-bold uppercase tracking-wider text-gray-500 mb-1">
                                    GN Division
                                  </p>
                                  <p className="text-gray-700">
                                    {dest.gnIdentifier}
                                  </p>
                                </div>
                                <div>
                                  <p className="font-bold uppercase tracking-wider text-gray-500 mb-1">
                                    Coordinates
                                  </p>
                                  <p className="font-mono text-gray-700">
                                    {dest.latitude}, {dest.longitude}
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
                                    {dest.createdAt
                                      ? formatDate(dest.createdAt)
                                      : "—"}
                                  </p>
                                </div>
                                <div>
                                  <p className="font-bold uppercase tracking-wider text-gray-500 mb-1">
                                    Updated
                                  </p>
                                  <p className="text-gray-700">
                                    {dest.updatedAt
                                      ? formatDate(dest.updatedAt)
                                      : "—"}
                                  </p>
                                </div>
                                <div className="md:col-span-3">
                                  <p className="font-bold uppercase tracking-wider text-gray-500 mb-1">
                                    Source References
                                  </p>
                                  {destinationSourcesQuery.isLoading ? (
                                    <p className="text-gray-500">
                                      Loading source references...
                                    </p>
                                  ) : (destinationSourcesQuery.data?.length ??
                                      0) === 0 ? (
                                    <p className="text-gray-500">—</p>
                                  ) : (
                                    <ul className="flex flex-col gap-1">
                                      {destinationSourcesQuery.data?.map(
                                        (ref) => (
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
                                        ),
                                      )}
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
                {!destinationsQuery.isLoading && destinations.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-4 py-12 text-center">
                      <EmptyState
                        message="No saved destinations found."
                        subMessage="Discover destinations above and save them to the database."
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
                {totalCount} destination(s)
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
