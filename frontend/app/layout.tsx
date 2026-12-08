import "./globals.css";
import type { ReactNode } from "react";
import { IBM_Plex_Sans } from "next/font/google";

const font = IBM_Plex_Sans({ subsets: ["latin"], weight: ["400", "500", "600"] });

export const metadata = {
  title: "AgentGuard",
  description: "An AI agent that proposes, code that decides, humans who approve.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className={`${font.className} min-h-screen bg-stone-50 text-stone-900 antialiased`}>{children}</body>
    </html>
  );
}
