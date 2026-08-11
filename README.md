# Smart Todo

[![CI](https://github.com/dkauzi/smart-todo/actions/workflows/ci.yml/badge.svg)](https://github.com/dkauzi/smart-todo/actions/workflows/ci.yml)

A small task manager with one real AI feature: type a task in plain English and
it gets parsed into a title, due date, and priority before you confirm it.

![Add-with-AI preview, showing the "Offline fallback" badge, resolved title and date](docs/smart-add-preview.png)

## What this is

- **A normal to-do list.** Add, check off, edit, and delete tasks.
- **One AI shortcut.** Type a task the way you'd say it out loud — *"remind me
  to submit taxes next Monday at noon"* — and click **Add with AI**. It reads
  out a title, a date, and (if relevant) a priority, and shows them to you to
  confirm or fix before anything is saved. Nothing is ever added silently.
- **It never breaks if the AI is unavailable.** No internet, no API key, the
  AI service is down — the app quietly switches to a simpler built-in helper
  instead of failing. You'll see a small "offline" label when that happens,
  but adding tasks always works.
- **Every change is checked automatically.** The badge above is a live test
  run — 27 automated tests plus a full build, on every commit.

Jump to: [Try it](#try-it) · [How it's built](#how-its-built) ·
[The AI feature, in detail](#the-ai-feature-in-detail) · [Testing](#testing) ·
[Trade-offs](#trade-offs--what-id-do-with-more-time)

## Try it

One command starts both halves of the app:

```bash
git clone <this-repo>
cd smart-todo
make dev
```

Then open **http://localhost:5173**. This works immediately with no setup —
the AI feature uses its offline fallback until you add a Claude API key, so
there's nothing to configure just to see it run.

To turn on real Claude-backed parsing:

```bash
cp .env.example backend/.env
# edit backend/.env and set ANTHROPIC_API_KEY, or OPENROUTER_API_KEY if
# that's the key you have on hand — either works, see below
make dev
```

**Prefer not to use Docker?**

```bash
make install     # one-time setup: backend venv + frontend npm install
make dev-local    # backend on :8000, frontend on :5173, both with hot reload
```

---

## How it's built

*The rest of this README is the technical detail — the reasoning I'd walk
through in a code review.*

Two independent processes talking over HTTP: a Python API and a React app.
No shared build step, no monorepo tooling — the simplest thing that works at
this size (see [Trade-offs](#trade-offs--what-id-do-with-more-time) for when
I'd revisit that).

```
backend/                  FastAPI + SQLModel (SQLite)
  app/
    models.py              Task model — also the create/update/read schemas
    crud.py                 plain data-access functions, no HTTP concerns
    database.py              SQLite engine/session
    routers/
      tasks.py               CRUD endpoints
      assistant.py            POST /api/assistant/parse
    llm/
      parser.py               Claude tool-use call + response validation
      fallback.py               deterministic regex/heuristic parser
  tests/                    pytest — CRUD, fallback parser, mocked LLM parser
frontend/                 React + Vite + TypeScript
  src/
    api.ts                  fetch wrapper, one function per endpoint
    components/
      TaskList.tsx / TaskItem.tsx   list, toggle, inline rename, delete
      SmartAddBar.tsx                the AI feature's UI
```

## The AI feature, in detail

**Natural-language → task.** I picked this over smart-labeling or a bulk
summarizer because it's the one with an actual UX payoff you can feel in a
30-second demo, and it forces the interesting design question: what happens
when the model is wrong, slow, or unavailable.

### Prompt strategy

The parser (`backend/app/llm/parser.py`) doesn't ask Claude for prose and then
regex a date out of it. It **forces a tool call** — `extract_task`, with a
JSON schema for `title` / `due_date` / `priority` — so the model's output is
already typed. Two things make the extraction reliable instead of guessy:

- **Today's date is injected into the system prompt.** Relative phrases
  ("next Monday", "tomorrow") are meaningless without a reference point, so
  the prompt states the actual current date and asks the model to resolve
  against it rather than infer "now" on its own.
- **The model is told to return `null` rather than guess.** If a sentence has
  no date, `due_date` should be `null`, not a hallucinated one. This matters
  more than it sounds — an LLM that "helpfully" invents a date is worse than
  one that admits it doesn't know.

I used `claude-haiku-4-5` deliberately, not a bigger model: this is single-
sentence structured extraction with a forced schema, not open-ended
reasoning. Paying for a larger model here would be a latency and cost tax
with no accuracy upside — matching model size to task is itself part of the
design, not an afterthought.

### Two ways to reach the same model

`backend/app/llm/parser.py` can call Claude Haiku two ways, tried in order:

1. **Anthropic direct** (`ANTHROPIC_API_KEY`) — native tool-use API.
2. **OpenRouter** (`OPENROUTER_API_KEY`), only if the first isn't configured —
   an OpenAI-compatible gateway that can also route to `anthropic/claude-haiku-4.5`.
   Same model, same forced-tool-call schema, just a different transport for
   whichever key you happen to have on hand.

Both paths share the one JSON schema and the one response validator
(`_parse_tool_response`) — the only provider-specific code is building the
request and pulling the tool call back out of two slightly different response
shapes. Neither key is required; see below.

### Error handling & fallback

Every failure mode degrades to a **deterministic regex/heuristic parser**
(`backend/app/llm/fallback.py`) instead of raising:

| Failure | Behavior |
|---|---|
| Neither `ANTHROPIC_API_KEY` nor `OPENROUTER_API_KEY` set | Skips the API call entirely, uses fallback |
| Network error / timeout (8s cap), either provider | Caught, logged, uses fallback |
| Model responds without a tool call | Caught, logged, uses fallback |
| Tool response has an empty/invalid title | Caught, logged, uses fallback |
| Tool response has an out-of-enum priority | Silently dropped to `null` — not fatal, doesn't need a fallback |

`POST /api/assistant/parse` therefore **always returns 200**. The response
carries a `source` (`"llm"` or `"fallback"`) and a `warning` when it degraded,
and the frontend surfaces both as a badge + inline note in the preview rather
than hiding the fact that the offline path was used. I'd rather the demo
visibly show "offline fallback" than pretend the AI feature works when it
silently didn't.

The fallback parser is intentionally not a general date-parsing library — it
covers today/tomorrow, weekday names ("next Friday"), a handful of
time-of-day phrases ("at noon", "at 5:30pm"), and a few urgency keywords for
priority. That's enough vocabulary to make the demo work with zero external
dependencies and zero API cost, and it's exactly what's covered by
`tests/test_fallback_parser.py`.

### Why parse-then-confirm, not parse-and-save

`/api/assistant/parse` never writes to the database. It hands back a
*proposal*; the task is only created when the user clicks **Confirm & add**,
by which point they've had the chance to fix anything the model (or the
fallback) got wrong. Treating LLM output as a suggestion rather than a
committed write is the one guardrail I wouldn't cut regardless of how small
the project's scope is.

## Testing

```bash
make test             # both suites
make test-backend      # pytest — 24 tests
make test-frontend      # vitest — 3 tests
```

Both suites (plus lint and the frontend production build) also run in CI on
every push and PR to `main` — see [`.github/workflows/ci.yml`](.github/workflows/ci.yml).
That's the badge at the top of this file.

Backend coverage:
- CRUD endpoints (`test_tasks_api.py`) against an in-memory SQLite engine
  injected via FastAPI's dependency override — no real database file touched.
- The fallback parser (`test_fallback_parser.py`) — relative weekdays, time-of-day
  parsing, priority keywords, the "no date mentioned" case — against a fixed
  reference date so the date math is deterministic.
- The LLM parser (`test_llm_parser.py`) — both provider clients are injected,
  so these tests hand `parse_task_text` MagicMocks and assert on every path:
  the Anthropic happy path, the OpenRouter happy path, neither key set, either
  client raising, a response with no tool call, an empty title, an invalid
  priority enum value, and that Anthropic wins when both keys are configured.
  No network calls, no real key needed to run the suite.

Frontend coverage (`SmartAddBar.test.tsx`) mocks `api.parseTaskText` to check
the quick-add path skips the assistant entirely, the LLM-sourced preview
renders and confirms correctly, and a fallback response is labeled and shows
its warning.

Also manually verified: `docker compose up --build`, then drove the running
app in a headless browser — quick add, AI parse → confirm, toggle done,
inline rename, delete — with zero console errors, both against the Vite dev
server and the containerized build.

## Trade-offs & what I'd do with more time

- **SQLite + no auth** is right for this scope (per the brief) but is the
  first thing to change for multiple real users — Postgres and a user column
  on `Task`, not a rewrite.
- **The fallback parser's "next `<weekday>`" heuristic is deliberately simple**
  (treats "next Friday" and "Friday" the same when today isn't Friday). Good
  enough for a demo; a production version would want the same disambiguation
  a calendar UI gives you, not more regex.
- **No retry/backoff on the Anthropic call.** For a single-user demo, one
  attempt with a fallback is enough; I'd add bounded retries with jitter before
  trusting this at real traffic, so a transient blip doesn't fall back
  unnecessarily.
- **No rate limiting on `/api/assistant/parse`.** Fine for local/demo use;
  the first thing I'd add before exposing this publicly, so one client can't
  run up an API bill.
- **No streaming.** The parse call is small and fast enough (single sentence,
  capped output) that a spinner is fine; I wouldn't add streaming complexity
  without a reason.

## Environment variables

See [`.env.example`](.env.example). Only `ANTHROPIC_API_KEY` *or*
`OPENROUTER_API_KEY` matters for the LLM feature (Anthropic wins if both are
set) — everything else has a sane default and the app is fully functional
with both unset.

Only `backend/.env` should ever hold a real key — `.env.example` is a
template and must stay checked into git with empty values.
