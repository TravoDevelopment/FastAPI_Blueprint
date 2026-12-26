import {
  Check,
  Compass,
  Heart,
  Loader2,
  MapPin,
  SlidersHorizontal,
  Sparkles,
  Trash2,
} from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "../../components/common/Button";
import { Input } from "../../components/common/Input";
import {
  useCreatePreferences,
  useCreateProfile,
  useDeleteProfile,
  useRemoveFavoritePlace,
  useRemovePreferredFeature,
  useReplacePreferredFeatures,
  useUpdatePreferences,
  useUpdateProfile,
} from "../../hooks/mutations/profile";
import {
  useCategories,
  useMyFavoritePlaces,
  useMyPreferences,
  useMyProfile,
} from "../../hooks/queries/profile";
import { useUser } from "../../hooks/queries/user";
import { getProblem, problemMessage } from "../../lib/problem";
import {
  ACCOMMODATION_OPTIONS,
  type CategoryNode,
  TRANSPORTATION_OPTIONS,
} from "../../models/profile";

function formatLabel(code: string): string {
  return code
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function flattenSubcategories(
  nodes: CategoryNode[],
): Map<string, { name: string; parentName: string }> {
  const map = new Map<string, { name: string; parentName: string }>();
  for (const parent of nodes) {
    for (const child of parent.children) {
      map.set(child.id, { name: child.name, parentName: parent.name });
    }
  }
  return map;
}

export function Profile() {
  const { data: user } = useUser();
  const { data: profile, isLoading: isProfileLoading } = useMyProfile();
  const hasProfile = Boolean(profile);

  const { data: preferences, isLoading: isPreferencesLoading } =
    useMyPreferences(hasProfile);
  const { data: categories = [], isLoading: isCategoriesLoading } =
    useCategories(true);
  const { data: favoritesPage } = useMyFavoritePlaces(hasProfile, 1, 20);

  const createProfile = useCreateProfile();
  const updateProfile = useUpdateProfile();
  const deleteProfile = useDeleteProfile();
  const createPreferences = useCreatePreferences();
  const updatePreferences = useUpdatePreferences();
  const replacePreferredFeatures = useReplacePreferredFeatures();
  const removePreferredFeature = useRemovePreferredFeature();
  const removeFavoritePlace = useRemoveFavoritePlace();

  const [draftFirstName, setDraftFirstName] = useState<string | null>(null);
  const [draftLastName, setDraftLastName] = useState<string | null>(null);
  const [draftTransport, setDraftTransport] = useState<string[] | null>(null);
  const [draftAccommodation, setDraftAccommodation] = useState<string[] | null>(
    null,
  );
  const [activeParentId, setActiveParentId] = useState<string | null>(null);
  const [draftSubcategoryIds, setDraftSubcategoryIds] = useState<
    string[] | null
  >(null);

  const firstName = draftFirstName ?? profile?.firstName ?? "";
  const lastName = draftLastName ?? profile?.lastName ?? "";
  const selectedTransport =
    draftTransport ?? preferences?.preferredTransportation ?? [];
  const selectedAccommodation =
    draftAccommodation ?? preferences?.preferredAccommodation ?? [];
  const selectedSubcategoryIds =
    draftSubcategoryIds ??
    preferences?.preferredFeatures.map((f) => f.subcategoryRef) ??
    [];

  const activeParent = categories.find((c) => c.id === activeParentId) ?? null;
  const subcategoryLookup = flattenSubcategories(categories);

  const fullName = [profile?.firstName, profile?.lastName]
    .filter(Boolean)
    .join(" ");
  const displayName = fullName || user?.username || "User";
  const displayEmail = user?.email ?? "";
  const displayRole = user?.role ?? "user";
  const avatarInitial = displayName.charAt(0).toUpperCase() || "U";

  const toggleItem = (
    list: string[],
    setter: React.Dispatch<React.SetStateAction<string[] | null>>,
    value: string,
  ) => {
    setter(
      list.includes(value)
        ? list.filter((item) => item !== value)
        : [...list, value],
    );
  };

  const handleSetupPreferences = async () => {
    try {
      await createProfile.mutateAsync({});
      await createPreferences.mutateAsync({
        preferredTransportation: [],
        preferredAccommodation: [],
      });
      toast.success("Profile created. You can now set your preferences.");
    } catch (error) {
      toast.error(problemMessage(error, "Could not set up profile."));
    }
  };

  const handleSaveDetails = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await updateProfile.mutateAsync({
        firstName: firstName.trim() || null,
        lastName: lastName.trim() || null,
      });
      setDraftFirstName(null);
      setDraftLastName(null);
      toast.success("Profile details updated.");
    } catch (error) {
      toast.error(problemMessage(error, "Could not update profile details."));
    }
  };

  const handleSavePreferences = async () => {
    try {
      const payload = {
        preferredTransportation: selectedTransport,
        preferredAccommodation: selectedAccommodation,
      };
      if (preferences) {
        await updatePreferences.mutateAsync(payload);
      } else {
        try {
          await createPreferences.mutateAsync(payload);
        } catch (err) {
          if (getProblem(err)?.code === "preferences_already_exists") {
            await updatePreferences.mutateAsync(payload);
          } else {
            throw err;
          }
        }
      }
      setDraftTransport(null);
      setDraftAccommodation(null);
      toast.success("Travel preferences saved.");
    } catch (error) {
      toast.error(problemMessage(error, "Could not save preferences."));
    }
  };

  const handleSaveCategories = async () => {
    try {
      if (!preferences) {
        await createPreferences.mutateAsync({
          preferredTransportation: selectedTransport,
          preferredAccommodation: selectedAccommodation,
        });
      }
      await replacePreferredFeatures.mutateAsync(selectedSubcategoryIds);
      setDraftSubcategoryIds(null);
      toast.success("Preferred categories saved.");
    } catch (error) {
      toast.error(
        problemMessage(error, "Could not save preferred categories."),
      );
    }
  };

  const handleRemoveSavedFeature = async (
    featureId: string,
    subcategoryRef: string,
  ) => {
    try {
      await removePreferredFeature.mutateAsync(featureId);
      setDraftSubcategoryIds((prev) =>
        (prev ?? selectedSubcategoryIds).filter((id) => id !== subcategoryRef),
      );
      toast.success("Category removed.");
    } catch (error) {
      toast.error(problemMessage(error, "Could not remove category."));
    }
  };

  const handleDeleteProfile = async () => {
    try {
      await deleteProfile.mutateAsync();
      setDraftFirstName(null);
      setDraftLastName(null);
      setDraftTransport(null);
      setDraftAccommodation(null);
      setDraftSubcategoryIds(null);
      setActiveParentId(null);
      toast.success("Profile deleted.");
    } catch (error) {
      toast.error(problemMessage(error, "Could not delete profile."));
    }
  };

  const handleRemoveFavorite = async (favoriteId: string) => {
    try {
      await removeFavoritePlace.mutateAsync(favoriteId);
      toast.success("Favorite place removed.");
    } catch (error) {
      toast.error(problemMessage(error, "Could not remove favorite place."));
    }
  };

  const isSettingUp = createProfile.isPending || createPreferences.isPending;
  const isSavingPreferences =
    createPreferences.isPending || updatePreferences.isPending;

  return (
    <main className="max-w-3xl w-full mx-auto px-6 pb-16 flex flex-col gap-6">
      <div>
        <p className="text-xs font-bold uppercase tracking-wider text-brand-400">
          ACCOUNT
        </p>
        <h1 className="text-3xl font-bold text-brand-600">Profile</h1>
        <p className="text-gray-700 mt-1">
          Your account information and travel personalization.
        </p>
      </div>

      {/* Account Summary Card */}
      <section className="bg-white rounded-xl shadow border border-brand-200/50 p-8 flex flex-col gap-6">
        <div className="flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="flex flex-col md:flex-row items-center gap-6">
            <div className="w-20 h-20 rounded-full bg-brand-400/10 flex items-center justify-center text-brand-400 text-4xl font-bold shrink-0">
              {avatarInitial}
            </div>
            <div className="text-center md:text-left">
              <h2 className="text-2xl font-bold text-brand-600 mb-1">
                {displayName}
              </h2>
              <p className="text-gray-700 mb-3">{displayEmail}</p>
              <span className="text-xs font-bold uppercase tracking-wider bg-brand-400/10 text-brand-400 px-3 py-1 rounded-full">
                {displayRole}
              </span>
            </div>
          </div>

          {hasProfile && (
            <Button
              variant="outline"
              onClick={handleDeleteProfile}
              disabled={deleteProfile.isPending}
              className="text-red-600 border-red-300 hover:bg-red-600 hover:text-white"
            >
              <Trash2 className="w-4 h-4" />
              Delete Profile
            </Button>
          )}
        </div>

        {hasProfile && (
          <form
            onSubmit={handleSaveDetails}
            className="pt-6 border-t border-brand-100/70 grid grid-cols-1 md:grid-cols-2 gap-4 items-end"
          >
            <Input
              label="First Name"
              value={firstName}
              onChange={(e) => setDraftFirstName(e.target.value)}
              placeholder="Ada"
              maxLength={100}
            />
            <Input
              label="Last Name"
              value={lastName}
              onChange={(e) => setDraftLastName(e.target.value)}
              placeholder="Lovelace"
              maxLength={100}
            />
            <div className="md:col-span-2 flex justify-end">
              <Button type="submit" disabled={updateProfile.isPending}>
                {updateProfile.isPending ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Check className="w-4 h-4" />
                )}
                Save Name
              </Button>
            </div>
          </form>
        )}
      </section>

      {/* Preferences & Categories Setup Section */}
      <section className="flex flex-col gap-4">
        <div
          aria-disabled={!hasProfile}
          className={`bg-white rounded-xl shadow border border-brand-200/50 p-8 flex flex-col gap-8 transition-opacity duration-300 ${
            !hasProfile
              ? "opacity-45 pointer-events-none select-none"
              : "opacity-100"
          }`}
        >
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <SlidersHorizontal className="w-5 h-5 text-brand-400" />
              <div>
                <h2 className="text-xl font-bold text-brand-600">
                  Travel Preferences
                </h2>
                <p className="text-sm text-gray-600">
                  Choose how you like to travel and stay.
                </p>
              </div>
            </div>
            {(isProfileLoading || isPreferencesLoading) && (
              <Loader2 className="w-5 h-5 text-brand-400 animate-spin" />
            )}
          </div>

          {/* Transportation */}
          <div className="flex flex-col gap-3">
            <h3 className="text-sm font-bold text-gray-700 uppercase tracking-wider">
              Preferred Transportation
            </h3>
            <div className="flex flex-wrap gap-2">
              {TRANSPORTATION_OPTIONS.map((option) => {
                const active = selectedTransport.includes(option);
                return (
                  <button
                    key={option}
                    type="button"
                    aria-pressed={active}
                    onClick={() =>
                      toggleItem(selectedTransport, setDraftTransport, option)
                    }
                    className={`px-3.5 py-1.5 rounded-full text-sm font-semibold border transition-all cursor-pointer ${
                      active
                        ? "bg-brand-400 text-white border-brand-400 shadow-sm"
                        : "bg-white text-gray-700 border-brand-200 hover:border-brand-400"
                    }`}
                  >
                    {formatLabel(option)}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Accommodation */}
          <div className="flex flex-col gap-3">
            <h3 className="text-sm font-bold text-gray-700 uppercase tracking-wider">
              Preferred Accommodation
            </h3>
            <div className="flex flex-wrap gap-2">
              {ACCOMMODATION_OPTIONS.map((option) => {
                const active = selectedAccommodation.includes(option);
                return (
                  <button
                    key={option}
                    type="button"
                    aria-pressed={active}
                    onClick={() =>
                      toggleItem(
                        selectedAccommodation,
                        setDraftAccommodation,
                        option,
                      )
                    }
                    className={`px-3.5 py-1.5 rounded-full text-sm font-semibold border transition-all cursor-pointer ${
                      active
                        ? "bg-brand-400 text-white border-brand-400 shadow-sm"
                        : "bg-white text-gray-700 border-brand-200 hover:border-brand-400"
                    }`}
                  >
                    {formatLabel(option)}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex justify-end">
            <Button
              onClick={handleSavePreferences}
              disabled={!hasProfile || isSavingPreferences}
            >
              {isSavingPreferences ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Check className="w-4 h-4" />
              )}
              Save Preferences
            </Button>
          </div>

          {/* Categories: Parent -> Children */}
          <div className="pt-6 border-t border-brand-100/70 flex flex-col gap-4">
            <div className="flex items-center gap-3">
              <Compass className="w-5 h-5 text-brand-400" />
              <div>
                <h3 className="text-lg font-bold text-brand-600">
                  Preferred Categories
                </h3>
                <p className="text-sm text-gray-600">
                  Select a parent category first, then pick subcategories.
                </p>
              </div>
            </div>

            {isCategoriesLoading ? (
              <div className="flex items-center gap-2 text-sm text-gray-500">
                <Loader2 className="w-4 h-4 animate-spin" />
                Loading categories...
              </div>
            ) : categories.length === 0 ? (
              <p className="text-sm text-gray-500">
                No active categories available yet.
              </p>
            ) : (
              <>
                <div className="flex flex-col gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-gray-500">
                    1. Parent Categories
                  </span>
                  <div className="flex flex-wrap gap-2">
                    {categories.map((parent) => {
                      const isSelected = activeParentId === parent.id;
                      const selectedChildCount = parent.children.filter((c) =>
                        selectedSubcategoryIds.includes(c.id),
                      ).length;
                      return (
                        <button
                          key={parent.id}
                          type="button"
                          aria-pressed={isSelected}
                          onClick={() =>
                            setActiveParentId(isSelected ? null : parent.id)
                          }
                          className={`px-4 py-2 rounded-lg text-sm font-bold border transition-all cursor-pointer flex items-center gap-2 ${
                            isSelected
                              ? "bg-brand-600 text-white border-brand-600 shadow-sm"
                              : "bg-white text-brand-600 border-brand-200 hover:border-brand-400"
                          }`}
                        >
                          <span>{parent.name}</span>
                          {selectedChildCount > 0 && (
                            <span
                              className={`text-xs px-1.5 py-0.5 rounded-full ${
                                isSelected
                                  ? "bg-white/20 text-white"
                                  : "bg-brand-400/10 text-brand-400"
                              }`}
                            >
                              {selectedChildCount}
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {activeParent && (
                  <div className="bg-brand-50/40 rounded-lg border border-brand-200/60 p-4 flex flex-col gap-3">
                    <span className="text-xs font-bold uppercase tracking-wider text-brand-600">
                      2. {activeParent.name} Subcategories
                    </span>
                    {activeParent.children.length === 0 ? (
                      <p className="text-sm text-gray-500">
                        No subcategories under {activeParent.name}.
                      </p>
                    ) : (
                      <div className="flex flex-wrap gap-2">
                        {activeParent.children.map((child) => {
                          const active = selectedSubcategoryIds.includes(
                            child.id,
                          );
                          return (
                            <button
                              key={child.id}
                              type="button"
                              aria-pressed={active}
                              onClick={() =>
                                toggleItem(
                                  selectedSubcategoryIds,
                                  setDraftSubcategoryIds,
                                  child.id,
                                )
                              }
                              className={`px-3.5 py-1.5 rounded-full text-sm font-semibold border transition-all cursor-pointer flex items-center gap-1.5 ${
                                active
                                  ? "bg-brand-400 text-white border-brand-400 shadow-sm"
                                  : "bg-white text-gray-700 border-brand-200 hover:border-brand-400"
                              }`}
                            >
                              {active && <Check className="w-3.5 h-3.5" />}
                              <span>{child.name}</span>
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}

                {selectedSubcategoryIds.length > 0 && (
                  <div className="flex flex-col gap-2">
                    <span className="text-xs font-bold uppercase tracking-wider text-gray-500">
                      Selected Subcategories
                    </span>
                    <div className="flex flex-wrap gap-2">
                      {selectedSubcategoryIds.map((subId) => {
                        const info = subcategoryLookup.get(subId);
                        const savedFeature =
                          preferences?.preferredFeatures.find(
                            (f) => f.subcategoryRef === subId,
                          );
                        return (
                          <span
                            key={subId}
                            className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-brand-400/10 text-brand-600 text-xs font-bold"
                          >
                            <span>
                              {info
                                ? `${info.parentName} · ${info.name}`
                                : subId}
                            </span>
                            <button
                              type="button"
                              aria-label={`Remove ${info?.name ?? subId}`}
                              onClick={() => {
                                if (savedFeature) {
                                  void handleRemoveSavedFeature(
                                    savedFeature.id,
                                    subId,
                                  );
                                } else {
                                  setDraftSubcategoryIds((prev) =>
                                    (prev ?? selectedSubcategoryIds).filter(
                                      (id) => id !== subId,
                                    ),
                                  );
                                }
                              }}
                              className="hover:text-red-600 cursor-pointer"
                            >
                              ×
                            </button>
                          </span>
                        );
                      })}
                    </div>
                  </div>
                )}

                <div className="flex justify-end">
                  <Button
                    onClick={handleSaveCategories}
                    disabled={!hasProfile || replacePreferredFeatures.isPending}
                  >
                    {replacePreferredFeatures.isPending ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Check className="w-4 h-4" />
                    )}
                    Save Categories
                  </Button>
                </div>
              </>
            )}
          </div>
        </div>

        {!hasProfile && !isProfileLoading && (
          <div className="flex justify-center">
            <Button
              onClick={handleSetupPreferences}
              disabled={isSettingUp}
              className="px-8 py-3"
            >
              {isSettingUp ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Sparkles className="w-4 h-4" />
              )}
              Setup Preferences
            </Button>
          </div>
        )}
      </section>

      {/* Favorite Places Section */}
      {hasProfile && (
        <section className="bg-white rounded-xl shadow border border-brand-200/50 p-8 flex flex-col gap-4">
          <div className="flex items-center gap-3">
            <Heart className="w-5 h-5 text-brand-400" />
            <div>
              <h2 className="text-xl font-bold text-brand-600">
                Favorite Places
              </h2>
              <p className="text-sm text-gray-600">
                Destinations and facilities you have saved.
              </p>
            </div>
          </div>

          {!favoritesPage || favoritesPage.items.length === 0 ? (
            <p className="text-sm text-gray-500">
              No favorite places saved yet.
            </p>
          ) : (
            <ul className="divide-y divide-brand-100/70">
              {favoritesPage.items.map((fav) => (
                <li
                  key={fav.id}
                  className="py-3 flex items-center justify-between gap-4"
                >
                  <div className="flex items-center gap-3">
                    <MapPin className="w-4 h-4 text-brand-400 shrink-0" />
                    <div>
                      <p className="text-sm font-bold text-brand-600">
                        {fav.placeRef}
                      </p>
                      <p className="text-xs uppercase tracking-wider text-gray-500">
                        {fav.placeType}
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    aria-label={`Remove favorite ${fav.placeRef}`}
                    onClick={() => handleRemoveFavorite(fav.id)}
                    disabled={removeFavoritePlace.isPending}
                    className="p-2 text-gray-500 hover:text-red-600 cursor-pointer"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </main>
  );
}
