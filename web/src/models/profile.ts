import { z } from "zod";

export const TRANSPORTATION_OPTIONS = [
  "train",
  "car",
  "bus",
  "flight",
  "bicycle",
  "walking",
  "ferry",
  "motorbike",
  "tuk_tuk",
] as const;

export const ACCOMMODATION_OPTIONS = [
  "hotel",
  "camping",
  "guesthouse",
  "hostel",
  "resort",
  "villa",
  "homestay",
  "apartment",
  "eco_lodge",
] as const;

export const userProfileSchema = z.object({
  id: z.string(),
  identityUserId: z.string(),
  firstName: z.string().nullable(),
  lastName: z.string().nullable(),
  createdAt: z.string().nullable(),
  updatedAt: z.string().nullable(),
});

export type UserProfile = z.infer<typeof userProfileSchema>;

export const preferredFeatureSchema = z.object({
  id: z.string(),
  preferencesId: z.string(),
  subcategoryRef: z.string(),
  createdAt: z.string().nullable(),
});

export type PreferredFeature = z.infer<typeof preferredFeatureSchema>;

export const userPreferencesSchema = z.object({
  id: z.string(),
  profileId: z.string(),
  preferredTransportation: z.array(z.string()).nullable(),
  preferredAccommodation: z.array(z.string()).nullable(),
  preferredFeatures: z.array(preferredFeatureSchema),
  createdAt: z.string().nullable(),
  updatedAt: z.string().nullable(),
});

export type UserPreferences = z.infer<typeof userPreferencesSchema>;

export interface CategoryNode {
  id: string;
  code: string;
  name: string;
  type: string;
  isActive: boolean;
  parentCategoryId: string | null;
  children: CategoryNode[];
}

export const categoryNodeSchema: z.ZodType<CategoryNode> = z.lazy(() =>
  z.object({
    id: z.string(),
    code: z.string(),
    name: z.string(),
    type: z.string(),
    isActive: z.boolean(),
    parentCategoryId: z.string().nullable(),
    children: z.array(categoryNodeSchema).default([]),
  }),
);

export const categoryListSchema = z.object({
  categories: z.array(categoryNodeSchema),
});

export const favoritePlaceSchema = z.object({
  id: z.string(),
  profileId: z.string(),
  placeType: z.enum(["destination", "facility"]),
  placeRef: z.string(),
  createdAt: z.string().nullable(),
});

export type FavoritePlace = z.infer<typeof favoritePlaceSchema>;

export const favoritePlaceListSchema = z.object({
  items: z.array(favoritePlaceSchema),
  pageInfo: z.object({
    page: z.number(),
    pageSize: z.number(),
    totalCount: z.number(),
  }),
});

export type FavoritePlaceList = z.infer<typeof favoritePlaceListSchema>;
