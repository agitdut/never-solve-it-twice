# HackerEarth submission draft — ContextCon

> Repository and video file are public; HackerEarth submission is the final step.

- **Project title:** Never Solve It Twice
- **Theme:** Challenge 2: Never Solve It Twice
- **Public GitHub repository:** https://github.com/agitdut/never-solve-it-twice
- **Demo video (under 5 minutes):** https://raw.githubusercontent.com/agitdut/never-solve-it-twice/main/video/demo-vo.mp4 (2:25, English synthetic narration plus burned-in captions)

## One-line summary

Three deterministic support agents share one Meko memory: search before
solving, learn every new fix, refuse near-miss matches, escalate unknowns,
and prove the result with a recorded Cloud run.

## The problem

Support teams repeatedly pay the full diagnostic cost for problems someone
already solved. A plain search box is not enough: an agent also needs a
confidence guard, because a ticket with similar words can have a different
root cause, and a wrong fix is worse than no fix. Unknown tickets should be
escalated, never guessed.

## How it works

1. Every ticket starts with Meko `context_search` over the shared datapack.
2. A deterministic guard accepts a learned case only on a strong hit with at
   least three distinct symptom terms, so shared generic words cannot trigger
   a neighbour's fix.
3. A genuinely new case is solved the slow way, then stored with
   `memory_add`: root cause, fix steps, and which agent learned it.
4. No confident case means escalation.
5. An auditor confirms fixes that worked and demotes fixes that failed, and
   every decision lands in a local decision trace.

The agents are deterministic rules plus retrieved memory, not a paid model.
That is deliberate: the behaviour is auditable, reproducible offline, and the
thing being measured is retrieval and governance, not model fluency.

## How Meko is used

Meko is the context layer, reached over its remote MCP endpoint. In the
recorded run: one `conversation_create`, one successful `datapack_list`
(the account's existing default datapack; no new datapack was created),
**36 `context_search` calls** (`force_source=auto`, limit 10) and
**12 `memory_add` calls**, with no retries. Meko retrieved the learned
records; the app applied its guard to that retrieved set. The decision trace
stayed local, and no conversation message, summary, or artifact was written,
to avoid extra metered calls on a one-time free allowance. Full sanitised
evidence, with account/conversation/datapack ids omitted, is in
`cloud_run_2026-12-17.json`; integration notes and quota guards are in
`MEKO.md`.

## Recorded results — and what is synthetic

The dataset is **36 synthetic tickets written for this demo**, not real
customer tickets: 6 cold cases, 14 reworded repeats, 6 near-miss neighbours,
6 repeats of those near misses, and 4 unknowns. It ran once against Meko
Cloud on 17 Dec 2026 and was not re-run.

- 12 cases learned, **20/20 repeats reused**, **0/6 near-miss wrong reuse**,
  4/4 unknowns escalated
- Meko's own ranking put the expected case **first on 20/20 repeats**
- Meko top scores: repeats 0.5754–0.7850 (average 0.665), near misses
  0.3290–0.3841, unknowns 0.1661–0.2022 — live retrieval cleanly separated
  the three groups
- Separate cross-agent search-only check: **6/6 correct** (6 searches,
  0 adds, fresh conversation per searching agent, top scores 0.6066–0.7850)
- Step model (labelled as a model, same offline and Cloud): 8.67 average
  steps for a first solve versus 3.0 for a repeat with memory, 118 steps
  saved across the 20 repeats. The Cloud evidence is the live retrieval,
  scores, and call record, not a measured wall-clock saving.

## Setup

No dependencies for the app, UI, or tests (Python 3 standard library):

```bash
python3 -m unittest discover -s tests -v   # offline tests
python3 app.py                             # offline demo table + metrics
python3 web.py                             # local UI at http://127.0.0.1:8765
```

Cloud access is explicit opt-in only (`meko_adapter.py`): it refuses to
construct unless `NEVER_SOLVE_MEKO_CLOUD=1`, reads the key only from the
`MEKO_API_KEY` environment variable, caps calls, and never retries or polls.
Do not re-run the recorded stream into the same datapack: the 12 cases are
already stored and `memory_add` has no duplicate check. Use your own account
and datapack if you want a fresh Cloud run.

## Limitations, stated plainly

- Synthetic, hand-written tickets and a step-count model; no real customer
  data, latency, or cost measurement.
- The core stream's `i % 3` rotation returned repeats to the agent that
  learned the case, so **0/20 core-stream repeats were cross-agent**. A
  separate search-only Cloud check (fresh conversation per searching agent,
  6 searches, 0 adds, every case learned by a different agent) returned
  **6/6 correct**, Meko top-1 every time; see
  `cross_agent_check_2026-12-17.json`. Queries were the recorded repeat
  texts, and the logical agents share one Meko `agent_id`/datapack by design.
- One datapack, one run, no retries; the trace stayed local and no summary
  turn or metrics artifact was written to Meko.
- The recorded run went through a secure-connection surrogate sending the
  same tool arguments; the env-key adapter transport in `meko_adapter.py`
  was not itself the transport exercised live.
- Deterministic keyword guard, not a language model: robust on this stream,
  but real tickets would need evaluation on real data before any accuracy
  claim.

## Links

- Repository: https://github.com/agitdut/never-solve-it-twice
- Video: https://raw.githubusercontent.com/agitdut/never-solve-it-twice/main/video/demo-vo.mp4
- Recorded evidence in the repository: `cloud_run_2026-12-17.json`, `cross_agent_check_2026-12-17.json`
- Presentation: `presentation.pdf`
- Source archive: `never-solve-it-twice-source.zip` (built for the form upload)

## Instructions to Run

Python 3, no dependencies. Unzip / clone, then:

```bash
python3 -m unittest discover -s tests -v
python3 app.py
python3 web.py   # http://127.0.0.1:8765
```

Offline by default and fully reproducible. Recorded Meko evidence is in
`cloud_run_2026-12-17.json` and `cross_agent_check_2026-12-17.json`. Cloud is
explicit opt-in (`NEVER_SOLVE_MEKO_CLOUD=1` + `MEKO_API_KEY` env var, your own
account/datapack); do not re-run the recorded stream into the same datapack.
