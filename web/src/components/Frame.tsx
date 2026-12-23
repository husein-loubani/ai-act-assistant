"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useLayoutEffect, useRef } from "react";
import { formatDay } from "@/lib/format";
import type { Knowledge } from "@/lib/types";
import { useLoaded } from "@/lib/useLoaded";
import { useGlass } from "./glass";

const PAGES = [
  { href: "/", name: "Ask" },
  { href: "/law", name: "Read the law" },
  { href: "/results", name: "Results" },
  { href: "/usage", name: "Usage" },
  { href: "/help", name: "Help" },
];

export function LawStatus() {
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

/** The pages, with a thumb that slides to the one that is open. */
function Pages() {
  const path = usePathname();
  const bar = useRef<HTMLElement>(null);
  const thumb = useRef<HTMLSpanElement>(null);
  const isHere = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));

  useLayoutEffect(() => {
    const place = () => {
      const here = bar.current!.querySelector<HTMLElement>("[aria-current]");
      const { style } = thumb.current!;
      style.opacity = here ? "1" : "0";
      if (!here) return;
      style.width = `${here.offsetWidth}px`;
      style.transform = `translateX(${here.offsetLeft}px)`;
      here.scrollIntoView?.({ block: "nearest", inline: "nearest" });
    };
    place();
    const observer = new ResizeObserver(place);
    observer.observe(bar.current!);
    return () => observer.disconnect();
  }, [path]);

  return (
    <nav aria-label="Pages" ref={bar}>
      <span className="thumb" ref={thumb} aria-hidden />
      {PAGES.map(({ href, name }) => (
        <Link key={href} href={href} aria-current={isHere(href) ? "page" : undefined}>
          {name}
        </Link>
      ))}
    </nav>
  );
}

export function Frame({ children }: { children: React.ReactNode }) {
  const bar = useGlass<HTMLElement>();
  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="top glass" ref={bar}>
        <Link href="/" className="brand">
          <span className="mark" aria-hidden />
          <span className="brand-name">AI Act assistant</span>
        </Link>
        <Pages />
        <LawStatus />
      </header>
      <main id="main" tabIndex={-1}>
        {children}
      </main>
    </>
  );
}
