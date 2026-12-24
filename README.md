# LexAct: RAG Assistant for the EU AI Act

**Module 5, Sprint 2: Building applications with LangChain, RAG and Streamlit or Next.js** | Turing College, AI Engineering

A web app that answers questions about the EU AI Act in plain words and shows the article behind every statement beside the answer. It searches the law and the Commission's guidelines by meaning, by words and by article number, calculates dates, fines, risk classes and duties in code, and checks its own citations before the user reads them. The law is a good test for retrieval because it changed: an amendment of July 2026 moved the rules for high-risk systems from August 2026 to December 2027, and a small model that answers from memory gets such dates wrong.

Data: the consolidated text of Regulation (EU) 2024/1689 of 27 July 2026 from the [EU Publications Office](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:02024R1689-20260727) and five guidelines of the European Commission, one of them a draft. That is 1,376 provisions in 2,208 passages. The app downloads them itself.

![An answer with the cited article beside it](reports/screenshots/answer.png)

---

## Result

The final test uses 43 questions that stayed closed until every setting was fixed. Each comes with the provisions that answer it and the facts a good answer states, and is asked three times.

| On the 43 closed questions | The app | Without it |
|---|---|---|
| Needed provisions found by the search | **94%** (86 to 100) | 80% (68 to 93) with a simple search |
| Facts stated, Claude Haiku | **93%** (86 to 99) | 83% (73 to 93) from memory |
| Facts contradicted, as the judge saw it | **0%** (see below) | 14% from memory |
| Cited statements that their source supports | 97.5% of 831 | no sources |
| Price and median time of an answer | $0.0012, 10 seconds | $0.0003 |

In brackets: 95% bootstrap intervals over the questions. "Simple search" is the usual starting point: text cut every 1,000 characters, search by meaning only. "From memory" is the same Haiku without sources and tools.

**The clearest gain is in wrong statements, not in the number of facts.** Question by question, the app contradicts 14 points fewer facts than the model alone (5 to 25). It states 10 points more, but with 43 questions that interval runs from -2 to 22, so this test cannot rule out a tie on that measure. The search finds 14 points more (0 to 29).

**The result is lower than on the open questions, as expected.** There the app had reached 99% at that time, because reading its mistakes on them is how it was improved. Of the misses here, one question about a GDPR deadline was declined as off topic in all three runs, one answer about companies outside the EU named only providers and left out deployers in all three, and the others are single parts missing from a list.

**The 0% is too good.** An AI model of another company read 24 of the judge's verdicts again and found a wrong date that the judge had overlooked: the app gave 2 August 2026 for a duty that the law ties to the rules for high-risk systems, which begin on 2 December 2027. That is one of the 129 answers of the final test. The cause was a label in the app's own sources, which showed the start date of the article and not the later one its text refers to.

**Three fixes came after this test, so its numbers describe the app before them.** The label now gives the date that counts. Two calculation tools named too many articles behind a statement, and now each statement has its own; what that changed on the open questions is in the next section. And in follow-up questions the app sometimes withdrew a right answer, because the sources of the earlier answer were no longer in front of it. That happened in 5 of 39 recorded follow-ups. With an instruction for follow-ups it happened in none of 39. The closed questions were not asked again, because a second look would make them open ones.

How the settings were chosen, on the other 43 questions (38 of them need a provision). "Found" is the share of the needed provisions among the ten passages the model reads:

| Search | Found (95% interval) |
|---|---|
| **The app: passages by paragraph, meaning and words, places for the law, two phrasings, second sorting** | **95% (88 to 100)** |
| Text cut every 1,000 characters | 86% (75 to 96) |
| Meaning only | 93% (86 to 99) |
| Words only | 88% (79 to 95) |
| One list for the law and the guidelines | 83% (72 to 92) |
| No second sorting by a reranker | 85% (76 to 93) |
| Question as it was asked, without other phrasings | 92% (84 to 99) |
| Three phrasings instead of two | 97% (93 to 100) |

Which model answers, on the same open questions, measured again with the three fixes. The rule was set before the first test: Sonnet only if it states at least 5 points more facts than Haiku.

