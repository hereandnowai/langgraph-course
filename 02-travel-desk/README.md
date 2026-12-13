# Caramel AI travel desk: a multi-agent LangGraph project

**LangGraph course, Video 2 of 2, by HERE AND NOW AI.** MIT license.

Caramel AI, the travel desk of HERE AND NOW AI, takes a trip request in a chat screen and finishes the booking:

1. a **supervisor** reads the request, checks what it heard, and remembers the traveler's wishes (not the budget: a budget is
   for one trip);
2. a **weather agent** (real forecast from Open-Meteo) and a **hotel agent** (a hotel list file) work **at the same time**;
3. the plan streams into the chat, word by word;
4. it **stops and asks a person**: Approve or Reject;
5. only after Approve, the **booking agent** writes the booking to a **SQLite database** and a confirmation email into an
   **outbox folder** (nothing is really sent).

The AI model runs free on your own computer (the weather comes from the free Open-Meteo service online): it is `qwen3.5:4b` in Ollama, with reasoning switched off. How fast depends on the
machine; see "Tested on" below for our real timings, with the GPU and on the CPU only.

```
   you ──► supervisor ──► (unclear) ──► clarify ──► you
              │
              ├─ Send ─► weather agent ─┐   (get_weather: Open-Meteo)
              └─ Send ─► hotel agent  ──┤   (find_hotels: data/hotels.json)
                                        ▼
                                      plan ──► approval (interrupt) ──► book ──► bookings.db + outbox/
                                                         └──► cancel (nothing booked, nothing sent)
   save points: data/checkpoints.db   ·   long-term memory: data/memory.db
```

## The files, in reading order

| # | File | What it does |
|---|------|--------------|
| 1 | `caramel/state.py` | the shared notepad (state) and its rules (reducers) |
| 2 | `caramel/tools.py` | the tools: real weather, and the hotel list |
| 3 | `caramel/records.py` | the booking database (SQLite) and the email outbox |
| 4 | `caramel/agents.py` | the model, and the specialist agents (each one a small agent-loop graph) |
| 5 | `caramel/supervisor.py` | reads the request, remembers wishes, routes, and sends work out in parallel |
| 6 | `caramel/booking.py` | the plan, the human approval, the booking and the cancel step |
| 7 | `caramel/graph.py` | wires it all into one graph, with save points and memory on disk |
| 8 | `app.py` | the web server: streams every step to the chat screen, and resumes on Approve |
| 9 | `web/chat.html` | the chat screen, with the Approve and Reject buttons |
| 10 | `change_mind.py` | time travel: go back to a save point, change the city, redo only the two agents and the plan |

Also: `data/hotels.json` (made-up sample hotels), `tests/test_desk.py` (ten tests, no model or internet needed).
Every line of code has a comment in plain English.

## Where each of the ten LangGraph concepts is used

| Concept (Video 1) | Where |
|---|---|
| 1 The graph: state, nodes, edges | `graph.py` (`StateGraph(Desk)`, `add_node`, `add_edge`) |
| 2 State rules (reducers) | `state.py` (`add_messages`, `operator.or_` on `reports`) |
| 3 Routing (conditional edges) | `supervisor.py` (`route`), `booking.py` (`after_plan`, `decided`) |
| 4 The agent loop | `agents.py` (`make_specialist`: think, tools, back to think) |
| 5 Persistence | `graph.py` (`SqliteSaver`), every chat is a thread |
| 6 Human approval | `booking.py` (`interrupt`), `app.py` (`Command(resume=...)`) |
| 7 Time travel | `change_mind.py` (`get_state_history`, `update_state`) |
| 8 Parallel steps | `supervisor.py` (one `Send` per agent) |
| 9 Long-term memory | `supervisor.py` (`runtime.store`), `graph.py` (`SqliteStore`) |
| 10 Subgraphs and streaming | `agents.py` (each agent is a compiled graph), `app.py` (`stream(..., subgraphs=True)`) |

## Set it up (Mac, Linux and Windows)

You need three free programs. Official download links:
- Git: https://git-scm.com/downloads
- uv: https://docs.astral.sh/uv/getting-started/installation/
- Ollama: https://ollama.com/download

Then, in a terminal (macOS Terminal, a Linux terminal, or Windows PowerShell; the commands are the same):

```sh
git clone https://github.com/hereandnowai/langgraph-course
cd langgraph-course/02-travel-desk
uv sync
ollama pull qwen3.5:4b
```

`uv sync` installs Python and every library into a `.venv` folder inside the project. `ollama pull` downloads the model
(about 4 GB). Make sure the Ollama app is running.

## Run it

```sh
uv run app.py
```

