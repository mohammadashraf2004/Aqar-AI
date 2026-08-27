"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { useSession } from "@/lib/session";

export default function Index() {
  const { status } = useSession();
  const router = useRouter();
  useEffect(() => {
    if (status === "authed") router.replace("/dashboard");
    else if (status === "anon") router.replace("/login");
  }, [status, router]);
  return <div className="p-10 text-sm text-ink-400">Loading…</div>;
}
