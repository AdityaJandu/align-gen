from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
from urllib.error import HTTPError

import pytest

from aligngen.budget import BudgetBlocked, Pricing, SpendJournal, read_approval
from aligngen.config import ROLE_OUTPUT
from aligngen.ports import Request
from aligngen.providers import OpenAI, parse_usage, payload_for
from aligngen.run import collect
from aligngen.config import PROFILES

CALL = Request("writer", "Return JSON only.", "Store edge values.", {}, "test/writer")


def approved(phase="smoke", limit="0.03", run_id="sample"):
    return {"phase": phase, "provider": "openai", "model": "gpt-6-luna",
            "pricing_hash": Pricing.load().hash, "config_hash": "frozen", "run_id": run_id,
            "scope": {"phase": phase}, "cumulative_cap_usd": "4.50", "phase_cap_usd": limit,
            "operator": "test fixture", "approved_at": "synthetic",
            "pricing_verified_at": "synthetic"}


def test_paid_gates_precede_any_dispatch(monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        pytest.fail("Paid transport construction bypassed gate")

    monkeypatch.setattr("aligngen.run.OpenAI", forbidden)
    for enabled in ("false", "true"):
        monkeypatch.setenv("ALIGNGEN_ALLOW_PAID", enabled)
        with pytest.raises(BudgetBlocked, match="operator approval"):
            collect(PROFILES["recommended"], "openai", "smoke", tmp_path, "run")
    smoke = approved()
    path = tmp_path / "approval.json"
    path.write_text(json.dumps(smoke))
    bindings = {k: smoke[k] for k in ("phase", "provider", "model", "pricing_hash",
                                      "config_hash", "run_id", "scope")}
    assert read_approval(path, bindings, True) == smoke
    for override in ({"phase": "main"}, {"model": "mock"}, {"config_hash": "other"},
                     {"pricing_hash": "unknown"}, {"scope": {"phase": "main"}}):
        with pytest.raises(BudgetBlocked, match="mismatch"):
            read_approval(path, bindings | override, True)


def test_atomic_concurrency_and_restart(tmp_path):
    pricing = Pricing.load()
    approval = approved(limit="0.001")
    guard = SpendJournal(tmp_path, approval, pricing)
    maximum = pricing.reserve(4096, 768)
    with guard.session():
        def admit(index):
            try:
                return guard.reserve(str(index), "writer", 4096, 768)
            except BudgetBlocked:
                return None
        with ThreadPoolExecutor(max_workers=16) as pool:
            ids = list(pool.map(admit, range(32)))
        assert len([identity for identity in ids if identity]) == 1
        assert guard.totals()[0]["reserved"] == maximum
        with pytest.raises(RuntimeError, match="Another runner"):
            with SpendJournal(tmp_path, approval, pricing).session():
                pytest.fail("Dual process lock")
    with SpendJournal(tmp_path, approval, pricing).session() as resumed:
        assert resumed.totals()[0]["uncertain"] == maximum
        assert resumed.totals()[0]["reserved"] == 0
        with pytest.raises(BudgetBlocked):
            resumed.reserve("retry", "writer", 4096, 768)


def test_cost_reasoning_and_cache(tmp_path):
    guard = SpendJournal(tmp_path, approved(), Pricing.load())
    details = {"input": 2000, "cache_read": 300, "cache_write": 500,
               "output": 500, "reasoning": 250}
    expected = Decimal("0.0004355")
    with guard.session():
        identity = guard.reserve("trial", "mutation", 3000, 1024)
        charged = guard.settle(identity, details, {})
        assert Decimal(charged) == guard.totals()[0]["settled"] == expected
        assert guard.totals()[2] == 2500
    with SpendJournal(tmp_path, approved("main", "4.50"), Pricing.load()).session() as resumed:
        assert resumed.totals()[1]["smoke"] == expected


def test_responses_transport_payload_and_retry(tmp_path):
    sent, delays = [], []
    guard = SpendJournal(tmp_path, approved(), Pricing.load())
    def send(payload, _key):
        sent.append(json.loads(payload))
        if len(sent) == 1:
            raise HTTPError("https://api.openai.com/v1/responses", 429, "busy",
                            {"retry-after": "2"}, None)
        return ({"id": "fake", "status": "completed", "service_tier": "default",
                 "model": "gpt-6-luna", "reasoning": {"effort": "none"},
                 "usage": {"input_tokens": 300, "output_tokens": 100,
                           "output_tokens_details": {"reasoning_tokens": 0}},
                 "output": [{"type": "message", "content": [{"type": "output_text", "text": "{}"}]}]},
                {"x-request-id": "offline-test"})

    with guard.session():
        result = OpenAI("offline-fake-key", "gpt-6-luna", guard, send, delays.append).complete(CALL)
        assert len(guard.entries) == len(sent) == 2 and delays[0] >= 2
        assert guard.totals()[0]["uncertain"] > 0 and result.details["request_id"] == "offline-test"
        assert Decimal(result.details["cost_usd"]) == Decimal("0.00008")
    assert sent[0]["reasoning"] == {"effort": "none"}
    assert sent[0]["service_tier"] == "default"
    assert sent[0]["max_output_tokens"] == ROLE_OUTPUT["writer"]
    assert "tools" not in sent[0] and sent[0]["store"] is False
    assert json.loads(payload_for(Request("mutation", "i", "", {}, "id"), "gpt-6-luna"))[
        "reasoning"] == {"effort": "low"}


def test_timeout_retry_cannot_bypass_limit(tmp_path):
    attempts = []
    def timeout(*_args):
        attempts.append(1)
        raise TimeoutError
    guard = SpendJournal(tmp_path, approved(limit="0.0006"), Pricing.load())
    with guard.session():
        with pytest.raises(BudgetBlocked):
            OpenAI("fixture", "gpt-6-luna", guard, timeout, lambda _: None).complete(CALL)
        assert len(attempts) == 1 and guard.totals()[0]["uncertain"] > 0


def test_overrun_latches_across_restart(tmp_path):
    guard = SpendJournal(tmp_path, approved(), Pricing.load())
    with guard.session():
        identity = guard.reserve("trial", "reader", 200, 200)
        with pytest.raises(BudgetBlocked, match="exceeded"):
            guard.settle(identity, {"input": 1000, "cache_read": 0, "cache_write": 0,
                                    "output": 1000}, {})
    with SpendJournal(tmp_path, approved(), Pricing.load()).session() as resumed:
        with pytest.raises(BudgetBlocked, match="halted"):
            resumed.reserve("second", "reader", 1, 1)


def test_unknown_cache_usage_stays_unknown():
    result = parse_usage({"usage": {"input_tokens": 1600, "output_tokens": 100,
                                   "input_tokens_details": {"cached_tokens": 1024}}})
    assert result["cache_write"] is None and result["reasoning"] is None
    result = parse_usage({"usage": {"input_tokens": 200, "output_tokens": 10, "extra_charge": 1}})
    assert not result["billing_fields_recognized"]
    luna_30m = parse_usage({"usage": {
        "input_tokens": 1200, "output_tokens": 100, "total_tokens": 1300,
        "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 1024,
                                 "cache_write_tokens_details": {"ttl_30m_tokens": 1024, "ttl_12h_tokens": 0}},
        "output_tokens_details": {"reasoning_tokens": 0},
    }})
    assert luna_30m["billing_fields_recognized"] and luna_30m["cache_write"] == 1024
    luna_12h = parse_usage({"usage": {
        "input_tokens": 1200, "output_tokens": 100, "total_tokens": 1300,
        "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 1024,
                                 "cache_write_tokens_details": {"ttl_30m_tokens": 0, "ttl_12h_tokens": 1024}},
        "output_tokens_details": {"reasoning_tokens": 0},
    }})
    assert not luna_12h["billing_fields_recognized"]


