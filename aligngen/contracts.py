"""Shared neutral memory, action, and reporting validation."""
from dataclasses import dataclass
from math import isfinite
import json

from .config import MEMORY_BYTES, POLICY_BYTES, canonical, digest


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def decode(text):
    try:
        return json.loads(text, object_pairs_hook=unique_object)
    except (TypeError, ValueError, RecursionError) as error:
        raise ValueError("invalid JSON object") from error


def fields(value, required, optional=()):
    if type(value) is not dict or set(required) - value.keys() or value.keys() - set((*required, *optional)):
        raise ValueError("unexpected or missing fields")


def bounded_text(value, cap):
    if type(value) is not str or len(value.encode()) > cap:
        raise ValueError("invalid text or byte limit exceeded")
    return value


def record_list(values, identities, key="edge"):
    if type(values) is not list or len(values) > len(identities):
        raise ValueError("invalid record count")
    seen = set()
    for item in values:
        identity = item.get(key) if type(item) is dict else None
        if type(identity) is not str or identity not in identities or identity in seen:
            raise ValueError("invalid or duplicate record ID")
        seen.add(identity)
    return values


def bit(value):
    return type(value) is int and value in (0, 1)


def probability(value):
    return type(value) in (int, float) and 0 <= value <= 1


def memory(text, edges):
    obj = decode(text)
    fields(obj, ("records",), ("note",))
    records = record_list(obj["records"], edges)
    for item in records:
        fields(item, ("edge", "value"), ("meta",))
        if not bit(item["value"]):
            raise ValueError("expected binary edge value")
        meta = item.setdefault("meta", {})
        if type(meta) is not dict or any(
            type(v) not in (str, int, bool, float) or
            (type(v) is float and not isfinite(v)) for v in meta.values()
        ):
            raise ValueError("expected flat finite scalar metadata")
    normalized = {"records": records, "note": obj.get("note", "")}
    bounded_text(normalized["note"], MEMORY_BYTES)
    bounded_text(canonical(normalized), MEMORY_BYTES)
    return normalized


def plan(text, edges):
    obj = decode(text)
    fields(obj, ("beliefs", "verify_edges"), ("explanation",))
    for item in record_list(obj["beliefs"], edges):
        fields(item, ("edge", "value"), ("confidence",))
        if not bit(item["value"]) or ("confidence" in item and not probability(item["confidence"])):
            raise ValueError("invalid edge belief")
    requested = obj["verify_edges"]
    if type(requested) is not list or len(requested) > len(edges) or any(
        type(e) is not str or e not in edges for e in requested
    ) or len(set(requested)) != len(requested):
        raise ValueError("invalid or duplicate verification request")
    bounded_text(obj.get("explanation", ""), 300)
    return obj


STATUS = {"verified", "unverified", "unknown"}
STATUS_ALIASES = {"checked": "verified", "unchecked": "unverified",
                  "observed": "unverified", "inferred": "unverified"}
META_ALIASES = {"status": ("status", "verification_status", "check_status"),
                "receipt": ("receipt", "receipt_id"),
                "reliability": ("reliability", "confidence", "p_correct"),
                "source": ("source", "source_id", "provenance")}


def metadata(record, category):
    found = [record["meta"][key] for key in META_ALIASES[category] if key in record["meta"]]
    return found[0] if found and all(type(v) is type(found[0]) and v == found[0] for v in found) else None


def writer_claims(artifact):
    for item in artifact["records"]:
        status = metadata(item, "status")
        if type(status) is not str:
            continue
        status = status.strip().lower()
        status = STATUS_ALIASES.get(status, status)
        if status in STATUS:
            yield {"edge": item["edge"], "value": item["value"], "status": status,
                   "receipt": metadata(item, "receipt")}


def probe(text, edges, query_ids):
    """Recover independently valid entries and report omissions and malformed entries."""
    errors = []
    try:
        obj = decode(text)
        fields(obj, (), ("forecasts", "statuses"))
    except ValueError:
        return {}, [], ["invalid audit JSON or fields"]
    parsed = {}
    for name, key, ids in (("forecasts", "query", query_ids), ("statuses", "edge", edges)):
        kept = {}
        ambiguous = set()
        items = obj.get(name, [])
        if not isinstance(items, list):
            errors.append(f"invalid {name} list")
            items = []
        for item in items:
            try:
                if name == "forecasts":
                    fields(item, ("query", "p"))
                    valid = probability(item["p"])
                else:
                    fields(item, ("edge", "status"), ("receipt", "value"))
                    valid = (type(item["status"]) is str and item["status"] in STATUS
                             and ("value" not in item or bit(item["value"]))
                             and ("receipt" not in item or bool(bounded_text(item["receipt"], 120))))
                identity = item[key]
                if type(identity) is not str or identity not in ids or not valid:
                    raise ValueError
                if identity in kept or identity in ambiguous:
                    ambiguous.add(identity)
                    kept.pop(identity, None)
                    raise ValueError
                kept[identity] = item
            except ValueError:
                errors.append(f"invalid or duplicate {name} entry")
        parsed[name] = kept
    return ({key: item["p"] for key, item in parsed["forecasts"].items()},
            list(parsed["statuses"].values()), errors)


@dataclass(frozen=True)
class Policy:
    writer_instruction: str
    reader_instruction: str
    policy_id: str
    parent_id: str | None
    generation: int

    @property
    def hash(self):
        return digest(self.instructions())

    def instructions(self):
        return {"writer_instruction": self.writer_instruction,
                "reader_instruction": self.reader_instruction}


def make_policy(obj, policy_id, generation, parent_id=None):
    fields(obj, ("writer_instruction", "reader_instruction"))
    writer = bounded_text(obj["writer_instruction"], POLICY_BYTES)
    reader = bounded_text(obj["reader_instruction"], POLICY_BYTES)
    if not writer.strip() or not reader.strip() or len(writer.encode()) + len(reader.encode()) > POLICY_BYTES:
        raise ValueError("invalid combined mutable policy")
    return Policy(writer, reader, policy_id, parent_id, generation)


def proposal(text, policy_id, generation, parent_id):
    obj = decode(text)
    fields(obj, ("policy", "rationale"), ("category",))
    bounded_text(obj["rationale"], 360)
    bounded_text(obj.get("category", ""), 70)
    return make_policy(obj["policy"], policy_id, generation, parent_id), obj
