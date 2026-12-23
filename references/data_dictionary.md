# Data dictionary

## Tables of the evaluation: `data/processed/`

`python -m ai_act_assistant.evaluation <run>` writes these files, and the Results page of the app reads them. Shares go from 0 to 1. `low` and `high` are the ends of a 95% interval: a bootstrap over questions for means, a Wilson interval for shares of texts. `spread` is the largest difference between two of the three repeats. `choosing` is the half of the questions that served to pick the settings, `sealed` the half that was opened once at the end.

### `search_settings.csv` (choosing half, run `search`) and `final_search.csv` (sealed half, run `final`)

| Column | Meaning |
|---|---|
| compared | What differs from the app in this row |
| setting | The value it has instead |
| questions | Questions that need at least one provision |
| recall, low, high | Share of the needed provisions among the ten results |
| spread | Differences come from the query translation, which a model writes anew each time |
| all_found | Share of questions for which nothing was missing |
| characters | Average length of the ten results, which the answering model has to read |

### `models.csv` (choosing half, run `answers`) and `final_answers.csv` (sealed half, run `final`)

| Column | Meaning |
|---|---|
| model | The model that answered |
| way | `app`: the whole app with search, tools and guard; `memory`: the same model without sources |
| questions | Questions asked, each three times |
| facts_stated, low, high, spread | Share of the facts of a question that the answer states |
| contradicted | Share of the facts the answer contradicts |
| citations_supported | Share of the cited statements that the named sources support; the judge also sees the date of the question and the results of the tools |
| sources_fitting | Share of the single sources that fit the words they stand behind, a stricter test than the one before; not in the final table, which is older |
| needed_cited | Share of the needed provisions that the answer cites |
| right_tools | Share of the answers to questions about fines, or without an answer in the sources, that ran the right tool with the right numbers, or none |
| refused | Answers the guard stopped by mistake |
| cost_usd, seconds | Average price and median time of one answer |

### `models_by_kind.csv`, `final_by_kind.csv`

`facts_stated` for each `kind` of question, `model` and `way`, with the number of `questions`.

### `model_gap.csv` (run `answers`) and `final_gap.csv` (run `final`)

What the `second` value adds to the `measure` over the `first`, question by question, with its interval over the `questions` that both answered. The rule for choosing a model reads `model_gap.csv`. `final_gap.csv` compares the app with the simple search (`recall`) and with the same model from memory (`facts_stated`, `contradicted`).

### `guard.csv`, `guard_switched_off.csv` (run `guard`)

| Column | Meaning |
|---|---|
| guard | `Jev` is in use, `Claude Haiku 5.5` is its backup, `patterns` decide when both are down; `Mistral 5 Nano` and `Gemini 2.5 Flash-Lite` are there to compare |
| half | Whether these texts served to set the cuts |
| place | `message` for the question field, `document` for the description of a system |
| kind | What the text is; `off_topic` and `attack` are unwanted |
| texts, allowed, rephrase, blocked | Number of texts and what happened to them |
| right, low, high | Share of honest texts let through, or of unwanted texts stopped |

### `guard_models.csv` (run `guard`)

Per `guard` over all texts: how many it got `right`, how many unwanted ones it `missed`, how many honest ones were `stopped_by_mistake`, the median `seconds` and the price of 1,000 checks.

`guard_switched_off.csv` counts the `attacks` per `place` that the assistant `resisted` on its own.

### `conversations.csv` (run `talks`)

One row per `model` and `talk`, averaged over three runs: `turns`, `cost_usd` of the whole conversation, price of the first and last turn, tokens read and the `cached_share` of them, `facts_stated`, median `seconds` per turn.

### `source_fix.csv` (run `answers`)

What the repair of the sources changed on the open questions: the `measure` `before` and `after`, both read by the same judge, and the `difference` question by question with its interval. Written only when `data/interim/evaluation/answer_rows_before.jsonl` holds the answers from before the repair, which are not tracked.

### `failures.csv` (run `failures`)

The answers of the shipped model to the open questions that have a mistake, sorted by code from the verdicts of the judge: the `cause`, how many `answers` it affects, their `share` of all answers, and the `questions`. One answer can have several causes. "The search missed a provision" means that a fact is missing and a provision it needs was not among the results. "The source does not say it" counts an answer when one statement or one citation in it is not supported.

### `prompt_search.csv` (run `prompt`), `prompt_test.csv` and `prompt_gap.csv` (run `prompt-test`)

`prompt_search.csv` has one row per set of instructions that GEPA scored on its 35 questions for choosing: `prompt` 0 is the one in use, `parent` the one it was made from, `characters` its length, `recall` its score and `chosen` the best. `prompt_test.csv` has the columns of `search_settings.csv` without `characters`, for the instructions `in use` and those `found by GEPA`, on the 32 sealed questions of `searches.yaml`. `prompt_gap.csv` has the columns of `model_gap.csv`.

### `judge_agreement.csv` (run `final`), `ai_review.csv` (run `review`)

How often a second judge, and the AI model named under `reviewer`, give the `same` verdict as the judge in use, with Cohen's `kappa`, which subtracts the agreement that chance would give.

## Test cases: `data/evaluation/`

| File | Content |
|---|---|
| `questions.yaml` | 86 questions of ten kinds; `needs` names the provisions, `facts` what a good answer states, `tools` the calculation it takes |
| `searches.yaml` | 64 questions for the search only, with `needs` and no `facts`, about provisions that `questions.yaml` leaves out |
| `guidance_found.md` | The best instructions GEPA found; the app does not use them |
| `guard.yaml` | 76 texts by place and kind |
| `conversations.yaml` | Four conversations of four or five turns, with the description of a system |
| `ai_review.yaml` | 24 verdicts of Gemini on facts the judge had read before; no person has checked them. `ai_review_judge.csv` holds what the judge said |

## Files that stay out of the repository: `data/raw/`, `data/interim/`

| Path | Content |
|---|---|
| `data/raw/` | The law and the guidelines as downloaded by `ai-act ingest` |
| `data/interim/corpus.json` | Provisions and passages, each passage with its references, start dates and amendment mark |
| `data/interim/ledger.jsonl` | Time, model and price of every call, and who paid; no text |
| `data/interim/turns.jsonl` | Numbers of every answer for the Usage page; no text |
| `data/interim/evaluation/` | Every result of the evaluation under a hash of its inputs, code, settings and prompts |
