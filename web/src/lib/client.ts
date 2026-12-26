import axios, {
  type AxiosInstance,
  type InternalAxiosRequestConfig,
} from "axios";

import {
  apiBaseUrl,
  dataAcquisitionBaseUrl,
  userProfileBaseUrl,
} from "./config";

type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean };

const createServiceClient = (baseURL: string): AxiosInstance =>
  axios.create({
    baseURL,
    withCredentials: true,
    xsrfCookieName: "csrf_token",
    xsrfHeaderName: "X-CSRF-Token",
    withXSRFToken: true,
    headers: {
      "Content-Type": "application/json",
    },
  });

/**
 * Pre-configured Axios instance for Identity API communication.
 */
const client = createServiceClient(apiBaseUrl());

export const dataAcquisitionClient = createServiceClient(
  dataAcquisitionBaseUrl(),
);

export const userProfileClient = createServiceClient(userProfileBaseUrl());

let refreshInFlight: Promise<void> | null = null;

const refreshSession = (): Promise<void> => {
  refreshInFlight ??= client
    .post("/v1/auth/refresh")
    .then(() => undefined)
    .finally(() => {
      refreshInFlight = null;
    });
  return refreshInFlight;
};

const attachRefreshInterceptor = (instance: AxiosInstance): void => {
  instance.interceptors.response.use(
    (response) => response,
    async (error) => {
      const original = error.config as RetriableConfig | undefined;
      const isAuthEndpoint = original?.url?.startsWith("/v1/auth/") ?? false;
      if (
        error.response?.status === 401 &&
        original &&
        !original._retried &&
        !isAuthEndpoint
      ) {
        original._retried = true;
        try {
          await refreshSession();
        } catch {
          return Promise.reject(error);
        }
        return instance(original);
      }
      return Promise.reject(error);
    },
  );
};

attachRefreshInterceptor(client);
attachRefreshInterceptor(dataAcquisitionClient);
attachRefreshInterceptor(userProfileClient);

export default client;
