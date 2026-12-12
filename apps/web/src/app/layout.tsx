import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "NexusOS — AI-Native ERP & CRM",
  description: "Multi-tenant Business Operating System (Phase 1: Identity, CRM & Audit).",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
