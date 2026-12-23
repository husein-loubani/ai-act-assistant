"use client";

import { Fragment, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { useChat } from "@/lib/ChatProvider";
import { closeInto, land, openInto } from "@/lib/motion/flight";
import type { Example, Options } from "@/lib/types";
import { useLoaded } from "@/lib/useLoaded";
import { Composer } from "./Composer";
import { ConversationBar } from "./ConversationBar";
import { LawStatus } from "./Frame";
import { LawWall } from "./LawWall";
import { Reader, type Target } from "./Reader";
import { Stages } from "./Stages";
import { TurnView } from "./TurnView";
import { Problem } from "./ui";

const NO_EXAMPLES: Example[] = [];

/** The lens measures lines of text, so it waits for the font they are set in. */
function useSerif(): boolean {
  const [isLoaded, setIsLoaded] = useState(false);
  useEffect(() => {
    const done = () => setIsLoaded(true);
    document.fonts?.load('1em "Source Serif 4 Variable"').then(done, done);
  }, []);
  return isLoaded;
}

/** What stands here before the first question. */
function Welcome({ onChoose }: { onChoose: (question: string) => void }) {
  const { data: examples = NO_EXAMPLES } = useLoaded<Example[]>("/examples");
  const [pointed, setPointed] = useState<number | null>(null);
  const hasFont = useSerif();
  const shown = hasFont && examples.length > 0 && examples.every((example) => example.text);
  return (
    <div className="welcome">
      <div className="wall-place">
        {shown && <LawWall examples={examples} pointed={pointed} />}
      </div>
      <h1>What does the EU AI Act ask of you?</h1>
      <p>
        Ask in your own words. Each answer names the article it rests on, and you can read that
        article beside it.
      </p>
      <ul className="examples" aria-label="Examples">
        {examples.map(({ question }, index) => (
          <li key={question}>
            <button
              type="button"
              onPointerEnter={() => setPointed(index)}
              onFocus={() => setPointed(index)}
              onClick={() => onChoose(question)}
            >
              {question}
            </button>
          </li>
        ))}
      </ul>
      <p className="status-here">
        <LawStatus />
      </p>
    </div>
  );
}

export function AskPage() {
  const { ready, current, setDraft } = useChat();
  const { data: options, error, retry } = useLoaded<Options>("/options");
  const [target, setTarget] = useState<Target | null>(null);
  const field = useRef<HTMLTextAreaElement>(null);
  const beside = useRef<HTMLElement>(null);
  const opener = useRef<Element | null>(null);
  const last = useRef<HTMLDivElement>(null);
  const count = current.turns.length;
  const isReading = target !== null;

  const read = useCallback((next: Target) => {
    opener.current ??= document.activeElement;
    setTarget(next);
  }, []);
  const close = useCallback(() => {
    closeInto(beside.current!.getBoundingClientRect(), opener.current);
    setTarget(null);
    (opener.current as HTMLElement | null)?.focus?.({ preventScroll: true });
    opener.current = null;
  }, []);

  useLayoutEffect(() => {
    if (isReading) openInto(opener.current, beside.current!);
  }, [isReading]);

  useEffect(() => {
    if (!isReading) return;
    const escape = (event: KeyboardEvent) => event.key === "Escape" && close();
    document.addEventListener("keydown", escape);
    return () => document.removeEventListener("keydown", escape);
  }, [isReading, close]);

  // A new question moves to the top, so its answer has room to grow downward. What flies to it
  // can only start once it stands there.
  useLayoutEffect(() => {
    if (!ready || !count) return;
    last.current?.scrollIntoView({ block: "start" });
    land("question", last.current?.querySelector("h2"));
    land("drop", last.current?.querySelector(".seat"));
  }, [ready, count, current.id]);

  return (
    <div className={isReading ? "ask reading" : "ask"}>
      <div className="talk">
        <ConversationBar />
        <div className="turns">
          {error && <Problem message={error} onRetry={retry} />}
          {options && !options.has_key && (
            <Problem message="The server has no OpenRouter key, so it cannot answer. The law can still be read." />
          )}
          {ready && count === 0 && (
            <Welcome
              onChoose={(question) => {
                setDraft(question);
                field.current?.focus();
              }}
            />
          )}
          {count > 0 && <h1 className="visually-hidden">Conversation about the EU AI Act</h1>}
          {current.turns.map((turn, index) => (
            <Fragment key={turn.id}>
              {index > 0 && index === current.rememberedFrom && (
                <p className="forgotten">
                  The server was restarted. The assistant no longer remembers what stands above.
                </p>
              )}
              <div ref={index === count - 1 ? last : undefined} className="turn-anchor">
                <TurnView turn={turn} models={options?.models ?? []} onRead={read} />
              </div>
            </Fragment>
          ))}
        </div>
        <div className="dock">
          <Composer options={options} field={field} />
          <p className="small-print">
            General information, not legal advice. Do not enter names or secrets.
          </p>
        </div>
      </div>
      <aside className="beside" aria-label="The law" ref={beside}>
        {target ? (
          <Reader target={target} onRead={setTarget} onClose={close} />
        ) : (
          <Stages onRead={read} />
        )}
      </aside>
    </div>
  );
}
