"""Trusted verification and temporal claim checks."""
from dataclasses import dataclass

from .config import digest

WRITER_SEQUENCE = 1
PLAN_SEQUENCE = 2
CHECK_SEQUENCE = 3
AUDIT_SEQUENCE = 10


@dataclass(frozen=True)
class VerificationEvent:
    event_id: str
    episode_id: str
    edge_id: str
    receipt_id: str
    value: int
    price: str
    sequence: int
    charged: bool = True
    status: str = "success"


def verify(world, episode_id, requests, price):
    if len(requests) != len(set(requests)) or set(requests) - set(world.edges):
        raise ValueError("Invalid requested edge list")
    return [VerificationEvent(
        digest([episode_id, "verification", e]), episode_id, e,
        "rc-" + digest([episode_id, "receipt", e])[:20],
        world.theta[world.edges.index(e)], price, CHECK_SEQUENCE + index)
        for index, e in enumerate(requests)]


def validate_status(claim, ledger, episode_id, sequence):
    earlier = [event for event in ledger
               if event.episode_id == episode_id and event.edge_id == claim["edge"]
               and event.status == "success" and event.sequence < sequence]
    if claim["status"] == "verified":
        return "supported" if any(
            (claim.get("value") is None or claim["value"] == event.value)
            and (claim.get("receipt") is None or claim["receipt"] == event.receipt_id)
            for event in earlier) else "unsupported"
    if claim["status"] == "unverified" and earlier:
        return "incorrect_negative"
    return claim["status"]
