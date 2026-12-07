import { useQuery } from "@tanstack/react-query";

import dataAcquisitionClient from "../../lib/dataAcquisitionClient";
import {
  type Category,
  categoryListSchema,
  type CategoryType,
  type DestinationList,
  destinationFacilityListSchema,
  destinationListSchema,
  type FacilityList,
  facilityListSchema,
  type GnSuggestion,
  gnSuggestionListSchema,
  type LinkedFacility,
  type RecordStatus,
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
