/** Speaking and listening. A recording goes to our own server, and answers are read on the device. */

export const canRecord = () =>
  typeof window !== "undefined" &&
  !!navigator.mediaDevices?.getUserMedia &&
  "MediaRecorder" in window;
export const canSpeak = () => typeof window !== "undefined" && "speechSynthesis" in window;

export interface Recording {
  /** Ends the recording and returns the sound. */
  stop: () => Promise<Blob>;
}

export const openMicrophone = () =>
  // Echo cancellation keeps the voice of the app out of the recording.
  navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true },
  });

export const closeMicrophone = (microphone: MediaStream) =>
  microphone.getTracks().forEach((track) => track.stop());

export async function record(): Promise<Recording> {
  const microphone = await openMicrophone();
  const recording = recordFrom(microphone);
  return {
    stop: () => {
      const sound = recording.stop();
      closeMicrophone(microphone);
      return sound;
    },
  };
}

/** Records from a microphone that stays open afterwards. */
export function recordFrom(microphone: MediaStream): Recording {
  const recorder = new MediaRecorder(microphone);
  const parts: Blob[] = [];
  recorder.ondataavailable = (event) => parts.push(event.data);
  recorder.start();
  return {
    stop: () =>
      new Promise((resolve) => {
        const finish = () => resolve(new Blob(parts, { type: recorder.mimeType }));
        if (recorder.state === "inactive") return finish();
        recorder.onstop = finish;
        recorder.stop();
      }),
  };
}

/** What is said aloud: the answer without source numbers and Markdown, one piece per line. */
export function spokenParts(markdown: string): string[] {
  return markdown
    .replace(/\s*\[\d+\]/g, "")
    .replace(/[*_`#>]/g, "")
    .split("\n")
    .map((line) => line.replace(/^\s*(?:-|\d+\.)\s+/, "").trim())
    .filter(Boolean);
}

const COMMON_WORDS: Record<string, string[]> = {
  en: ["the", "and", "is", "for", "that", "you", "of", "to"],
  fr: ["le", "les", "des", "est", "pour", "vous", "une", "et"],
  de: ["der", "die", "und", "ist", "für", "das", "nicht", "sie"],
  es: ["el", "los", "que", "para", "es", "una", "las", "y"],
  it: ["il", "che", "per", "di", "una", "è", "sono", "e"],
};

/** The language to read a text in: by script, else by its most common small words. */
export function languageOf(text: string): string {
  if (/\p{Script=Arabic}/u.test(text)) return "ar";
  const words = text.toLowerCase().match(/\p{L}+/gu) ?? [];
  const score = (language: string) =>
    words.filter((word) => COMMON_WORDS[language]!.includes(word)).length;
  return Object.keys(COMMON_WORDS).reduce((best, language) =>
    score(language) > score(best) ? language : best,
  );
}

/** Some browsers list their voices only a moment after they are asked for the first time. */
function voices(): Promise<SpeechSynthesisVoice[]> {
  const found = speechSynthesis.getVoices();
  if (found.length) return Promise.resolve(found);
  return new Promise((resolve) => {
    const answer = () => resolve(speechSynthesis.getVoices());
    speechSynthesis.addEventListener("voiceschanged", answer, { once: true });
    setTimeout(answer, 1000);
  });
}

export const NO_VOICE = "This device has no voice for the language of the answer.";

/** Reads a text aloud with a voice of the device. Ends when all is read or `stopSpeaking` ran. */
export async function speak(markdown: string): Promise<void> {
  stopSpeaking();
  const language = languageOf(markdown);
  // A voice that is not local would send the answer to a speech service.
  const voice = (await voices()).find(
    (item) => item.localService && item.lang.toLowerCase().startsWith(language),
  );
  if (!voice) throw new Error(NO_VOICE);
  // One line at a time, because some browsers fall silent in the middle of a long text.
  for (const part of spokenParts(markdown)) {
    const finished = await new Promise<boolean>((resolve) => {
      const speech = new SpeechSynthesisUtterance(part);
      speech.voice = voice;
      speech.lang = voice.lang;
      speech.onend = () => resolve(true);
      speech.onerror = () => resolve(false);
      speechSynthesis.speak(speech);
    });
    if (!finished) return;
  }
}

export function stopSpeaking(): void {
  if (canSpeak()) speechSynthesis.cancel();
}

/** Calls back with the loudness of the microphone, about 20 times a second. */
export function watchLevel(
  microphone: MediaStream,
  onLevel: (level: number, now: number) => void,
): () => void {
  const context = new AudioContext();
  const analyser = context.createAnalyser();
  analyser.fftSize = 1024;
  context.createMediaStreamSource(microphone).connect(analyser);
  const samples = new Float32Array(analyser.fftSize);
  const timer = setInterval(() => {
    analyser.getFloatTimeDomainData(samples);
    const power = samples.reduce((sum, value) => sum + value * value, 0) / samples.length;
    onLevel(Math.sqrt(power), performance.now());
  }, 50);
  return () => {
    clearInterval(timer);
    void context.close();
  };
}
