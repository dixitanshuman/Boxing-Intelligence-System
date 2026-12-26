import Link from "next/link";
export default function Missing() {
  return <main className="wrap"><div className="head"><h1>Not found</h1><p className="lede">There is no boxer, event or page at this address. Boxer pages can move when records are merged or split.</p></div><Link className="btn" href="/boxers">Search boxers</Link></main>;
}
