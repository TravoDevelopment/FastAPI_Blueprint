/**
 * Base URLs for the backend services.
 *
 * - `VITE_API_URL` → Identity service (default http://localhost:8000 in dev).
 * - `VITE_DATA_ACQUISITION_URL` → Data Acquisition service (default http://localhost:8020 in dev).
 * - `VITE_USER_PROFILE_URL` → User Profile service (default http://localhost:8030 in dev).
 */
export const apiBaseUrl = (): string =>
  import.meta.env.VITE_API_URL ??
  (import.meta.env.DEV ? "http://localhost:8000" : "");

export const dataAcquisitionBaseUrl = (): string =>
  import.meta.env.VITE_DATA_ACQUISITION_URL ??
  (import.meta.env.DEV ? "http://localhost:8020" : "");

export const userProfileBaseUrl = (): string =>
  import.meta.env.VITE_USER_PROFILE_URL ??
  (import.meta.env.DEV ? "http://localhost:8030" : "");
