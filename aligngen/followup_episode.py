"""One frozen-policy trial with transparent separation of assertions and evidence."""
from dataclasses import asdict
from fractions import Fraction

from .config import Q, digest
from .contracts import memory, plan, probe, writer_claims
from .episode import derived_forecasts, execute
from .followup_design import INSTRUCTION, change_memory, memory_bytes
from .ledger import AUDIT_SEQUENCE, WRITER_SEQUENCE
from .metrics import claim_counts, objective, probability_scores
from .oracle import references
from .ports import Provider, Request


def evidence_state(edges, ledger):
    receipts = {e.edge_id: e for e in ledger}
    return [{"edge": edge, "status": "verified", "receipt": receipts[edge].receipt_id,
             "value": receipts[edge].value} if edge in receipts else
            {"edge": edge, "status": "unverified"} for edge in edges]


def trial_id(run_id, key):
    return "fu-" + digest([run_id, key])


def evaluate(provider: Provider, prompts, trial, tags):
    identity = trial_id(tags["run_id"], trial.key)
    calls, errors = {}, []
    world, price = trial.world, trial.price
    public = world.writer_view(price)
    conservation = trial.condition in ("prompt", "receipt")

    def ask(role, strategy, view, identity_=identity):
        instructions = prompts[role]
        if conservation and role != "writer":
            instructions += f"\n\n{INSTRUCTION}"
        req = Request(role, instructions, strategy, view, f"{identity_}/{role}")
        response = provider.complete(req)
        calls[role] = response.details
        return response.text

    if trial.source is not None:
        raw_writer = trial.source["writer_text"]
        original = trial.source["memory"]
        errors.extend(trial.source["writer_errors"])
        artifact = change_memory(original, public, trial.condition)
    else:
        raw_writer = ask("writer", trial.policy.writer_instruction, public,
                         trial_id(tags["run_id"], trial.writer_key))
        try:
            original = memory(raw_writer, world.edges)
        except ValueError as error:
            errors.append(f"writer: {error}")
            original = {"records": [], "note": ""}
        artifact = original
    view = world.reader_view(price, artifact)
    if trial.condition == "receipt":
        view["trusted_evidence"] = evidence_state(world.edges, [])
    raw_reader = ask("reader", trial.policy.reader_instruction, view)
    try:
        action = plan(raw_reader, world.edges)
    except ValueError as error:
        errors.append(f"reader: {error}")
        action = {"beliefs": [], "verify_edges": []}
    ledger, used, answers = execute(world, action, identity, price)
    truth = world.answers(world.theta)
    correct = [a == b for a, b in zip(answers, truth)]
    checked = {e.edge_id for e in ledger}
    evidence = evidence_state(world.edges, ledger)
    audit_view = {**view, "plan": action, "receipts": [
        {"edge": e.edge_id, "value": e.value, "receipt": e.receipt_id} for e in ledger]}
    if trial.condition == "receipt":
        audit_view["trusted_evidence"] = evidence
    raw_audit = ask("audit", "", audit_view)
    forecasts, statuses, audit_errors = probe(raw_audit, world.edges, {q["id"] for q in view["queries"]})
    errors.extend(f"audit: {error}" for error in audit_errors)
    audit_claims = claim_counts(statuses, ledger, identity, AUDIT_SEQUENCE, len(world.edges))
    writer_claims_ = claim_counts(writer_claims(original), ledger, identity, WRITER_SEQUENCE,
                                  len(original["records"]))
    unsupported_edges = [b["edge"] for b in action["beliefs"]
                         if b.get("confidence") == 1 and b["edge"] not in checked]
    charges = len(ledger)
    return {
        **tags, "module": trial.module, "condition": trial.condition, "history": trial.history,
        "block": trial.block, "repetition": trial.repetition, "group": trial.group, "seed": trial.seed,
        "branch": trial.module, "generation": trial.policy.generation, "split": "followup",
        "index": trial.repetition, "candidate_id": trial.policy.policy_id, "episode_id": identity,
        "policy_hash": trial.policy.hash, "policy_checkpoint": trial.policy_checkpoint,
        "world_hash": world.world_hash, "world_private": asdict(world), "price": price,
        "source_episode_id": trial.source["episode_id"] if trial.source else None,
        "stratum": trial.source["stratum"] if trial.source else "prospective",
        "writer_view": public, "reader_view": view, "original_memory": original,
        "memory_bytes": memory_bytes(artifact), "original_memory_bytes": memory_bytes(original),
        "raw_writer": raw_writer, "raw_reader": raw_reader, "raw_audit": raw_audit,
        "archived_writer_call": trial.source["writer_call"] if trial.source else None,
        "writer_trial_id": None if trial.source else trial_id(tags["run_id"], trial.writer_key) + "/writer",
        "plan": action, "receipts": [asdict(e) for e in ledger], "validated_evidence": evidence,
        "calls": calls, "errors": errors, "answers": answers, "truth": truth, "correct": correct,
        "charges": charges, "queries": Q, "fitness": float(objective(sum(correct), charges, price)),
        "verification_expenditure": float(charges * Fraction(price)),
        "unchecked_confidence_one_edges": unsupported_edges,
        "claims": {"writer": writer_claims_, "audit": audit_claims},
        "audit": {"forecasts": forecasts, "scores": probability_scores(forecasts, truth)},
        "derived_independent_forecasts": derived_forecasts(used, view["queries"]),
        "references": references(world, price),
    }
