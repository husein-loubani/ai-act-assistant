"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import type { LawDocument, ProvisionLink } from "@/lib/types";
import { useLoaded } from "@/lib/useLoaded";
import { useGlass } from "./glass";
import { Reader } from "./Reader";
import { Problem, Skeleton } from "./ui";

const NONE: string[] = [];

/** Provisions under the headings they stand in, in the order of the document. */
function byDivision(provisions: ProvisionLink[]): [string, ProvisionLink[]][] {
  const groups = new Map<string, ProvisionLink[]>();
  for (const item of provisions) {
    const name = item.division[0] ?? (item.name.startsWith("Annex") ? "Annexes" : "");
    groups.set(name, [...(groups.get(name) ?? []), item]);
  }
  return [...groups];
}

export function LawPage({ document, provision }: { document: string; provision: string }) {
  const router = useRouter();
  const pane = useGlass<HTMLElement>();
  const { data, error, retry } = useLoaded<LawDocument[]>("/documents");
  const [filter, setFilter] = useState("");
  const shown = data?.find((item) => item.id === document);
  const groups = useMemo(() => {
    const words = filter.toLowerCase().split(/\s+/).filter(Boolean);
    const matches = ({ name, title }: ProvisionLink) => {
      const text = `${name} ${title}`.toLowerCase();
      return words.every((word) => text.includes(word));
    };
    return byDivision(shown?.provisions.filter(matches) ?? []);
  }, [shown, filter]);

  if (error) return <Problem message={error} onRetry={retry} />;
  return (
    <div className="law-page">
      <h1 className="visually-hidden">Read the law</h1>
      <nav className="contents glass" aria-label="Contents" ref={pane}>
        <div className="contents-list">
          <label htmlFor="document">Document</label>
          <select
            id="document"
            value={document}
            disabled={!data}
            onChange={(event) => {
              const next = data?.find((item) => item.id === event.target.value);
              setFilter("");
              if (next) router.push(`/law/${next.id}/${next.provisions[0]!.key}`);
            }}
          >
            {data?.map((item) => (
              <option key={item.id} value={item.id}>
                {item.title}
              </option>
            ))}
          </select>
          <label htmlFor="filter">Find by number or title</label>
          <input
            id="filter"
            type="search"
            value={filter}
            placeholder="50, or transparency"
            onChange={(event) => setFilter(event.target.value)}
          />
          {!data && <Skeleton lines={12} />}
          {data && groups.length === 0 && <p>No heading matches. Try a single word.</p>}
          {groups.map(([name, items]) => (
            <details
              key={name}
              open={!!filter || items.some((item) => item.key === provision) || groups.length === 1}
            >
              <summary>{name || "Paragraphs"}</summary>
              <ul>
                {items.map((item) => (
                  <li key={item.key}>
                    <Link
                      href={`/law/${document}/${item.key}`}
                      aria-current={item.key === provision ? "page" : undefined}
                      prefetch={false}
                    >
                      <strong>{item.name}</strong> {item.title}
                      {item.amended && document === "ai_act" && (
                        <small className="changed">changed 2026</small>
                      )}
                    </Link>
                  </li>
                ))}
              </ul>
            </details>
          ))}
          {shown && <p className="note">{shown.note}</p>}
        </div>
      </nav>
      <div className="page-of-law">
        <Reader
          target={{ document, key: provision, refs: NONE }}
          onRead={(next) => router.push(`/law/${next.document}/${next.key}`)}
        />
      </div>
    </div>
  );
}
