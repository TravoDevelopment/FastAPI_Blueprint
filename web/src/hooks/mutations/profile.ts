import { useMutation, useQueryClient } from "@tanstack/react-query";

import { userProfileClient } from "../../lib/client";
import {
  type FavoritePlace,
  favoritePlaceSchema,
  type PreferredFeature,
  preferredFeatureSchema,
  type UserPreferences,
  userPreferencesSchema,
  type UserProfile,
  userProfileSchema,
} from "../../models/profile";
import { PROFILE_QUERY_KEYS } from "../queries/profile";

export interface ProfilePayload {
  firstName?: string | null;
  lastName?: string | null;
}

export interface PreferencesPayload {
  preferredTransportation?: string[] | null;
  preferredAccommodation?: string[] | null;
}

export interface SaveFavoritePlacePayload {
  placeType: "destination" | "facility";
  placeRef: string;
}

export const useCreateProfile = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: ProfilePayload = {}): Promise<UserProfile> => {
      const response = await userProfileClient.post("/v1/profiles", payload);
      return userProfileSchema.parse(response.data);
    },
    onSuccess: (profile) => {
      queryClient.setQueryData(PROFILE_QUERY_KEYS.profile, profile);
      queryClient.invalidateQueries({ queryKey: PROFILE_QUERY_KEYS.profile });
    },
  });
};

export const useUpdateProfile = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: ProfilePayload): Promise<UserProfile> => {
      const response = await userProfileClient.patch(
        "/v1/profiles/me",
        payload,
      );
      return userProfileSchema.parse(response.data);
    },
    onSuccess: (profile) => {
      queryClient.setQueryData(PROFILE_QUERY_KEYS.profile, profile);
    },
  });
};

export const useDeleteProfile = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (): Promise<void> => {
      await userProfileClient.delete("/v1/profiles/me");
    },
    onSuccess: () => {
      queryClient.setQueryData(PROFILE_QUERY_KEYS.profile, null);
      queryClient.setQueryData(PROFILE_QUERY_KEYS.preferences, null);
      queryClient.invalidateQueries({ queryKey: ["user-profile"] });
    },
  });
};

export const useCreatePreferences = () => {
  const queryClient = useQueryClient();
  return useMutation({
    onMutate: async () => {
      await queryClient.cancelQueries({
        queryKey: PROFILE_QUERY_KEYS.preferences,
      });
    },
    mutationFn: async (
      payload: PreferencesPayload,
    ): Promise<UserPreferences> => {
      const response = await userProfileClient.post(
        "/v1/profiles/me/preferences",
        payload,
      );
      return userPreferencesSchema.parse(response.data);
    },
    onSuccess: (preferences) => {
      queryClient.setQueryData(PROFILE_QUERY_KEYS.preferences, preferences);
      queryClient.invalidateQueries({
        queryKey: PROFILE_QUERY_KEYS.preferences,
      });
    },
  });
};

export const useUpdatePreferences = () => {
  const queryClient = useQueryClient();
  return useMutation({
    onMutate: async () => {
      await queryClient.cancelQueries({
        queryKey: PROFILE_QUERY_KEYS.preferences,
      });
    },
    mutationFn: async (
      payload: PreferencesPayload,
    ): Promise<UserPreferences> => {
      const response = await userProfileClient.patch(
        "/v1/profiles/me/preferences",
        payload,
      );
      return userPreferencesSchema.parse(response.data);
    },
    onSuccess: (preferences) => {
      queryClient.setQueryData(PROFILE_QUERY_KEYS.preferences, preferences);
      queryClient.invalidateQueries({
        queryKey: PROFILE_QUERY_KEYS.preferences,
      });
    },
  });
};

export const useAddPreferredFeature = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (subcategoryRef: string): Promise<PreferredFeature> => {
      const response = await userProfileClient.post(
        "/v1/profiles/me/preferences/features",
        { subcategoryRef },
      );
      return preferredFeatureSchema.parse(response.data);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: PROFILE_QUERY_KEYS.preferences,
      });
    },
  });
};

export const useReplacePreferredFeatures = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (
      subcategoryRefs: string[],
    ): Promise<PreferredFeature[]> => {
      const response = await userProfileClient.put(
        "/v1/profiles/me/preferences/features",
        { subcategoryRefs },
      );
      return preferredFeatureSchema.array().parse(response.data);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: PROFILE_QUERY_KEYS.preferences,
      });
    },
  });
};

export const useRemovePreferredFeature = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (featureId: string): Promise<void> => {
      await userProfileClient.delete(
        `/v1/profiles/me/preferences/features/${featureId}`,
      );
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: PROFILE_QUERY_KEYS.preferences,
      });
    },
  });
};

export const useSaveFavoritePlace = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (
      payload: SaveFavoritePlacePayload,
    ): Promise<FavoritePlace> => {
      const response = await userProfileClient.post(
        "/v1/profiles/me/favorites",
        payload,
      );
      return favoritePlaceSchema.parse(response.data);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ["user-profile", "favorites"],
      });
    },
  });
};

export const useRemoveFavoritePlace = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (favoriteId: string): Promise<void> => {
      await userProfileClient.delete(`/v1/profiles/me/favorites/${favoriteId}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ["user-profile", "favorites"],
      });
    },
  });
};
