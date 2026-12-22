import Link from "next/link";
import type { ReactNode } from "react";
import { signOut } from "@/app/login/actions";
import { Nav } from "./nav";

export function Shell({ hero, children }: { hero?: ReactNode; children: ReactNode }) {
  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header className="top">
        <div className="wrap"><Link className="brand" href="/">Boxing Intelligence</Link><Nav /></div>
        <div className="ropes" />
      </header>
      {hero}
      <main id="main" className="wrap">{children}</main>
      <footer className="foot"><div className="wrap">
        <span>Results from December 2022 to December 2026. <Link href="/data">How the data is counted</Link></span>
        <form action={signOut}><button type="submit">Sign out</button></form>
      </div></footer>
    </>
  );
}