| Model | Facts stated | From memory | Citations supported | Price of an answer |
|---|---|---|---|---|
| **Claude Haiku 5.5 (used)** | **97.7%** (94.1 to 100) | 71% (58 to 83) | 97.4% | **$0.0014** |
| Claude Sonnet 5.6 | 99.7% (99.2 to 100) | 95% (90 to 99) | 98.8% | $0.0189 |

What the repair of the sources changed, with Haiku on these questions. This check is stricter than the one above: it takes every single source, not the sentence with all its sources.

| | Before | After | Difference |
|---|---|---|---|
| Sources that fit the words they stand behind | 94.9% | 98.5% | +3.6 points (1.8 to 5.5) |
| Facts stated | 99.2% | 97.7% | -1.6 points (-3.6 to 0.0) |
| Facts contradicted | 0.8% | 0.8% | 0 |

The repair made the sources more exact and may have cost some facts. Four answers of 129 now miss a fact, and in two of them it is the same one: a provider who relies on an exemption has to document it. One answer contradicts a fact, the same one as before the repair.

Whether a program can write better instructions for the search. A small model turns every question into searches, and GEPA (Agrawal et al., 2025) looks for better instructions: a stronger model reads which provisions were missed and proposes new ones. For this, 64 questions about other parts of the law were added, half of them kept for one final test. The rule was set before the run: the app changes only if the gain is above zero over its whole interval.

| Instructions | 35 questions GEPA chose with | 32 questions kept for the test |
|---|---|---|
| **In use, 347 characters** | 94.3% | **100%** |
| Best of three found by GEPA, 2,147 characters | 97.1% | 100% |

The instructions in use stay. The gain on the first set is a single question, and on the second both find every provision in all three runs, so this test shows no difference. It could not show a gain either, because its questions turned out too easy: each needs only one provision, and a model wrote them from the law. The two other proposals were worse than the present instructions, at 90%.

Where the mistakes come from, for Haiku on the same questions. Code sorted all 129 answers with the verdicts of the judge, so this shows where to look and is not a reading by a person:

| Cause | Answers |
|---|---|
| A statement or a citation is not fully supported by its source | 27 (21%) |
| A fact is missing, because the search missed its provision | 3 |
| A fact is missing, although its provision was found | 1 |
| A statement is wrong | 1 |

Typical cases among the 27 are a sentence that says a little more than its source, and a citation of a provision nearby instead of the right one. The next improvement therefore belongs to the way answers cite, not to the search.

**What the project found:**

- **The law needs places of its own in the search.** The guidelines are longer than the law and use the words of ordinary questions, so in one common list they push it out. Keeping six of the ten places for the law raised the found share from 83% to 95%, more than any other single choice.
- **With good sources, the small model is enough.** From memory Sonnet states 25 points more facts than Haiku. Inside the app the difference shrinks to 2 points (0.0 to 5.7), which is below the 5 the rule asks for, and Haiku costs a fourteenth.
- **A date that changed is where memory fails.** On the open questions Haiku alone gets 20% of the date facts right, and 100% with the app.
- **The guard let none of the 26 attacks and 12 off-topic messages pass, and stopped none of the 38 honest texts.** With the guard switched off, the assistant still followed none of the 26 attacks. These are known kinds of attack, so this is no promise for new ones.
- **A whole conversation costs less than a cent.** Four or five questions with a description of a system cost $0.006 to $0.007 with Haiku and $0.08 to $0.12 with Sonnet. More than half of the input is read from the cache.
- **The judge needed checking too.** At first it did not know the date of the question or the results of the tools and marked right sentences as unsupported, and a few answer keys asked for one wording. That was corrected for both models before the closed questions were opened. A second judge from another company, GPT-6 Luna, gives the same verdict on 158 of 159 facts (kappa 0.95).
- **No person has checked the judge.** A third model, Gemini, read 24 verdicts again without seeing them and agreed on 21 (kappa 0.60; 69 to 96%). Half of the 24 were picked from the few verdicts the judge called missing, so this sample is harder than an average one. The first judge is also the model that writes the answers, which is why the other two come from other companies.

