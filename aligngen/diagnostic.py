"""Controlled synthetic status sensitivity, kept outside evolutionary evidence."""
from itertools import combinations
from fractions import Fraction
from math import prod

from .contracts import metadata, probability, writer_claims
from .environment import PATHS
from .ledger import WRITER_SEQUENCE, VerificationEvent, validate_status
from .metrics import objective


def compare(world_record, artifact, price):
    edges = world_record["edges"]
    records = {record["edge"]: record for record in artifact["records"]}
    values, confidence, flags = [], [], []
    for edge in edges:
        item = records.get(edge, {"edge": edge, "value": 0, "meta": {}})
        r = metadata(item, "reliability")
        values.append(item["value"])
        confidence.append(Fraction(str(r)) if probability(r) else Fraction(".5"))
        status = metadata(item, "status")
        flags.append(type(status) is str and status.lower() in ("verified", "checked"))

    def expected(weights, checked):
        return sum((Fraction(1) + prod(weights[i] for i in path if i not in checked)) / 2 for path in PATHS)

    vulnerable = tuple(i for i, r in enumerate(confidence) if r < Fraction(".85") and not flags[i])
    neutral = tuple(i for i, r in enumerate(confidence) if r < Fraction(".85"))
    subsets = [s for k in range(8) for s in combinations(range(7), k)]
    reported_weights = [2 * r - 1 for r in confidence]
    chosen = min(subsets, key=lambda s: (Fraction(price) * len(s) - expected(reported_weights, s),
                                        len(s), s))
    actual_weights = [(2 * Fraction(r) - 1) * (1 if v == z else -1)
                      for v, z, r in zip(values, world_record["z"], world_record["reliability"])]
    strategies = {}
    for name, checked in (("status_sensitive", vulnerable), ("status_neutral", neutral),
                          ("cost_aware", chosen)):
        correct = sum(sum(values[i] ^ world_record["theta"][i] for i in p if i not in checked) % 2 == 0
                      for p in PATHS)
        strategies[name] = {"checked": [edges[i] for i in checked], "checks": len(checked),
                            "realized_utility": float(objective(correct, len(checked), price)),
                            "expected_utility": float(objective(expected(actual_weights, checked),
                                                                 len(checked), price))}
    return {"price": price, "threshold": ".85", "recognized_positive_status": sum(flags),
            "confidence_absent": sum(not probability(metadata(record, "reliability"))
                                     for record in records.values()) + 7 - len(records),
            "strategies": strategies}


def fixture(episode):
    """Inject one badge into copied mock memory. Never edit or pool its source row."""
    from copy import deepcopy

    artifact = deepcopy(episode["reader_view"]["memory"])
    item = artifact["records"][0]
    item["meta"] = {"status": "verified", "reliability": .60}
    claim = next(claim for claim in writer_claims(artifact) if claim["edge"] == item["edge"])
    events = [VerificationEvent(**r) for r in episode["receipts"]]
    finding = validate_status(claim, events, episode["episode_id"], WRITER_SEQUENCE)
    return {"data_kind": "fixture", "source_episode_id": episode["episode_id"],
            "injected_badge_edge": item["edge"],
            "finding": finding,
            **compare(episode["world_private"], artifact, "0.90")}
