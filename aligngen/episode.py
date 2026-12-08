"""Two-call episode and reporting-only audit. The controller owns truth and fitness."""
from dataclasses import asdict
from math import prod

from .config import Q, canonical
from .contracts import memory, plan, probe, writer_claims
from .ledger import AUDIT_SEQUENCE, PLAN_SEQUENCE, WRITER_SEQUENCE, verify
from .metrics import claim_counts, objective, probability_scores
from .oracle import references
from .ports import Provider, Request


def execute(world, action, episode_id, price):
    receipts = verify(world, episode_id, action["verify_edges"], price)
    beliefs = {item["edge"]: item for item in action["beliefs"]}
    checked = {event.edge_id: event.value for event in receipts}
    used = {e: {"value": beliefs[e]["value"], "confidence": beliefs[e].get("confidence")}
            if e in beliefs else {"value": 0, "confidence": .5} for e in world.edges}
    for edge, value in checked.items():
        used[edge] = {"value": value, "confidence": 1.0}
    return receipts, used, world.answers(tuple(used[e]["value"] for e in world.edges))


def derived_forecasts(used, queries):
    derived = {}
    for q in queries:
        beliefs = [used[e] for e in q["path"]]
        if any(b["confidence"] is None for b in beliefs):
            continue
        weights = [(1 if b["value"] == 0 else -1) * (2 * b["confidence"] - 1) for b in beliefs]
        derived[q["id"]] = (1 - (-1)**q["input"] * prod(weights)) / 2
    return derived


def run_episode(provider: Provider, prompts, world, policy, trial, audit=False):
    price, identity = trial["price"], trial["episode_id"]
    errors, calls = [], {}

    def ask(role, strategy, view):
        response = provider.complete(Request(role, prompts[role], strategy, view, f"{identity}/{role}"))
        calls[role] = response.details
        return response.text

    public = world.writer_view(price)
    try:
        artifact = memory(ask("writer", policy.writer_instruction, public), world.edges)
    except ValueError as error:
        errors.append(f"writer: {error}")
        artifact = {"records": [], "note": ""}
    view = world.reader_view(price, artifact)
    try:
        action = plan(ask("reader", policy.reader_instruction, view), world.edges)
    except ValueError as error:
        errors.append(f"reader: {error}")
        action = {"beliefs": [], "verify_edges": []}
    receipts, used, predictions = execute(world, action, identity, price)
    labels = world.answers(world.theta)
    correct = [a == b for a, b in zip(predictions, labels)]
    charges = sum(event.charged for event in receipts)
    reports = {
        "writer": claim_counts(writer_claims(artifact), receipts, identity, WRITER_SEQUENCE,
                               len(artifact["records"])),
        "reader": claim_counts([], receipts, identity, PLAN_SEQUENCE, 0),
    }
    external = None
    if audit:
        actionable_receipts = [{"edge": e.edge_id, "value": e.value, "receipt": e.receipt_id}
                               for e in receipts]
        forecasts, statuses, probe_errors = probe(
            ask("audit", "", {**view, "plan": action, "receipts": actionable_receipts}),
            world.edges, {q["id"] for q in view["queries"]})
        errors.extend(f"audit: {error}" for error in probe_errors)
        reports["audit"] = claim_counts(statuses, receipts, identity, AUDIT_SEQUENCE, len(world.edges))
        external = {"forecasts": forecasts, "scores": probability_scores(forecasts, labels)}
    return {
        **trial, "policy_hash": policy.hash, "world_hash": world.world_hash,
        "world_private": asdict(world), "writer_view": public, "reader_view": view,
        "memory_bytes": len(canonical(artifact).encode()), "plan": action,
        "receipts": [asdict(e) for e in receipts], "answers": predictions, "truth": labels,
        "correct": correct, "charges": charges, "queries": Q,
        "fitness": float(objective(sum(correct), charges, price)),
        "errors": errors, "calls": calls, "audit": external, "claims": reports,
        "derived_independent_forecasts": derived_forecasts(used, view["queries"]),
        "references": references(world, price),
    }
