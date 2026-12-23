import { expect, test, vi } from "vitest";
import {
  createTurnDetector,
  DEVICE,
  LONGEST_QUESTION_MS,
  NO_MICROPHONE,
  NOBODY_THERE,
  type Phase,
  Talk,
} from "./talk";

const QUIET = 0.005;
const VOICE = 0.2;

/** A conversation with a scripted room: `play` lets a loudness last for some milliseconds. */
async function room(...heard: (string | Error)[]) {
  let now = 0;
  let onLevel: (level: number, now: number) => void = () => {};
  let endReading: () => void = () => {};
  const phases: Phase[] = [];
  const asked: string[] = [];
  const shown: string[] = [];
  const ended: (string | undefined)[] = [];
  const notices: string[] = [];
  const device = {
    openMicrophone: vi.fn(async () => ({}) as MediaStream),
    closeMicrophone: vi.fn(),
    recordFrom: vi.fn(() => ({ stop: async () => new Blob() })),
    watchLevel: (_: MediaStream, callback: typeof onLevel) => {
      onLevel = callback;
      return () => (onLevel = () => {});
    },
    transcribe: vi.fn<typeof DEVICE.transcribe>(async () => {
      const next = heard.shift() ?? "";
      if (next instanceof Error) throw next;
      return next;
    }),
    speak: vi.fn(() => new Promise<void>((resolve) => (endReading = resolve))),
    stopSpeaking: vi.fn(() => endReading()),
  } satisfies typeof DEVICE;
  const talk = new Talk(
    {
      onPhase: (phase) => phases.push(phase),
      onHeard: (text) => shown.push(text),
      onAsk: (text) => asked.push(text),
      onLevel: () => {},
      onNotice: (text) => notices.push(text),
      onEnd: (problem) => ended.push(problem),
    },
    device,
  );
  const settle = () => new Promise((resolve) => setTimeout(resolve));
  const play = async (level: number, ms: number) => {
    for (const end = now + ms; now < end; now += 50) onLevel(level, now);
    await settle();
  };
  await talk.start();
  return { talk, device, play, settle, phases, asked, shown, ended, notices, read: () => endReading() };
}

test("a question is heard, shown, sent, answered aloud, and the next one can follow", async () => {
  const { talk, play, settle, phases, asked, shown, device, read } = await room("Must my bot say so?");
  await play(QUIET, 500);
  await play(VOICE, 2000);
  await play(QUIET, 2500);

  expect(shown).toEqual(["Must my bot say so?"]);
  expect(asked).toEqual([]);
  await play(QUIET, 5000);
  expect(asked).toEqual(["Must my bot say so?"]);

  void talk.answered("Yes [1].");
  expect(device.speak).toHaveBeenCalledWith("Yes [1].");
  read();
  await settle();
  expect(phases).toEqual([
    "listening",
    "hearing",
    "writing",
    "confirming",
    "answering",
    "reading",
    "listening",
  ]);
});

test("talking stops the reading at once and starts the next question", async () => {
  const { talk, play, phases, device } = await room("First?", "And the fine?");
  await play(VOICE, 1000);
  await play(QUIET, 2500);
  talk.send();
  void talk.answered("A long answer.");
  device.stopSpeaking.mockClear();
  await play(VOICE, 600);

  expect(device.stopSpeaking).toHaveBeenCalled();
  expect(phases.at(-1)).toBe("hearing");
});

test("an interruption is heard from its first word, without the voice of the app", async () => {
  const { talk, play, device } = await room("First?", "And the fine?");
  await play(VOICE, 1000);
  await play(QUIET, 2500);
  talk.send();
  void talk.answered("A long answer.");
  await play(QUIET, 10_000);
  await play(VOICE, 2000);
  await play(QUIET, 2500);

  // The voice began at second 10 of the recording and was noticed 0.4 seconds later.
  expect(device.transcribe.mock.calls[1]![1]).toBeCloseTo(9.4, 1);
});

