import type { Metadata } from "next";
import { ThemeProvider } from "@/lib/theme";
import { BlockModulesInit } from "./BlockModulesInit";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Lecture Studio — Biên soạn Slide & Video Bài giảng Thông minh",
  description:
    "Chuyển hóa học liệu PDF, DOCX, PPTX, Ảnh thành Slide tương tác và Video bài giảng chuẩn sư phạm.",
};

const THEME_INIT_SCRIPT = `
(function() {
  try {
    var saved = localStorage.getItem('lecture-ui-theme');
    var theme = (saved === 'light' || saved === 'dark')
      ? saved
      : (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    document.documentElement.setAttribute('data-theme', theme);
  } catch (e) {
    document.documentElement.setAttribute('data-theme', 'dark');
  }
})();
`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="vi" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="min-h-screen bg-canvas text-fg antialiased">
        <BlockModulesInit />
        <ThemeProvider>{children}</ThemeProvider>
      </body>
    </html>
  );
}
