import type { Metadata } from "next";
import { Instrument_Sans, Saira_Extra_Condensed } from "next/font/google";
import "./globals.css";

const display = Saira_Extra_Condensed({ subsets: ["latin"], weight: ["700", "800"], variable: "--font-display" });
const body = Instrument_Sans({ subsets: ["latin"], variable: "--font-body" });

export const metadata: Metadata = {
  title: { default: "Boxing Intelligence", template: "%s | Boxing Intelligence" },
  description: "Indian boxing results since December 2022.",
  robots: { index: false, follow: false },
};

export default function Root({ children }: { children: React.ReactNode }) {
  return <html lang="en-IN" className={`${display.variable} ${body.variable}`}><body>{children}</body></html>;
}
