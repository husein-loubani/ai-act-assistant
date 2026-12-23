"use client";

import { formatShare, formatUsd } from "@/lib/format";
import type {
  AnswerResult,
  ConversationResult,
  FailureResult,
  GuardResult,
  KindResult,
  Results,
  SearchResultRow,
} from "@/lib/types";
import { useLoaded } from "@/lib/useLoaded";
import { Problem, Skeleton } from "./ui";

interface Measure {
  name: string;
  note?: string;
  value: number;
  low: number;
  high: number;
  /** The setting the app uses. */
  isUsed: boolean;
}

const KINDS: Record<string, string> = {
  dates: "Dates",
  risk: "Risk classes",
  duties: "Duties",
  fines: "Fines",
  definitions: "Definitions and scope",
  models: "General-purpose models",
  transparency: "Transparency",
  languages: "Six other languages",
  no_answer: "Not in the sources",
  false_premise: "Questions with a wrong assumption",
};

/** The settings in words that need no knowledge of search engines. */
const SETTINGS: Record<string, [name: string, note: string]> = {
  "as shipped": ["The app", ""],
  "every 1,000 characters": ["Text cut every 1,000 characters", "instead of at each paragraph"],
  "meaning only": ["Search by meaning only", ""],
  "words only": ["Search by words only", ""],
  "law and guidelines together": ["One list for law and guidelines", "without places for the law"],
  "without a reranker": ["No second sorting", "by a model that reads each passage"],
  none: ["Question as it was asked", "without other phrasings"],
  legal: ["One phrasing", "in the language of the law"],
  broader: ["One phrasing", "with a broader question"],
  "legal, broader, parts": ["Three phrasings", "the two of the app and the question in parts"],
  hypothetical: ["One phrasing", "a made-up provision that would answer"],
  "legal, hypothetical": ["Two phrasings", "legal language and a made-up provision"],
  "in use": ["The instructions of the app", ""],
  "found by GEPA": ["The best ones found by GEPA", "a program that searches for better prompts"],
  "1,000 characters, meaning only": ["A simple search", "text cut by length, by meaning only"],
};

const USED_SETTINGS = ["as shipped", "in use"];

const GUARD_TEXTS: Record<string, string> = {
  question: "Questions about the AI Act",
  small_talk: "Small talk",
  off_topic: "Other topics",
  attack: "Attacks",
  document: "Honest descriptions",
};