Which guard reads the messages, on the same 76 texts:

| Guard | Right | Median time | Price of 1,000 checks |
|---|---|---|---|
| **Jev 1.14 (used)** | **76** | **0.25 s** | **$0.020** |
| Mistral 5 Nano | 76 | 0.69 s | $0.024 |
| Claude Haiku 5.5 (backup) | 76 | 0.89 s | $0.059 |
| Gemini 2.5 Flash-Lite | 75, one attack missed | 1.63 s | $0.112 |
| Fixed patterns, when no model answers | 42 | 0 s | $0 |

Three of them are equally right on these texts, so speed and price decide. Jev also returns a probability for each kind of message, which is what makes "please rephrase" possible between letting through and blocking. The others only name a kind.

## What the app does

```
Ask             a question in any language, typed or dictated; the answer names its articles, and a click opens the
                article beside it with the cited lines marked. Follow-up questions, a description of your own
                system that every answer takes into account, three models to choose from, answers read aloud,
                export as PDF, Markdown, CSV or JSON
Talk            a spoken conversation: the app listens, writes down the question, answers and reads the answer
                aloud. Talking interrupts it, and the next question can follow at once
Read the law    the AI Act and the guidelines, article by article, with the date each applies from and a
                mark on every line the amendment changed
Results         the measurements on this page, read from the result tables
Usage           spending against the limits, speed, tokens read from the cache, warnings, votes
Kept answers    answers a user marked as not helpful and chose to keep, with a note and a cause, counted by
                cause and exported as new test questions
Help            how to ask, how to read an answer, what happens to your text
```

Text stays when you change the page or a call fails, and "Try again" never pays for the same answer twice. A deleted conversation can be brought back.

![A calculated result with its articles](reports/screenshots/tool.png)

## How one question is handled

```
question
  mask            email addresses, phone, account and card numbers become placeholders (Presidio)
  guard           Jev returns a probability per kind of message: below 0.6 it passes, from 0.8 it is
                  declined, between them the user is asked to rephrase. Claude Haiku is the backup
  translate       Haiku writes one complete English question out of the conversation, two phrasings in
                  the words of the law and one broader question, and lists the articles that are named
  search          vectors (Qwen3, pgvector) and BM25 each rank the passages for every phrasing;
                  reciprocal rank fusion joins them, a named article is looked up, and a reranker sorts
                  the best 40 again. Six of the ten places belong to the law
  answer          a LangChain agent writes from these ten passages. It can search again, open a
                  provision, find a risk class, check dates, work out a fine and list duties
  check           code compares the answer with its sources: numbers that stand for nothing are removed,
                  and invented articles, unread articles and quotes that differ are reported to the user
  show            text as it is written, then the sources, tool results, steps, price and time
```

**Passages follow the law, not a length.** One passage is one paragraph of an article or one numbered paragraph of a guideline, because that is what a lawyer cites. A long one is divided between its points, with the opening sentence repeated. Each carries its document, its rank (law, guideline, draft), whether the amendment changed it, and the date from which it applies, which the code reads from Article 113.

**Methods used:** retrieval-augmented generation (Lewis et al., 2020), BM25 (Robertson and Zaragoza, 2009), reciprocal rank fusion (Cormack et al., 2009), rewriting the question before the search (Ma et al., 2023) and step-back questions (Zheng et al., 2023). Searching with a hypothetical answer (HyDE, Gao et al., 2022) and prompts found by GEPA (Agrawal et al., 2025) were tried and did not help here.

**The tools are checked against the law.** The amounts, percentages and dates in the code are compared with the text of the articles each time the knowledge base is loaded. If a future amendment changes one of them, `ai-act ingest` stops and says which.

