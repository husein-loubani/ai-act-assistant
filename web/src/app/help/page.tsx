import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Help" };

const MCP = `{
  "mcpServers": {
    "ai-act": { "command": "ai-act-mcp" }
  }
}`;

export default function Page() {
  return (
    <div className="document">
      <h1>Help</h1>

      <h2>Ask a good question</h2>
      <p>
        Say what your system does, who uses it and whether you built or bought it. &ldquo;We bought
        a tool that ranks job applicants. What must we do?&rdquo; gets a better answer than
        &ldquo;Is my AI allowed?&rdquo; If you have several questions about the same system, choose{" "}
        <strong>Describe your system</strong> below the question field once, and every answer in
        the conversation uses it.
      </p>

      <p>
        You can also say it. Choose <strong>Dictate</strong>, ask, and choose Stop. Your words
        appear in the question field in the language you spoke, and nothing is sent before you
        choose Ask.
      </p>
      <p>
        Choose <strong>Talk</strong> for a conversation without your hands. Pause when your
        question is complete. It is shown for four seconds, so you can add to it or edit it, and
        then it is sent. The answer is read aloud. Talk while it is read, and it stops and listens
        to you. Headphones help when the room is loud. After a minute of silence the microphone
        closes.
      </p>

      <h2>Read an answer</h2>
      <p>
        The names in an answer, such as Art. 50(1), are buttons. They open the source beside the
        answer with the cited lines marked in yellow. A filled name is the law. An outlined name is
        a Commission guideline, which explains the law without being binding, and one of them is
        still a draft.
      </p>
      <p>
        After each answer the app compares its sources with the text. When a source does not exist,
        a quote differs from the text or an article was named without being read, a warning says so
        below the answer.
      </p>
      <p>
        <strong>Read aloud</strong> below an answer reads it with a voice of your device, without
        the source names.
      </p>
      <p>
        Risk classes, dates, fines and duties appear on a card of their own. Code works them out
        from the rules of the law, so a language model never does the arithmetic.
      </p>

      <h2>What it knows</h2>
      <p>
        The AI Act in the text of 27 July 2026, with the changes of Regulation (EU) 2026/1744, and
        five Commission guidelines. It does not know the recitals, national laws, court decisions,
        or other EU laws such as the GDPR. The top of the page says when a newer text of the law
        has been published.
      </p>

      <h2>What happens to your text</h2>
      <p>
        Your question goes to language models through OpenRouter. None of the providers may train
        on it. The guard, the search and the replacement model run only at providers that delete it
        as soon as they have answered. Claude, which writes the answers, runs at Anthropic, which
        may keep a request for a limited time to find abuse; whoever runs this server can switch
        that off, at another price. Email addresses, phone numbers with a country code, bank account and
        card numbers are replaced before that. Names are not, so leave them out. The server keeps a
        conversation in its memory for up to six hours and never writes it to a disk. Your browser
        keeps it until you close the tab, unless you choose to keep it on your device. A recording
        goes to the server of this app only. It becomes text there and is not kept.
      </p>
      <p>
        There is one exception, and you decide on it each time. After{" "}
        <strong>Not helpful</strong> you can choose <strong>Keep this answer</strong>. The server
        then stores that question, your description, the answer and your note, so the mistake can
        be studied. You find them under <Link href="/kept">Kept answers</Link> and can delete them
        there.
      </p>

      <h2>Use the tools in another program</h2>
      <p>
        The six tools behind the assistant are also an MCP server, so Claude Desktop, VS Code and
        other programs can use them. Add this to the settings of the program:
      </p>
      {/* Focusable, so the keyboard can scroll it on a narrow screen. */}
      <pre tabIndex={0}>
        <code>{MCP}</code>
      </pre>

      <h2>What it is not</h2>
      <p>
        A lawyer. It can misread your situation or the law. Before you decide anything that
        matters, <Link href="/law/ai_act/art_1">read the provision yourself</Link> and ask someone
        who is qualified.
      </p>
    </div>
  );
}
