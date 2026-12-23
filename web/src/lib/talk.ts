/**
 * A spoken conversation: listen, write down, ask, read the answer aloud, listen again.
 *
 * Both sides are heard at any time. Talking while the answer is read stops the reading and
 * starts the next question. What was heard is shown for a moment before it is sent, because a
 * wrong word would cost an answer to a question nobody asked. No React in here.
 */

import { transcribe } from "./api";
import {
  closeMicrophone,
  openMicrophone,
  recordFrom,
  speak,
  stopSpeaking,
  watchLevel,
  type Recording,
} from "./voice";

export type Phase =
  | "connecting"
  | "listening"
  | "hearing"
  | "writing"
  | "confirming"
  | "answering"
  | "reading";

export const SEND_AFTER_MS = 4000;
/** Nobody wants a microphone that stays open in an empty room. */
export const NOBODY_THERE_MS = 60_000;
export const LONGEST_QUESTION_MS = 90_000;
export const NO_MICROPHONE = "The microphone is not available. Allow it in the browser, or type.";
export const NOBODY_THERE = "The conversation ended, because nothing was said for a minute.";

const SILENCE_ENDS_MS = 1800;
const SPEECH_STARTS_MS = 200;
/** While the app itself speaks, a voice has to be louder and last longer to interrupt it. */
const INTERRUPTS_MS = 400;
const INTERRUPTS_FACTOR = 3;
const MIN_LEVEL = 0.02;
/** A voice is noticed a little after it began, so the question starts this much earlier. */
const LEAD_S = 1;

/** Tells from the loudness of the microphone when someone starts and stops talking. */
export function createTurnDetector() {
  let floor = MIN_LEVEL / 2;
  let talking = false;
  let since: number | null = null;
  return (level: number, now: number, appSpeaks = false): "start" | "end" | null => {
    const limit = Math.max(MIN_LEVEL, floor * 3) * (appSpeaks ? INTERRUPTS_FACTOR : 1);
    const loud = level > limit;
    // Follow the noise of the room slowly, and only while nobody talks.
    if (!talking && !loud && !appSpeaks) floor = floor * 0.95 + level * 0.05;
    if (loud === talking) {
      since = null;
      return null;
    }
    since ??= now;
    const needed = talking ? SILENCE_ENDS_MS : appSpeaks ? INTERRUPTS_MS : SPEECH_STARTS_MS;
    if (now - since < needed) return null;
    talking = loud;
    since = null;
    return loud ? "start" : "end";
  };
}

export interface TalkEvents {
  onPhase: (phase: Phase) => void;
  /** The question so far, before it is sent. */
  onHeard: (text: string) => void;
  onAsk: (text: string) => void;
  onLevel: (level: number) => void;
  /** Something did not work, and the conversation goes on. */
  onNotice: (message: string) => void;
  /** The conversation is over; `problem` says why when nobody ended it. */
  onEnd: (problem?: string) => void;
}

/** What the conversation needs from the browser and the server; the tests put in their own. */
export const DEVICE = {
  openMicrophone,
  closeMicrophone,
  recordFrom,
  watchLevel,
  transcribe,
  speak,
  stopSpeaking,
};

export class Talk {
  private phase: Phase = "connecting";
  private over = false;
  private microphone?: MediaStream;
  private recording?: Recording;
  private stopWatching = () => {};
  private readonly detect = createTurnDetector();
  private question = "";
  private talking = false;
  /** When the current phase, and its recording, began; null until its first loudness arrives. */
  private since: number | null = null;
  /** The second of the recording at which the question begins. */
  private from = 0;

  constructor(
    private readonly on: TalkEvents,
    private readonly device: typeof DEVICE = DEVICE,
  ) {}

  async start(): Promise<void> {
    try {
      this.microphone = await this.device.openMicrophone();
    } catch {
      return this.end(NO_MICROPHONE);
    }
    // Left while the browser was still asking for permission.
    if (this.over) return this.device.closeMicrophone(this.microphone);
    this.stopWatching = this.device.watchLevel(this.microphone, (level, now) =>
      this.hear(level, now),
    );
    this.wait("listening");
  }

  /** The answer has arrived: read it, then listen for the next question. */
  async answered(text: string): Promise<void> {
    if (this.over || !this.is("answering")) return;
    this.wait("reading");
    try {
      await this.device.speak(text);
    } catch (error) {
      if (!this.over) this.on.onNotice((error as Error).message);
    }
    // Somebody interrupted, or the conversation is over.
    if (this.over || !this.is("reading")) return;
    this.wait("listening");
  }

  stopReading(): void {
    this.device.stopSpeaking();
  }

  send(): void {
    if (this.over || !this.is("confirming")) return;
    const question = this.question;
    this.question = "";
    this.go("answering");
    this.on.onAsk(question);
  }

  end(problem?: string): void {
    if (this.over) return;
    this.over = true;
    this.stopWatching();
    this.device.stopSpeaking();
    void this.recording?.stop();
    if (this.microphone) this.device.closeMicrophone(this.microphone);
    this.on.onEnd(problem);
  }

  private is(...phases: Phase[]): boolean {
    return phases.includes(this.phase);
  }

  private go(phase: Phase): void {
    this.phase = phase;
    this.since = null;
    this.on.onPhase(phase);
  }

  /** Waits for a voice, and records already, because a voice is noticed only after a moment. */
  private wait(phase: "listening" | "confirming" | "reading"): void {
    void this.recording?.stop();
    this.recording = this.device.recordFrom(this.microphone!);
    this.go(phase);
  }

  private hear(level: number, now: number): void {
    if (this.over) return;
    this.since ??= now;
    this.on.onLevel(level);
    const change = this.detect(level, now, this.is("reading"));
    if (change) this.talking = change === "start";
    const lasted = now - this.since;
    // Not only at the moment a voice begins: it may have begun while the last words were
    // still being written down.
    if (this.talking && this.is("listening", "confirming", "reading")) {
      this.from = Math.max(0, lasted / 1000 - LEAD_S);
      this.go("hearing");
      // After the phase changed, so the reading that ends here does not start to listen.
      this.device.stopSpeaking();
    } else if (this.is("hearing") && (!this.talking || lasted > LONGEST_QUESTION_MS)) {
      this.talking = false;
      void this.write();
    } else if (this.is("confirming") && lasted > SEND_AFTER_MS) {
      this.send();
    } else if (this.is("listening") && lasted > NOBODY_THERE_MS) {
      this.end(NOBODY_THERE);
    }
  }

  private async write(): Promise<void> {
    this.go("writing");
    try {
      const sound = await this.recording!.stop();
      this.recording = undefined;
      const text = (await this.device.transcribe(sound, this.from)).trim();
      if (this.over) return;
      // Someone who goes on talking before the question is sent adds to it.
      this.question = [this.question, text].filter(Boolean).join(" ");
    } catch (error) {
      if (!this.over) this.end((error as Error).message);
      return;
    }
    if (!this.question) return this.wait("listening");
    this.on.onHeard(this.question);
    this.wait("confirming");
  }
}
