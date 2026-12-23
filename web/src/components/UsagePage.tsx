"use client";

import Link from "next/link";
import { formatDay, formatSeconds, formatShare, formatUsd } from "@/lib/format";
import type { Knowledge, Usage } from "@/lib/types";
import { useLoaded } from "@/lib/useLoaded";
import { Problem, Skeleton } from "./ui";

const TOOLS: Record<string, string> = {
  search_law: "Search the law again",
  read_provision: "Read a provision",
  classify_system: "Classify a system",
  check_dates: "Check dates",
  calculate_fine: "Calculate a fine",
  list_duties: "List duties",
};

function Facts({ rows }: { rows: [string, string][] }) {
  return (
    <dl className="facts">
      {rows.map(([name, value]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function Accounts({ usage }: { usage: Usage }) {
  return usage.accounts.map((account) => (
    <div key={account.name} className="account">
      <p>
        <strong>{account.name}</strong>
        <span>
          {formatUsd(account.spent_usd)} of {formatUsd(account.limit_usd)}
        </span>
      </p>
      <meter
        min={0}
        max={account.limit_usd}
        value={account.spent_usd}
        aria-label={`${account.name}: share of the limit that is spent`}
      />
    </div>
  ));
}

export function UsagePage() {
  const usage = useLoaded<Usage>("/usage", { fresh: true });
  const knowledge = useLoaded<Knowledge>("/knowledge");
  if (usage.error) return <Problem message={usage.error} onRetry={usage.retry} />;
  if (!usage.data) return <Skeleton lines={10} />;
  const { turns } = usage.data;
  const some = (value: number | null, format: (value: number) => string) =>
    value === null ? "none yet" : format(value);
  const law = knowledge.data?.law;
  return (
    <div className="document">
      <h1>Usage</h1>
      <p>
        What the assistant costs and how it does, measured on this server. The log holds numbers
        only, never a question or an answer.
      </p>
      <h2>Spending</h2>
      <Accounts usage={usage.data} />
      <p>At its limit, the server stops asking models and says so.</p>
      <h2>Answers</h2>
      <Facts
        rows={[
          ["Answered", String(turns.answered)],
          ["Turned away by the guard", String(turns.refused)],
          ["Failed", String(turns.failed)],
          ["Typical time", some(turns.median_seconds, formatSeconds)],
          ["Slowest", some(turns.slowest_seconds, formatSeconds)],
          ["Average cost", some(turns.cost_per_answer_usd, formatUsd)],
          ["Input read from the cache", some(turns.cached_share, formatShare)],
          ["Shown with a warning about its sources", String(turns.with_problems)],
          ["Marked helpful, not helpful", `${turns.helpful}, ${turns.not_helpful}`],
        ]}
      />
      {Object.keys(turns.tools).length > 0 && (
        <>
          <h2>Tools used</h2>
          <Facts
            rows={Object.entries(turns.tools)
              .sort((a, b) => b[1] - a[1])
              .map(([name, count]) => [TOOLS[name] ?? name, String(count)])}
          />
        </>
      )}
      <h2>Error analysis</h2>
      <p>
        After &ldquo;Not helpful&rdquo; an answer can be kept with a note.{" "}
        <Link href="/kept">Read the kept answers</Link>, sort them by what went wrong, and take
        them along as test questions.
      </p>
      <h2>Knowledge base</h2>
      {knowledge.error && <Problem message={knowledge.error} onRetry={knowledge.retry} />}
      {knowledge.data && (
        <Facts
          rows={[
            ["Provisions", knowledge.data.provisions.toLocaleString("en-US")],
            ["Passages to search", knowledge.data.passages.toLocaleString("en-US")],
            ["Search by meaning", knowledge.data.search_ready ? "ready" : "database not running"],
            ["Text of the law", law ? formatDay(law.used) : "could not be compared"],
            ["Newest text published", law ? formatDay(law.latest) : "not known right now"],
          ]}
        />
      )}
    </div>
  );
}
