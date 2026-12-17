#!/usr/bin/env python3
"""Never Solve It Twice — local prototype for ContextCon (Meko as shared memory).

Design rule from the hackathon theme: search shared memory BEFORE solving,
learn from every fix, and prove the repeat case got cheaper.

This prototype runs fully offline with a local memory store that mirrors the
Meko MCP surface we plan to use (context_search / memory_add / conversation
trace). Swapping in Meko Cloud is a one-class change (see MekoMemory below);
no Meko quota is touched until that account exists and we seed it once.

Agents are deterministic on purpose: decisions come from auditable rules +
retrieved memory, not from a paid model. That keeps the build $0 and makes
every demo number reproducible.
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from dataclasses import dataclass, field

STOP = set(
    "the a an and or to of in on for with is are was were be been it this that "
    "i we you they my our your when after before not no yes can cant cannot "
    "saya aku kami kita yang dan atau di ke dari untuk dengan adalah tidak "
    "bisa sudah saat setelah sebelum ini itu".split()
)


def _stem(word: str) -> str:
    """Tiny suffix stemmer so deliveries/retrying/charged match delivery/retry/charge."""
    for suffix, repl in (("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)] + repl
    return word


def tokens(text: str) -> list[str]:
    return [_stem(t) for t in re.findall(r"[a-z0-9]+", text.lower())
            if t not in STOP and len(t) > 2]


# ---------------------------------------------------------------- memory ---
@dataclass
class MemoryRecord:
    record_id: str
    title: str
    symptoms: str
    root_cause: str
    fix_steps: list[str]
    learned_by: str
    verified: bool = False
    reuse_count: int = 0
    failures: int = 0


class LocalMemory:
    """Offline stand-in with the same verbs as the Meko MCP tools we will use.

    context_search -> ranked retrieval over learned fixes
    memory_add     -> persist a newly solved case
    trace          -> conversation/decision log (Meko conversation tools)
    """

    def __init__(self) -> None:
        self.records: list[MemoryRecord] = []
        self.traces: list[dict] = []
        self.searches = 0
        self.adds = 0

    def context_search(self, query: str, limit: int = 3) -> list[tuple[float, MemoryRecord, int]]:
        self.searches += 1
        q = Counter(tokens(query))
        if not q or not self.records:
            return []
        # idf over the learned corpus so rare symptom words weigh more
        df = Counter()
        docs = []
        for rec in self.records:
            doc = Counter(tokens(f"{rec.title} {rec.symptoms} {rec.root_cause}"))
            docs.append(doc)
            df.update(doc.keys())
        n = len(self.records)
        scored = []
        for rec, doc in zip(self.records, docs):
            score = 0.0
            matched = 0
            for term, qtf in q.items():
                if term in doc:
                    matched += 1
                    idf = math.log(1 + n / (1 + df[term]))
                    score += qtf * (1 + math.log(doc[term])) * idf
            # verified, often-reused fixes rank above unverified ones;
            # a fix that failed in the field is demoted, never silently trusted
            score *= 1.15 if rec.verified else 0.9
            score *= 1 + 0.05 * min(rec.reuse_count, 5)
            score *= 0.5 ** rec.failures
            if score > 0:
                scored.append((round(score, 3), rec, matched))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return scored[:limit]

    def memory_add(self, rec: MemoryRecord) -> None:
        self.adds += 1
        self.records.append(rec)

    def trace(self, agent: str, event: str, detail: str) -> None:
        self.traces.append({"agent": agent, "event": event, "detail": detail})


class MekoMemory(LocalMemory):
    """Production swap-in point. Not instantiated in the prototype.

    Meko Cloud is a remote MCP server (https://mcp.mekodata.ai/mcp) keyed by
    a user API key from Settings > API Keys. The three verbs above map to
    context_search, memory_add, and the conversation tools. Free-tier quota
    is a one-time allowance (no renewal, deletes do not refund), so the plan
    is: prove everything locally first, then seed Cloud once with the final
    dataset and spend searches only on the recorded demo + evaluation.
    """

    def __init__(self, api_key: str) -> None:  # pragma: no cover - needs account
        raise NotImplementedError("Use meko_adapter.MekoMemory (opt-in, env key); see MEKO.md.")


# ----------------------------------------------------------------- cases ---
@dataclass
class Ticket:
    ticket_id: str
    reporter: str
    text: str
    # ground truth for the synthetic evaluation only; agents never read it
    expected_case: str = ""
    kind: str = "cold"  # cold | repeat | near-miss | unknown (synthetic labels)


# Playbook = what a human/LLM resolver would work out the slow way the first
# time. Each entry lists the diagnostic steps a from-scratch solve costs.
PLAYBOOK = {
    "webhook-timeout": {
        "title": "Webhook deliveries timing out after deploy",
        "root_cause": "Endpoint does synchronous work before acking; provider retries pile up.",
        "fix_steps": [
            "Ack 200 immediately and enqueue the payload",
            "Process from the queue with idempotency key = event id",
            "Replay the provider's failed deliveries once",
        ],
        "diagnostic_steps": 7,
        "keywords": "webhook timeout delivery retry endpoint ack queue payload event",
    },
    "sso-redirect-loop": {
        "title": "SSO login redirect loop",
        "root_cause": "IdP returns to a callback URL that does not match the registered one (trailing slash).",
        "fix_steps": [
            "Compare callback URL in IdP vs app config character by character",
            "Align trailing slash and scheme",
            "Clear the stale session cookie and retest in incognito",
        ],
        "diagnostic_steps": 6,
        "keywords": "sso login redirect loop callback saml oidc idp session cookie",
    },
    "csv-export-empty": {
        "title": "CSV export downloads empty",
        "root_cause": "Export job filters by the reporter's timezone; rows fall outside the window.",
        "fix_steps": [
            "Check the export window timezone against stored UTC timestamps",
            "Widen the window by one day and re-run",
            "Set the workspace timezone explicitly in export settings",
        ],
        "diagnostic_steps": 5,
        "keywords": "csv export empty download report rows timezone window file",
    },
    "double-charge": {
        "title": "Customer charged twice for one invoice",
        "root_cause": "Checkout retry created a second payment intent before the first settled.",
        "fix_steps": [
            "Find both payment intents for the invoice",
            "Refund the duplicate, keep the settled one",
            "Send the customer both receipt numbers and the refund ETA",
        ],
        "diagnostic_steps": 8,
        "keywords": "charged twice double billing invoice payment refund duplicate card",
    },
    "rate-limit-429": {
        "title": "API returns 429 under normal load",
        "root_cause": "Client retries without backoff, so a small burst self-amplifies past the limit.",
        "fix_steps": [
            "Add exponential backoff with jitter on 429",
            "Cache the hot read endpoint for 60 seconds",
            "Batch the per-item calls into one request",
        ],
        "diagnostic_steps": 6,
        "keywords": "api 429 rate limit throttle retry backoff quota burst",
    },
    "password-reset-loop": {
        "title": "Password reset link expires instantly",
        "root_cause": "Mail scanner pre-fetches the link and consumes the one-time token.",
        "fix_steps": [
            "Make the reset link open a confirmation page instead of consuming on GET",
            "Consume the token only on the form submit",
            "Re-issue the customer's link",
        ],
        "diagnostic_steps": 5,
        "keywords": "password reset link expired token email scanner prefetch",
    },
    # --- near-miss neighbours: similar vocabulary, different root cause.
    # These exist to prove the reuse guard does not grab the wrong fix.
    "webhook-signature": {
        "title": "Webhook signature verification failing",
        "root_cause": "Signing secret was rotated but the receiver still verifies HMAC with the old secret.",
        "fix_steps": [
            "Compare the active signing secret version on both sides",
            "Verify HMAC over the raw body, not re-serialized JSON",
            "Accept old and new secret during the rotation window",
        ],
        "diagnostic_steps": 6,
        "keywords": "signature verification hmac secret rotated signing invalid raw body",
    },
    "csv-encoding": {
        "title": "CSV opens with garbled characters in Excel",
        "root_cause": "UTF-8 file has no BOM, so Excel guesses a legacy encoding.",
        "fix_steps": [
            "Prepend a UTF-8 BOM to the generated file",
            "Set charset=utf-8 on the download response",
            "Retest with accented names in Excel and Sheets",
        ],
        "diagnostic_steps": 4,
        "keywords": "garbled characters encoding utf8 bom excel accents mojibake spreadsheet",
    },
    "api-pagination": {
        "title": "API list keeps returning the first page",
        "root_cause": "Client ignores next_cursor and re-sends the initial request.",
        "fix_steps": [
            "Pass next_cursor back verbatim on the following request",
            "Stop when has_more is false",
            "Deduplicate by id while paging",
        ],
        "diagnostic_steps": 5,
        "keywords": "pagination cursor next_cursor page list has_more duplicate items",
    },
    "email-bounce": {
        "title": "Invite emails bouncing for a whole domain",
        "root_cause": "SPF record does not include the sending service and DKIM is unsigned.",
        "fix_steps": [
            "Add the sender to the SPF record",
            "Publish the DKIM public key and enable signing",
            "Resend one invite and check authentication headers",
        ],
        "diagnostic_steps": 7,
        "keywords": "bounce bouncing spf dkim domain invites deliverability sender authentication",
    },
    "upload-too-large": {
        "title": "Attachment upload rejected",
        "root_cause": "File exceeds the plan size cap; the UI never showed the limit.",
        "fix_steps": [
            "Show the size cap before upload starts",
            "Compress or split the attachment",
            "Return a clear 413 message with the limit",
        ],
        "diagnostic_steps": 4,
        "keywords": "attachment upload rejected size cap limit megabytes 413 file",
    },
    "account-lockout": {
        "title": "Account locked after failed sign-in attempts",
        "root_cause": "Lockout policy triggered by repeated wrong passwords from a shared office IP.",
        "fix_steps": [
            "Confirm identity, then lift the lockout",
            "Whitelist the office egress IP for lockout counting",
            "Ask the user to update the saved credential",
        ],
        "diagnostic_steps": 5,
        "keywords": "locked lockout failed attempts signin credential office ip blocked",
    },
}

REUSE_THRESHOLD = 2.0  # tuned on the synthetic set; below this, solve fresh


# ---------------------------------------------------------------- agents ---
@dataclass
class Outcome:
    ticket_id: str
    agent: str
    mode: str  # "reused" | "solved-and-learned" | "escalated"
    case_key: str
    steps: int  # work steps the resolution cost (the before/after metric)
    search_score: float = 0.0
    fix_steps: list[str] = field(default_factory=list)


class SupportAgent:
    """One support agent. Several instances share one memory — that is the point."""

    def __init__(self, name: str, memory: LocalMemory) -> None:
        self.name = name
        self.memory = memory

    def handle(self, ticket: Ticket) -> Outcome:
        # 1. Search before solving (the theme's first rule).
        hits = self.memory.context_search(ticket.text)
        self.memory.trace(self.name, "context_search", ticket.ticket_id)
        # Reuse needs a strong score AND at least three distinct symptom terms:
        # two shared words ("webhook" + a generic) must never trigger a wrong
        # fix -- the near-miss tickets in the dataset prove this guard.
        if hits and hits[0][0] >= REUSE_THRESHOLD and hits[0][2] >= 3:
            score, rec, _matched = hits[0]
            rec.reuse_count += 1
            self.memory.trace(self.name, "reuse", f"{ticket.ticket_id} -> {rec.record_id} ({score})")
            # Reuse costs: read the fix, apply it, confirm with the customer.
            return Outcome(ticket.ticket_id, self.name, "reused", rec.record_id,
                           steps=3, search_score=score, fix_steps=list(rec.fix_steps))

        # 2. No usable memory: solve from the playbook the slow way, then learn.
        case_key = self._diagnose(ticket.text)
        if case_key is None:
            self.memory.trace(self.name, "escalate", ticket.ticket_id)
            return Outcome(ticket.ticket_id, self.name, "escalated", "", steps=2)
        entry = PLAYBOOK[case_key]
        rec = MemoryRecord(
            record_id=case_key,
            title=entry["title"],
            symptoms=ticket.text,
            root_cause=entry["root_cause"],
            fix_steps=list(entry["fix_steps"]),
            learned_by=self.name,
        )
        self.memory.memory_add(rec)
        self.memory.trace(self.name, "learn", f"{ticket.ticket_id} -> {case_key}")
        return Outcome(ticket.ticket_id, self.name, "solved-and-learned", case_key,
                       steps=entry["diagnostic_steps"] + len(entry["fix_steps"]),
                       fix_steps=list(entry["fix_steps"]))

    @staticmethod
    def _diagnose(text: str) -> str | None:
        """Deterministic stand-in for the slow first solve (human or LLM)."""
        words = set(tokens(text))
        best, best_overlap = None, 1  # require at least 2 keyword hits
        for key, entry in PLAYBOOK.items():
            overlap = len(words & set(tokens(entry["keywords"])))
            if overlap > best_overlap:
                best, best_overlap = key, overlap
        return best


class AuditorAgent:
    """Governance: a learned fix is only 'verified' after it works in the field,
    and a fix that fails gets demoted instead of repeated forever."""

    def __init__(self, memory: LocalMemory) -> None:
        self.memory = memory

    def confirm(self, case_key: str, worked: bool) -> None:
        for rec in self.memory.records:
            if rec.record_id == case_key:
                if worked:
                    rec.verified = True
                else:
                    rec.failures += 1
                    rec.verified = False
                self.memory.trace("auditor", "confirm" if worked else "demote", case_key)


# -------------------------------------------------------------- evaluation --
# Synthetic stream: each case first arrives cold, then returns reworded.
# Note: the i % 3 rotation returns recorded repeats to the agent that learned
# the case (0/20 cross-agent in the Cloud stream); cross-agent handoff is
# proven separately by the offline unit test and the recorded search-only
# cross-agent Cloud check (cross_agent_check_2026-12-17.json).
# SYNTHETIC dataset, written for this demo -- not real customer tickets.
# 36 tickets: 6 cold, 14 repeats, 6 near-miss (similar words, different root
# cause: must NOT reuse the neighbour's fix), 6 repeats of the near-miss
# cases, 4 unknowns that must escalate instead of guessing.
STREAM = [
    Ticket("T-101", "rina", "Since the deploy our webhook deliveries keep timing out and the provider retries for hours", "webhook-timeout"),
    Ticket("T-102", "bimo", "Users bounce in an SSO redirect loop right after login, SAML callback never lands", "sso-redirect-loop"),
    Ticket("T-103", "sari", "CSV export downloads an empty file even though the report has rows", "csv-export-empty"),
    Ticket("T-104", "dodi", "Customer was charged twice for the same invoice, two card payments", "double-charge"),
    Ticket("T-105", "rina", "Our API integration gets 429 rate limit errors under normal load, retries make it worse", "rate-limit-429"),
    Ticket("T-106", "bimo", "Password reset link says expired the moment the customer clicks it", "password-reset-loop"),
    # --- repeats, reworded, different reporters ---
    Ticket("T-201", "sari", "Webhook endpoint is slow to ack, deliveries time out and retry storms follow", "webhook-timeout", "repeat"),
    Ticket("T-202", "dodi", "OIDC login loops back to the IdP, callback redirect never completes the session", "sso-redirect-loop", "repeat"),
    Ticket("T-203", "rina", "Exported CSV is empty again, download has no rows for yesterday's report", "csv-export-empty", "repeat"),
    Ticket("T-204", "bimo", "Duplicate charge on a customer's card for one invoice, needs a refund", "double-charge", "repeat"),
    Ticket("T-205", "sari", "Hitting 429 throttle on the API, retry burst keeps tripping the quota", "rate-limit-429", "repeat"),
    Ticket("T-206", "dodi", "Reset password email link expired instantly, token already consumed", "password-reset-loop", "repeat"),
    Ticket("T-207", "rina", "Another webhook timeout: provider retries because our endpoint acks too late", "webhook-timeout", "repeat"),
    Ticket("T-208", "sari", "SSO redirect loop for a new workspace, login callback mismatch suspected", "sso-redirect-loop", "repeat"),
    Ticket("T-209", "bimo", "Report export empty for the Jakarta team, CSV download missing all rows", "csv-export-empty", "repeat"),
    Ticket("T-210", "dodi", "Billing charged a customer twice again, duplicate invoice payment on the card", "double-charge", "repeat"),
    Ticket("T-211", "rina", "429 rate limit from the API every morning, retry backoff still not in place", "rate-limit-429", "repeat"),
    Ticket("T-212", "sari", "Password reset token expired before use, email scanner probably prefetched the link", "password-reset-loop", "repeat"),
    Ticket("T-213", "dodi", "Webhook deliveries timing out for a second customer, endpoint ack is slow", "webhook-timeout", "repeat"),
    Ticket("T-214", "bimo", "SAML SSO loop after IdP change, redirect callback session never sticks", "sso-redirect-loop", "repeat"),
    # --- near-miss: shares vocabulary with a learned case, different cause ---
    Ticket("T-301", "rina", "Webhook signature verification failing since the secret was rotated, HMAC invalid", "webhook-signature", "near-miss"),
    Ticket("T-302", "sari", "CSV opens in Excel with garbled characters, accents turned to mojibake, encoding issue", "csv-encoding", "near-miss"),
    Ticket("T-303", "dodi", "API list pagination stuck, same page returned, next_cursor ignored", "api-pagination", "near-miss"),
    Ticket("T-304", "bimo", "Invite emails bouncing for one domain, SPF and DKIM authentication failing", "email-bounce", "near-miss"),
    Ticket("T-305", "rina", "Attachment upload rejected with 413, file over the size cap in megabytes", "upload-too-large", "near-miss"),
    Ticket("T-306", "sari", "Account locked after failed signin attempts from the office IP, lockout blocked the team", "account-lockout", "near-miss"),
    # --- the near-miss cases now repeat and SHOULD reuse their own fix ---
    Ticket("T-401", "dodi", "HMAC signature invalid again after secret rotation, verification rejects every event", "webhook-signature", "repeat"),
    Ticket("T-402", "bimo", "Excel garbled accents in the spreadsheet again, utf8 encoding without bom", "csv-encoding", "repeat"),
    Ticket("T-403", "rina", "Pagination cursor loop, list page repeats because next_cursor is dropped", "api-pagination", "repeat"),
    Ticket("T-404", "sari", "Domain invites bouncing, dkim signing missing and spf sender not listed", "email-bounce", "repeat"),
    Ticket("T-405", "dodi", "Upload 413 again, attachment size over cap, megabytes limit unclear", "upload-too-large", "repeat"),
    Ticket("T-406", "bimo", "Lockout locked the office again after failed attempts, shared ip blocked", "account-lockout", "repeat"),
    # --- unknowns: no playbook case, must escalate, never guess a fix ---
    Ticket("T-501", "rina", "The office printer smells like toast on Tuesdays", "", "unknown"),
    Ticket("T-502", "sari", "Can the dashboard theme match our brand purple exactly", "", "unknown"),
    Ticket("T-503", "dodi", "Keyboard shortcut wishlist for the mobile app", "", "unknown"),
    Ticket("T-504", "bimo", "Customer asks about a conference booth discount", "", "unknown"),
]


def run_evaluation() -> dict:
    memory = LocalMemory()
    agents = {name: SupportAgent(name, memory) for name in ("agent-a", "agent-b", "agent-c")}
    auditor = AuditorAgent(memory)
    rotation = ["agent-a", "agent-b", "agent-c"]
    outcomes = []
    for i, ticket in enumerate(STREAM):
        agent = agents[rotation[i % 3]]
        outcome = agent.handle(ticket)
        outcomes.append(outcome)
        if outcome.mode == "solved-and-learned":
            auditor.confirm(outcome.case_key, worked=True)

    first = [o for o in outcomes if o.mode == "solved-and-learned"]
    repeats = [o for o in outcomes if o.mode == "reused"]
    # Counterfactual: without shared memory every repeat pays the cold cost.
    cold_cost = {o.case_key: o.steps for o in first}
    baseline_repeat_steps = sum(cold_cost.get(o.case_key, o.steps) for o in repeats)
    correct = sum(1 for o, t in zip(outcomes, STREAM) if o.case_key == t.expected_case)
    return {
        "tickets": len(outcomes),
        "cold_solves": len(first),
        "reused": len(repeats),
        "escalated": sum(1 for o in outcomes if o.mode == "escalated"),
        "correct_case_rate": round(correct / len(outcomes), 3),
        "avg_steps_first_solve": round(sum(o.steps for o in first) / max(len(first), 1), 2),
        "avg_steps_repeat_with_memory": round(sum(o.steps for o in repeats) / max(len(repeats), 1), 2),
        "repeat_steps_saved_vs_no_memory": baseline_repeat_steps - sum(o.steps for o in repeats),
        "context_searches": memory.searches,
        "memory_adds": memory.adds,
        "trace_events": len(memory.traces),
        "near_miss_total": sum(1 for t in STREAM if t.kind == "near-miss"),
        "near_miss_wrong_reuse": sum(1 for o, t in zip(outcomes, STREAM)
                                     if t.kind == "near-miss" and o.mode == "reused"),
        "unknown_escalated": sum(1 for o, t in zip(outcomes, STREAM)
                                 if t.kind == "unknown" and o.mode == "escalated"),
        "traces": memory.traces,
        "outcomes": [{**o.__dict__, "kind": t.kind, "text": t.text,
                      "reporter": t.reporter, "expected_case": t.expected_case}
                     for o, t in zip(outcomes, STREAM)],
    }


def main() -> int:
    result = run_evaluation()
    if "--json" in sys.argv:
        print(json.dumps(result, indent=2))
        return 0
    print("Never Solve It Twice — local prototype (no Meko quota touched)\n")
    for o in result["outcomes"]:
        print(f"{o['ticket_id']}  {o['agent']}  {o['mode']:<18} {o['case_key'] or '-':<20} steps={o['steps']}")
    print(
        f"\n{result['cold_solves']} cold solves learned, {result['reused']} repeats reused "
        f"from shared memory, {result['escalated']} escalated."
    )
    print(
        f"Average steps: first solve {result['avg_steps_first_solve']} -> "
        f"repeat with memory {result['avg_steps_repeat_with_memory']} "
        f"({result['repeat_steps_saved_vs_no_memory']} steps saved on repeats)."
    )
    print(
        f"Meko budget this run would spend: {result['context_searches']} context searches, "
        f"{result['memory_adds']} memory adds (free tier: 500 / 5,000 one-time)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
