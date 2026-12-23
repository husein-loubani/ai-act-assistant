/**
 * Conversations stay in this browser. They last as long as the tab, unless the user asks to
 * keep them on the device.
 */

import type { Conversation } from "./chat";

const KEY = "ai-act-conversations";
const KEEP = "ai-act-keep";
const LIMIT = 30;

export interface Saved {
  conversations: Conversation[];
  active: string;
  draft: string;
}

export function keepsOnDevice(): boolean {
  return localStorage.getItem(KEEP) === "yes";
}

export function load(): Saved | null {
  try {
    const text = sessionStorage.getItem(KEY) ?? localStorage.getItem(KEY);
    return text ? (JSON.parse(text) as Saved) : null;
  } catch {
    return null;
  }
}

export function save(saved: Saved): void {
  const onScreen = (item: Conversation) => Number(item.id === saved.active);
  const newest = [...saved.conversations]
    .sort((a, b) => onScreen(b) - onScreen(a) || b.updated - a.updated)
    .slice(0, LIMIT);
  // Browsers give a page about 5 MB. When that is full, the oldest conversations go first,
  // so the one on the screen survives a reload.
  for (let count = newest.length; count > 0; count = Math.floor(count / 2)) {
    const text = JSON.stringify({ ...saved, conversations: newest.slice(0, count) });
    try {
      sessionStorage.setItem(KEY, text);
      if (keepsOnDevice()) localStorage.setItem(KEY, text);
      return;
    } catch {
      // Full or blocked: try fewer. The page itself still holds everything.
    }
  }
}

export function setKeepsOnDevice(keep: boolean): void {
  if (keep) {
    localStorage.setItem(KEEP, "yes");
    const text = sessionStorage.getItem(KEY);
    if (text) localStorage.setItem(KEY, text);
  } else {
    localStorage.removeItem(KEEP);
    localStorage.removeItem(KEY);
  }
}
