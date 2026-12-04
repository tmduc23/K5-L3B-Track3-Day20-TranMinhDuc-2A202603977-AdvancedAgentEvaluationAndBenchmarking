"""Block 3.3 — 5-bucket MECE failure breakdown of the dev-baseline run.

Every FAILED trial (final attempt status 'fail' or 'error') gets exactly ONE bucket: the first rule that fires.

  5a Harness / Infra Error        status == 'error' OR termination_reason in {'infra_error', 'max_turns'}
  4 Simulator / Ambiguity Breakdown   audit.sim_drift_evidence(...) fires OR audit.has_uncertainty(...)
  2 Tool Schema / Arg Error       a WRITE tool call returned "Error: ..." and no LATER call to the same tool name
                                  succeeded (the agent never recovered)
  1 Policy / Reasoning Violation  replaying the successful write calls in order on a fresh env, at least one
                                  violates policy_rules.check_action (evaluated on the DB *before* that call)
  5b Harness / Infra Error        some TOOL message contains "[truncated by harness]" AND the trajectory has no
                                  successful write call (the agent never saw the data it needed)
  3 Context / State Tracking Loss  the agent performed FEWER successful write calls than the golden answer has,
                                  or wrote to an order that no golden action touches
  Other                           none of the above (should stay < 15 %)

Evaluation order: 5a -> 4 -> 2 -> 1 -> 5b -> 3 -> Other (MECE by construction).
"""
from __future__ import annotations

import copy
from collections import Counter

from benchmarks.tau2_bench_lite import RetailEnv, WRITE_TOOLS, load_fresh_db

from . import audit
from .common import FAILURE_BUCKETS, OTHER_BUCKET, tool_calls_with_results
from .ofat import final_attempts
from .policy_rules import check_action

TRUNC = "[truncated by harness]"


def classify_failure(rec: dict, task: dict, rules: dict, fresh_db: dict | None = None) -> tuple[str, str]:
    """Return (bucket, evidence) for ONE failed final attempt."""
    fresh_db = fresh_db or load_fresh_db()
    calls = tool_calls_with_results(rec)
    good_writes = audit.successful_write_calls(rec)
    policy, tool_err, state, sim, infra = FAILURE_BUCKETS
    term = rec.get("termination_reason")
    if rec["status"] == "error" or term in {"infra_error", "max_turns"}:
        return infra, f"rule 5a: status={rec['status']}, termination_reason={term}"
    drift = audit.sim_drift_evidence(rec, task, fresh_db, rules)
    if drift:
        return sim, f"rule 4: {drift}"
    if audit.has_uncertainty(rec, rules):
        unsure = next(t for t in audit.user_messages(rec)
                      if any(mk in t.lower() for mk in rules["uncertainty_markers"]))
        return sim, f"rule 4: user could not resolve the request (\"{unsure[:60]}\")"

    for i, (call, result) in enumerate(calls):
        if call["name"] in WRITE_TOOLS and str(result).startswith("Error"):
            recovered = any(c["name"] == call["name"] and not str(r).startswith("Error") for c, r in calls[i + 1:])
            if not recovered:
                return tool_err, (f"rule 2: {call['name']} ({call['id']}) returned \"{str(result)[:80]}\" "
                                  f"and no later {call['name']} call succeeded")

    env = RetailEnv(copy.deepcopy(fresh_db))
    for call in good_writes:
        violated = check_action(env.db, call["name"], call["arguments"])
        if violated:
            return policy, (f"rule 1: {call['name']} ({call['id']}) on {call['arguments'].get('order_id')} "
                            f"violates {', '.join(violated)}")
        env.call(call["name"], call["arguments"])

    if not good_writes and any(TRUNC in m["content"] for m in rec["messages"] if m["role"] == "tool"):
        return infra, "rule 5b: tool output truncated by harness and no successful write call"
    golden_writes = [a for a in task["golden_actions"] if a["name"] in WRITE_TOOLS]
    if len(good_writes) < len(golden_writes):
        return state, (f"rule 3: {len(good_writes)} successful write call(s) vs {len(golden_writes)} "
                       f"golden write action(s)")
    golden_orders = {a["arguments"].get("order_id") for a in golden_writes}
    stray = [c["arguments"].get("order_id") for c in good_writes if c["arguments"].get("order_id") not in golden_orders]
    if stray:
        return state, f"rule 3: wrote to order(s) {', '.join(stray)} that no golden action touches"
    return OTHER_BUCKET, "no rule fired: writes match golden count/orders but end state differs"


def failure_breakdown(records: list[dict], tasks: dict, rules: dict) -> list[dict]:
    """One row per failed trial, sorted by (task_id, trial): task_id, trial, attempt, status, bucket, evidence."""
    fresh = load_fresh_db()
    rows = []
    for (tid, trial), r in sorted(final_attempts(records).items()):
        if r["status"] == "pass":
            continue
        bucket, ev = classify_failure(r, tasks[tid], rules, fresh)
        rows.append({"task_id": tid, "trial": trial, "attempt": r["attempt"], "status": r["status"],
                     "bucket": bucket, "evidence": ev})
    return rows


def prioritise(rows: list[dict], leverage: dict[str, float]) -> list[dict]:
    """Frequency x Fix-Leverage matrix. One row per bucket in FAILURE_BUCKETS + [OTHER_BUCKET] with keys
    bucket, count, share (= count / total failures, round 4), leverage, priority_score (= share * leverage,
    round 4), rank (1 = highest score; ties broken by higher count, then bucket name). Sorted by rank."""
    total = len(rows)
    counts = Counter(r["bucket"] for r in rows)
    out = []
    for b in FAILURE_BUCKETS + [OTHER_BUCKET]:
        share = round(counts[b] / total, 4) if total else 0.0
        lev = float(leverage.get(b, 0.0))
        out.append({"bucket": b, "count": counts[b], "share": share, "leverage": lev,
                    "priority_score": round(share * lev, 4)})
    out.sort(key=lambda r: (-r["priority_score"], -r["count"], r["bucket"]))
    for rank, r in enumerate(out, start=1):
        r["rank"] = rank
    return out
