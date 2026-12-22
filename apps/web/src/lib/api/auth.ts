import type { User } from "@lecture/design-system";
import { apiFetch, json } from "./client";

// TODO(PR-FE-01): Thêm hàm gọi /auth/refresh.
export function login(email: string, password: string) {
  return apiFetch<{ access_token: string; refresh_token: string }>(
    "/auth/login",
    json("POST", { email, password })
  );
}

export function getMe(token: string) {
  return apiFetch<User>("/auth/me", {}, token);
}
