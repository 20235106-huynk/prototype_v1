import type { User } from "@lecture/design-system";
import { apiFetch, json } from "./client";

export function login(email: string, password: string) {
  return apiFetch<{ access_token: string; refresh_token: string }>(
    "/auth/login",
    json("POST", { email, password })
  );
}

export function refreshAccessToken(refreshToken: string) {
  return apiFetch<{ access_token: string; refresh_token: string }>(
    "/auth/refresh",
    json("POST", { refresh_token: refreshToken })
  );
}

export function getMe(token: string) {
  return apiFetch<User>("/auth/me", {}, token);
}
