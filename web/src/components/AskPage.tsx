"use client";

import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { useChat } from "@/lib/ChatProvider";
import type { Options } from "@/lib/types";
import { useLoaded } from "@/lib/useLoaded";
import { Composer } from "./Composer";
import { ConversationBar } from "./ConversationBar";
import { Reader, type Target } from "./Reader";
import { Stages } from "./Stages";
import { TurnView } from "./TurnView";
import { Problem } from "./ui";

export function AskPage() {
  const { ready, current, setDraft } = useChat();
  const { data: options, error, retry } = useLoaded<Options>("/options");
  const [target, setTarget] = useState<Target | null>(null);
  const field = useRef<HTMLTextAreaElement>(null);
  const opener = useRef<Element | null>(null);
  const last = useRef<HTMLDivElement>(null);
  const count = current.turns.length;

  const read = useCallback((next: Target) => {
    opener.current ??= document.activeElement;
    setTarget(next);
  }, []);
  const close = useCallback(() => {
    setTarget(null);
    (opener.current as HTMLElement | null)?.focus?.();
    opener.current = null;
  }, []);

  useEffect(() => {
    if (!target) return;
    const escape = (event: KeyboardEvent) => event.key === "Escape" && close();
    document.addEventListener("keydown", escape);
    return () => document.removeEventListener("keydown", escape);
  }, [target, close]);

  // A new question moves to the top, so its answer has room to grow downward.
  useEffect(() => {
    if (ready && count) last.current?.scrollIntoView({ block: "start" });
  }, [ready, count, current.id]);

  return (
    <div className={target ? "ask reading" : "ask"}>
      <div className="talk">
        <ConversationBar />
        <div className="turns">
          {error && <Problem message={error} onRetry={retry} />}
          {options && !options.has_key && (
            <Problem message="The server has no OpenRouter key, so it cannot answer. The law can still be read." />
          )}
          {ready && count === 0 && (
            <div className="welcome">
              <h1>What does the EU AI Act ask of you?</h1>
              <p>
                Ask in your own words. Each answer names the article it rests on, and you can read
                that article beside it.
              </p>
              <ul className="examples" aria-label="Examples">
                {options?.examples.map((example) => (
                  <li key={example}>
                    <button
                      type="button"
                      onClick={() => {
                        setDraft(example);
                        field.current?.focus();
                      }}
                    >
                      {example}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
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
      <aside className="beside" aria-label="The law">
        {target ? (
          <Reader target={target} onRead={setTarget} onClose={close} />
        ) : (
          <Stages onRead={read} />
        )}
      </aside>
    </div>
  );
}
