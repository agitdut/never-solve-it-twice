#!/usr/bin/env python3
"""Meko Cloud adapter -- OPT-IN ONLY, never imported by the offline demo.

What is verified from official Meko docs (read 17 Dec 2026, see MEKO.md):
- One remote MCP endpoint for every account/datapack: https://mcp.mekodata.ai/mcp
- Auth: header  Authorization: Bearer <api key>  PLUS a User-Agent header.
  Meko rejects requests missing either; X-Api-Key / API_KEY headers do not work.
- Keys are created in Settings > API Keys, start with mko_tkn_, shown once.
- Tool names + typical inputs: context_search(query, conversation_id,
  agent_id, datapack_id, limit, force_source), memory_add(text,
  conversation_id, agent_id, run_id, metadata, messages, datapack_id),
  conversation_create / conversation_add_message, datapack_list/search.
- context_search returns separate memory / knowledge_base / conversation
  buckets plus match_quality and agent_hint; force_source can limit it.
- Free quota is a one-time lifetime allowance; deletes do not refund.

Verified live 17 Dec 2026 from tools/list (49 tools, no quota spent):
- context_search requires query + conversation_id; memory_add requires
  text + conversation_id, and its metadata is a JSON *string*, not an object.
- conversation_create takes agent_id / title / session_id (dedup key) /
  datapack_id, all optional in the schema, but datapack_id is required
  whenever no server-side default resolves.
- datapack_list schema defaults conversation_id to "", yet the server
  answered {"error": "conversation_id_required"} to our one smoke-test call
  without it. So a conversation must be created FIRST, then datapack_list.
  Tool results arrive as {"content": [{"type": "text", "text": "<json>"}],
  "isError": false} -- errors can hide inside that text with isError false.
- context_search force_source="memory" reapplies a runtime min-score floor;
  the "auto" path keeps the full memory list. We use auto + limit 10 and let
  the local guard decide, so an undocumented floor cannot veto a repeat.

The recorded 17 Dec Cloud run verified the response shape live (see MEKO.md
and cloud_run_2026-12-17.json). It ran through a secure-connection surrogate
sending the same tool arguments, so this env-key transport itself was not the
one exercised live. Each learned case is a marked JSON block in memory_add
text, parsed back from the retrieved memory hits.

Quota guards: refuses to construct unless NEVER_SOLVE_MEKO_CLOUD=1, key only
from the MEKO_API_KEY environment variable (the app reads it and sends the
Bearer header; the env name itself is not an auth mechanism), hard call cap,
no retries, no polling. The key is never logged or printed.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request

from app import LocalMemory, MemoryRecord

ENDPOINT = "https://mcp.mekodata.ai/mcp"
MARKER = "never-solve-it-twice/case-v1"


class QuotaGuardError(RuntimeError):
    pass


class MekoMemory(LocalMemory):
    """Same verbs as LocalMemory, backed by Meko MCP tools."""

    def __init__(self, datapack_id: str | None = None, max_calls: int = 60,
                 agent_id: str = "never-solve-it-twice",
                 conversation_id: str | None = None):
        if os.environ.get("NEVER_SOLVE_MEKO_CLOUD") != "1":
            raise QuotaGuardError(
                "Cloud is opt-in: set NEVER_SOLVE_MEKO_CLOUD=1 for the one seeded run.")
        key = os.environ.get("MEKO_API_KEY", "")
        if not key:
            raise QuotaGuardError("MEKO_API_KEY env var is not set (never hardcode it).")
        super().__init__()
        self._key = key
        self.datapack_id = datapack_id or os.environ.get("MEKO_DATAPACK_ID")
        self.agent_id = agent_id
        self.max_calls = max_calls
        self.calls = 0
        self._rpc_id = 0
        self._session_id = None
        self._initialize()
        # Every data tool needs a conversation_id (verified live), so the
        # conversation comes first -- even datapack_list refuses without it.
        self.conversation_id = (conversation_id
                                or os.environ.get("MEKO_CONVERSATION_ID")
                                or self._create_conversation())

    def _create_conversation(self) -> str:
        result = self._tool("conversation_create", {
            "agent_id": self.agent_id, "datapack_id": self.datapack_id,
            "title": "Never Solve It Twice - seeded evaluation",
            "session_id": os.environ.get("MEKO_SESSION_ID", "never-solve-it-twice-evaluation")})
        for node in _all_nodes(result):
            if isinstance(node, dict):
                for key in ("conversation_id", "id"):
                    if isinstance(node.get(key), str) and node[key]:
                        return node[key]
        raise RuntimeError("conversation_create returned no conversation id; stopping")

    # -- transport (standard MCP streamable HTTP; unverified against Meko) --
    def _rpc(self, method: str, params: dict | None = None, notify: bool = False):
        if self.calls >= self.max_calls:
            raise QuotaGuardError(f"call cap {self.max_calls} reached; stopping, no retry")
        self.calls += 1
        self._rpc_id += 1
        payload = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notify:
            payload["id"] = self._rpc_id
        headers = {
            "Authorization": f"Bearer {self._key}",          # documented
            "User-Agent": "never-solve-it-twice/1.0",         # documented as required
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        req = urllib.request.Request(ENDPOINT, data=json.dumps(payload).encode(),
                                     headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:  # one attempt, no retry
            self._session_id = resp.headers.get("Mcp-Session-Id", self._session_id)
            body = resp.read().decode("utf-8", "replace")
        if notify or not body.strip():
            return {}
        if body.lstrip().startswith(("event:", "data:")):  # SSE framing
            lines = [ln[5:].strip() for ln in body.splitlines() if ln.startswith("data:")]
            body = lines[-1] if lines else "{}"
        msg = json.loads(body)
        if "error" in msg:
            raise RuntimeError(f"MCP error on {method}: {msg['error']}")
        return msg.get("result", {})

    def _initialize(self):
        self._rpc("initialize", {
            "protocolVersion": "2025-03-26", "capabilities": {},
            "clientInfo": {"name": "never-solve-it-twice", "version": "1.0"}})
        self._rpc("notifications/initialized", notify=True)

    def _tool(self, name: str, arguments: dict):
        args = {k: v for k, v in arguments.items() if v is not None}
        result = self._rpc("tools/call", {"name": name, "arguments": args})
        # Observed live: errors can arrive as JSON inside content text with
        # isError false, so check the parsed text too, not just isError.
        if result.get("isError"):
            raise RuntimeError(f"Meko tool {name} returned isError; stopping, no retry")
        roots = [result]
        for item in result.get("content", []):
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                try:
                    roots.append(json.loads(item["text"]))
                except ValueError:
                    pass
        for node in roots:
            if isinstance(node, dict) and node.get("error"):
                raise RuntimeError(f"Meko tool {name} error: {node['error']}; stopping, no retry")
        return result

    # -- documented tools ----------------------------------------------------
    def datapack_list(self):
        """Smoke test call (docs' own connection check). Spends no search/add quota."""
        return self._tool("datapack_list", {"conversation_id": self.conversation_id})

    def context_search(self, query: str, limit: int = 3):
        self.searches += 1
        # auto (not force_source=memory): auto keeps the full memory list,
        # memory-only reapplies an undocumented runtime score floor.
        result = self._tool("context_search", {
            "query": query, "conversation_id": self.conversation_id,
            "agent_id": self.agent_id, "datapack_id": self.datapack_id,
            "limit": max(limit, 10), "force_source": "auto"})
        records, seen = [], set()
        for text in _all_text(result):
            rec = _parse_case(text)
            if rec and rec.record_id not in seen:
                seen.add(rec.record_id); records.append(rec)
        if not records:
            return []
        # Bucket score fields are undocumented; re-score the retrieved set
        # together with the same guard the offline demo uses (verified
        # offline: correct on all 36 tickets even with unverified flags).
        probe = LocalMemory(); probe.records = records
        return probe.context_search(query, limit=limit)

    def memory_add(self, rec: MemoryRecord) -> None:
        self.adds += 1
        self.records.append(rec)
        block = {"marker": MARKER, **{k: getattr(rec, k) for k in
                 ("record_id", "title", "symptoms", "root_cause", "fix_steps", "learned_by")}}
        self._tool("memory_add", {
            "text": f"Support case {rec.record_id}: {rec.title}. Symptoms: "
                    f"{rec.symptoms} Root cause: {rec.root_cause}\n"
                    f"```json\n{json.dumps(block)}\n```",
            "conversation_id": self.conversation_id,
            "agent_id": self.agent_id, "datapack_id": self.datapack_id,
            # schema: metadata is a JSON string, not an object
            "metadata": json.dumps({"case_key": rec.record_id,
                                    "learned_by": rec.learned_by})})

    # trace() stays local by default: conversation turns are metered too, so
    # the seeded run writes ONE conversation with a summary turn, not 84 turns.


def _all_nodes(node):
    """Every node, also descending into JSON encoded inside text fields
    (observed live: content[0].text is itself a JSON document)."""
    yield node
    if isinstance(node, str) and node.lstrip().startswith(("{", "[")):
        try:
            yield from _all_nodes(json.loads(node))
        except ValueError:
            pass
    elif isinstance(node, dict):
        for v in node.values():
            yield from _all_nodes(v)
    elif isinstance(node, list):
        for v in node:
            yield from _all_nodes(v)


def _all_text(node):
    for n in _all_nodes(node):
        if isinstance(n, str):
            yield n


def _parse_case(text: str):
    for m in re.finditer(r"\{[^{}]*\"marker\"\s*:\s*\"" + re.escape(MARKER) + r"\".*?\}", text, re.S):
        try:
            d = json.loads(m.group(0))
            return MemoryRecord(**{k: d[k] for k in
                ("record_id", "title", "symptoms", "root_cause", "fix_steps", "learned_by")})
        except (ValueError, KeyError):
            continue
    return None


if __name__ == "__main__":
    print(__doc__)
    print("Planned seeded run: 36 context_search + 12 memory_add + 1 datapack_list "
          "smoke test + 1 conversation summary. Nothing was called just now.")
