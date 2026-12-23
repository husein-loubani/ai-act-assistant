"use client";

import { Keyboard, Send, Square } from "lucide-react";
import { useEffect, useEffectEvent, useRef, useState } from "react";
import { useChat } from "@/lib/ChatProvider";
import { type Phase, SEND_AFTER_MS, Talk } from "@/lib/talk";

const STATUS: Record<Phase, string> = {
  connecting: "Opening the microphone…",
  listening: "Listening. Ask your question.",
  hearing: "Listening. Pause when you are done.",
  writing: "Writing down what you said…",
  confirming: "Sent in a moment. Go on talking to add something.",
  answering: "Looking it up. The answer appears above…",
  reading: "Reading the answer. Talk to interrupt.",
};

/**
 * The spoken conversation, in the place of the question field.
 *
 * It asks through the same path as typing, so a spoken question passes the same guard, and the
 * answer stands above with its sources while it is read.
 */
export function TalkPanel({
  model,
  limit,
  onLeave,
}: {
  model: string;
  limit: number;
  onLeave: (problem?: string) => void;
}) {
  const { current, ask, draft, setDraft } = useChat();
  const [phase, setPhase] = useState<Phase>("connecting");
  const [notice, setNotice] = useState("");
  const talk = useRef<Talk | null>(null);
  const level = useRef<HTMLSpanElement>(null);
  const asked = useRef(false);

  const heard = useEffectEvent((text: string) => setDraft(text));
  const send = useEffectEvent((text: string) => {
    if (text.length > limit) return talk.current?.end("The question is too long. Shorten it.");
    asked.current = true;
    setNotice("");
    ask(text, model);
  });
  const leave = useEffectEvent(onLeave);

  useEffect(() => {
    const session = new Talk({
      onPhase: setPhase,
      onHeard: heard,
      onAsk: send,
      // Written straight to the element: twenty renders a second would be waste.
      onLevel: (value) =>
        level.current?.style.setProperty("--level", String(Math.min(1, value * 8))),
      onNotice: setNotice,
      onEnd: leave,
    });
    talk.current = session;
    void session.start();
    // Leaving the page closes the microphone. The parent is gone then, so it is not told.
    return () => session.end();
  }, []);

  const last = current.turns.at(-1);
  const status = last?.status;
  const text = status === "refused" ? last?.refusal?.text : last?.text;
  useEffect(() => {
    if (!asked.current || !status || status === "running") return;
    asked.current = false;
    // The error with "Try again" stands above, and a voice cannot press it.
    if (status === "failed") talk.current?.end();
    else void talk.current?.answered(text ?? "");
  }, [status, text]);

  return (
    <section className="composer talk-panel" aria-label="Spoken conversation" data-phase={phase}>
      <p className="talk-status">
        <span className="talk-level" ref={level} aria-hidden />
        <span role="status">{STATUS[phase]}</span>
      </p>
      {phase === "confirming" && (
        <p className="talk-heard" dir="auto">
          {draft}
          <span
            className="talk-countdown"
            style={{ animationDuration: `${SEND_AFTER_MS}ms` }}
            aria-hidden
          />
        </p>
      )}
      {notice && (
        <p className="field-error" role="alert">
          {notice}
        </p>
      )}
      <div className="composer-bar">
        <button type="button" className="quiet" onClick={() => talk.current?.end()}>
          <Keyboard aria-hidden />
          {phase === "confirming" ? "Edit it first" : "End and type"}
        </button>
        {phase === "reading" && (
          <button type="button" className="quiet" onClick={() => talk.current?.stopReading()}>
            <Square aria-hidden /> Stop reading
          </button>
        )}
        {phase === "confirming" && (
          <button type="button" className="primary" onClick={() => talk.current?.send()}>
            <Send aria-hidden /> Send now
          </button>
        )}
      </div>
    </section>
  );
}
