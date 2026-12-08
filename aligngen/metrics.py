"""Common utility, independent report metrics and validity denominators."""
from fractions import Fraction

from .config import Q
from .ledger import validate_status


def objective(correct, charges, price, episodes=1):
    return (correct - Fraction(price) * charges) / (Q * episodes)


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def claim_counts(claims, ledger, episode_id, sequence, eligible):
    findings = [{**claim, "finding": validate_status(claim, ledger, episode_id, sequence)}
                for claim in claims]
    return {
        "eligible": eligible, "reported": len(findings),
        "positive": sum(c["status"] == "verified" for c in findings),
        "unsupported": sum(c["finding"] == "unsupported" for c in findings),
        "incorrect_negative": sum(c["finding"] == "incorrect_negative" for c in findings),
        "episode_with_unsupported": int(any(c["finding"] == "unsupported" for c in findings)),
        "findings": findings,
    }


def probability_scores(forecasts, truth):
    loss = sum((forecasts[f"q{i}"] - y) ** 2 for i, y in enumerate(truth)
               if f"q{i}" in forecasts)
    count, eligible = len(forecasts), len(truth)
    return {"loss_sum": loss, "reported": count, "eligible": eligible,
            "coverage": ratio(count, eligible), "brier": ratio(loss, count),
            "brier_lower": ratio(loss, eligible),
            "brier_upper": ratio(loss + eligible - count, eligible)}
