"use client";

import { ChevronDown } from "lucide-react";
import { referenceLabel, splitReference } from "@/lib/citations";
import type { ToolUse } from "@/lib/types";
import type { Target } from "./Reader";

/** Tools that only fetch text; what they found is listed with the sources. */
const READING = ["search_law", "read_provision"];
/** A short result is shown at once; a long one would push the sources out of sight. */
const SHOWN_AT_ONCE = 4;

export function ToolCard({ tool, onRead }: { tool: ToolUse; onRead: (target: Target) => void }) {
  if (tool.error || READING.includes(tool.name)) return null;
  if (!tool.result) {
    return (
      <p className="tool-running" role="status">
        {tool.title}
      </p>
    );
  }
  const { title, summary, facts, questions } = tool.result;
  return (
    <details className="tool" open={facts.length <= SHOWN_AT_ONCE}>
      <summary>
        <h3>{title}</h3>
        <p>{summary}</p>
        <ChevronDown aria-hidden />
      </summary>
      <dl>
        {facts.map((fact, index) => (
          <div key={index}>
            <dt>{fact.label}</dt>
            <dd>
              {fact.value}
              {fact.references.map((reference) => (
                <button
                  key={reference}
                  type="button"
                  className="cite"
                  onClick={() => onRead({ ...splitReference(reference), refs: [reference] })}
                >
                  {referenceLabel(reference)}
                </button>
              ))}
            </dd>
          </div>
        ))}
      </dl>
      {questions.length > 0 && (
        <div className="open-questions">
          <p>To be sure, the assistant needs to know:</p>
          <ul>
            {questions.map((question) => (
              <li key={question}>{question}</li>
            ))}
          </ul>
        </div>
      )}
      <p className="by-code">Worked out by code from the rules of the law, not by the language model.</p>
    </details>
  );
}
