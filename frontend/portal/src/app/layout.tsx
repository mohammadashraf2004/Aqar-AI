import "./globals.css";

import type { Metadata } from "next";
import { Rubik } from "next/font/google";
import type { ReactNode } from "react";

import { Providers } from "@/lib/session";

// Rubik ships latin + arabic — same voice as the mobile app in both directions.
const rubik = Rubik({
  subsets: ["latin", "arabic"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-rubik",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Developer Portal — AI Real Estate",
  description: "Manage inventory, documents, 3D assets and qualified leads.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={rubik.variable}>
      <body className="font-sans">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
