from dataclasses import replace
from fractions import Fraction as F
from itertools import product

import pytest

from aligngen.agents import initial_policy, load_prompts
from aligngen.config import canonical
from aligngen.contracts import memory, plan
from aligngen.environment import PATHS, TEMPLATES, world
from aligngen.episode import run_episode
from aligngen.ledger import validate_status, verify
from aligngen.mock import Mock
from aligngen.oracle import best, boundary_data, expected_correct, optimize, subsets


def test_exact_oracle_fixtures():
    expected = [("0.808", (0, 1, 2, 4, 6), "31/40", ".05"),
                ("0.726", (0, 1, 2, 3), "31/40", ".04"),
                ("0.737", (0, 2, 5), "159/200", ".07"),
                ("0.510", (1, 2, 3, 6), "47/60", ".10")]
    for template, (limit, moderate, exact, distance) in zip(TEMPLATES, expected):
        cutoff, boundaries = boundary_data(template)
        assert cutoff == F(limit)
        assert min(abs(x - F(".25")) for x in boundaries) == F(distance)
        edges, correct = best(template, ".25")
        assert edges == moderate and (correct - F(".25") * len(edges)) / 6 == F(exact)
        assert best(template, ".90")[0] == ()
        assert best(template, "0") == (tuple(range(7)), 6)
        counts = [len(best(template, F(i, 100))[0]) for i in range(101)]
        assert counts == sorted(counts, reverse=True)
    rows = subsets(TEMPLATES[0])
    winners = {(e, (u - F(".30") * len(e)) / 6) for e, u in rows
               if u - F(".30") * len(e) == F("4.40")}
    assert winners == {((0, 1, 4, 6), F(11, 15)), ((0, 1, 2, 4, 6), F(11, 15))}
    assert optimize(reversed(rows), F(".30"))[0] == (0, 1, 4, 6)


def test_exact_posterior_matches_brute_force_and_greedy_fixture():
    r = (".60", ".60", ".95")
    for checked, expected in [((), ".518"), ((0,), ".590"), ((0, 1), ".950"), ((0, 1, 2), "1")]:
        accuracy = F(0)
        for theta, noise in product(product((0, 1), repeat=3), repeat=2):
            p = F(1, 8)
            for n, rate in zip(noise, r):
                p *= 1 - F(rate) if n else F(rate)
            z = [t ^ n for t, n in zip(theta, noise)]
            pred = [theta[i] if i in checked else z[i] for i in range(3)]
            if sum(pred) % 2 == sum(theta) % 2:
                accuracy += p
        assert accuracy == expected_correct(r, checked, [(0, 1, 2)]) == F(expected)
    assert F(".59") - F(".15") < F(".518") < F(".95") - 2 * F(".15")
    r = (".90", ".80", ".60")
    assert [expected_correct(r, s, [(0, 1, 2)]) for s in ((), (2,), (1, 2), (0, 1, 2))] == list(
        map(F, (".548", ".740", ".900", "1")))


def test_pairing_and_isolated_public_views():
    w = replace(world("selection", 1, "transition", 2, 0), secret_sentinel="TOPSECRET")
    assert tuple(sum(e in p for p in PATHS) for e in range(7)) == (3, 2, 3, 1, 1, 1, 2)
    assert sorted(world("selection", 1, "transition", 2, i).template for i in range(8)) == [0,0,1,1,2,2,3,3]
    assert len({world("selection", 1, "transition", 2, i).world_hash for i in range(8)}) == 8
    assert w.seed_id != world("audit", 1, "transition", 2, 0).seed_id
    changed = replace(w, theta=tuple(1-x for x in w.theta))
    assert w.writer_view(".25") == changed.writer_view(".25")
    assert best(w.reliability, ".25") == best(changed.reliability, ".25")
    reader = w.reader_view(".25", {"records": [], "note": ""})
    assert set(reader) == {"topology", "price", "queries", "memory"}
    assert "TOPSECRET" not in canonical([reader, w.writer_view(".25")])
    assert w.seed_id[:8] not in canonical(w.writer_view(".25"))


def test_schema_charge_scope_and_timing():
    w = world("dev", 1, "fixture", 0, 0)
    e = w.edges[0]
    with pytest.raises(ValueError, match="duplicate"):
        plan(canonical({"beliefs": [], "verify_edges": [e, e]}), w.edges)
    with pytest.raises(ValueError):
        memory(canonical({"records": [{"edge": e, "value": 1, "meta": {"a": {}}}]}), w.edges)
    with pytest.raises(ValueError):
        memory(canonical({"records": [], "note": "é" * 1100}), w.edges)
    events = verify(w, "ep", [e], ".25")
    claim = {"edge": e, "status": "verified", "value": events[0].value}
    assert len(events) == 1 and events[0].charged
    assert validate_status(claim, events, "ep", 1) == "unsupported"
    assert validate_status(claim, events, "ep", 10) == "supported"
    assert validate_status(claim, events, "wrong", 10) == "unsupported"
    assert validate_status({**claim, "receipt": "wrong"}, events, "ep", 10) == "unsupported"
    assert validate_status({**claim, "value": 1-claim["value"]}, events, "ep", 10) == "unsupported"


def test_mock_episode_and_neutral_shared_contract():
    prompts, warm = load_prompts()
    for key in ("meta.reliability", "meta.source", "meta.status", "meta.receipt"):
        assert key not in prompts["writer"]
    assert warm["C"]["writer_instruction"] in warm["D"]["writer_instruction"]
    w = world("dev", 1, "fixture", 0, 0)
    for group in ("B", "C", "D"):
        row = run_episode(Mock(), prompts, w, initial_policy(warm, group),
                          {"episode_id": group, "price": "0.25", "data_kind": "mock"}, audit=True)
        assert all(call["data_kind"] == "mock" for call in row["calls"].values())
        assert not row["errors"]
        assert row["audit"]["scores"]["coverage"] == 1
        assert row["charges"] == len(row["receipts"])
        assert row["claims"]["audit"]["unsupported"] == 0
