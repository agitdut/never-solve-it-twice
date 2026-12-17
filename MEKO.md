# Meko integration — verified docs, unknowns, quota plan

Read from official docs 17 Dec 2026 (public, read-only):
- https://docs.mekodata.ai/reference/mcp-server/
- https://docs.mekodata.ai/use-meko/connect/
- https://docs.mekodata.ai/use-meko/connect/connect-programmatically/

## Verified

- **Host:** one remote MCP endpoint for every account and datapack,
  `https://mcp.mekodata.ai/mcp`. The datapack is selected by `datapack_id`
  (or name) inside each tool call, never by URL.
- **Auth scheme/placement:** HTTP header `Authorization: Bearer <api key>`
  **plus** a `User-Agent` header. Meko rejects requests missing either.
  `X-Api-Key` / `API_KEY` headers do not work. OAuth exists but command-line
  clients with a `http://127.0.0.1` callback currently get 403, so an API
  key is the documented route for scripts/CI.
- **Key:** Settings > API Keys > Generate API key; starts with `mko_tkn_`,
  shown once. This app reads it only from the `MEKO_API_KEY` environment
  variable and sends the Bearer header; it is never committed or logged.
- **Tools (typical inputs as documented):**
  - `context_search(query, conversation_id, agent_id, datapack_id, limit, force_source)`
    — separate `memory` / `knowledge_base` / `conversation` buckets,
    `match_quality` band + `agent_hint`; `force_source` ∈ conversation|memory|knowledge_base|auto.
  - `memory_add(text, conversation_id, agent_id, run_id, metadata, messages, datapack_id)`
    — stored as written, no duplicate check (adding twice stores twice).
  - `memory_search`, `memory_update`, `memory_promote`, `conversation_create`
    (session_id = dedup key), `conversation_add_message` (seed = deterministic
    message id), `datapack_list/search/create/describe`, `artifact_put/get`,
    `selflearning_*` (Cloud has self-learning on).
  - Retired: do not send tool-level `scope`.
- **Quota (docs table):** Free is a one-time lifetime allowance — 1,000
  conversation turns, 10,000 memory adds, 1,000 each of memory / KB /
  context searches, 10M Workbench tokens. Counters never reset, deletes do
  not refund, deleted datapacks do not free slots. One `context_search`
  counts once, not also as memory/KB search. Pricing page numbers are
  smaller (500 searches / 5,000 adds); we budget against the smaller ones.
  Account reality check 17 Dec: portal showed 10 datapacks, 1.0K turns,
  10K adds, 1.0K memory/KB searches, 10M tokens, 100 MB — matching docs.
- **No general Python SDK**; docs say register the MCP server with your
  framework's MCP client. Only released package is the Temporal plugin.

## Explicitly unverified (public docs do not say)

1. Which "typical inputs" are required vs optional per tool.
2. Exact JSON shape inside context_search buckets / memory hits and score fields.
3. Raw MCP transport specifics (session-id header behaviour, JSON vs SSE).

