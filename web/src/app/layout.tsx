import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "MedQA · 看懂健康知识，查阅回答依据",
  description:
    "了解饮食营养、食品安全和医疗健康知识，查看关联原文与适用条件，也支持学习和日常操作问答。",
  applicationName: "MedQA",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#f3f7f6",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
