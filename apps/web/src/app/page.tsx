"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { hasSessionIndicator } from "@/lib/api";

export default function HomePage() {
  const router = useRouter();
  useEffect(() => {
    router.replace(hasSessionIndicator() ? "/dashboard" : "/login");
  }, [router]);
  return (
    <div style={{ padding: 48, textAlign: "center", color: "var(--muted)" }}>
      Redirecting to NexusOS…
    </div>
  );
}