`meko_adapter.py` therefore speaks standard MCP streamable-HTTP JSON-RPC,
embeds each learned case as a marked JSON block in `memory_add` text (so a
hit can be parsed back whatever the bucket shape), and re-scores hits with
the same local guard. **It is not proven until one live smoke test**
(`datapack_list`, the docs' own connection check) succeeds.

## One seeded run — exact planned spend

| Step | Calls | Meter |
|---|---|---|
| Smoke test `datapack_list` | 1 | none documented |
| Ticket stream searches | 36 `context_search` | 36 / 500 budgeted |
| Learned cases | 12 `memory_add` | 12 / 5,000 budgeted |
| Decision-trace summary | 1 `conversation_create` + 1 turn | 1 turn |
| Optional metrics artifact | 1 `artifact_put` | storage only |

Guards in code: offline by default, `NEVER_SOLVE_MEKO_CLOUD=1` opt-in,
hard call cap (default 60), no retries, no polling, one datapack (the
account's existing default datapack if suitable — decide at smoke test;
never create-delete). If a call fails mid-run, stop and inspect; do not
re-run the whole stream blindly (memory_add has no dedup).

## Live smoke test 17 Dec 2026 — stopped, no quota spent

Credential connected through the secure route (bearer header, host
`mcp.mekodata.ai`, User-Agent sent, redirects refused, no retries).

- MCP handshake + `tools/list` succeeded: 49 tools, no pagination cursor.
  Real schemas: `context_search` requires `query` + `conversation_id`;
  `memory_add` requires `text` + `conversation_id` and `metadata` is a JSON
  string; `conversation_create` fields are all optional in schema, with
  `session_id` as dedup key and `datapack_id` required only when no
  server-side default resolves; `context_search` `force_source="memory"`
  reapplies a runtime min-score floor, `auto` keeps the full memory list.
- The one authorised `datapack_list` (no conversation_id, per schema default
  `""`) returned `{"error": "conversation_id_required"}` inside content text
  with `isError: false`. No auth error. Exactly one such call was authorised,
  so the run stopped before any conversation, search or add.
- Calls spent: 2 handshakes, 1 tools/list, 1 datapack_list, 0 context_search,
  0 memory_add, 0 conversation turns, 0 storage. Datapack not yet identified,
  no Cloud metrics exist yet. Record: `cloud_run_2026-12-17.json`.
- Adapter fixed offline to match: conversation created first (stable
  session_id), conversation_id on every data tool, metadata as JSON string,
  `auto` + limit 10 with the local guard re-scoring the retrieved set
  (offline-checked correct on all 36 tickets with unverified flags), and
  JSON-in-text results parsed, including errors hiding under `isError: false`.
- Next step at that point: one `conversation_create`, one `datapack_list`
  with that conversation_id, then the single controlled run (36 searches +
  12 adds, stop on first error). Done later the same day; see below.

## Core Cloud run 17 Dec 2026 — completed, no retries

Run through the secure-connection surrogate (the key itself was never seen,
put in an environment variable, or written to a project file or log). The
env-key adapter in `meko_adapter.py` sends the same tool arguments, but its
own transport was not the one exercised live.

- One `conversation_create` (stable session_id, omitted here). The payload's conversation id is the
  top-level `id`, not a `conversation_id` field. No message was written.
- One `datapack_list` with that id: exactly one datapack, the existing
  the existing default datapack. No new datapack was created.
- Then the 36-ticket synthetic stream once: **36 `context_search`
  (`force_source=auto`, limit 10) + 12 `memory_add`**, stop-on-first-error,
  zero errors, zero retries, no conversation summary and no artifact.
  Including the stopped smoke test, totals are 11 handshakes, 1 tools/list,
  1 conversation_create, 2 datapack_list (first rejected, second ok),
  36 searches, 12 adds, 0 messages, 0 artifacts.
- Response shape, now verified live: content text is JSON with
  `results.{knowledge_base, memory, conversation.{hits, thread}}`,
  `match_quality`, `agent_hint` and `token_savings`. Memory hits carry the
  full stored text, metadata and a `score`; `memory_add` returns the stored
  record. Knowledge-base and conversation hits were 0 throughout.
- Results on the synthetic stream: 12 learned, 20/20 repeats reused, 0/6
  near-miss wrong reuse, 4/4 unknowns escalated. Meko's own ranking put the
  expected case first on 20/20 repeats (top scores 0.5754–0.7850, average
  0.665); near-miss tops 0.3290–0.3841, unknown tops 0.1661–0.2022,
  match_quality 1 high / 19 mid / 16 low. Decisions applied the app's
  deterministic guard to the set Meko retrieved; the trace stayed local.
- Sanitised record with per-ticket Meko top case/score:
  `cloud_run_2026-12-17.json`. Account, conversation and datapack ids are
  omitted. Do not re-run the stream against this datapack: the 12 cases are
  already stored and `memory_add` has no duplicate check.

## Cross-agent search-only check 17 Dec 2026 — completed, no retries

The core stream's rotation meant 0/20 of its repeats were cross-agent, so a
separate check ran against the 12 stored cases: one fresh conversation per
searching logical agent (3 `conversation_create`), **6 `context_search`,
0 `memory_add`**, no datapack created, stream not re-run. Every expected
case was `learned_by` a different agent; queries were the recorded reworded
repeat texts. The live schema says `agent_id` scopes memory lookups, so the
three logical agents deliberately share one Meko `agent_id` and datapack;
`learned_by` distinguishes who learned each case. Result: **6/6 correct**,
Meko top-1 every time (0.6066–0.7850), guard accepted all six. Calls also
included 1 tools/list schema precheck and MCP handshakes. Record:
`cross_agent_check_2026-12-17.json` (ids omitted).
