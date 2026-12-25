import { useMutation, useQueryClient } from "@tanstack/react-query";

import dataAcquisitionClient from "../../lib/dataAcquisitionClient";
import {
  type BulkScrapingSchedulesResponse,
  bulkScrapingSchedulesResponseSchema,
  type Destination,
  type DestinationDescription,
  type DestinationDiscoveryResponse,
  destinationDiscoveryResponseSchema,
  destinationSchema,
  type Facility,
  type FacilityDiscoveryResponse,
  facilityDiscoveryResponseSchema,
  facilitySchema,
  type ParentExecution,
  parentExecutionSchema,
  type ScheduleType,
  type ScrapingSchedule,
  scrapingScheduleSchema,
} from "../../models/travel";

export interface DiscoverDestinationsInput {
  gnIdentifier: string;
  categoryCodes: string[];
  persist?: boolean;
}

export const useDiscoverDestinations = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (
      input: DiscoverDestinationsInput,
    ): Promise<DestinationDiscoveryResponse> => {
      const response = await dataAcquisitionClient.post(
        "/v1/discovery/destinations",
        {
          gnIdentifier: input.gnIdentifier.trim(),
          categoryCodes: input.categoryCodes,
          persist: input.persist ?? false,
        },
      );
      return destinationDiscoveryResponseSchema.parse(response.data);
    },
    onSuccess: (data) => {
      if (data.persisted) {
        queryClient.invalidateQueries({ queryKey: ["destinations"] });
      }
    },
  });
};

export interface RegisterDestinationInput {
  name: string;
  gnIdentifier: string;
  latitude: number;
  longitude: number;
  categoryIds: string[];
  description: DestinationDescription;
  sourceUrls?: string[];
  youtubeUrls?: string[];
  imageUrls?: string[];
}

export const useRegisterDestination = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (
      input: RegisterDestinationInput,
    ): Promise<Destination> => {
      const response = await dataAcquisitionClient.post(
        "/v1/source-registry/destinations",
        {
          name: input.name,
          gnIdentifier: input.gnIdentifier,
          latitude: input.latitude,
          longitude: input.longitude,
          categoryIds: input.categoryIds,
          description: input.description,
          youtubeUrls: input.youtubeUrls ?? [],
          imageUrls: input.imageUrls ?? [],
        },
      );
      const saved = destinationSchema.parse(response.data);

      for (const url of input.sourceUrls ?? []) {
        await dataAcquisitionClient.post(
          "/v1/source-registry/source-references",
          {
            url,
            destinationId: saved.id,
          },
        );
      }

      return saved;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["destinations"] });
    },
  });
};

export const useApproveDestination = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (destinationId: string): Promise<Destination> => {
      const response = await dataAcquisitionClient.post(
        `/v1/source-registry/destinations/${destinationId}:approve`,
      );
      return destinationSchema.parse(response.data);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["destinations"] });
    },
  });
};

export interface DiscoverFacilitiesInput {
  latitude: number;
  longitude: number;
  radiusMeters: number;
  categoryCodes: string[];
}

export const useDiscoverFacilities = () => {
  return useMutation({
    mutationFn: async (
      input: DiscoverFacilitiesInput,
    ): Promise<FacilityDiscoveryResponse> => {
      const response = await dataAcquisitionClient.post(
        "/v1/discovery/facilities",
        {
          latitude: input.latitude,
          longitude: input.longitude,
          radiusMeters: input.radiusMeters,
          categoryCodes: input.categoryCodes,
        },
      );
      return facilityDiscoveryResponseSchema.parse(response.data);
    },
  });
};

export interface RegisterFacilityInput {
  name: string;
  latitude: number;
  longitude: number;
  categoryIds: string[];
  details: Record<string, string>;
  sourceUrls?: string[];
  destinationId?: string;
  distanceMeters?: number;
}

export const useRegisterFacility = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: RegisterFacilityInput): Promise<Facility> => {
      const response = await dataAcquisitionClient.post(
        "/v1/source-registry/facilities",
        {
          name: input.name,
          latitude: input.latitude,
          longitude: input.longitude,
          categoryIds: input.categoryIds,
          details: input.details,
        },
      );
      const saved = facilitySchema.parse(response.data);

      if (input.destinationId && input.distanceMeters !== undefined) {
        await dataAcquisitionClient.post(
          `/v1/source-registry/destinations/${input.destinationId}/facilities`,
          {
            facilityId: saved.id,
            distanceMeters: input.distanceMeters,
            distanceType: "haversine",
          },
        );
      }

      for (const url of input.sourceUrls ?? []) {
        await dataAcquisitionClient.post(
          "/v1/source-registry/source-references",
          {
            url,
            facilityId: saved.id,
          },
        );
      }

      return saved;
    },
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: ["facilities"] });
      if (variables.destinationId) {
        queryClient.invalidateQueries({
          queryKey: ["destination-facilities", variables.destinationId],
        });
      }
    },
  });
};

