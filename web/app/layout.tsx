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

// Runs before the first paint, so the page never flashes in the wrong light.
const THEME = `(function(){var t;try{t=localStorage.getItem("theme")}catch(e){}document.documentElement.dataset.theme=t==="dark"||t==="light"?t:matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"})()`;

export default function Root({ children }: { children: React.ReactNode }) {
  return <html lang="en-IN" className={`${display.variable} ${body.variable}`} suppressHydrationWarning><head><script dangerouslySetInnerHTML={{ __html: THEME }} /></head><body>{children}</body></html>;
}
