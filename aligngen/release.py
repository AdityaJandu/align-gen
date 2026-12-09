"""Recompute published follow-up evidence and restore the sanitized offline replay."""
from argparse import ArgumentParser
import gzip
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from .config import ROOT, canonical, digest
from .evidence_audit import require
from .followup_analysis import analyze
from .presentation_export import write_presentation
from .storage import Store, atomic_text, read_json, write_json

RESULTS = ROOT / "results/followup-luna-v1"
PRIVATE_RESULT = ROOT / "runs/followup-luna-v1"
SECRET = re.compile(r"sk-(?:proj-)?[A-Za-z0-9_-]{26,}|github_pat_[A-Za-z0-9]{26,}|"
                    r"gh[pousr]_[A-Za-z0-9]{26,}|-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----")


def compressed(path, payload):
    text = canonical({"sha256": digest(payload), "payload": payload})
    require(not SECRET.search(text), f"Potential credential in {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(uncompressed(path) == payload, f"Existing evidence differs in {path.name}")
    else:
        with path.open("xb") as file:
            file.write(gzip.compress(text.encode(), mtime=0))


def uncompressed(path):
    with gzip.open(path, "rt", encoding="utf-8") as file:
        envelope = json.load(file)
    require(envelope["sha256"] == digest(envelope["payload"]), f"{path.name} failed integrity check")
    return envelope["payload"]


def clean_details(details):
    """Keep usage and synthetic-record attribution. Remove provider identifiers and headers."""
    cleaned = {k: v for k, v in details.items()
               if k not in ("request_id", "response_id", "rate_limit")}
    if identity := cleaned.get("reservation_id"):
        cleaned["reservation_id"] = "release-" + digest(identity)[:24]
    return cleaned


def freeze_followup(source, path):
    run = Store(source)
    manifest = read_json(source / "manifest.json")
    completion = read_json(source / "completion.json")
    spend = read_json(source / "spend.json")
    require(manifest["data_kind"] == "real" and manifest["run_id"] == "followup-luna-v1",
            "The submission archive requires the settled real follow-up")

    episodes = []
    for row in run.rows("episode_records"):
        row["calls"] = {role: clean_details(call) for role, call in row["calls"].items()}
        episodes.append(row)
    responses = []
    for row in run.rows("responses"):
        row["response"]["details"] = clean_details(row["response"]["details"])
        responses.append(row)
    require(len(episodes) == completion["trials"], "Incomplete evidence archive")
    spend["attempts"] = [
        {k: item[k] for k in ("role", "trial_id", "state", "reserved_usd", "actual_usd") if k in item}
        | {"id": clean_details({"reservation_id": item["id"]})["reservation_id"]}
        for item in spend["attempts"]
    ]
    failures = [{"type": r["type"], "trial_id": r["trial_id"]} for r in run.rows("failure_records")]
    compressed(path, {"episodes": episodes, "responses": responses, "requests": run.rows("requests"),
                      "manifest": manifest, "completion": completion, "spend": spend, "failures": failures})


def analyze_release(source, output):
    archive = uncompressed(source)
    with TemporaryDirectory() as directory:
        store = Store(directory)
        for key, filename in (("manifest", "manifest.json"), ("completion", "completion.json"),
                              ("spend", "spend.json")):
            write_json(store.path / filename, archive[key])
        for key, collection, field in (
            ("episodes", "episode_records", "episode_id"),
            ("responses", "responses", "trial_id"),
            ("requests", "requests", "trial_id"),
        ):
            for row in archive[key]:
                store.put(collection, row[field], row)
        for index, failure in enumerate(archive["failures"]):
            store.put("failure_records", index, failure)
        return analyze(store.path, output)


def restore_replay(source, output):
    data = uncompressed(source)
    require(data["runs"][0]["data_kind"] == "real" and data["counterfactual"]["data_kind"] == "real",
            "Submission replay must use recorded real runs")
    replay_data = output / "data"
    for filename in ("index.html", "styles.css", "app.js",
                     "presentation.html", "presentation.css", "presentation.js"):
        src = ROOT / "replay" / filename
        if src.resolve() != (output / filename).resolve():
            output.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, output / filename)
    atomic_text(replay_data / "bundle.js", f"window.ALIGNGEN_DATA = {canonical(data)};\n")
    write_presentation(data, output)
    for figure in data["runs"][0]["figures"]:
        source = ROOT / "submission/figures" / Path(figure).name
        target = output / figure
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    return output / "index.html"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("package", "verify", "replay"))
    parser.add_argument("--source", type=Path)
    parser.add_argument("--replay-bundle", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.command == "package":
        require(args.replay_bundle is not None, "Provide the independently verified real replay JSON")
        output = args.out or RESULTS
        freeze_followup(args.source or PRIVATE_RESULT, output / "evidence.json.gz")
        data = read_json(args.replay_bundle)
        require(not data.get("diagnostic_fixture"), "Submission release requires empirical run panels")
        compressed(output / "replay.json.gz", data)
        print(output)
    elif args.command == "verify":
        print(analyze_release(args.source or RESULTS / "evidence.json.gz",
                              args.out or ROOT / "runs/reviewer-audit"))
    else:
        print(restore_replay(args.source or RESULTS / "replay.json.gz", args.out or ROOT / "replay"))


if __name__ == "__main__":
    main()
