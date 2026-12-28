import { useQuery } from "@tanstack/react-query";

import { dataAcquisitionClient, userProfileClient } from "../../lib/client";
import { getProblem } from "../../lib/problem";
import {
  categoryListSchema,
  type CategoryNode,
  type FavoritePlaceList,
  favoritePlaceListSchema,
  type UserPreferences,
  userPreferencesSchema,
  type UserProfile,
  userProfileSchema,
} from "../../models/profile";

export const PROFILE_QUERY_KEYS = {
  profile: ["user-profile", "me"] as const,
  preferences: ["user-profile", "preferences"] as const,
  categories: ["data-acquisition", "categories"] as const,
  favorites: (page: number, pageSize: number) =>
    ["user-profile", "favorites", page, pageSize] as const,
};

export const fetchMyProfile = async (): Promise<UserProfile | null> => {
  try {
    const response =
      await userProfileClient.get<UserProfile>("/v1/profiles/me");
    return userProfileSchema.parse(response.data);
  } catch (error) {
    if (getProblem(error)?.code === "profile_not_found") {
      return null;
    }
    throw error;
  }
};

export const useMyProfile = () => {
  return useQuery({
    queryKey: PROFILE_QUERY_KEYS.profile,
    queryFn: fetchMyProfile,
    retry: false,
  });
};

export const fetchMyPreferences = async (): Promise<UserPreferences | null> => {
  try {
    const response = await userProfileClient.get<UserPreferences>(
      "/v1/profiles/me/preferences",
    );
    return userPreferencesSchema.parse(response.data);
  } catch (error) {
    const code = getProblem(error)?.code;
    if (code === "profile_not_found" || code === "preferences_not_found") {
      return null;
    }
    throw error;
  }
};

export const useMyPreferences = (enabled: boolean) => {
  return useQuery({
    queryKey: PROFILE_QUERY_KEYS.preferences,
    queryFn: fetchMyPreferences,
    enabled,
    retry: false,
  });
};

export const fetchCategories = async (): Promise<CategoryNode[]> => {
  const response = await dataAcquisitionClient.get(
    "/v1/source-registry/categories",
    { params: { activeOnly: true } },
  );
  return categoryListSchema.parse(response.data).categories;
};

export const useCategories = (enabled = true) => {
  return useQuery({
    queryKey: PROFILE_QUERY_KEYS.categories,
    queryFn: fetchCategories,
    enabled,
    staleTime: 1000 * 60 * 5,
  });
};

export const fetchMyFavoritePlaces = async (
  page = 1,
  pageSize = 20,
): Promise<FavoritePlaceList> => {
  const response = await userProfileClient.get<FavoritePlaceList>(
    "/v1/profiles/me/favorites",
    { params: { page, pageSize } },
  );
  return favoritePlaceListSchema.parse(response.data);
};

export const useMyFavoritePlaces = (
  enabled: boolean,
  page = 1,
  pageSize = 20,
) => {
  return useQuery({
    queryKey: PROFILE_QUERY_KEYS.favorites(page, pageSize),
    queryFn: () => fetchMyFavoritePlaces(page, pageSize),
    enabled,
    retry: false,
  });
};
