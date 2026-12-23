/** What a conversation is, and how the events of the server change it. No React in here. */

import type { Done, Refusal, Source, Step, StepName, ToolUse, TurnEvent } from "./types";

export type TurnStatus = "running" | "done" | "refused" | "failed";

export interface Turn {
  id: string;
  question: string;
  model: string;
  status: TurnStatus;
  steps: Step[];
  sources: Source[];
  tools: ToolUse[];
  text: string;
  done?: Done;
  refusal?: Refusal;
  error?: string;
  helpful?: boolean;
  /** The user agreed to store this answer for the error analysis. */
  kept?: boolean;
}

export interface Conversation {
  id: string;
  /** The id the server gave; empty until the first question, or after the server forgot it. */
  serverId: string;
  description: string;
  /** What the user typed about the system and has not saved yet. */
  typedDescription?: string;
  /** The server starts to remember at this turn; the ones before it are only shown. */
  rememberedFrom: number;
  turns: Turn[];
  updated: number;
}

export const STEP_ORDER: StepName[] = ["guard", "translate", "search", "answer"];

export function newConversation(now = Date.now()): Conversation {
  return {
    id: crypto.randomUUID(),
    serverId: "",
    description: "",
    rememberedFrom: 0,
    turns: [],
    updated: now,
  };
}

export function newTurn(question: string, model: string): Turn {
  return started({ id: crypto.randomUUID(), question, model } as Turn);
}

/** The turn as it is before its first event, for a new question or a repeated one. */
export function started({ id, question, model }: Turn): Turn {
  return { id, question, model, status: "running", steps: [], sources: [], tools: [], text: "" };
}

function put<T>(items: T[], item: NoInfer<T>, same: (other: T) => boolean): T[] {
  return items.some(same) ? items.map((other) => (same(other) ? item : other)) : [...items, item];
}

export function applyEvent(turn: Turn, event: TurnEvent): Turn {
  switch (event.type) {
    case "step":
      return { ...turn, steps: put(turn.steps, event, (other) => other.name === event.name) };
    case "sources":
      return { ...turn, sources: event.sources };
    case "tool":
      return { ...turn, tools: put(turn.tools, event, (other) => other.id === event.id) };
    case "answer_started":
      return { ...turn, text: "" };
    case "text":
      return { ...turn, text: turn.text + event.text };
    case "refused":
      return { ...turn, status: "refused", refusal: event };
    case "done":
      return { ...turn, status: "done", text: event.text, done: event };
    case "failed":
      return { ...turn, status: "failed", error: event.message };
    case "waiting":
      return turn;
  }
}

export function citedSources(turn: Turn): Source[] {
  const cited = new Set(turn.done?.cited);
  return turn.sources.filter((source) => cited.has(source.number));
}

export function titleOf(conversation: Conversation): string {
  return conversation.turns[0]?.question ?? "New conversation";
}
