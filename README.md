# Never Solve It Twice

Built for **ContextCon: Remember Everything** (Yugabyte/Meko on HackerEarth),
agentic-support theme. MIT licensed. The dataset is synthetic and labelled
as such everywhere; the Cloud numbers below come from one recorded Meko run.

## Idea

Three support agents share one memory (Meko). Every ticket follows the theme:
**search before solving → learn from every fix → prove it with metrics.**

1. Agent runs `context_search` on the ticket first.
2. Strong hit (score threshold + at least three distinct symptom terms, so two
   shared words can never trigger a wrong fix — see the near-miss tickets) → reuse the
   learned fix in 3 steps.
3. No usable hit → solve the slow way, then `memory_add` the root cause and
   fix so the *next* agent never pays that cost again.
4. An auditor agent verifies fixes that worked in the field and demotes fixes
   that failed, so bad memory decays instead of being repeated forever.
5. Every search/reuse/learn/confirm lands in a decision trace.

Agents are deterministic (auditable rules + retrieved memory), not a paid
model. That is the honest $0 design: the value being judged is retrieval,
governance, handoff, and measured before/after — not model fluency.

## Run it (offline, zero Meko quota)

```bash
python3 app.py            # demo table + metrics
python3 app.py --json     # machine-readable metrics
python3 web.py            # UI at http://127.0.0.1:8765 (stdlib only)
python3 -m unittest discover -s tests -v
```

Current synthetic evaluation (36 tickets, labelled synthetic: 6 cold,
14 reworded repeats, 6 near-miss neighbours, 6 repeats of those, 4 unknowns):

- 12 cold solves learned, 20/20 repeats reused, 4/4 unknowns escalated,
  **0/6 near-miss tickets reused the wrong fix**, 100% correct case
- Average steps: **8.67 first solve → 3.0 repeat with memory**
  (118 steps saved across the 20 repeats vs no shared memory)
- Quota this run would spend on Meko Cloud: 36 context searches,
  12 memory adds — against a conservative one-time budget of 500 / 5,000

These are prototype numbers on synthetic data, labeled as such.

## Real Meko Cloud run (17 Dec 2026)

The same 36-ticket synthetic stream then ran once against Meko Cloud, in the
account's existing default datapack, with no retries: 1 `conversation_create`,
1 successful `datapack_list`, **36 `context_search`, 12 `memory_add`**, and no
conversation message, summary or artifact. Meko retrieved the learned records
(`force_source=auto`, limit 10); the app applied its deterministic guard to
that retrieved set. Record: `cloud_run_2026-12-17.json` (ids omitted).

- 12 cases learned, **20/20 repeats reused**, **0/6 near-miss wrong reuse**,
  4/4 unknowns escalated, 100% correct case on this synthetic stream
- Meko's own ranking put the expected case **first on 20/20 repeats**
  (top scores 0.5754–0.7850, average 0.665), while near-miss top scores were
  0.3290–0.3841 and unknowns 0.1661–0.2022
- Same step model as offline: 8.67 first solve → 3.0 repeat, 118 steps saved.
  The headline counts match offline because the stream and step model are the
  same; the Cloud evidence is the live retrieval, scores and call record.
- The decision trace stayed local in this run; no summary turn or metrics
  artifact was written, to avoid extra metered calls.
- Honest limit: the stream's `i % 3` rotation returned repeats to the agent
  that learned the case, so 0/20 core-stream repeats were cross-agent. A
  separate search-only Cloud check covers that gap (below).

## Cross-agent Cloud check (17 Dec 2026, search-only)

Against the 12 cases already stored: one fresh conversation per searching
logical agent, **6 `context_search`, 0 `memory_add`**, no retries, every
expected case `learned_by` a different agent, queries = the recorded
reworded repeat texts. The three logical agents deliberately share one Meko
`agent_id` and datapack (the live schema says `agent_id` scopes memory
lookups, so sharing it is the shared-memory design); `learned_by` in the
stored record distinguishes who learned each case.

- **6/6 correct**: Meko ranked the expected case first every time
  (top scores 0.6066–0.7850) and the deterministic guard accepted all six.
- Record: `cross_agent_check_2026-12-17.json` (ids omitted).

## Meko mapping

`LocalMemory` in `app.py` mirrors the Meko MCP verbs, so going live is a
one-class swap (`MekoMemory` in `meko_adapter.py`):

| Prototype | Meko Cloud (remote MCP, https://mcp.mekodata.ai/mcp) |
|---|---|
| `context_search(query)` | `context_search` over the datapack |
| `memory_add(record)` | `memory_add` (root cause + fix + learned-by) |
| `trace(agent, event, detail)` | local decision trace in the recorded run (conversation created, no messages written) |
| verified / demoted flags | local auditor flags; not written back to Meko in the recorded run |
| playbook + ticket stream | synthetic stream in `app.py`; learned cases stored as Meko memories |

Free-tier guardrails (allowance is one-time, no renewal, deletes do not
refund counters or datapack slots):

- Prove everything locally first (done for the core loop).
- Use the existing default datapack; never create-delete to "reset".
- Seed once with the final dataset (tens of adds, not thousands).
- Spend searches only on the recorded demo and the final evaluation run;
  no retry loops, no polling, no load tests against Cloud.
- API key from Settings > API Keys stays out of the repo and chat.

## Files and setup

- `app.py` — deterministic agents, guard, synthetic stream, offline evaluation
- `web.py` — stdlib-only local UI (offline replay, labelled as such)
- `meko_adapter.py` — opt-in Meko MCP adapter: env key only, call cap, no retries
- `MEKO.md` — verified integration notes, quota plan, recorded-run detail
- `cloud_run_2026-12-17.json` / `cross_agent_check_2026-12-17.json` — sanitised recorded evidence, ids omitted
- `video/` — captioned demo built locally from the recorded run, plus script
- `SUBMISSION.md` — submission text draft

No dependencies for the app, UI, or tests (Python 3 standard library).
Cloud is explicit opt-in only: `NEVER_SOLVE_MEKO_CLOUD=1` plus a
`MEKO_API_KEY` environment variable, never a committed key. Do not re-run
the recorded stream into the same datapack (`memory_add` has no dedup);
use your own account and datapack for a fresh run.
