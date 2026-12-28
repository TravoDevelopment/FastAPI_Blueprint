import { z } from "zod";

export const categoryTypeSchema = z.enum(["destination", "facility"]);
export type CategoryType = z.infer<typeof categoryTypeSchema>;

export const recordStatusSchema = z.enum(["pending", "approved", "rejected"]);
export type RecordStatus = z.infer<typeof recordStatusSchema>;

export const categorySchema = z.object({
  id: z.string(),
  code: z.string(),
  name: z.string(),
  type: categoryTypeSchema,
  isActive: z.boolean(),
});
export type Category = z.infer<typeof categorySchema>;

export const categoryListSchema = z.object({
  categories: z.array(categorySchema),
});

export const coordinatesSchema = z.object({
  latitude: z.number(),
  longitude: z.number(),
});

export const destinationDescriptionSchema = z.preprocess((value) => {
  if (typeof value === "string") {
    const trimmed = value.trim();
    return trimmed ? { overview: trimmed } : {};
  }
  return value ?? {};
}, z.record(z.string(), z.string()));

export type DestinationDescription = z.infer<
  typeof destinationDescriptionSchema
>;

export const destinationCandidateSchema = z.object({
  name: z.string(),
  coordinates: coordinatesSchema,
  categoryCodes: z.array(z.string()),
  description: destinationDescriptionSchema,
  sourceUrls: z.array(z.string()),
  youtubeUrls: z.array(z.string()).default([]),
  imageUrls: z.array(z.string()).default([]),
  verificationStatus: z.literal("unverified"),
});
export type DestinationCandidate = z.infer<typeof destinationCandidateSchema>;

export const destinationDiscoveryResponseSchema = z.object({
  candidates: z.array(destinationCandidateSchema),
  rejectedCount: z.number(),
  persisted: z.boolean(),
});
export type DestinationDiscoveryResponse = z.infer<
  typeof destinationDiscoveryResponseSchema
>;

export const pageInfoSchema = z.object({
  page: z.number(),
  pageSize: z.number(),
  totalCount: z.number(),
});

export const destinationSchema = z.object({
  id: z.string(),
  name: z.string(),
  gnIdentifier: z.string(),
  latitude: z.number(),
  longitude: z.number(),
  categoryIds: z.array(z.string()),
  description: destinationDescriptionSchema,
  youtubeUrls: z.array(z.string()).default([]),
  imageUrls: z.array(z.string()).default([]),
  status: recordStatusSchema,
  createdAt: z.string().nullable(),
  updatedAt: z.string().nullable(),
});
export type Destination = z.infer<typeof destinationSchema>;

export const destinationListSchema = z.object({
  destinations: z.array(destinationSchema),
  pageInfo: pageInfoSchema,
});
export type DestinationList = z.infer<typeof destinationListSchema>;

export const facilityCandidateSchema = z.object({
  name: z.string(),
  coordinates: coordinatesSchema,
  categoryCodes: z.array(z.string()),
  details: z.string(),
  sourceUrls: z.array(z.string()),
  verificationStatus: z.literal("unverified"),
});
export type FacilityCandidate = z.infer<typeof facilityCandidateSchema>;

export const nearbyFacilitySchema = z.object({
  facility: facilityCandidateSchema,
  distanceMeters: z.number(),
});
export type NearbyFacility = z.infer<typeof nearbyFacilitySchema>;

export const facilityDiscoveryResponseSchema = z.object({
  facilities: z.array(nearbyFacilitySchema),
  persisted: z.literal(false),
});
export type FacilityDiscoveryResponse = z.infer<
  typeof facilityDiscoveryResponseSchema
>;

export const facilitySchema = z.object({
  id: z.string(),
  name: z.string(),
  latitude: z.number(),
  longitude: z.number(),
  categoryIds: z.array(z.string()),
  details: z.record(z.string(), z.string()),
  status: recordStatusSchema,
  createdAt: z.string().nullable(),
  updatedAt: z.string().nullable(),
});
export type Facility = z.infer<typeof facilitySchema>;

export const facilityListSchema = z.object({
  facilities: z.array(facilitySchema),
  pageInfo: pageInfoSchema,
});
export type FacilityList = z.infer<typeof facilityListSchema>;

export const linkedFacilitySchema = z.object({
  facility: facilitySchema,
  distanceMeters: z.number(),
  distanceType: z.string(),
});
export type LinkedFacility = z.infer<typeof linkedFacilitySchema>;

export const destinationFacilityListSchema = z.object({
  facilities: z.array(linkedFacilitySchema),
});

export const gnSuggestionSchema = z.object({
  gnIdentifier: z.string(),
  name: z.string(),
  dsd: z.string(),
  district: z.string(),
});
export type GnSuggestion = z.infer<typeof gnSuggestionSchema>;

export const gnSuggestionListSchema = z.object({
  results: z.array(gnSuggestionSchema),
});

export const scheduleFrequencySchema = z.literal("weekly");
export type ScheduleFrequency = z.infer<typeof scheduleFrequencySchema>;

