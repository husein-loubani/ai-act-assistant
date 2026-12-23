"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { formatDay } from "@/lib/format";
import type { Knowledge } from "@/lib/types";
import { useLoaded } from "@/lib/useLoaded";

const PAGES = [
  { href: "/", name: "Ask" },
  { href: "/law", name: "Read the law" },
  { href: "/results", name: "Results" },
  { href: "/usage", name: "Usage" },
  { href: "/help", name: "Help" },
];

function LawStatus() {
  const { data } = useLoaded<Knowledge>("/knowledge");
  if (!data) return null;
  if (!data.law) return <span className="law-status">Could not check for a newer text</span>;
  if (data.law.is_current) {
    return <span className="law-status">Text of {formatDay(data.law.used)}, the newest</span>;
  }
  return (
    <span className="law-status old">
      A newer text of {formatDay(data.law.latest)} exists. Answers use {formatDay(data.law.used)}.
    </span>
  );
}

export function Frame({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const isHere = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));
  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="top">
        <Link href="/" className="brand">
          AI Act assistant
        </Link>
        <nav aria-label="Pages">
          {PAGES.map(({ href, name }) => (
            <Link key={href} href={href} aria-current={isHere(href) ? "page" : undefined}>
              {name}
            </Link>
          ))}
        </nav>
        <LawStatus />
      </header>
      <main id="main" tabIndex={-1}>
        {children}
      </main>
    </>
  );
}