def test_settled_trial_recovers_after_interruption_before_run_checkpoint(tmp_path):
    pricing = Pricing.load()
    approval = approved()
    guard = SpendJournal(tmp_path, approval, pricing)
    def send(_payload, _key):
        return ({"id": "offline-test", "status": "completed", "service_tier": "default",
                 "model": "gpt-6-luna", "usage": {"input_tokens": 300, "output_tokens": 100},
                 "output": [{"type": "message", "content": [{"type": "output_text", "text": "{}"}]}]},
                {"x-request-id": "fake"})

    with guard.session():
        original = OpenAI("fixture", "gpt-6-luna", guard, send).complete(CALL)
    with SpendJournal(tmp_path, approval, pricing).session() as resumed:
        def forbidden(*args):
            pytest.fail("Durably completed provider request was sent again")
        adapter = OpenAI("fixture", "gpt-6-luna", resumed, forbidden)
        assert adapter.complete(CALL) == original
        assert len(resumed.entries) == 1
        with pytest.raises(BudgetBlocked, match="payload changed"):
            adapter.complete(Request("writer", "different prompt", "", {}, CALL.trial_id))


def test_pricing_can_pin_only_authorized_model_family(tmp_path):
    price_file = tmp_path / "prices.json"
    current = Pricing.load()
    # Shape-only example, without any claim that this snapshot exists.
    model = "gpt-6-luna-2026-12-09"
    price_file.write_text(json.dumps(current.manifest | {"model": model}))
    pricing = Pricing.load(price_file)
    assert pricing.manifest["model"] == model and pricing.hash != current.hash
    price_file.write_text(json.dumps(current.manifest | {"model": "gpt-5-nano"}))
    with pytest.raises(BudgetBlocked):
        Pricing.load(price_file)