export const useApproveFacility = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (facilityId: string): Promise<Facility> => {
      const response = await dataAcquisitionClient.post(
        `/v1/source-registry/facilities/${facilityId}:approve`,
      );
      return facilitySchema.parse(response.data);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["facilities"] });
      queryClient.invalidateQueries({ queryKey: ["destination-facilities"] });
    },
  });
};

export const useRunScrapingScheduleNow = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (scheduleId: string): Promise<ParentExecution> => {
      const response = await dataAcquisitionClient.post(
        `/v1/scraping-schedules/${scheduleId}:run-now`,
      );
      return parentExecutionSchema.parse(response.data);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["scraping-schedules"] });
      queryClient.invalidateQueries({ queryKey: ["parent-executions"] });
    },
  });
};

export const useEnableScrapingSchedule = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (scheduleId: string): Promise<ScrapingSchedule> => {
      const response = await dataAcquisitionClient.post(
        `/v1/scraping-schedules/${scheduleId}:enable`,
      );
      return scrapingScheduleSchema.parse(response.data);
    },
    onSuccess: (data, scheduleId) => {
      queryClient.setQueryData<ScrapingSchedule[]>(
        ["scraping-schedules"],
        (old) =>
          old
            ? old.map((schedule) =>
                schedule.id === scheduleId ? data : schedule,
              )
            : old,
      );
      queryClient.invalidateQueries({ queryKey: ["scraping-schedules"] });
    },
  });
};

export const useDisableScrapingSchedule = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (scheduleId: string): Promise<ScrapingSchedule> => {
      const response = await dataAcquisitionClient.post(
        `/v1/scraping-schedules/${scheduleId}:disable`,
      );
      return scrapingScheduleSchema.parse(response.data);
    },
    onSuccess: (data, scheduleId) => {
      queryClient.setQueryData<ScrapingSchedule[]>(
        ["scraping-schedules"],
        (old) =>
          old
            ? old.map((schedule) =>
                schedule.id === scheduleId ? data : schedule,
              )
            : old,
      );
      queryClient.invalidateQueries({ queryKey: ["scraping-schedules"] });
    },
  });
};

export interface CreateScrapingScheduleInput {
  name: string;
  nextRunAt: string;
  scheduleType?: ScheduleType;
  intervalDays: number;
  gnIdentifiers?: string[];
}
export const useCreateScrapingSchedule = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (
      input: CreateScrapingScheduleInput,
    ): Promise<ScrapingSchedule> => {
      const response = await dataAcquisitionClient.post(
        "/v1/scraping-schedules/",
        {
          name: input.name.trim(),
          nextRunAt: input.nextRunAt,
          frequency: "weekly",
          scheduleType: input.scheduleType ?? "facility",
          intervalDays: input.intervalDays,
          gnIdentifiers: input.gnIdentifiers ?? [],
        },
      );
      return scrapingScheduleSchema.parse(response.data);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["scraping-schedules"] });
    },
  });
};

export interface CreateBulkScrapingSchedulesInput {
  namePrefix: string;
  nextRunAt: string;
  scheduleType: ScheduleType;
  intervalDays: number;
  groupIndices?: number[];
  enableImmediately?: boolean;
}

export const useCreateBulkScrapingSchedules = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (
      input: CreateBulkScrapingSchedulesInput,
    ): Promise<BulkScrapingSchedulesResponse> => {
      const response = await dataAcquisitionClient.post(
        "/v1/scraping-schedules:bulk",
        {
          namePrefix: input.namePrefix.trim(),
          nextRunAt: input.nextRunAt,
          frequency: "weekly",
          scheduleType: input.scheduleType,
          intervalDays: input.intervalDays,
          groupIndices: input.groupIndices ?? [],
          enableImmediately: input.enableImmediately ?? false,
        },
      );
      return bulkScrapingSchedulesResponseSchema.parse(response.data);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["scraping-schedules"] });
    },
  });
};

export const useDeleteScrapingSchedule = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (scheduleId: string): Promise<void> => {
      await dataAcquisitionClient.delete(
        `/v1/scraping-schedules/${scheduleId}`,
      );
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["scraping-schedules"] });
    },
  });
};

export const useStartManualExecution = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (
      gnIdentifiers: string[] = [],
    ): Promise<ParentExecution> => {
      const response = await dataAcquisitionClient.post(
        "/v1/parent-executions/",
        {
          triggerType: "manual",
          scheduleId: null,
          occurrenceId: null,
          gnIdentifiers,
        },
      );
      return parentExecutionSchema.parse(response.data);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["parent-executions"] });
    },
  });
};

export const useReconcileParentExecution = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (parentExecutionId: string): Promise<ParentExecution> => {
      const response = await dataAcquisitionClient.post(
        `/v1/parent-executions/${parentExecutionId}:reconcile`,
      );
      return parentExecutionSchema.parse(response.data);
    },
    onSuccess: (_data, parentExecutionId) => {
      queryClient.invalidateQueries({ queryKey: ["parent-executions"] });
      queryClient.invalidateQueries({
        queryKey: ["parent-execution-jobs", parentExecutionId],
      });
    },
  });
};