Open http://127.0.0.1:8000 and try:
- `Hi, I am Emma. Please book me 3 nights in Lisbon from December 20, under 150 euros a night. I like quiet places.`
  (use a date within the next two weeks: weather forecasts reach about 16 days ahead). The supervisor's code reads
  the city, the date, the nights and the budget (see `READ` in `tests/test_desk.py` for every example):
  dates like `December 20`, `Dec 20th`, `20 December`, `December the 20th`, `2026-12-20`, `the 27th`, `tomorrow`,
  `day after tomorrow`, `tonight` or `next Friday`; budgets like `under 150 euros`, `under 100 a night`, `max 120` or
  `90 a night` (no budget means up to 300 euros a night). Something written that it can't read (`February 30`,
  `next week`, `22/12`, `under a hundred euros`, `a few nights`), or a date in the past, makes the desk ask.
  Each new request starts fresh: only an answer to the desk's own question adds to the request before it.
- press **Approve**: the booking lands in `data/bookings.db` and the email in `outbox/`
- press **New chat** (a new conversation) and type `Now book Porto too, 2 nights from December 23.`: "quiet" is remembered
  from the first chat, so the pick is Blue Tile House. A traveler with no memory gets Riverside Port Inn, the best rated.
  The budget is not remembered: it is for one trip only.
- `Can you book me a hotel?` (the supervisor asks for the city and the date)
- `Will it rain in Tokyo tomorrow?` (only the weather agent runs)

Stop the server while it waits for your approval, start it again, and reload the page: the question is still there.
Every Approve button carries the id of its own question, so a card from an older message (or another tab) can never approve
a newer trip: the server answers "That question is out of date, so nothing was done."

To make Caramel AI forget the remembered wishes, stop the server and delete `data/memory.db` (it is made again on the next
start). Telling it new wishes while booking replaces the old ones.

Time travel, in the terminal:

```sh
uv run change_mind.py
```

The tests (no Ollama and no internet needed):

```sh
uv run pytest
```

To use another model you pulled with Ollama, set `CARAMEL_MODEL`, for example
`CARAMEL_MODEL=ollama:<model name> uv run app.py` (PowerShell: `$env:CARAMEL_MODEL="ollama:<model name>"; uv run app.py`).
Any chat model that LangChain's `init_chat_model` can load and that supports tool calling will work.

## Industry habits in this project

- **The model suggests, code checks, a person approves.** Any AI model, small or large, can guess, so the model only names
  the task and a city; dates, nights, budget, wish words and the city itself are read by code from the traveler's own words
  (a city the model names is kept only if that word is in the message). The hotel step keeps a hotel only if it is in the
  right city and inside the budget, whatever the model asked the tool.
- **Prices come from data, never from the model.** The hotel tool returns text for the model and the exact records for our
  code (`response_format="content_and_artifact"`).
- **Nothing irreversible happens before approval**, and the approval step has no side effects (a resumed step starts again
  from its first line).
- **Safe to retry.** The booking number is built from the trip, and the database ignores a second insert of the same number,
  so a restart can never book twice.
- **Failures are answers, not crashes**: no internet, an unknown city, dates too far ahead, a budget nothing fits, an agent
  that keeps looping (`recursion_limit`), a model that writes too much (`num_predict`).

## Use the same structure for other request desks

Supervisor, specialist agents working in parallel, a human approval, then the system of record and an outbox:
- **IT help desk**: diagnose agent + knowledge-base agent, approval before a password reset, ticket database.
- **HR leave desk**: calendar agent + policy agent, the manager approves, leave database, email to the team.
- **Customer refunds**: order agent + policy agent, approval above an amount, refunds table, customer email.
- **Clinic appointments**: availability agent + patient-history agent, the front desk confirms, bookings table.

## Credits and notes

- Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0). Its free API needs no key and is for
  non-commercial use; check Open-Meteo's terms before using it in a commercial product.
- The hotels in `data/hotels.json` are made-up sample data. Email addresses use `example.com`.
- Tested with langgraph 1.3.3, langchain 1.6.0, langchain-ollama 1.2.0, langgraph-checkpoint-sqlite 3.2.0, FastAPI and
  `qwen3.5:4b` in Ollama 0.40, at the time of making the video (December 2026).

## Tested on (real timings)

One booking request (the Lisbon message above, from Send to the Approve card; six model calls) on an Apple M4 Max laptop with
128 GB of memory (macOS):
- **with the GPU** (Ollama's default on this Mac): about 5 seconds (5.4 s);
- **CPU only** (GPU switched off: Ollama's llama.cpp runner, `num_gpu=0`, `num_thread=4`, `num_ctx=8192`, the same `qwen3.5:4b`
  model in its q4_K_M build): 81 seconds for the first request (the model loads) and 46 seconds once loaded. Same answer,
  same approval card.

This is a fast laptop; on an older or smaller machine expect it to be slower, especially on the CPU only. If it is too slow,
try a smaller model with `CARAMEL_MODEL` (see above). We have not timed Windows or Linux machines.
- Official LangGraph documentation: https://docs.langchain.com/oss/python/langgraph/overview

MIT license, (c) 2026 HERE AND NOW AI.
