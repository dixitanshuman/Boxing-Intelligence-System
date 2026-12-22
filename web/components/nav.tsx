"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const PAGES = [["/la28", "LA 2028"], ["/india", "India’s record"], ["/boxers", "Boxers"], ["/scouting", "Scouting"], ["/events", "Events"], ["/compare", "Head to head"], ["/states", "States"]] as const;

export function Nav() {
  const path = usePathname();
  return <nav aria-label="Main">{PAGES.map(([href, name]) => <Link key={href} href={href} aria-current={path.startsWith(href) ? "page" : undefined}>{name}</Link>)}</nav>;
}