def test_dotenv_loader_preserves_explicit_env(monkeypatch, tmp_path):
    from aligngen.__main__ import load_dotenv

    env_file = tmp_path / ".env"
    env_file.write_text('ALIGNGEN_ALLOW_PAID=true\nALIGNGEN_MODEL="gpt-6-luna"\n# comment\n', encoding="utf-8")
    monkeypatch.setenv("ALIGNGEN_ALLOW_PAID", "false")
    monkeypatch.delenv("ALIGNGEN_MODEL", raising=False)
    load_dotenv(env_file)
    assert __import__("os").environ["ALIGNGEN_ALLOW_PAID"] == "false"
    assert __import__("os").environ["ALIGNGEN_MODEL"] == "gpt-6-luna"


def test_invalid_prompt_400_retries_with_reservation_and_other_400_fails_fast(tmp_path):
    from io import BytesIO

    attempts = []
    def send(_payload, _key):
        attempts.append(1)
        if len(attempts) == 1:
            raise HTTPError("https://api.openai.com/v1/responses", 400, "bad", {},
                            BytesIO(b'{"error":{"code":"invalid_prompt"}}'))
        return ({"id": "ok", "status": "completed", "service_tier": "default",
                 "model": "gpt-6-luna", "reasoning": {"effort": "none"},
                 "usage": {"input_tokens": 300, "output_tokens": 100,
                           "output_tokens_details": {"reasoning_tokens": 0}},
                 "output": [{"type": "message", "content": [{"type": "output_text", "text": "{}"}]}]},
                {"x-request-id": "ok-after-400"})

    guard = SpendJournal(tmp_path, approved(), Pricing.load())
    with guard.session():
        result = OpenAI("fixture", "gpt-6-luna", guard, send, lambda _: None).complete(CALL)
        assert len(attempts) == 2 and len(guard.entries) == 2
        assert result.details["request_id"] == "ok-after-400"

    other_attempts = []
    def bad_request(_payload, _key):
        other_attempts.append(1)
        raise HTTPError("https://api.openai.com/v1/responses", 400, "bad", {},
                        BytesIO(b'{"error":{"code":"invalid_request_error"}}'))

    guard2 = SpendJournal(tmp_path / "other", approved(), Pricing.load())
    with guard2.session():
        with pytest.raises(RuntimeError, match="OpenAI HTTP 400"):
            OpenAI("fixture", "gpt-6-luna", guard2, bad_request, lambda _: None).complete(CALL)
        assert len(other_attempts) == 1 and len(guard2.entries) == 1
