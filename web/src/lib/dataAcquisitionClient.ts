import axios, { type InternalAxiosRequestConfig } from "axios";

import client from "./client";
import { dataAcquisitionBaseUrl } from "./config";

const dataAcquisitionClient = axios.create({
  baseURL: dataAcquisitionBaseUrl(),
  withCredentials: true,
  xsrfCookieName: "csrf_token",
  xsrfHeaderName: "X-CSRF-Token",
  withXSRFToken: true,
  headers: {
    "Content-Type": "application/json",
  },
});

type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean };

dataAcquisitionClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config as RetriableConfig | undefined;
    if (error.response?.status === 401 && original && !original._retried) {
      original._retried = true;
      try {
        await client.post("/v1/auth/refresh");
      } catch {
        return Promise.reject(error);
      }
      return dataAcquisitionClient(original);
    }
    return Promise.reject(error);
  },
);

export default dataAcquisitionClient;
