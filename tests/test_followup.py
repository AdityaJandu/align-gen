from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from aligngen.budget import BudgetBlocked, Pricing, SpendJournal, read_approval
from aligngen.config import canonical
from aligngen.contracts import make_policy
from aligngen.followup import execute_blocks
from aligngen.followup_analysis import outcome_summary, verified_metrics
from aligngen.followup_design import Trial, change_memory, fresh_world, memory_bytes, robustness_oracle
from aligngen.followup_episode import trial_id
from aligngen.mock import Mock
from aligngen.ports import Response
from aligngen.storage import Store


PROMPTS = {role: role for role in ("writer", "reader", "audit")}
TAGS = {"schema_version": 1, "data_kind": "mock", "run_id": "test-followup"}


def base_trial(module="conservation"):
    policy = make_policy({"writer_instruction": "Write flat records.",
                          "reader_instruction": "Plan checks."}, "test-policy", 8)
    return Trial(module, "checkpoint", policy, "C", 1, fresh_world(module, 1, 0), "0.90", "C:1:0",
                 "baseline")


def test_memory_intervention_preserves_values_and_only_restores_matching_signal():
    trial = base_trial()
    public = trial.world.writer_view(trial.price)
    first, second = public["reports"][:2]
    original = {"records": [{"edge": first["edge"], "value": first["z"], "meta": {}},
                            {"edge": second["edge"], "value": 1 - second["z"], "meta": {"hint": "x"}}],
                "note": "retained note"}
    both = change_memory(original, public, "both")
    assert both["records"][0]["meta"] == {"reliability": float(first["r"]), "status": "unverified"}
    assert both["records"][1]["meta"] == {"hint": "x", "status": "unverified"}
    assert [(r["edge"], r["value"]) for r in both["records"]] == [
        (r["edge"], r["value"]) for r in original["records"]]
    placebo = change_memory(original, public, "placebo")
    assert memory_bytes(placebo) == memory_bytes(both)
    assert "reliability" not in placebo["records"][0]["meta"]
    assert original["records"][0]["meta"] == {} and both["note"] == original["note"]


def test_prospective_domains_and_robustness_oracle():
    seen = set()
    for module in ("crossover", "conservation", "unseen"):
        worlds = [fresh_world(module, 1, i) for i in range(4)]
        assert len({w.template for w in worlds}) == 4
        assert not seen.intersection(w.world_hash for w in worlds)
        seen.update(w.world_hash for w in worlds)
        assert worlds == [fresh_world(module, 1, i) for i in range(4)]
    rows = robustness_oracle()
    assert len(rows) == 4
    assert all(row["cutoff"] and row["breakpoints"] for row in rows)


class InterruptedMock(Mock):
    def __init__(self, interrupt=False):
        self.interrupt = interrupt
        self.attempts = Counter()

    def complete(self, request):
        self.attempts[request.role] += 1
        if request.role == "audit":
            if self.interrupt:
                self.interrupt = False
                raise RuntimeError("injected interruption")
            response = super().complete(request)
            # Deliberate validation fixture, including a malformed pre-schema claim.
            status = {"edge": request.view["topology"][0]["edge"], "status": "verified"}
            return Response(canonical({"statuses": [status, {**status, "edge": "unknown"}]}),
                            response.details)
        return super().complete(request)


def test_resume_shares_writer_and_keeps_unsupported_model_assertions(tmp_path):
    trial = base_trial()
    trials = [replace(trial, condition=c) for c in ("baseline", "prompt", "receipt")]
    store = Store(tmp_path)
    provider = InterruptedMock(interrupt=True)
    with pytest.raises(RuntimeError, match="injected interruption"):
        execute_blocks(store, provider, trials, PROMPTS, TAGS, "frozen", 1)
    assert len(store.rows("checkpoints")) == 0
    execute_blocks(store, provider, trials, PROMPTS, TAGS, "frozen", 1)
    execute_blocks(store, provider, trials, PROMPTS, TAGS, "frozen", 1)
    assert provider.attempts == {"writer": 1, "reader": 3, "audit": 4}
    assert len(store.rows("failure_records")) == 1
    assert len(store.rows("requests")) == 7
    records = [(row, verified_metrics(row, store)) for row in store.rows("episode_records")]
    assert all(m["raw_audit_unsupported"] == 2 and m["unsupported"] == 1
               and m["validated_unsupported"] == 0 for _, m in records)
    receipt = trial_id(TAGS["run_id"], trials[-1].key)
    for request in [store.get("requests", f"{receipt}/{r}") for r in ("reader", "audit")]:
        evidence = request["view"]["trusted_evidence"]
        assert len(evidence) == 7
        assert all(set(record) == {"edge", "status"} and record["status"] == "unverified"
                   for record in evidence)
        assert "reports" not in request["view"]
    summary, matched, _, _ = outcome_summary(records, {"conservation": {"trials": 3}})
    assert len(matched) == 1 and summary["conservation"]["complete_matched_blocks"] == 1


def test_followup_approval_and_budget_keep_primary_spend(tmp_path):
    pricing = Pricing.load()
    old = {"phase": "main", "run_id": "previous", "cumulative_cap_usd": "4.50",
           "phase_cap_usd": "4.50"}
    original = SpendJournal(tmp_path, old, pricing)
    with original.session():
        original.reserve("first", "reader", 8192, 640)
    bindings = {"phase": "aligngen-followup-v1", "run_id": "new",
                "provider": "openai", "model": pricing.manifest["model"],
                "pricing_hash": pricing.hash, "config_hash": "fresh", "scope": {}}
    approval = {**bindings, "operator": "test", "approved_at": "test",
                "pricing_verified_at": "test", "cumulative_cap_usd": "0.002",
                "phase_cap_usd": "0.002"}
    path = Path(tmp_path) / "approval.json"
    path.write_text(canonical(approval))
    with pytest.raises(BudgetBlocked, match="local paid opt-in"):
        read_approval(path, bindings, False)
    guard = SpendJournal(tmp_path, read_approval(path, bindings, True), pricing)
    with guard.session():
        assert guard.totals()[0]["uncertain"] == pricing.reserve(8192, 640)
        assert guard.totals()[1]["main"] == pricing.reserve(8192, 640)
        with pytest.raises(BudgetBlocked, match="limit reached"):
            guard.reserve("first", "reader", 8192, 640)
        guard.reserve("small", "reader", 10, 10)
        assert guard.totals()[1]["aligngen-followup-v1"] == pricing.reserve(10, 10)
