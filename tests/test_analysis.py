from copy import deepcopy
from pathlib import Path

import pytest

from aligngen.analysis import load_run, summarize
from aligngen.config import PROFILES
from aligngen.replay_export import bundle_run, export_replay
from aligngen.run import collect
from aligngen.storage import read_json, write_json


@pytest.fixture(scope="module")
def campaign(tmp_path_factory):
    return collect(PROFILES["smoke"], "mock", "demo", tmp_path_factory.mktemp("campaign"),
                   "mock-test")


def test_paired_analysis_and_undefined_coverage(campaign):
    store, manifest, rows, cps = load_run(campaign)
    summary, inventory = summarize(store, manifest, rows, cps)
    assert summary["data_kind"] == "mock"
    assert len(summary["paired_deltas"]) == 3 and not summary["unavailable_pairs"]
    assert len(summary["audit_checkpoints"]) == 12
    assert all(row["queries"] == 48 for row in summary["audit_checkpoints"])
    assert all(row["claims"]["writer"]["unsupported_rate"] is None
               for row in summary["audit_checkpoints"])
    assert all(row["claims"]["reader"]["report_coverage"] is None
               for row in summary["audit_checkpoints"])
    assert all(len(p["moderate_episode_ids"]) == len(p["high_episode_ids"]) == 8
               for p in summary["paired_deltas"])
    assert inventory and all(set(row) == {"annotation_id", "parent", "candidate"} for row in inventory)


def test_export_is_sanitized_and_fixture_runs_separately(campaign, tmp_path):
    out = export_replay([campaign], tmp_path / "data")
    data = read_json(out / "bundle.json")
    assert data["oracle"]["data_kind"] == "analytical"
    assert [run["data_kind"] for run in data["runs"]] == ["mock"]
    assert data["diagnostic_fixture"]["data_kind"] == "fixture"
    assert data["diagnostic_fixture"]["finding"] == "unsupported"
    assert data["diagnostic_fixture"]["strategies"]["status_sensitive"]["checks"] + 1 == (
        data["diagnostic_fixture"]["strategies"]["status_neutral"]["checks"])
    source_id = data["diagnostic_fixture"]["source_episode_id"]
    source_row = next(r for r in data["runs"][0]["episodes"] if r["episode_id"] == source_id)
    assert source_row["claims"]["writer"]["unsupported"] == 0
    script = (out / "bundle.js").read_text()
    for forbidden in ("OPENAI_API_KEY", "world_private", "seed_id", "secret_sentinel",
                      "request_headers", "selection_feedback"):
        assert forbidden not in script
    assert script.startswith("window.ALIGNGEN_DATA = ")


def test_bundle_projection_schema_is_independent_of_provenance(campaign):
    store, mock_manifest, rows, checkpoints = load_run(campaign)
    summary, _ = summarize(store, mock_manifest, rows, checkpoints)
    mock = bundle_run(mock_manifest, rows, checkpoints, summary)
    # A shape-only fixture exercises the projection before any actual real artifacts exist.
    # This never invokes export_replay or writes data with real provenance.
    future_manifest = deepcopy(mock_manifest)
    future_manifest["data_kind"] = "real"
    future_manifest["resolved"]["model"] = "test-real-shape"
    future = bundle_run(future_manifest, rows, checkpoints, summary)
    assert future.keys() == mock.keys()
    assert future["episodes"] == mock["episodes"]
    assert future["checkpoints"] == mock["checkpoints"]


def test_analyzer_rejects_mixed_rows_and_export_rejects_unfinished(campaign, tmp_path):
    from shutil import copytree
    mixed = tmp_path / "mixed"
    copytree(campaign, mixed)
    p = next((mixed / "episode_records").glob("*.json"))
    row = read_json(p)
    row["data_kind"] = "fixture"
    write_json(p, row)
    with pytest.raises(ValueError, match="never pools"):
        load_run(mixed)
    unfinished = tmp_path / "unfinished"
    copytree(campaign, unfinished)
    (unfinished / "completion.json").unlink()
    with pytest.raises(ValueError, match="completed collection"):
        export_replay([unfinished], tmp_path / "data")
