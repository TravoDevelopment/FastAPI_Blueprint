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

export const destinationCandidateSchema = z.object({
  name: z.string(),
  coordinates: coordinatesSchema,
  categoryCodes: z.array(z.string()),
  description: z.string(),
  sourceUrls: z.array(z.string()),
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
  description: z.string(),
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
