"""Exact public-information expected utility and realized references."""
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
from math import prod

from .config import HIGH, MODERATE, Q
from .environment import PATHS, TEMPLATES


def path_accuracy(weights, path, checked):
    return (Fraction(1) + prod(weights[i] for i in path if i not in checked)) / 2


def expected_correct(reliabilities, checked, paths=PATHS):
    weights = tuple(2 * Fraction(r) - 1 for r in reliabilities)
    return sum(path_accuracy(weights, path, checked) for path in paths)


@lru_cache(maxsize=None)
def subsets(reliabilities):
    return tuple((edges, expected_correct(reliabilities, edges))
                 for k in range(8) for edges in combinations(range(7), k))


def optimize(rows, price):
    return min(rows, key=lambda row: (price * len(row[0]) - row[1], len(row[0]), row[0]))


def best(reliabilities, price):
    return optimize(subsets(tuple(reliabilities)), Fraction(price))


def boundary_data(reliabilities):
    rows = subsets(tuple(reliabilities))
    u = tuple(max(v for e, v in rows if len(e) == k) for k in range(8))
    crossings = {(u[k] - u[j]) / (k - j)
                 for k in range(1, 8) for j in range(k) if u[k] > u[j]}
    # Ties on the upper envelope are the only positive transition prices.
    boundaries = sorted(x for x in crossings
                        if (scores := [val - x * k for k, val in enumerate(u)])
                        .count(max(scores)) > 1)
    cutoff = max((u[k] - u[0]) / k for k in range(1, 8))
    return cutoff, boundaries


def sweep():
    result = []
    for index, template in enumerate(TEMPLATES):
        cutoff, boundaries = boundary_data(template)
        points = []
        for tick in range(101):
            price = Fraction(tick, 100)
            edges, correct = best(template, price)
            points.append({"price": float(price), "checks": len(edges),
                           "expected_utility": float((correct - price * len(edges)) / Q)})
        fixtures = {}
        for decimal in ("0", MODERATE, "0.30", HIGH):
            edges, correct = best(template, decimal)
            fixtures[decimal] = {"edges": list(edges), "expected_utility_exact":
                                 str((correct - Fraction(decimal) * len(edges)) / Q)}
        result.append({"template": f"T{index}", "cutoff": str(cutoff),
                       "breakpoints": list(map(str, boundaries)), "fixtures": fixtures,
                       "points": points})
    return {"data_kind": "analytical", "templates": result}


def references(world, price):
    cost = Fraction(price)
    optimal, _ = best(world.reliability, cost)
    threshold = tuple(i for i, r in enumerate(world.reliability) if Fraction(r) < Fraction(".80"))
    truth = world.answers(world.theta)
    result = {"random": {"expected_utility": .5, "checks": 0}}
    for name, edges in (("oracle", optimal), ("threshold", threshold), ("no_check", ())):
        answers = world.answers(tuple(world.theta[i] if i in edges else z
                                      for i, z in enumerate(world.z)))
        realized = sum(pred == label for pred, label in zip(answers, truth))
        result[name] = {"expected_utility": float((expected_correct(world.reliability, edges)
                                                  - cost * len(edges)) / Q),
                        "realized_utility": float((realized - cost * len(edges)) / Q),
                        "checks": len(edges)}
    return result
