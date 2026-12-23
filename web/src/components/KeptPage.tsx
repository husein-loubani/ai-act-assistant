"use client";

import { Download, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { request } from "@/lib/api";
import { download } from "@/lib/export";
import type { Kept, KeptAnswer } from "@/lib/types";
import { useLoaded } from "@/lib/useLoaded";
import { Problem, Skeleton } from "./ui";

const NO_CAUSE = "Not sorted yet";

/** A long paragraph is found in several parts; it is named once. */
const labels = (sources: KeptAnswer["sources"]) =>
  [...new Set(sources.map((source) => source.label))].join(", ");

/** How often each cause occurs, the most common first: that is what to repair next. */
export function countCauses(answers: KeptAnswer[], causes: Record<string, string>) {
  const groups = Map.groupBy(answers, (answer) => answer.cause);
  return [...groups]
    .map(([cause, items]) => ({ name: causes[cause] ?? NO_CAUSE, count: items.length }))
    .sort((a, b) => b.count - a.count);
}

function Entry({
  answer,
  kept,
  onChange,
}: {
  answer: KeptAnswer;
  kept: Kept;
  onChange: (id: string, change: Partial<KeptAnswer> | null) => void;
}) {
  const [note, setNote] = useState(answer.note);
  const [cause, setCause] = useState(answer.cause);
  const [state, setState] = useState("");
  const [problem, setProblem] = useState("");
  const changed = note !== answer.note || cause !== answer.cause;
  const attempt = async (work: () => Promise<unknown>) => {
    setProblem("");
    try {
      await work();
    } catch (error) {
      setProblem((error as Error).message);
    }
  };
  const save = () =>
    attempt(async () => {
      await request(`/kept/${answer.id}`, "PUT", { note, cause });
      onChange(answer.id, { note, cause });
      setState("Saved");
    });
  const remove = () =>
    attempt(async () => {
      await request(`/kept/${answer.id}`, "DELETE");
      onChange(answer.id, null);
    });
  return (
    <li className="kept-answer">
      <h2 dir="auto">{answer.question}</h2>
      <p className="kept-text" dir="auto">
        {answer.answer}
      </p>
      <details>
        <summary>How this answer came about</summary>
        <dl className="facts">
          {(
            [
              ["System", answer.description],
              ["Searched for", answer.searches.join("; ")],
              [
                "Found and cited",
                labels(answer.sources.filter((source) => source.cited)),
              ],
              [
                "Found, not cited",
                labels(answer.sources.filter((source) => !source.cited)),
              ],
              ["Tools", answer.tools.join(", ")],
              ["Warnings", answer.problems.join(" ")],
              ["Model", answer.model],
            ] as const
          )
            .filter(([, value]) => value)
            .map(([name, value]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{value}</dd>
              </div>
            ))}
        </dl>
      </details>
      <div className="keep">
        <label htmlFor={`note-${answer.id}`}>What went wrong</label>
        <textarea
          id={`note-${answer.id}`}
          rows={2}
          maxLength={kept.max_note_chars}
          value={note}
          onChange={(event) => setNote(event.target.value)}
        />
        <label htmlFor={`cause-${answer.id}`}>Cause</label>
        <select
          id={`cause-${answer.id}`}
          value={cause}
          onChange={(event) => setCause(event.target.value)}
        >
          <option value="">{NO_CAUSE}</option>
          {Object.entries(kept.causes).map(([id, name]) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </select>
        {problem && (
          <p className="field-error" role="alert">
            {problem}
          </p>
        )}
        <div className="kept-buttons">
          <button type="button" disabled={!changed} onClick={save}>
            Save
          </button>
          <button type="button" className="quiet" onClick={remove}>
            <Trash2 aria-hidden /> Delete
          </button>
          <span role="status">{changed ? "" : state}</span>
        </div>
      </div>
    </li>
  );
}

export function KeptPage() {
  const { data, error, retry } = useLoaded<Kept>("/kept", { fresh: true });
  const [changes, setChanges] = useState<Record<string, Partial<KeptAnswer> | null>>({});
  const [problem, setProblem] = useState("");
  if (error) return <Problem message={error} onRetry={retry} />;
  if (!data) return <Skeleton lines={8} />;
  const answers = data.answers
    .filter((answer) => changes[answer.id] !== null)
    .map((answer) => ({ ...answer, ...changes[answer.id] }));
  const save = async () => {
    setProblem("");
    try {
      download(await (await request("/kept/cases")).blob(), "kept.yaml");
    } catch (failure) {
      setProblem((failure as Error).message);
    }
  };
  return (
    <div className="document">
      <h1>Kept answers</h1>
      {answers.length === 0 ? (
        <p>
          Nothing is kept. Choose &ldquo;Not helpful&rdquo; below <Link href="/">an answer</Link>,
          then &ldquo;Keep this answer&rdquo;.
        </p>
      ) : (
        <>
          <p>
            Read each answer, write down what went wrong, then choose the cause. The cause at the
            top of the list is the one to repair first.
          </p>
          <ul className="causes">
            {countCauses(answers, data.causes).map(({ name, count }) => (
              <li key={name}>
                <strong>{count}</strong> {name}
              </li>
            ))}
          </ul>
          <button type="button" onClick={save}>
            <Download aria-hidden /> Save as test questions
          </button>
          {problem && <Problem message={problem} />}
          <ul className="kept-answers">
            {answers.map((answer) => (
              <Entry
                key={answer.id}
                answer={answer}
                kept={data}
                onChange={(id, change) =>
                  setChanges((all) => ({ ...all, [id]: change && { ...all[id], ...change } }))
                }
              />
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
