"use client";

/**
 * The conversations of this browser. The provider sits above the pages, so an answer goes on
 * while the user reads the law, and an answer that a reload interrupted is picked up again.
 */

import {
  type Dispatch,
  type SetStateAction,
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { ApiError, readTurn, request } from "./api";
import {
  applyEvent,
  type Conversation,
  newConversation,
  newTurn,
  started,
  type Turn,
} from "./chat";
import { load, save } from "./storage";
import type { TurnEvent } from "./types";

interface Chat {
  ready: boolean;
  conversations: Conversation[];
  current: Conversation;
  draft: string;
  busy: boolean;
  setDraft: Dispatch<SetStateAction<string>>;
  ask: (question: string, model: string) => void;
  retry: (turn: Turn) => void;
  judge: (turn: Turn, helpful: boolean) => void;
  /** Store one answer on the server, for the error analysis. */
  keep: (turn: Turn, note: string) => Promise<void>;
  describe: (text: string) => Promise<void>;
  /** Keep what is typed about the system until it is saved, also when the panel closes. */
  typeDescription: (text: string) => void;
  open: (id: string) => void;
  startNew: () => void;
  remove: (id: string) => void;
  restore: (conversation: Conversation) => void;
}

const Context = createContext<Chat | null>(null);

export function useChat(): Chat {
  const chat = useContext(Context);
  if (!chat) throw new Error("useChat needs a ChatProvider above it.");
  return chat;
}

const NOT_THERE =
  "The server no longer has this answer, so it cannot be kept. Ask the question again first.";

const FIRST: Conversation = {
  id: "first",
  serverId: "",
  description: "",
  rememberedFrom: 0,
  turns: [],
  updated: 0,
};

export function ChatProvider({ children }: { children: React.ReactNode }) {
  const [conversations, setConversations] = useState<Conversation[]>([FIRST]);
  const [active, setActive] = useState(FIRST.id);
  const [draft, setDraft] = useState("");
  const [ready, setReady] = useState(false);
  const latest = useRef(conversations);

  /** Changes are applied to the ref at once, so events that arrive together all count. */
  const update = useCallback((id: string, change: (item: Conversation) => Conversation) => {
    latest.current = latest.current.map((item) => (item.id === id ? change(item) : item));
    setConversations(latest.current);
  }, []);

  const changeTurn = useCallback(
    (id: string, turnId: string, change: (turn: Turn) => Turn) =>
      update(id, (item) => ({
        ...item,
        updated: Date.now(),
        turns: item.turns.map((turn) => (turn.id === turnId ? change(turn) : turn)),
      })),
    [update],
  );

  /** The conversation on the server, made anew when there is none. */
  const connect = useCallback(
    async (id: string, from: number): Promise<string> => {
      const known = latest.current.find((item) => item.id === id);
      if (known?.serverId) return known.serverId;
      const made = await (await request("/conversations", "POST")).json();
      if (known?.description) {
        const text = known.description;
        await request(`/conversations/${made.id}/description`, "PUT", { text });
      }
      update(id, (item) => ({ ...item, serverId: made.id, rememberedFrom: from }));
      return made.id;
    },
    [update],
  );

  /** Do something on the server, once more in a new conversation if it forgot the old one. */
  const onServer = useCallback(
    async (id: string, from: number, work: (server: string) => Promise<void>) => {
      try {
        await work(await connect(id, from));
      } catch (error) {
        if (!(error instanceof ApiError && error.kind === "gone")) throw error;
        update(id, (item) => ({ ...item, serverId: "" }));
        await work(await connect(id, from));
      }
    },
    [connect, update],
  );

  const run = useCallback(
    async (id: string, turn: Turn) => {
      const position = latest.current
        .find((item) => item.id === id)!
        .turns.findIndex((item) => item.id === turn.id);
      try {
        await onServer(id, position, async (server) => {
          const body = { turn_id: turn.id, question: turn.question, model: turn.model };
          changeTurn(id, turn.id, started);
          await readTurn(server, body, (event: TurnEvent) =>
            changeTurn(id, turn.id, (item) => applyEvent(item, event)),
          );
        });
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        changeTurn(id, turn.id, (item) => ({ ...item, status: "failed", error: message }));
      }
    },
    [changeTurn, onServer],
  );

  useEffect(() => {
    const saved = load();
    const found = saved?.conversations.length ? saved.conversations : [newConversation()];
    latest.current = found;
    // The storage exists only in the browser, so the first render cannot know it.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setConversations(found);
    setActive(found.some((item) => item.id === saved?.active) ? saved!.active : found[0]!.id);
    setDraft(saved?.draft ?? "");
    setReady(true);
    for (const item of found) {
      for (const turn of item.turns) if (turn.status === "running") void run(item.id, turn);
    }
  }, [run]);

  useEffect(() => {
    if (!ready) return;
    const timer = setTimeout(() => save({ conversations, active, draft }), 200);
    return () => clearTimeout(timer);
  }, [ready, conversations, active, draft]);

  const current = conversations.find((item) => item.id === active) ?? conversations[0]!;
  const busy = current.turns.some((turn) => turn.status === "running");

  const chat = useMemo<Chat>(
    () => ({
      ready,
      conversations,
      current,
      draft,
      busy,
      setDraft,
      ask(question, model) {
        const turn = newTurn(question, model);
        update(current.id, (item) => ({ ...item, turns: [...item.turns, turn] }));
        setDraft("");
        void run(current.id, turn);
      },
      retry(turn) {
        changeTurn(current.id, turn.id, started);
        void run(current.id, turn);
      },
      judge(turn, helpful) {
        changeTurn(current.id, turn.id, (item) => ({ ...item, helpful }));
        const path = `/conversations/${current.serverId}/turns/${turn.id}/feedback`;
        // A vote that does not arrive is not worth an error message.
        request(path, "POST", { helpful }).catch(() => undefined);
      },
      async keep(turn, note) {
        const path = `/conversations/${current.serverId}/turns/${turn.id}/keep`;
        try {
          await request(path, "POST", { note });
        } catch (error) {
          if (error instanceof ApiError && error.kind === "gone") throw new ApiError(NOT_THERE);
          throw error;
        }
        changeTurn(current.id, turn.id, (item) => ({ ...item, kept: true }));
      },
      typeDescription(text) {
        update(current.id, (item) => ({ ...item, typedDescription: text }));
      },
      async describe(text) {
        const { id, turns } = current;
        await onServer(id, turns.length, async (server) => {
          const answer = await request(`/conversations/${server}/description`, "PUT", { text });
          const kept = (await answer.json()).text as string;
          update(id, (item) => ({ ...item, description: kept, typedDescription: undefined }));
        });
      },
      open: setActive,
      startNew() {
        const empty = latest.current.find(
          (item) => !item.turns.length && !item.description && !item.typedDescription,
        );
        const next = empty ?? newConversation();
        if (!empty) {
          latest.current = [next, ...latest.current];
          setConversations(latest.current);
        }
        setActive(next.id);
      },
      remove(id) {
        const gone = latest.current.find((item) => item.id === id);
        if (gone?.serverId) {
          request(`/conversations/${gone.serverId}`, "DELETE").catch(() => undefined);
        }
        const rest = latest.current.filter((item) => item.id !== id);
        latest.current = rest.length ? rest : [newConversation()];
        setConversations(latest.current);
        if (id === active) setActive(latest.current[0]!.id);
      },
      restore(conversation) {
        // The server has deleted its copy, so it starts anew with the next question.
        latest.current = [{ ...conversation, serverId: "" }, ...latest.current];
        setConversations(latest.current);
        setActive(conversation.id);
      },
    }),
    [ready, conversations, current, draft, busy, active, update, run, changeTurn, onServer],
  );

  return <Context value={chat}>{children}</Context>;
}
