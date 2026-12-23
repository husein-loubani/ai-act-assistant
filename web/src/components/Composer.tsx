"use client";

import { ArrowUp, AudioLines, FileCheck, FilePlus, Mic, Square } from "lucide-react";
import { type RefObject, useEffect, useRef, useState } from "react";
import { useChat } from "@/lib/ChatProvider";
import { transcribe } from "@/lib/api";
import { takeOff } from "@/lib/motion/flight";
import type { Options } from "@/lib/types";
import { canRecord, canSpeak, record, type Recording } from "@/lib/voice";
import { NO_MICROPHONE } from "@/lib/talk";
import { useGlass } from "./glass";
import { TalkPanel } from "./TalkPanel";
import { Menu } from "./ui";

const MODEL_KEY = "ai-act-model";

function SystemDescription({ limit, close }: { limit: number; close: () => void }) {
  const { current, describe, typeDescription } = useChat();
  const text = current.typedDescription ?? current.description;
  const [state, setState] = useState<{ saving?: boolean; error?: string }>({});
  const save = async (value: string) => {
    setState({ saving: true });
    try {
      await describe(value);
      close();
    } catch (error) {
      setState({ error: (error as Error).message });
    }
  };
  return (
    <form
      className="description"
      onSubmit={(event) => {
        event.preventDefault();
        void save(text);
      }}
    >
      <label htmlFor="description">Your AI system</label>
      <p id="description-help">
        What it does, who uses it, and whether you built or bought it. Every answer in this
        conversation takes it into account.
      </p>
      <textarea
        id="description"
        rows={6}
        dir="auto"
        maxLength={limit}
        value={text}
        aria-describedby="description-help"
        onChange={(event) => typeDescription(event.target.value)}
        placeholder="We are a bank with 300 employees. We bought a tool that scores loan applications…"
      />
      {state.error && (
        <p className="field-error" role="alert">
          {state.error}
        </p>
      )}
      <div className="row">
        <button type="submit" className="primary" disabled={state.saving || !text.trim()}>
          {state.saving ? "Saving…" : "Save description"}
        </button>
        {current.description && (
          <button type="button" className="quiet" onClick={() => void save("")}>
            Remove it
          </button>
        )}
      </div>
    </form>
  );
}

const HEARD_NOTHING = "Nothing was heard. Check the microphone and try again.";

/** Dictate instead of typing. The words land in the field, where they can be corrected first. */
function Dictation({ onText, onProblem }: { onText: (text: string) => void; onProblem: (text: string) => void }) {
  const [state, setState] = useState<"ready" | "recording" | "writing">("ready");
  const running = useRef<Recording | null>(null);
  const left = useRef(false);
  // Leaving the page closes the microphone, also when the browser is still asking for it.
  useEffect(() => {
    left.current = false;
    return () => {
      left.current = true;
      void running.current?.stop();
    };
  }, []);

  const start = async () => {
    onProblem("");
    try {
      const recording = await record();
      if (left.current) return void recording.stop();
      running.current = recording;
      setState("recording");
    } catch {
      onProblem(NO_MICROPHONE);
    }
  };
  const finish = async () => {
    setState("writing");
    try {
      const text = await transcribe(await running.current!.stop());
      if (text) onText(text);
      else onProblem(HEARD_NOTHING);
    } catch (error) {
      onProblem((error as Error).message);
    }
    running.current = null;
    setState("ready");
  };
  const label = { ready: "Dictate", recording: "Stop", writing: "Writing" }[state];

  return (
    <button
      type="button"
      className="quiet speak"
      aria-pressed={state === "recording"}
      disabled={state === "writing"}
      onClick={state === "recording" ? finish : start}
    >
      {state === "recording" ? <Square aria-hidden /> : <Mic aria-hidden />}
      <span aria-live="polite">{label}</span>
    </button>
  );
}

export function Composer({
  options,
  field,
}: {
  options: Options | undefined;
  field: RefObject<HTMLTextAreaElement | null>;
}) {
  const { ready, draft, setDraft, ask, busy, current } = useChat();
  const [problem, setProblem] = useState("");
  const [talking, setTalking] = useState(false);
  const [chosen, setChosen] = useState<string | null>(null);
  const stored = ready ? localStorage.getItem(MODEL_KEY) : null;
  const wanted = chosen ?? stored;
  const model = options?.models.some((item) => item.id === wanted) ? wanted! : options?.default_model;
  const limit = options?.max_question_chars ?? Infinity;
  const over = draft.length - limit;
  const canSend = ready && !!model && !!draft.trim() && !busy && over <= 0;
  const sendButton = useRef<HTMLButtonElement>(null);
  const send = () => {
    if (!canSend) return;
    takeOff("question", field.current);
    takeOff("drop", document.querySelector(".lens") ?? sendButton.current);
    ask(draft.trim(), model!);
  };

  const pane = useGlass<HTMLDivElement>();

  if (talking && model) {
    return (
      <TalkPanel
        model={model}
        limit={limit}
        onLeave={(reason) => {
          setTalking(false);
          setProblem(reason ?? "");
          field.current?.focus();
        }}
      />
    );
  }

  return (
    // Not a form, because the panel for the description inside it is one.
    <div className={busy ? "composer glass busy" : "composer glass"} ref={pane}>
      <label htmlFor="question" className="visually-hidden">
        Your question about the AI Act
      </label>
      <textarea
        id="question"
        ref={field}
        rows={1}
        dir="auto"
        value={draft}
        placeholder={current.turns.length ? "Ask a follow-up question" : "Ask about the AI Act"}
        aria-invalid={over > 0}
        aria-describedby={over > 0 ? "question-length" : undefined}
        onChange={(event) => setDraft(event.target.value)}
        onKeyDown={(event) => {
          if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
          event.preventDefault();
          send();
        }}
      />
      {over > 0 && (
        <p id="question-length" className="field-error" role="alert">
          {over.toLocaleString("en-US")} characters too long
        </p>
      )}
      {problem && (
        <p className="field-error" role="alert">
          {problem}
        </p>
      )}
      <div className="composer-bar">
        <Menu
          up
          icon={current.description ? <FileCheck aria-hidden /> : <FilePlus aria-hidden />}
          label={
            <>
              <span className="wide-only">
                {current.description ? "System described" : "Describe your system"}
              </span>
              <span className="narrow-only">
                {current.description ? "System saved" : "Your system"}
              </span>
            </>
          }
        >
          {(close) => (
            <SystemDescription limit={options?.max_description_chars ?? 4000} close={close} />
          )}
        </Menu>
        {ready && canRecord() && (
          <Dictation
            onProblem={setProblem}
            onText={(text) => {
              setDraft((before) => (before.trim() ? `${before.trimEnd()} ${text}` : text));
              field.current?.focus();
            }}
          />
        )}
        {ready && canRecord() && canSpeak() && (
          <button
            type="button"
            className="quiet speak"
            disabled={busy || !model}
            onClick={() => {
              setProblem("");
              setTalking(true);
            }}
          >
            <AudioLines aria-hidden />
            <span>Talk</span>
          </button>
        )}
        <label className="model">
          <span className="visually-hidden">Model that answers</span>
          <select
            value={model ?? ""}
            disabled={!options}
            onChange={(event) => {
              setChosen(event.target.value);
              localStorage.setItem(MODEL_KEY, event.target.value);
            }}
          >
            {options?.models.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <button
          ref={sendButton}
          type="button"
          className="primary"
          disabled={!canSend}
          onClick={send}
        >
          <ArrowUp aria-hidden />
          <span>{busy ? "Answering" : "Ask"}</span>
        </button>
      </div>
    </div>
  );
}
