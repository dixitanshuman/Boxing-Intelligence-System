"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

const PAGES = [["/la28", "LA 2028"], ["/india", "India’s record"], ["/boxers", "Boxers"], ["/scouting", "Scouting"], ["/events", "Events"], ["/compare", "Head to head"], ["/states", "States"], ["/data", "How it works"]] as const;

export function Nav() {
  const path = usePathname();
  const nav = useRef<HTMLElement>(null);
  // On narrow screens the menu scrolls sideways: bring the current page into view.
  useEffect(() => {
    const current = nav.current?.querySelector<HTMLElement>("[aria-current]");
    if (nav.current && current) nav.current.scrollLeft += current.getBoundingClientRect().left - nav.current.getBoundingClientRect().left - (nav.current.clientWidth - current.offsetWidth) / 2;
  }, [path]);
  return <nav ref={nav} aria-label="Main">{PAGES.map(([href, name]) => <Link key={href} href={href} aria-current={path.startsWith(href) ? "page" : undefined}>{name}</Link>)}</nav>;
}
