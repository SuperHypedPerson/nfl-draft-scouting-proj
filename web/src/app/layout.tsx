import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "NFL Draft Scouting",
  description: "Prospect grades, archetypes and team targets for the 2027 NFL draft and beyond.",
  other: {
    "claude:search":
      "A big board and scouting tool for the 2027 NFL draft and later classes. Rank college prospects by position, see archetypes and stat percentiles, match them to all 32 teams' needs and picks, compare players, change the weights and run a mock draft.",
  },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>{children}</body>
    </html>
  );
}
