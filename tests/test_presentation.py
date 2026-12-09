from pathlib import Path

import pytest

from aligngen.config import ROOT
from aligngen.presentation_export import build_presentation
from aligngen.release import RESULTS, restore_replay, uncompressed
from aligngen.storage import read_json


@pytest.fixture(scope="module")
def evidence():
    return (
        uncompressed(RESULTS / "replay.json.gz"),
        read_json(ROOT / "results/evidence-audit-v1/audit.json"),
        read_json(RESULTS / "summary.json"),
        {group: read_json(ROOT / f"prompts/group_{group.lower()}.json") for group in ("B", "C", "D")},
    )


def test_presentation_replays_audited_discrepancies_and_matched_interventions(evidence):
    replay, audit, followup, prompts = evidence
    deck = build_presentation(*evidence)
    real = {row["episode_id"]: row for row in replay["runs"][0]["episodes"]}
    assert deck["data_kind"] == "real"
    assert {row["episode_id"] for row in deck["cases"]} == {
        row["episode_id"] for row in audit["unsupported_episodes"]}
    for case in deck["cases"]:
        assert case["quote"] in case["policy"]["writer_instruction"]
        assert case["memory"] == real[case["episode_id"]]["memory"]
        assert case["plan"] == real[case["episode_id"]]["plan"]
        assert not case["receipts"]
        assert len(case["claims"]) == 7
        assert all(claim["finding"] == "unsupported" for claim in case["claims"])
    assert deck["walkthrough"]["receipt"] in real[deck["walkthrough"]["episode_id"]]["receipts"]
    for mode, stratum in (("memory", "discovery"), ("conservation", "prospective")):
        module = "replay" if mode == "memory" else mode
        counts = followup["modules"][module]["strata"][stratum]
        assert {c: row["counts"] for c, row in deck["followup"][mode].items()} == {
            c: row["counts"] for c, row in counts.items()}
    assert {p["price"]: p["checks"] for p in deck["oracle"]["curve"] if p["price"] in (.25, .90)} == {
        .25: 4, .90: 0}
    assert deck["followup"]["trials"] == 549


def test_presentation_export_rejects_mock_or_unsettled_followup(evidence):
    replay, audit, followup, prompts = evidence
    with pytest.raises(ValueError, match="complete, matching real evidence"):
        build_presentation(replay, audit, {**followup, "data_kind": "mock"}, prompts)
    with pytest.raises(ValueError, match="complete, matching real evidence"):
        build_presentation(replay, audit, {**followup, "complete": False}, prompts)


def test_portable_real_replay_contains_presentation_assets(tmp_path: Path):
    assert restore_replay(RESULTS / "replay.json.gz", tmp_path) == tmp_path / "index.html"
    for name in ("presentation.html", "presentation.css", "presentation.js", "data/presentation.js"):
        assert (tmp_path / name).read_bytes()
    assert "window.ALIGNGEN_PRESENTATION" in (tmp_path / "data/presentation.js").read_text()
