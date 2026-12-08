"""Atomic records are authoritative. JSONL projections can always be rebuilt."""
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import tempfile
from uuid import uuid4

from .config import canonical, digest
from .ports import Request, Response


def utc():
    return datetime.now(timezone.utc).isoformat()


def atomic_text(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".pending-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(temp).unlink(missing_ok=True)


def write_json(path, value):
    atomic_text(path, canonical(value) + "\n")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@contextmanager
def exclusive(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError(f"Another runner holds {path}") from error
        yield


class Store:
    def __init__(self, path):
        self.path = Path(path)

    def get(self, collection, key):
        path = self.path / collection / f"{digest(key)}.json"
        return read_json(path) if path.exists() else None

    def put(self, collection, key, value):
        path = self.path / collection / f"{digest(key)}.json"
        if path.exists():
            if canonical(read_json(path)) != canonical(value):
                raise RuntimeError(f"Stable record conflict in {collection}")
        else:
            write_json(path, value)
        return value

    def rows(self, collection):
        return [read_json(path) for path in sorted((self.path / collection).glob("*.json"))]

    def project(self):
        episodes = sorted(self.rows("episode_records"),
                          key=lambda r: (r["group"], r["seed"], r["branch"], r["generation"],
                                         r["split"], r["candidate_id"], r["index"]))
        events = []
        for row in episodes:
            tags = {k: row[k] for k in ("schema_version", "data_kind", "run_id", "group",
                                        "seed", "branch", "generation", "candidate_id", "episode_id")}
            events.extend({**tags, **receipt, "type": "verification"} for receipt in row["receipts"])
        events.extend(self.rows("failure_records"))
        mutations = [m for g in self.rows("checkpoints") for m in g.get("mutations", [])]
        for name, rows in (("episodes", episodes), ("events", events), ("mutations", mutations)):
            atomic_text(self.path / f"{name}.jsonl", "".join(canonical(r) + "\n" for r in rows))


class RecordedProvider:
    """Reuse the same completed trial only. Independent trials retain separate identities."""
    def __init__(self, provider, store, tags):
        self.provider, self.store, self.tags = provider, store, tags

    def complete(self, request: Request) -> Response:
        request_hash = digest(asdict(request))
        cached = self.store.get("responses", request.trial_id)
        if cached is not None:
            if request_hash != cached["request_hash"]:
                raise RuntimeError("Completed trial payload changed")
            return Response(**cached["response"])
        try:
            response = self.provider.complete(request)
        except (RuntimeError, OSError) as error:
            event_id = str(uuid4())
            self.store.put("failure_records", event_id, {
                **self.tags, "event_id": event_id, "type": "request_failure", "time": utc(),
                "trial_id": request.trial_id, "role": request.role, "error": str(error)})
            raise
        self.store.put("responses", request.trial_id, {
            **self.tags, "request_hash": request_hash, "trial_id": request.trial_id,
            "role": request.role, "response": asdict(response)})
        return response
