"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

const PAGES = [["/", "Home"], ["/leaderboards", "Leaderboards"], ["/talent", "Talent ID"], ["/la28", "LA 2028"], ["/india", "India’s record"], ["/boxers", "Boxers"], ["/compare", "Compare"], ["/events", "Competitions"], ["/states", "States"], ["/data", "How we measure"]] as const;

export function Nav() {
  const path = usePathname();
  const nav = useRef<HTMLElement>(null);
  // On narrow screens the menu scrolls sideways: bring the current page into view.
  useEffect(() => {
    const current = nav.current?.querySelector<HTMLElement>("[aria-current]");
    if (nav.current && current) nav.current.scrollLeft += current.getBoundingClientRect().left - nav.current.getBoundingClientRect().left - (nav.current.clientWidth - current.offsetWidth) / 2;
  }, [path]);
  return <nav ref={nav} aria-label="Main">{PAGES.map(([href, name]) => <Link key={href} href={href} aria-current={(href === "/" ? path === "/" : path.startsWith(href)) ? "page" : undefined}>{name}</Link>)}</nav>;
}
