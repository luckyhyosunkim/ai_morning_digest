import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Morning Digest | Briefing preferences",
  description: "Personalize your daily technology briefing.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return <html lang="en"><body>{children}</body></html>;
}