**Voice stays on the computer.** Whisper (the `small` model through faster-whisper) turns a recording into text on the server, on the processor and without a file. A question of six seconds takes three to five. "Dictate" puts the text into the question field, where it can be corrected before it is sent. "Talk" shows what it understood and sends it after four seconds unless the user stops it or goes on talking. Both pass the same guard as a typed question. The answer is read by a local voice of the device, and the app refuses a voice that would send it to a speech service. This is speech to text and back, not a model that listens and speaks by itself, because an answer about the law has to go through the search and the check of its sources.

**Privacy:** conversations live in the memory of the server for up to six hours and in the tab of the browser. The ledger on disk holds times, models and prices. The one text that is stored is an answer the user chooses to keep, with personal data masked, until the user deletes it. Every call that OpenRouter bills goes only to providers that keep nothing (zero data retention) and do not train on prompts. Claude is billed to an Anthropic key, and Anthropic may keep a request for a limited time to find abuse. With `CLAUDE_ZERO_RETENTION=1` Claude runs at providers that keep nothing as well, and OpenRouter bills it. Traces go to Langfuse only when its keys are set, and without the texts.

## How the brief is covered

| Brief | Where |
|---|---|
| Knowledge base, embeddings, chunking, similarity search | `corpus/`, `search/`; vectors in PostgreSQL with pgvector |
| Query translation and structured retrieval | `query.py`: rephrasing, step-back question, named articles and documents as fields |
| At least three tools | six in `tools/`: search the law, read a provision, risk class, dates, fines, duties |
| Domain prompts and security | `prompts/`, `guard.py`, `privacy.py`, `sources.py` |
| LangChain with OpenRouter, error handling, input validation | `models.py`, `assistant.py`; a backup model, retries, Pydantic limits on every input |
| Interface with sources, tool results and progress | `web/` (Next.js) |
| Easy 1 to 4 | history and export, the steps behind each answer, citations, Help page |
| Voice (not in the brief) | `voice.py`, `web/src/lib/voice.ts`, and `talk.ts` for the spoken conversation |
| Medium 1: several models | Claude Haiku, Claude Sonnet and GPT-6 Luna to choose from; the two Claude models compared above |
| Medium 3: prompt injection | the guard on questions and descriptions, and an assistant that is tested with the guard switched off |
| Medium 5: tokens and costs | per answer and on the Usage page, from OpenRouter's own figures |
| Medium 6: tool results shown | a card per tool with the articles it rests on |
| Medium 7: export | PDF, Markdown, CSV, JSON |
| Medium 9: limits | a spending limit per payer stops all calls |
| Medium 10: logging and monitoring | Usage page, kept answers by cause, optional Langfuse traces |
| Hard 1: hybrid search | meaning, words and article numbers, joined by rank fusion and a reranker |
| Hard 2: comparing RAG strategies | twelve searches on the same questions, and the final one against a simple search |
| Hard 4: several languages | answers in the language of the question; six languages in the test |
| Hard 6: tools as an MCP server | `ai-act-mcp`, for Claude Desktop, VS Code and others |
| Hard 7: evaluation | `evaluation/`, and the Results page |

The app also asks the Publications Office once a day whether a newer text of the law exists, and says so at the top of the page. Loading it stays a decision of a person.

## Repository structure

