import { afterEach, expect, test, vi } from "vitest";
import { languageOf, NO_VOICE, speak, spokenParts, stopSpeaking } from "./voice";

afterEach(() => vi.unstubAllGlobals());

/** A device with these voices; `end` decides how a line ends. */
function device(voices: { lang: string; localService: boolean }[], end = "onend") {
  const said: string[] = [];
  vi.stubGlobal("SpeechSynthesisUtterance", class {
    voice = undefined;
    lang = "";
    onend = () => {};
    onerror = () => {};
    constructor(readonly text: string) {}
  });
  vi.stubGlobal("speechSynthesis", {
    getVoices: () => voices,
    cancel: vi.fn(),
    speak: (speech: { text: string; onend: () => void; onerror: () => void }) => {
      said.push(speech.text);
      speech[end as "onend" | "onerror"]();
    },
  });
  return said;
}

test("source numbers and Markdown are not read aloud", () => {
  expect(spokenParts("**Yes** [1][2].\n\n- Keep the logs [3].\n1. Tell people.")).toEqual([
    "Yes.",
    "Keep the logs.",
    "Tell people.",
  ]);
});

test.each([
  ["The rules apply to you and to the bank.", "en"],
  ["Les règles pour ces systèmes, et vous.", "fr"],
  ["Das ist nicht für die Bank.", "de"],
  ["Los proveedores deben informar para que las personas sepan.", "es"],
  ["نعم، ينطبق القانون", "ar"],
])("%s is read as %s", (text, language) => {
  expect(languageOf(text)).toBe(language);
});

test("an answer is read line by line with a voice of the device", async () => {
  const said = device([
    { lang: "en-US", localService: false },
    { lang: "en-GB", localService: true },
  ]);

  await speak("The answer is yes [1].\n- Tell the people.");

  expect(said).toEqual(["The answer is yes.", "Tell the people."]);
});

test("a text is not sent to a voice on the network", async () => {
  const said = device([{ lang: "en-US", localService: false }]);

  await expect(speak("The answer is yes.")).rejects.toThrow(NO_VOICE);
  expect(said).toEqual([]);
});

test("stopping ends the reading and not only the line", async () => {
  const said = device([{ lang: "en-US", localService: true }], "onerror");

  await speak("The first line.\nThe second line.");
  stopSpeaking();

  expect(said).toEqual(["The first line."]);
});