export const scheduleTypeSchema = z.enum(["facility", "place"]);
export type ScheduleType = z.infer<typeof scheduleTypeSchema>;

export const gnDivisionGroupSchema = z.object({
  groupIndex: z.number(),
  groupName: z.string(),
  divisionCount: z.number(),
  gnIdentifiers: z.array(z.string()),
  sampleNames: z.array(z.string()),
  districts: z.array(z.string()),
});
export type GnDivisionGroup = z.infer<typeof gnDivisionGroupSchema>;

export const gnDivisionGroupListSchema = z.object({
  groups: z.array(gnDivisionGroupSchema),
  totalDivisions: z.number(),
});
export type GnDivisionGroupList = z.infer<typeof gnDivisionGroupListSchema>;

export const scrapingScheduleSchema = z.object({
  id: z.string(),
  name: z.string(),
  frequency: scheduleFrequencySchema,
  scheduleType: scheduleTypeSchema.default("facility"),
  intervalDays: z.number(),
  nextRunAt: z.string(),
  gnIdentifiers: z.array(z.string()).default([]),
  isEnabled: z.boolean(),
  isDeleted: z.boolean(),
  createdAt: z.string().nullable(),
  updatedAt: z.string().nullable(),
});
export type ScrapingSchedule = z.infer<typeof scrapingScheduleSchema>;

export const scrapingScheduleListSchema = z.object({
  items: z.array(scrapingScheduleSchema),
  totalCount: z.number(),
});
export type ScrapingScheduleList = z.infer<typeof scrapingScheduleListSchema>;

export const bulkScrapingSchedulesResponseSchema = z.object({
  items: z.array(scrapingScheduleSchema),
  createdCount: z.number(),
});
export type BulkScrapingSchedulesResponse = z.infer<
  typeof bulkScrapingSchedulesResponseSchema
>;

export const triggerTypeSchema = z.enum(["scheduled", "manual"]);
export type TriggerType = z.infer<typeof triggerTypeSchema>;

export const parentExecutionStatusSchema = z.enum([
  "discovering",
  "running",
  "succeeded",
  "partial_failed",
  "failed",
  "cancelled",
]);
export type ParentExecutionStatus = z.infer<typeof parentExecutionStatusSchema>;

export const parentExecutionSchema = z.object({
  id: z.string(),
  triggerType: triggerTypeSchema,
  scheduleType: scheduleTypeSchema.default("facility"),
  status: parentExecutionStatusSchema,
  scheduleId: z.string().nullable(),
  occurrenceId: z.string().nullable(),
  gnIdentifiers: z.array(z.string()).default([]),
  discoveryCompleted: z.boolean(),
  createdAt: z.string().nullable(),
  startedAt: z.string().nullable(),
  completedAt: z.string().nullable(),
  totalCount: z.number(),
  succeededCount: z.number(),
  failedCount: z.number(),
  cancelledCount: z.number(),
});
export type ParentExecution = z.infer<typeof parentExecutionSchema>;

export const parentExecutionListSchema = z.object({
  items: z.array(parentExecutionSchema),
  totalCount: z.number(),
});
export type ParentExecutionList = z.infer<typeof parentExecutionListSchema>;

export const scrapingJobStatusSchema = z.enum([
  "queued",
  "scraping",
  "awaiting_review",
  "handing_off",
  "succeeded",
  "retryable_failure",
  "permanent_failure",
  "cancelled",
  "failed",
]);
export type ScrapingJobStatus = z.infer<typeof scrapingJobStatusSchema>;

export const retryPolicySchema = z.object({
  maxAttempts: z.number(),
  delaySeconds: z.number(),
});

export const scrapingJobSchema = z.object({
  id: z.string(),
  parentExecutionId: z.string(),
  sequence: z.number(),
  destinationId: z.string(),
  placeName: z.string(),
  latitude: z.number(),
  longitude: z.number(),
  categoryId: z.string().nullable(),
  categoryCode: z.string(),
  facilityCategoryName: z.string(),
  radiusMeters: z.number(),
  status: scrapingJobStatusSchema,
  resultReference: z.string().nullable(),
  retryPolicy: retryPolicySchema,
  createdAt: z.string().nullable(),
  updatedAt: z.string().nullable(),
});
export type ScrapingJob = z.infer<typeof scrapingJobSchema>;

export const scrapingJobListSchema = z.object({
  items: z.array(scrapingJobSchema),
  pageInfo: pageInfoSchema,
});
export type ScrapingJobList = z.infer<typeof scrapingJobListSchema>;

export const sourceReferenceSchema = z.object({
  id: z.string(),
  url: z.string(),
  destinationId: z.string().nullable(),
  facilityId: z.string().nullable(),
  collectedAt: z.string(),
  verificationStatus: z.enum(["pending", "verified"]),
});
export type SourceReference = z.infer<typeof sourceReferenceSchema>;

export const sourceReferenceListSchema = z.object({
  sourceReferences: z.array(sourceReferenceSchema),
});