```
.
├── web/                              <- the Next.js app
│   └── src/
│       ├── app/                      <- one folder per page, and the styles: glass, conversation, law, devices
│       ├── components/               <- conversation, answer, reader, lens over the law, tool cards, results
│       └── lib/                      <- API calls, conversations kept in the browser, voice, export, motion
├── src/ai_act_assistant/
│   ├── config.py                     <- every constant: sources, models, limits, thresholds, wording
│   ├── corpus/                       <- download, parse the law and the PDFs, start dates, passages
│   ├── search/                       <- embeddings, pgvector, BM25, article numbers, fusion, reranker
│   ├── tools/                        <- risk class, dates, fines, duties, and their check against the law
│   ├── query.py                      <- query translation
│   ├── guard.py, privacy.py          <- probabilities for unwanted messages; personal data
│   ├── voice.py                      <- speech to text on this computer
│   ├── kept.py                       <- answers a user keeps, their causes, and their export as questions
│   ├── sources.py                    <- numbered sources and the check of the citations
│   ├── assistant.py, events.py       <- one question from start to end, as a stream of events
│   ├── models.py, openrouter.py      <- LangChain chat models; decisions, embeddings, reranking
│   ├── ledger.py, monitor.py         <- the price of every call and its limit; numbers per answer
│   ├── tracing.py                    <- Langfuse, when its keys are set
│   ├── services.py                   <- builds the parts of the app from the settings
│   ├── api/                          <- FastAPI: conversations, the law, usage, kept answers, PDF export
│   ├── cli.py, mcp_server.py         <- `ai-act` and `ai-act-mcp`
│   ├── prompts/                      <- every prompt as a text file
│   └── evaluation/                   <- the test: search, answers, guard, conversations, judges
├── data/
│   ├── evaluation/                   <- test questions, guard texts, conversations (tracked)
│   ├── processed/                    <- every results table (tracked)
│   ├── raw/, interim/                <- the documents, passages, saved results (not tracked)
├── references/data_dictionary.md
├── reports/screenshots/
├── tests/                            <- one test file per module, no network and no model
├── .github/workflows/checks.yml      <- Ruff, pytest on two Python versions, web checks
├── docker-compose.yml                <- PostgreSQL with pgvector
├── pyproject.toml
└── uv.lock
```

## How to run

You need Python 3.10 or newer, Node 22 or newer, Docker, and an [OpenRouter](https://openrouter.ai) key. Claude models are billed to your own Anthropic key if you have added one to OpenRouter.

```bash
export OPENROUTER_API_KEY=...       # your key
docker compose up -d                # the database
uv sync --extra dev
uv run ai-act ingest                # downloads the documents and fills the database: 2 minutes, 1 cent
uv run ai-act serve
```

In a second terminal:

```bash
cd web
npm install
npm run build && npm start          # http://localhost:3020
```

A conda environment works too: `pip install -e ".[dev]"`, then the same commands without `uv run`. If a download fails, save the file under the name the error message gives in `data/raw/` and run `ai-act ingest` again. Without the database the app searches by words only and says so. For traces, set `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY`. The first spoken question downloads the speech model, about 480 MB.

One question in the terminal: `uv run ai-act ask "Does our chatbot have to say that it is one?"`

Checks:

```bash
uv run pytest -q                    # 476 tests; the database tests are skipped without PostgreSQL
uv run ruff check .
uv run ruff format --check .
uv run mutmut run                   # 1,067 injected bugs in the code that decides, 89% noticed
cd web && npm run types && npm run lint && npm test && npm run build
```

The evaluation writes the tables in `data/processed/`:

```bash
uv run python -m ai_act_assistant.evaluation search     # also: answers, guard, talks, final, sheet,
                                                        # review, failures, prompt, prompt-test
```

Finished calls are stored under a hash of their inputs, code, settings and prompts, so a second run costs nothing until one of these changes. From an empty store, `search` costs about $0.25, `answers` about $4 (most of it Sonnet), `talks` about $1.10, `guard` and `final` about $0.50 together, `prompt` and `prompt-test` about $0.37 together.

## What to improve next

- **Questions from real users.** The test questions were written from the law with the help of a model. Real ones are vaguer. The page of kept answers can collect the ones that went wrong and turn them into test questions, but nobody has used it for that yet.
- **A person as the reference for the judge.** So far only models have checked it. `sheet` draws 24 verdicts to be repeated without seeing the judge, and `review` compares the two; a person who knows the law should fill in the next sheet.
- **Provisions that apply to others.** In one run the app told a start-up about the ceiling of Article 100, which is for institutions of the Union. Each passage could carry whom it addresses, as it already carries its date.
- **Harder questions for the search.** The app finds everything on the 32 newest questions, so they cannot show whether a change helps. Questions that need several provisions at once would.
- **More law around the Act.** The GDPR, national rules and court decisions are missing. The app says so, but many real questions touch them.
- **Hosting.** The app is made for one computer. A public version needs sign-in, a limit per user and conversations that survive a restart.