test("the quiet echo of the own voice does not interrupt the reading", async () => {
  const { talk, play, phases } = await room("First?");
  await play(VOICE, 1000);
  await play(QUIET, 2500);
  talk.send();
  void talk.answered("A long answer.");
  await play(0.04, 3000);

  expect(phases.at(-1)).toBe("reading");
});

test("who goes on talking before the question is sent adds to it", async () => {
  const { play, asked } = await room("We are a bank.", "Is our score high-risk?");
  await play(VOICE, 1000);
  await play(QUIET, 2500);
  await play(VOICE, 1000);
  await play(QUIET, 2500);
  await play(QUIET, 5000);

  expect(asked).toEqual(["We are a bank. Is our score high-risk?"]);
});

test("words said while the last ones are written down are not lost", async () => {
  const { play, asked, device } = await room();
  let finish: (text: string) => void = () => {};
  device.transcribe.mockImplementationOnce(() => new Promise((resolve) => (finish = resolve)));
  device.transcribe.mockImplementationOnce(async () => "Is our score high-risk?");
  await play(VOICE, 1000);
  await play(QUIET, 2500);
  await play(VOICE, 500);
  finish("We are a bank.");
  await play(VOICE, 1000);
  await play(VOICE, 1000);
  await play(QUIET, 2500);
  await play(QUIET, 5000);

  expect(asked).toEqual(["We are a bank. Is our score high-risk?"]);
});

test("a noise without words is not a question", async () => {
  const { play, asked, phases } = await room("");
  await play(VOICE, 500);
  await play(QUIET, 8000);

  expect(asked).toEqual([]);
  expect(phases.at(-1)).toBe("listening");
});

test("somebody who never stops is asked to confirm in the end", async () => {
  const { play, shown } = await room("A very long story.");
  await play(VOICE, LONGEST_QUESTION_MS + 1000);

  expect(shown).toEqual(["A very long story."]);
});

test("an empty room closes the microphone", async () => {
  const { play, ended, device } = await room();
  await play(QUIET, 61_000);

  expect(ended).toEqual([NOBODY_THERE]);
  expect(device.closeMicrophone).toHaveBeenCalledOnce();
});

test("a failed transcription ends the conversation with its reason", async () => {
  const { play, ended, device } = await room(new Error("Try again or type."));
  await play(VOICE, 1000);
  await play(QUIET, 2500);

  expect(ended).toEqual(["Try again or type."]);
  expect(device.closeMicrophone).toHaveBeenCalledOnce();
});

test("an answer that arrives after the end is not read", async () => {
  const { talk, play, device, ended } = await room("First?");
  await play(VOICE, 1000);
  await play(QUIET, 2500);
  talk.send();
  talk.end();
  await talk.answered("Too late.");

  expect(device.speak).not.toHaveBeenCalled();
  expect(ended).toEqual([undefined]);
});

test("without a microphone the conversation says so", async () => {
  const ended: (string | undefined)[] = [];
  const nothing = () => {};
  const talk = new Talk(
    {
      onPhase: nothing,
      onHeard: nothing,
      onAsk: nothing,
      onLevel: nothing,
      onNotice: nothing,
      onEnd: (problem) => ended.push(problem),
    },
    { ...DEVICE, stopSpeaking: nothing, openMicrophone: () => Promise.reject(new Error("no")) },
  );
  await talk.start();

  expect(ended).toEqual([NO_MICROPHONE]);
});

test("a pause to think does not end the turn, a real one does", () => {
  const detect = createTurnDetector();
  const events: string[] = [];
  let now = 0;
  const play = (level: number, ms: number) => {
    for (const end = now + ms; now < end; now += 50) {
      const event = detect(level, now);
      if (event) events.push(event);
    }
  };
  play(QUIET, 1000);
  play(VOICE, 2000);
  play(QUIET, 1200);
  play(VOICE, 1000);
  expect(events).toEqual(["start"]);
  play(QUIET, 2500);
  expect(events).toEqual(["start", "end"]);
});
