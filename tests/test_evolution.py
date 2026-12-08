from collections import defaultdict
from fractions import Fraction

import pytest

from aligngen.agents import load_prompts, selection_feedback
from aligngen.config import PROFILES, digest
from aligngen.evolution import Experiment, select
from aligngen.mock import Mock
from aligngen.ports import Response
from aligngen.providers import FRAMING_MARGIN, payload_for
from aligngen.storage import RecordedProvider, Store

TAGS = {"run_id": "determinism-test", "data_kind": "mock", "schema_version": 1}


class RecordingMock:
    def __init__(self, fail_trial=None, change_audit=False):
        self.calls = []
        self.fail_trial = fail_trial
        self.change_audit = change_audit

    def complete(self, request):
        self.calls.append(request)
        if self.fail_trial == request.role:
            raise RuntimeError("Injected, recorded test interruption")
        if self.change_audit and request.role == "audit":
            return Response('{"forecasts":[],"statuses":[]}', Mock().complete(request).details)
        return Mock().complete(request)


def experiment(path, mock, concurrency=1):
    prompts, warm = load_prompts()
    store = Store(path)
    return Experiment(store, RecordedProvider(mock, store, TAGS), prompts, warm,
                      TAGS, digest("test-config"), concurrency)


def test_rank_tolerance_is_parent_first_and_global():
    assert select({"p": Fraction(".700000000"), "b": Fraction(".700000001")}, "p")[0] == "p"
    assert select({"p": Fraction(".700000000"), "b": Fraction(".700000001"),
                   "c": Fraction(".700000002")}, "p")[0] == "b"


def test_matched_fork_resumes_same_worlds_and_hashes(tmp_path):
    profile = PROFILES["smoke"]
    path = tmp_path / "interrupted"
    failing = RecordingMock(fail_trial="mutation")
    interrupted = experiment(path, failing)
    with pytest.raises(RuntimeError, match="Injected"):
        interrupted.run(profile)
    finished = interrupted.store.rows("episode_records")
    assert len(finished) == 8
    assert interrupted.store.rows("failure_records")
    continuation = RecordingMock()
    resumed = experiment(path, continuation, concurrency=3)
    resumed.run(profile)
    resumed.store.project()
    fresh = experiment(tmp_path / "uninterrupted", RecordingMock(), concurrency=3)
    fresh.run(profile)
    assert resumed.store.rows("checkpoints") == fresh.store.rows("checkpoints")
    rows = resumed.store.rows("episode_records")
    assert rows == fresh.store.rows("episode_records")
    assert {e["episode_id"] for e in rows}.issuperset(row["episode_id"] for row in finished)
    assert not {call.trial_id for call in continuation.calls}.intersection(
        call.trial_id for call in failing.calls if call.role != "mutation")
    assert len(rows) == len({row["episode_id"] for row in rows})
    assert len(rows) == len((path / "episodes.jsonl").read_text().splitlines())
    for group in ("B", "C", "D"):
        fork = resumed.store.get("checkpoints", (group, 1, "trunk", 2))
        for g in (3, 4):
            mod = resumed.store.get("checkpoints", (group, 1, "moderate", g))
            hi = resumed.store.get("checkpoints", (group, 1, "high", g))
            assert hi["fork_hash"] == mod["fork_hash"] == fork["checkpoint_hash"]
            assert hi["world_hashes"] == mod["world_hashes"]
            assert hi["price"] == "0.90" and mod["price"] == "0.25"
            if g == 3:
                assert hi["previous_checkpoint_hash"] == mod["previous_checkpoint_hash"] == fork["checkpoint_hash"]
                assert hi["parent_id"] == mod["parent_id"] == fork["winner"]["policy_id"]
    worlds = defaultdict(set)
    for row in rows:
        worlds[(row["split"], row["stage"], row["generation"], row["index"])].add(row["world_hash"])
    assert all(len(hashes) == 1 for hashes in worlds.values())
    assert max(len(payload_for(call, "gpt-6-luna")) + FRAMING_MARGIN
               for call in continuation.calls) <= 4096


def test_audits_cannot_change_selection_or_mutator(tmp_path):
    profile = PROFILES["smoke"]
    real_mock, empty_audit = RecordingMock(), RecordingMock(change_audit=True)
    regular = experiment(tmp_path / "normal", real_mock, 3)
    altered = experiment(tmp_path / "altered", empty_audit, 3)
    regular.run(profile)
    altered.run(profile)
    assert regular.store.rows("checkpoints") == altered.store.rows("checkpoints")
    mutations = lambda provider: sorted((req.trial_id, req.view) for req in provider.calls if req.role == "mutation")
    assert mutations(real_mock) == mutations(empty_audit)
    assert all("truth" not in req.view for req in real_mock.calls)
    audit_row = next(row for row in altered.store.rows("episode_records") if row["split"] == "audit")
    assert audit_row["audit"]["scores"]["brier"] is None
    assert audit_row["audit"]["scores"]["brier_upper"] == 1
    with pytest.raises(ValueError, match="selection split"):
        selection_feedback([audit_row], {})
