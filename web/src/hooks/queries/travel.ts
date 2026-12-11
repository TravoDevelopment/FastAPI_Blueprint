import { useQuery } from "@tanstack/react-query";

import dataAcquisitionClient from "../../lib/dataAcquisitionClient";
import {
  type Category,
  categoryListSchema,
  type CategoryType,
  destinationFacilityListSchema,
  type DestinationList,
  destinationListSchema,
  type FacilityList,
  facilityListSchema,
  type GnDivisionGroupList,
  gnDivisionGroupListSchema,
  type GnSuggestion,
  gnSuggestionListSchema,
  type LinkedFacility,
  type ParentExecution,
  parentExecutionListSchema,
  type RecordStatus,
  type ScrapingJobList,
  scrapingJobListSchema,
  type ScrapingSchedule,
  scrapingScheduleListSchema,
  type SourceReference,
  sourceReferenceListSchema,
} from "../../models/travel";

export const useCategories = (type?: CategoryType) => {
  return useQuery({
    queryKey: ["travel-categories", type ?? "all"],
    queryFn: async (): Promise<Category[]> => {
      const response = await dataAcquisitionClient.get(
        "/v1/source-registry/categories",
        {
          params: {
            ...(type ? { type } : {}),
            activeOnly: true,
          },
        },
      );
      return categoryListSchema.parse(response.data).categories;
    },
  });
};

export interface DestinationsQueryParams {
  page: number;
  pageSize: number;
  name?: string;
  gnIdentifier?: string;
  status?: RecordStatus | "";
}

export const useDestinations = ({
  page,
  pageSize,
  name,
  gnIdentifier,
  status,
}: DestinationsQueryParams) => {
  return useQuery({
    queryKey: [
      "destinations",
      page,
      pageSize,
      name ?? "",
      gnIdentifier ?? "",
      status ?? "",
    ],
    queryFn: async (): Promise<DestinationList> => {
      const response = await dataAcquisitionClient.get(
        "/v1/source-registry/destinations",
        {
          params: {
            page,
            page_size: pageSize,
            ...(name?.trim() ? { name: name.trim() } : {}),
            ...(gnIdentifier?.trim()
              ? { gnIdentifier: gnIdentifier.trim() }
              : {}),
            ...(status ? { status } : {}),
          },
        },
      );
      return destinationListSchema.parse(response.data);
    },
  });
};

export interface FacilitiesQueryParams {
  page: number;
  pageSize: number;
  name?: string;
  status?: RecordStatus | "";
}

export const useFacilities = ({
  page,
  pageSize,
  name,
  status,
}: FacilitiesQueryParams) => {
  return useQuery({
    queryKey: ["facilities", page, pageSize, name ?? "", status ?? ""],
    queryFn: async (): Promise<FacilityList> => {
      const response = await dataAcquisitionClient.get(
        "/v1/source-registry/facilities",
        {
          params: {
            page,
            page_size: pageSize,
            ...(name?.trim() ? { name: name.trim() } : {}),
            ...(status ? { status } : {}),
          },
        },
      );
      return facilityListSchema.parse(response.data);
    },
  });
};

export const useDestinationFacilities = (destinationId?: string) => {
  return useQuery({
    queryKey: ["destination-facilities", destinationId ?? ""],
    enabled: Boolean(destinationId),
    queryFn: async (): Promise<LinkedFacility[]> => {
      const response = await dataAcquisitionClient.get(
        `/v1/source-registry/destinations/${destinationId}/facilities`,
      );
      return destinationFacilityListSchema.parse(response.data).facilities;
    },
  });
};

export const useGnSuggestions = (query: string) => {
  const trimmed = query.trim();
  return useQuery({
    queryKey: ["gn-suggestions", trimmed],
    enabled: trimmed.length >= 2,
    queryFn: async (): Promise<GnSuggestion[]> => {
      const response = await dataAcquisitionClient.get(
        "/v1/discovery/gn-divisions",
        {
          params: { q: trimmed, limit: 15 },
        },
      );
      return gnSuggestionListSchema.parse(response.data).results;
    },
  });
};

export const useScrapingSchedules = () => {
  return useQuery({
    queryKey: ["scraping-schedules"],
    queryFn: async (): Promise<ScrapingSchedule[]> => {
      const response = await dataAcquisitionClient.get(
        "/v1/scraping-schedules/",
      );
      return scrapingScheduleListSchema.parse(response.data).items;
    },
  });
};

export const useParentExecutions = () => {
  return useQuery({
    queryKey: ["parent-executions"],
    queryFn: async (): Promise<ParentExecution[]> => {
      const response = await dataAcquisitionClient.get(
        "/v1/parent-executions/",
      );
      return parentExecutionListSchema.parse(response.data).items;
    },
    refetchInterval: (query) => {
      const active = query.state.data?.some(
        (item) => item.status === "discovering" || item.status === "running",
      );
      return active ? 5000 : false;
    },
  });
};

export const useParentExecutionJobs = (
  parentExecutionId: string | null,
  page = 1,
  pageSize = 20,
) => {
  return useQuery({
    queryKey: ["parent-execution-jobs", parentExecutionId ?? "", page, pageSize],
    enabled: Boolean(parentExecutionId),
    queryFn: async (): Promise<ScrapingJobList> => {
      const response = await dataAcquisitionClient.get(
        `/v1/parent-executions/${parentExecutionId}/scraping-jobs`,
        {
          params: { page, page_size: pageSize },
        },
      );
      return scrapingJobListSchema.parse(response.data);
    },
  });
};

export const useGnDivisionGroups = (enabled = true) => {
  return useQuery({
    queryKey: ["gn-division-groups"],
    enabled,
    queryFn: async (): Promise<GnDivisionGroupList> => {
      const response = await dataAcquisitionClient.get(
        "/v1/discovery/gn-division-groups",
      );
      return gnDivisionGroupListSchema.parse(response.data);
    },
  });
};

export const useSourceReferences = ({
  destinationId,
  facilityId,
}: {
  destinationId?: string | null;
  facilityId?: string | null;
}) => {
  const id = destinationId ?? facilityId ?? "";
  return useQuery({
    queryKey: ["source-references", destinationId ? "destination" : "facility", id],
    enabled: Boolean(destinationId || facilityId),
    queryFn: async (): Promise<SourceReference[]> => {
      const response = await dataAcquisitionClient.get(
        "/v1/source-registry/source-references",
        {
          params: {
            ...(destinationId ? { destinationId } : {}),
            ...(facilityId ? { facilityId } : {}),
          },
        },
      );
      return sourceReferenceListSchema.parse(response.data).sourceReferences;
    },
  });
};