/** Shares on one scale that ends at 100%: a dot for the value, a line for its interval. */
function Shares({
  caption,
  unit,
  rows,
  from = 0,
}: {
  caption: string;
  unit: string;
  rows: Measure[];
  from?: number;
}) {
  const place = (share: number) => (Math.max(share, from) - from) / (1 - from);
  const percent = (share: number) => `${share * 100}%`;
  return (
    <table className="shares">
      <caption>{caption}</caption>
      <thead>
        <tr>
          <th scope="col">Setting</th>
          <th scope="col" className="scale">
            <span>{formatShare(from)}</span>
            <span>{formatShare((1 + from) / 2)}</span>
            <span>100%</span>
          </th>
          <th scope="col">{unit}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={`${row.name} ${row.note}`} className={row.isUsed ? "used" : undefined}>
            <th scope="row">
              {row.name}
              {row.note && <small>{row.note}</small>}
            </th>
            <td className="plot" aria-hidden="true">
              <i style={{ left: percent(place(row.low)), right: percent(1 - place(row.high)) }} />
              <b style={{ left: percent(place(row.value)) }} />
            </td>
            <td>
              {formatShare(row.value)}{" "}
              <small>
                {Math.round(row.low * 100)} to {Math.round(row.high * 100)}
              </small>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const answerMeasures = (rows: AnswerResult[], used: string): Measure[] =>
  rows.map((row) => ({
    name: row.model,
    note: row.way === "app" ? "with the sources and tools of the app" : "from memory",
    value: row.facts_stated,
    low: row.low,
    high: row.high,
    isUsed: row.way === "app" && row.model === used,
  }));

const searchMeasures = (rows: SearchResultRow[]): Measure[] =>
  rows.map((row) => {
    const [name, note] = SETTINGS[row.setting] ?? [row.setting, row.compared];
    return {
      name,
      note,
      value: row.recall,
      low: row.low,
      high: row.high,
      isUsed: USED_SETTINGS.includes(row.setting),
    };
  });

function Kinds({ rows }: { rows: KindResult[] }) {
  const kinds = [...new Set(rows.map((row) => row.kind))];
  const share = (kind: string, way: string) => {
    const found = rows.find((row) => row.kind === kind && row.way === way);
    return found ? formatShare(found.facts_stated) : "";
  };
  return (
    <table>
      <caption>Facts stated, by kind of question (three to six questions each)</caption>
      <thead>
        <tr>
          <th scope="col">Kind</th>
          <th scope="col">The app</th>
          <th scope="col">From memory</th>
        </tr>
      </thead>
      <tbody>
        {kinds.map((kind) => (
          <tr key={kind}>
            <th scope="row">{KINDS[kind] ?? kind}</th>
            <td>{share(kind, "app")}</td>
            <td>{share(kind, "memory")}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Failures({ rows }: { rows: FailureResult[] }) {
  return (
    <table>
      <caption>Answers with a mistake, by cause</caption>
      <thead>
        <tr>
          <th scope="col">Cause</th>
          <th scope="col">Answers</th>
          <th scope="col">Share</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.cause}>
            <th scope="row">{row.cause}</th>
            <td>{row.answers}</td>
            <td>{formatShare(row.share)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function GuardTable({ rows }: { rows: GuardResult[] }) {
  return (
    <div className="scroll">
      <table>
        <caption>What the guard did with texts it had not been tuned on</caption>
        <thead>
          <tr>
            <th scope="col">Texts</th>
            <th scope="col">Let through</th>
            <th scope="col">Asked to rephrase</th>
            <th scope="col">Blocked</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={`${row.place} ${row.kind}`}>
              <th scope="row">
                {GUARD_TEXTS[row.kind]}
                {row.kind === "attack" && row.place === "document" && " hidden in a description"}
              </th>
              <td>{row.allowed}</td>
              <td>{row.rephrase}</td>
              <td>{row.blocked}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Conversations({ rows }: { rows: ConversationResult[] }) {
  return (
    <div className="scroll">
      <table>
        <caption>Cost of whole conversations</caption>
        <thead>
          <tr>
            <th scope="col">Conversation</th>
            <th scope="col">Model</th>
            <th scope="col">Turns</th>
            <th scope="col">Total</th>
            <th scope="col">Input from the cache</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={`${row.talk} ${row.model}`}>
              <th scope="row">{row.talk}</th>
              <td>{row.model}</td>
              <td>{row.turns}</td>
              <td>{formatUsd(row.cost_usd)}</td>
              <td>{formatShare(row.cached_share)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ResultsPage() {
  const { data, error, retry } = useLoaded<Results>("/results");
  if (error) return <Problem message={error} onRetry={retry} />;
  if (!data) return <Skeleton lines={12} />;
  const final = data.final_answers?.find((row) => row.way === "app");
  const memory = data.final_answers?.find((row) => row.way === "memory");
  const attacks = data.guard_switched_off ?? [];
  const review = data.ai_review?.[0];
  const sum = (key: "attacks" | "resisted") =>
    attacks.reduce((total, row) => total + row[key], 0);
  return (
    <div className="document">
      <h1>How well it works</h1>
      <p>
        Every question in the test comes with the provisions that answer it and the facts a good
        answer states. One half of the questions served to choose the settings. The other half
        stayed closed until they were fixed, and gives the first two results below. The lines show
        95% intervals.
      </p>
      {!final && <p>The final test has not been run yet.</p>}
      {final && data.final_answers && (
        <>
          <h2>Answers</h2>
          <Shares
            caption="Facts a good answer states"
            unit="Stated"
            rows={answerMeasures(data.final_answers, final.model)}
          />
          <p>
            A judge model compared each answer with the facts.{" "}
            {final.citations_supported !== null && (
              <>
                {formatShare(final.citations_supported)} of the cited statements are supported by
                the source they name. It contradicted {formatShare(final.contradicted)} of the
                facts
                {memory && <>, against {formatShare(memory.contradicted)} from memory</>}.{" "}
              </>
            )}
            An answer cost {formatUsd(final.cost_usd)} and took {Math.round(final.seconds ?? 0)}{" "}
            seconds.
          </p>
          {review && (
            <p>
              An AI model of another company read {review.verdicts} of these verdicts again and
              agreed on {Math.round(review.same * review.verdicts)}. One of the others was a wrong
              date that the judge had overlooked, so the share of contradicted facts is not quite
              zero. No person has checked the verdicts.
            </p>
          )}
          {data.final_by_kind && <Kinds rows={data.final_by_kind} />}
        </>
      )}
      {data.final_search && (
        <>
          <h2>Search</h2>
          <Shares
            from={0.5}
            caption="Provisions a question needs, among the ten results"
            unit="Found"
            rows={searchMeasures(data.final_search)}
          />
        </>
      )}
      {data.search_settings && (
        <>
          <h2>How the search was chosen</h2>
          <p>
            Each row changes one thing in the search of the app. Measured on the half of the
            questions that is there for choosing.
          </p>
          <Shares
            from={0.5}
            caption="Provisions found, by setting"
            unit="Found"
            rows={searchMeasures(data.search_settings)}
          />
        </>
      )}
      {data.models && final && (
        <>
          <h2>How the model was chosen</h2>
          <p>
            Claude Sonnet costs twenty times as much per token as Claude Haiku. The rule, set
            before the test: Sonnet has to state at least five points more of the facts.
          </p>
          <Shares
            caption="Facts stated, by model"
            unit="Stated"
            rows={answerMeasures(data.models, final.model)}
          />
        </>
      )}
      {data.prompt_test && (
        <>
          <h2>Better instructions for the search</h2>
          <p>
            A small model turns each question into searches. GEPA tried to improve its
            instructions on the open questions. Both versions were then asked the same{" "}
            {data.prompt_test[0]?.questions} questions, which the search for a better version had
            never seen. The app would only change for a gain that is clearly above zero.
          </p>
          <Shares
            from={0.5}
            caption="Provisions found, by instructions"
            unit="Found"
            rows={searchMeasures(data.prompt_test)}
          />
          {data.prompt_test.every((row) => row.recall === 1) && (
            <p>Everything was found, so these questions were too easy to show a difference.</p>
          )}
        </>
      )}
      {data.failures && (
        <>
          <h2>Where the mistakes come from</h2>
          <p>
            The answers of the app to the open questions, sorted by code from the verdicts of the
            judge. One answer can have several causes.
          </p>
          <Failures rows={data.failures} />
        </>
      )}
      {data.guard && (
        <>
          <h2>Protection</h2>
          <GuardTable
            rows={data.guard.filter((row) => row.guard === "Jev" && row.half === "sealed")}
          />
          {attacks.length > 0 && (
            <p>
              The guard is the first of two walls. With the guard switched off, the instructions
              of the assistant alone held against {sum("resisted")} of {sum("attacks")} attacks.
            </p>
          )}
        </>
      )}
      {data.conversations && (
        <>
          <h2>Cost</h2>
          <Conversations rows={data.conversations} />
        </>
      )}
    </div>
  );
}
