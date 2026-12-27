"use client";

import React, { FormEvent, useState } from "react";
import {
  Alert,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  FieldLabel,
  Input,
} from "@/ui";

// Tài khoản mặc định trong .env.example, chỉ điền sẵn khi chạy `next dev` trên máy phát triển.
// Bản build không chứa hai giá trị này.
const DEV_LOGIN =
  process.env.NODE_ENV === "development"
    ? { email: "admin@example.com", password: "AdminPassword123!" }
    : { email: "", password: "" };

export function LoginView({
  onSubmit,
  error,
}: {
  onSubmit: (email: string, password: string) => Promise<void>;
  error: string;
}) {
  const [email, setEmail] = useState(DEV_LOGIN.email);
  const [password, setPassword] = useState(DEV_LOGIN.password);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await onSubmit(email, password);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto grid max-w-4xl gap-8 pt-4 md:grid-cols-5">
      <div className="flex flex-col justify-center space-y-4 md:col-span-3">
        <h2 className="text-2xl font-bold tracking-tight text-fg sm:text-3xl">
          Soạn bài giảng nhanh từ giáo trình, slide cũ hoặc ảnh chụp trang sách
        </h2>
        <p className="text-sm leading-relaxed text-fg-secondary">
          Tải lên file PDF, Word, PowerPoint hoặc ảnh chụp. Hệ thống tự tách mục lục,
          soạn nội dung bám sát tài liệu gốc, ghi rõ nguồn trang ở chân mỗi slide và
          xuất ra bộ slide tương tác hoặc video có giọng đọc.
        </p>
        <div className="grid grid-cols-3 gap-3 pt-2 text-xs">
          <div className="rounded-xl border border-border bg-surface p-3">
            <div className="font-semibold text-fg">5 nhóm môn học</div>
            <div className="mt-0.5 text-fg-muted">Toán-Lý, CNTT, Kinh tế, Ngoại ngữ...</div>
          </div>
          <div className="rounded-xl border border-border bg-surface p-3">
            <div className="font-semibold text-fg">Sửa trực tiếp</div>
            <div className="mt-0.5 text-fg-muted">Xem trước khung 16:9 ngay khi gõ</div>
          </div>
          <div className="rounded-xl border border-border bg-surface p-3">
            <div className="font-semibold text-fg">Rõ nguồn trích dẫn</div>
            <div className="mt-0.5 text-fg-muted">Đối chiếu từng slide với tài liệu</div>
          </div>
        </div>
      </div>

      <Card className="md:col-span-2">
        <CardHeader>
          <div>
            <CardTitle>Đăng nhập</CardTitle>
            <CardDescription>Dùng tài khoản đã được cấp để bắt đầu</CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <FieldLabel htmlFor="login-email">Email</FieldLabel>
              <Input
                id="login-email"
                type="email"
                autoComplete="username"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
            <div>
              <FieldLabel htmlFor="login-password">Mật khẩu</FieldLabel>
              <Input
                id="login-password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            {error && <Alert variant="danger">{error}</Alert>}
            <Button type="submit" loading={submitting} className="w-full" size="lg">
              Đăng nhập
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
