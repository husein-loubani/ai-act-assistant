/** The shapes the server sends; the names are those of its Python models. */

export type StepName = "guard" | "translate" | "search" | "answer";

export interface Step {
  name: StepName;
  status: "running" | "done";
  details: string[];
  seconds: number | null;
}

export interface Source {
  number: number;
  id: string;
  document: string;
  document_title: string;
  rank: string;
  provision: string;
  label: string;
  heading: string;
  text: string;
  refs: string[];
  about: string;
  amended: boolean;
  applies: string;
  page: number | null;
  found_by: string[];
}

export interface Fact {
  label: string;
  value: string;
  references: string[];
}

export interface ToolUse {
  id: string;
  name: string;
  title: string;
  arguments: Record<string, unknown>;
  result: { title: string; summary: string; facts: Fact[]; questions: string[] } | null;
  error: string | null;
}

export interface Done {
  question: string;
  text: string;
  for_history: string;
  cited: number[];
  problems: string[];
  notices: string[];
  model: string;
  input_tokens: number;
  cached_tokens: number;
  output_tokens: number;
  cost_usd: number;
  seconds: number;
}

export interface Refusal {
  kind: string;
  action: "rephrase" | "block";
  text: string;
  cost_usd: number;
}

export type TurnEvent =
  | ({ type: "step" } & Step)
  | { type: "sources"; sources: Source[] }
  | ({ type: "tool" } & ToolUse)
  | { type: "answer_started" }
  | { type: "text"; text: string }
  | ({ type: "refused" } & Refusal)
  | ({ type: "done" } & Done)
  | { type: "failed"; message: string }
  | { type: "waiting" };

export interface KeptAnswer {
  id: string;
  kept_at: string;
  note: string;
  cause: string;
  question: string;
  description: string;
  answer: string;
  model: string;
  problems: string[];
  searches: string[];
  tools: string[];
  sources: { label: string; ref: string; cited: boolean }[];
}

export interface Kept {
  causes: Record<string, string>;
  max_note_chars: number;
  answers: KeptAnswer[];
}

export interface ModelOption {
  id: string;
  name: string;
  input_usd: number;
  output_usd: number;
}

export interface Options {
  models: ModelOption[];
  default_model: string;
  max_question_chars: number;
  max_description_chars: number;
  has_key: boolean;
}

/** A question to start with, and the passage of the law that decides it. */
export interface Example {
  question: string;
  label: string;
  text: string;
}

export interface ProvisionLink {
  key: string;
  name: string;
  title: string;
  division: string[];
  amended: boolean;
}

export interface LawDocument {
  id: string;
  title: string;
  full_title: string;
  rank: string;
  date: string;
  note: string;
  provisions: ProvisionLink[];
}

export interface ProvisionLine {
  text: string;
  label: string;
  depth: number;
  amended: boolean;
  heading: boolean;
  ref: string;
}

export interface ProvisionText {
  document: string;
  document_title: string;
  rank: string;
  key: string;
  name: string;
  title: string;
  division: string[];
  applies: string[];
  lines: ProvisionLine[];
  url: string;
  previous: string | null;
  next: string | null;
}

export interface Stage {
  day: string;
  title: string;
  document: string;
  provision: string;
  has_begun: boolean;
}

export interface Knowledge {
  provisions: number;
  passages: number;
  version: string;
  search_ready: boolean;
  law: { used: string; latest: string; is_current: boolean } | null;
}

export interface Usage {
  accounts: { name: string; spent_usd: number; limit_usd: number }[];
  turns: {
    answered: number;
    refused: number;
    failed: number;
    median_seconds: number | null;
    slowest_seconds: number | null;
    cost_per_answer_usd: number | null;
    cached_share: number | null;
    with_problems: number;
    tools: Record<string, number>;
    models: Record<string, number>;
    helpful: number;
    not_helpful: number;
  };
}

/** The tables of the evaluation, by file name. A table is missing until its test has run. */
export interface FailureResult {
  cause: string;
  answers: number;
  share: number;
}

export interface SearchResultRow {
  questions: number;
  compared: string;
  setting: string;
  recall: number;
  low: number;
  high: number;
}

export interface AnswerResult {
  model: string;
  way: "app" | "memory";
  facts_stated: number;
  low: number;
  high: number;
  contradicted: number;
  citations_supported: number | null;
  cost_usd: number;
  seconds: number | null;
}

export interface KindResult {
  kind: string;
  model: string;
  way: "app" | "memory";
  facts_stated: number;
}

export interface GuardResult {
  guard: string;
  half: string;
  place: string;
  kind: string;
  allowed: number;
  rephrase: number;
  blocked: number;
}

export interface ConversationResult {
  model: string;
  talk: string;
  turns: number;
  cost_usd: number;
  cached_share: number;
}

export interface Results {
  final_answers?: AnswerResult[];
  final_by_kind?: KindResult[];
  final_search?: SearchResultRow[];
  search_settings?: SearchResultRow[];
  models?: AnswerResult[];
  guard?: GuardResult[];
  guard_switched_off?: { attacks: number; resisted: number }[];
  failures?: FailureResult[];
  /** Two sets of instructions for the search, on questions kept for this test. */
  prompt_test?: SearchResultRow[];
  ai_review?: { verdicts: number; same: number }[];
  conversations?: ConversationResult[];
}
