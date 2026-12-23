"use client";

import { Download, History, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { request } from "@/lib/api";
import { useChat } from "@/lib/ChatProvider";
import { type Conversation, titleOf } from "@/lib/chat";
import {
  download,
  type ExportFormat,
  toCsv,
  toJson,
  toMarkdown,
  toPdfTurns,
} from "@/lib/export";
import { keepsOnDevice, setKeepsOnDevice } from "@/lib/storage";
import { useGlass } from "./glass";
import { Menu } from "./ui";

const FORMATS: { format: ExportFormat; name: string }[] = [
  { format: "pdf", name: "PDF, to read or print" },
  { format: "md", name: "Markdown" },
  { format: "csv", name: "CSV, one row per answer" },
  { format: "json", name: "JSON, with all sources" },
];

function ExportList({ close }: { close: () => void }) {
  const { current } = useChat();
  const [error, setError] = useState("");
  const make = async (format: ExportFormat): Promise<Blob> => {
    if (format === "pdf") {
      const turns = toPdfTurns(current);
      return (await request("/export/pdf", "POST", { turns })).blob();
    }
    if (format === "csv") return new Blob([toCsv(current)], { type: "text/csv" });
    if (format === "json") return new Blob([toJson(current)], { type: "application/json" });
    return new Blob([toMarkdown(current)], { type: "text/markdown" });
  };
  const run = async (format: ExportFormat) => {
    try {
      const day = new Date().toISOString().slice(0, 10);
      download(await make(format), `ai-act-${day}.${format}`);
      close();
    } catch (problem) {
      setError((problem as Error).message);
    }
  };
  return (
    <div className="choices">
      {FORMATS.map(({ format, name }) => (
        <button key={format} type="button" onClick={() => void run(format)}>
          {name}
        </button>
      ))}
      {error && (
        <p className="field-error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

function PastConversations({ close }: { close: () => void }) {
  const { conversations, current, open, remove, restore } = useChat();
  const [deleted, setDeleted] = useState<Conversation | null>(null);
  const [keep, setKeep] = useState(keepsOnDevice);
  const past = conversations
    .filter((item) => item.turns.length > 0)
    .sort((a, b) => b.updated - a.updated);
  return (
    <div className="past">
      {past.length === 0 && <p>Your conversations will be listed here.</p>}
      <ul>
        {past.map((item) => (
          <li key={item.id}>
            <button
              type="button"
              dir="auto"
              aria-current={item.id === current.id ? "true" : undefined}
              onClick={() => {
                open(item.id);
                close();
              }}
            >
              {titleOf(item)}
            </button>
            <button
              type="button"
              className="icon"
              aria-label={`Delete: ${titleOf(item)}`}
              onClick={() => {
                remove(item.id);
                setDeleted(item);
              }}
            >
              <Trash2 aria-hidden />
            </button>
          </li>
        ))}
      </ul>
      <p className="undo" role="status">
        {deleted && (
          <>
            <span>Deleted “{titleOf(deleted)}”</span>
            <button
              type="button"
              className="link"
              onClick={() => {
                restore(deleted);
                setDeleted(null);
              }}
            >
              Undo
            </button>
          </>
        )}
      </p>
      <label className="check-row">
        <input
          type="checkbox"
          checked={keep}
          onChange={(event) => {
            setKeep(event.target.checked);
            setKeepsOnDevice(event.target.checked);
          }}
        />
        <span>
          Keep them on this device
          <small>Otherwise they are gone when you close this tab.</small>
        </span>
      </label>
    </div>
  );
}

export function ConversationBar() {
  const { current, startNew } = useChat();
  const hasAnswer = current.turns.some((turn) => turn.status === "done");
  const pane = useGlass<HTMLDivElement>();
  return (
    <div className="conversation-bar">
      <div className="glass" ref={pane}>
        <button
          type="button"
          className="quiet"
          disabled={current.turns.length === 0}
          onClick={startNew}
        >
          <Plus aria-hidden />
          <span>
            New<span className="wide-only"> conversation</span>
          </span>
        </button>
        <Menu icon={<History aria-hidden />} label="Conversations">
          {(close) => <PastConversations close={close} />}
        </Menu>
        {hasAnswer && (
          <Menu icon={<Download aria-hidden />} label="Export">
            {(close) => <ExportList close={close} />}
          </Menu>
        )}
      </div>
    </div>
  );
}
