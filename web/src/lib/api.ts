/** Calls to the server, with every failure turned into something a person can act on. */

import type { TurnEvent } from "./types";

export type ErrorKind = "retry" | "busy" | "gone" | "invalid";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly kind: ErrorKind = "retry",
  ) {
    super(message);
  }
}

export const OFFLINE = "The connection to the server was lost. What you wrote is kept.";
const SILENT = "The server is not answering. Start it with: ai-act serve";
const KINDS: Record<number, ErrorKind> = { 409: "busy", 410: "gone", 422: "invalid" };

export async function request(path: string, method = "GET", body?: unknown): Promise<Response> {
  const init: RequestInit = { method };
  if (body instanceof Blob) init.body = body;
  else if (body !== undefined) {
    init.headers = { "Content-Type": "application/json" };
    init.body = JSON.stringify(body);
  }
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch {
    throw new ApiError(OFFLINE);
  }
  if (response.ok) return response;
  let detail: unknown;
  try {
    detail = (await response.json()).detail;
  } catch {
    detail = undefined;
  }
  // The page server answers 500 in plain text when the API behind it is not running.
  throw new ApiError(typeof detail === "string" ? detail : SILENT, KINDS[response.status]);
}

export async function getJson<T>(path: string): Promise<T> {
  return (await request(path)).json();
}

/** The words of a recording, from a moment on. The server keeps nothing of it. */
export async function transcribe(sound: Blob, fromSeconds = 0): Promise<string> {
  const response = await request(`/transcribe?from_s=${fromSeconds}`, "POST", sound);
  return (await response.json()).text;
}

/** The events of a turn, one JSON value per line, handed on as they arrive. */
export async function readTurn(
  conversation: string,
  body: { turn_id: string; question: string; model: string },
  onEvent: (event: TurnEvent) => void,
): Promise<void> {
  const response = await request(`/conversations/${conversation}/turns`, "POST", body);
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  let ended = false;
  const handle = (line: string) => {
    if (!line.trim()) return;
    const event = JSON.parse(line) as TurnEvent;
    ended ||= ["done", "refused", "failed"].includes(event.type);
    onEvent(event);
  };
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += value;
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      lines.forEach(handle);
    }
    handle(buffer);
  } catch {
    throw new ApiError(OFFLINE);
  }
  if (!ended) throw new ApiError(OFFLINE);
}
