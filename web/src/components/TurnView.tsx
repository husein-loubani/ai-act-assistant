"use client";

import { Check, Copy, Square, ThumbsDown, ThumbsUp, Volume2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useChat } from "@/lib/ChatProvider";
import { citedSources, type Turn } from "@/lib/chat";
import { withLabels } from "@/lib/citations";
import type { ModelOption } from "@/lib/types";
import { canSpeak, speak, stopSpeaking } from "@/lib/voice";
import { Answer, Citation } from "./Answer";
import type { Target } from "./Reader";
import { ToolCard } from "./ToolCard";
import { HowItWasMade, Progress } from "./Work";
import { Problem } from "./ui";

/** From this length on a question is shown as text that scrolls, so the answer stays in sight. */
const LONG_QUESTION = 300;

/** Cited sources, those with the same origin and dates together. */
function Sources({ turn, onRead }: { turn: Turn; onRead: (target: Target) => void }) {
  const groups = Map.groupBy(citedSources(turn), (source) => source.about);
  if (!groups.size) return null;
  return (
    <section className="sources" aria-label="Sources of this answer">
      <h3>Sources</h3>
      <ul>
        {[...groups].map(([about, sources]) => (
          <li key={about}>
            <span>{about}</span>
            {sources.map((source) => (
              <Citation key={source.number} source={source} onRead={onRead} />
            ))}
          </li>
        ))}
      </ul>
    </section>
  );
}

function ReadAloud({ text }: { text: string }) {
  const [reading, setReading] = useState(false);
  const [problem, setProblem] = useState("");
  useEffect(() => stopSpeaking, []);
  const read = async () => {
    setProblem("");
    setReading(true);
    try {
      await speak(text);
    } catch (error) {
      setProblem((error as Error).message);
    }
    setReading(false);
  };
  return (
    <>
      <button type="button" className="quiet" onClick={reading ? stopSpeaking : read}>
        {reading ? <Square aria-hidden /> : <Volume2 aria-hidden />}
        {reading ? "Stop reading" : "Read aloud"}
      </button>
      {problem && <span role="alert">{problem}</span>}
    </>
  );
}

function Actions({ turn }: { turn: Turn }) {
  const { judge } = useChat();
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    await navigator.clipboard.writeText(withLabels(turn.text, turn.sources));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };
  return (
    <div className="actions">
      <button type="button" className="quiet" onClick={copy}>
        {copied ? <Check aria-hidden /> : <Copy aria-hidden />}
        <span aria-live="polite">{copied ? "Copied" : "Copy"}</span>
      </button>
      {canSpeak() && <ReadAloud text={turn.text} />}
      <button
        type="button"
        className="quiet"
        aria-pressed={turn.helpful === true}
        onClick={() => judge(turn, true)}
      >
        <ThumbsUp aria-hidden /> Helpful
      </button>
      <button
        type="button"
        className="quiet"
        aria-pressed={turn.helpful === false}
        onClick={() => judge(turn, false)}
      >
        <ThumbsDown aria-hidden /> Not helpful
      </button>
    </div>
  );
}

export function TurnView({
  turn,
  models,
  onRead,
}: {
  turn: Turn;
  models: ModelOption[];
  onRead: (target: Target) => void;
}) {
  const { retry, setDraft } = useChat();
  return (
    <article className="turn" aria-busy={turn.status === "running"}>
      <h2 dir="auto" {...(turn.question.length > LONG_QUESTION && { className: "long", tabIndex: 0 })}>
        {turn.question}
      </h2>
      {turn.status === "running" && <Progress turn={turn} />}
      {turn.text && <Answer text={turn.text} sources={turn.sources} onRead={onRead} />}
      {turn.tools.map((tool) => (
        <ToolCard key={tool.id} tool={tool} onRead={onRead} />
      ))}
      {turn.status === "refused" && (
        <div className="refusal">
          <p>{turn.refusal?.text}</p>
          {turn.refusal?.action === "rephrase" && (
            <button type="button" onClick={() => setDraft(turn.question)}>
              Edit the question
            </button>
          )}
        </div>
      )}
      {turn.status === "failed" && (
        <Problem message={turn.error ?? ""} onRetry={() => retry(turn)} />
      )}
      {turn.done && turn.done.problems.length > 0 && (
        <div className="check" role="note">
          <p>Check this answer before you use it:</p>
          <ul>
            {turn.done.problems.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        </div>
      )}
      {turn.done?.notices.map((notice) => (
        <p key={notice} className="notice">
          {notice}
        </p>
      ))}
      <Sources turn={turn} onRead={onRead} />
      {turn.done && <Actions turn={turn} />}
      <HowItWasMade turn={turn} models={models} onRead={onRead} />
    </article>
  );
}
