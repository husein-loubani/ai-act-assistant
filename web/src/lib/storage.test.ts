import { afterEach, expect, test, vi } from "vitest";
import { newConversation } from "./chat";
import { load, save } from "./storage";

afterEach(() => {
  vi.restoreAllMocks();
  sessionStorage.clear();
});

test("when the storage is full, the open and the newest conversations are kept", () => {
  const conversations = [1, 2, 3, 4].map((updated) => newConversation(updated));
  const real = Storage.prototype.setItem;
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(function (this: Storage, key, value) {
    if (JSON.parse(value).conversations.length > 2) throw new DOMException("QuotaExceededError");
    real.call(this, key, value);
  });

  save({ conversations, active: conversations[0]!.id, draft: "" });

  expect(load()!.conversations.map((item) => item.updated)).toEqual([1, 4]);
});

test("a blocked storage does not stop the page", () => {
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new DOMException("SecurityError");
  });
  const talk = newConversation();

  expect(() => save({ conversations: [talk], active: talk.id, draft: "" })).not.toThrow();
});
