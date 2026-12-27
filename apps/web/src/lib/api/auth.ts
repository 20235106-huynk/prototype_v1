import type { User } from "@lecture/design-system";
import { apiFetch, json } from "./client";

export interface TokenPair {
  access_token: string;
  refresh_token: string;
}

export function login(email: string, password: string) {
  return apiFetch<TokenPair>("/auth/login", json("POST", { email, password }));
}

export function refreshTokens(refreshToken: string) {
  return apiFetch<TokenPair>("/auth/refresh", json("POST", { refresh_token: refreshToken }));
}

export function getMe(token: string) {
  return apiFetch<User>("/auth/me", {}, token);
}
