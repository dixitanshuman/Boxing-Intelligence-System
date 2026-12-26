import type { Metadata } from "next";
import { one, type Params } from "@/lib/format";
import { safeNext } from "@/lib/session";
import { RingScene, Shapes } from "@/components/ring";
import { LoginForm } from "./form";

export const metadata: Metadata = { title: "Sign in" };

export default async function Login({ searchParams }: { searchParams: Promise<Params> }) {
  return <><div className="ropes" /><Shapes /><div className="login"><RingScene /><LoginForm next={safeNext(one((await searchParams).next))} /></div></>;
}
