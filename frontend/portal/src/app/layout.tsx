import "./globals.css";

import type { Metadata } from "next";
import type { ReactNode } from "react";

import { Providers } from "@/lib/session";

export const metadata: Metadata = {
  title: "Developer Portal — AI Real Estate",
  description: "Manage inventory and qualified leads.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
