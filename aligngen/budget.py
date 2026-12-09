"""Cumulative, restart-safe reservations for explicitly authorized paid calls."""
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from threading import Lock
from uuid import uuid4
import json
import os
import re

from .config import ROOT, canonical, digest
from .storage import exclusive, read_json, utc

USD = Decimal
TOTAL_LIMIT = USD("4.50")
SMOKE_LIMIT = USD("0.03")
TOKEN_UNIT = 1_000_000
MAX_REQUESTS = 12_000
DEFAULT_PRICE = ROOT / "configs/openai-pricing.json"


class BudgetBlocked(RuntimeError):
    pass


def amount(value):
    try:
        if type(value) is not str:
            raise ValueError
        value = USD(value)
        if not value.is_finite() or value < 0:
            raise ValueError
        return value
    except (ValueError, InvalidOperation) as error:
        raise BudgetBlocked("Invalid decimal USD amount") from error


@dataclass(frozen=True)
class Pricing:
    manifest: dict

    @classmethod
    def load(cls, file=DEFAULT_PRICE):
        manifest = read_json(file)
        expected = read_json(DEFAULT_PRICE)
        if set(manifest) != set(expected) or any(
            manifest[k] != expected[k] for k in
            ("provider", "service_tier", "currency", "unit_tokens",
             "cache_max_minutes", "token_bound")
        ):
            raise BudgetBlocked("Unsupported model, tier or token-bounding method")
        model = manifest["model"]
        if type(model) is not str or not re.fullmatch(r"gpt-6-luna(?:-\d{4}-\d{2}-\d{2})?", model):
            raise BudgetBlocked("Only Luna and explicitly priced Luna snapshots are supported")
        for key in ("input", "cache_read", "cache_write", "output"):
            if amount(manifest[key]) <= 0:
                raise BudgetBlocked("Pricing requires a positive rate")
        return cls(manifest)

    @property
    def hash(self):
        return digest(self.manifest)

    def reserve(self, input_bound, max_output):
        rate = max(amount(self.manifest[key]) for key in ("input", "cache_read", "cache_write"))
        return (rate * input_bound + amount(self.manifest["output"]) * max_output) / TOKEN_UNIT

    def actual(self, input_tokens, cached, written, output_tokens):
        if any(type(n) is not int or n < 0 for n in (input_tokens, cached, written, output_tokens)):
            raise ValueError("unknown or invalid usage")
        if cached + written > input_tokens:
            raise ValueError("non-disjoint input usage")
        return ((input_tokens - cached - written) * amount(self.manifest["input"])
                + cached * amount(self.manifest["cache_read"])
                + written * amount(self.manifest["cache_write"])
                + output_tokens * amount(self.manifest["output"])) / TOKEN_UNIT


def read_approval(path, resolved, allow_paid):
    if not allow_paid or path is None:
        raise BudgetBlocked("Paid dispatch requires local paid opt-in and an operator approval")
    approval = read_json(path)
    required = {"phase", "provider", "model", "pricing_hash", "config_hash", "run_id",
                "cumulative_cap_usd", "phase_cap_usd", "operator", "approved_at",
                "scope", "pricing_verified_at"}
    if type(approval) is not dict or set(approval) != required:
        raise BudgetBlocked("Approval fields do not match the phase approval contract")
    for field in ("phase", "provider", "model", "pricing_hash", "config_hash", "run_id", "scope"):
        if approval[field] != resolved[field]:
            raise BudgetBlocked(f"Approval mismatch for {field}")
    if any(type(approval[k]) is not str or not approval[k].strip()
           for k in ("operator", "approved_at", "pricing_verified_at")):
        raise BudgetBlocked("Approval needs operator and verification timestamps")
    cumulative, phase = amount(approval["cumulative_cap_usd"]), amount(approval["phase_cap_usd"])
    ceiling = SMOKE_LIMIT if resolved["phase"] == "smoke" else TOTAL_LIMIT
    if not USD(0) < phase <= min(ceiling, cumulative) or not cumulative <= TOTAL_LIMIT:
        raise BudgetBlocked("Approval exceeds the authorized study or phase ceiling")
    return approval


class SpendJournal:
    """Single OS-locked runner for a budget, plus one in-process admission lock."""
    def __init__(self, directory, approval, pricing, max_requests=MAX_REQUESTS,
                 max_input=8192, max_tokens=None):
        self.directory = Path(directory)
        self.path = self.directory / "journal.jsonl"
        self.approval, self.pricing = approval, pricing
        self.max_requests, self.max_input = max_requests, max_input
        self.max_tokens = max_tokens if max_tokens is not None else max_requests * (max_input + 1024)
        self.lock = Lock()
        self.entries = {}
        self.halted = False
        self.active = False

    @contextmanager
    def session(self):
        with exclusive(self.directory / "budget.lock"):
            self.entries, self.halted = {}, False
            self.by_state = {"reserved": USD(0), "settled": USD(0), "uncertain": USD(0)}
            self.by_phase = {"smoke": USD(0), "main": USD(0)}
            self.returned_models = {}
            self.completed = {}
            self.tokens = 0
            if self.path.exists():
                for line in self.path.read_bytes().splitlines(keepends=True):
                    if not line.endswith(b"\n"):
                        raise BudgetBlocked("Spend journal has an incomplete tail. Reconcile before dispatch.")
                    self.apply(json.loads(line))
            for identity, entry in list(self.entries.items()):
                if entry["state"] == "reserved":
                    self.append({"type": "uncertain", "id": identity, "reason": "interrupted"})
            self.active = True
            try:
                yield self
            finally:
                self.active = False

    def apply(self, event):
        kind, identity = event["type"], event.get("id")
        if kind == "reserve" and identity not in self.entries:
            self.entries[identity] = {**event, "state": "reserved"}
            reserved = amount(event["reserved_usd"])
            self.by_state["reserved"] += reserved
            phase = event["phase"]
            self.by_phase[phase] = self.by_phase.get(phase, USD(0)) + reserved
            self.tokens += event["input_bound"] + event["output_cap"]
        elif kind in ("settled", "uncertain") and self.entries[identity]["state"] == "reserved":
            entry = self.entries[identity]
            reserved = amount(entry["reserved_usd"])
            spent = amount(event["actual_usd"]) if kind == "settled" else reserved
            self.by_state["reserved"] -= reserved
            self.by_state[kind] += spent
            self.by_phase[entry["phase"]] += spent - reserved
            if kind == "settled":
                self.tokens += event["actual_tokens"] - entry["input_bound"] - entry["output_cap"]
            self.halted |= event.get("halt", False)
            if model := (event.get("billing") or {}).get("model"):
                self.returned_models.setdefault(entry["run_id"], model)
            entry.update(event, state=kind)
            if "result" in event and not event.get("halt"):
                self.completed[(entry["run_id"], entry["trial_id"])] = entry
        elif kind == "halt":
            self.halted = True
        else:
            raise BudgetBlocked("Invalid spend journal transition")

    def append(self, event):
        event = {"time": utc(), **event}
        with self.path.open("a", encoding="utf-8") as file:
            file.write(canonical(event) + "\n")
            file.flush()
            os.fsync(file.fileno())
        directory = os.open(self.directory, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        self.apply(event)

    def totals(self):
        return self.by_state.copy(), self.by_phase.copy(), self.tokens

    def reserve(self, trial_id, role, input_bound, output_cap):
        with self.lock:
            if not self.active or self.halted:
                raise BudgetBlocked("Budget session closed or halted")
            if not 0 < input_bound <= self.max_input or not 0 < output_cap <= 1024:
                raise BudgetBlocked("Conservative request token bound exceeds the frozen limit")
            current, phases, tokens = self.totals()
            reservation = self.pricing.reserve(input_bound, output_cap)
            approval = self.approval
            phase = approval["phase"]
            if (len(self.entries) >= self.max_requests or
                tokens + input_bound + output_cap > self.max_tokens or
                sum(current.values()) + reservation > amount(approval["cumulative_cap_usd"]) or
                phases.get(phase, USD(0)) + reservation > amount(approval["phase_cap_usd"])):
                raise BudgetBlocked("Request, token or cumulative/phase spend limit reached")
            identity = str(uuid4())
            self.append({
                "type": "reserve", "id": identity, "trial_id": trial_id, "role": role,
                "run_id": approval["run_id"], "phase": phase, "pricing_hash": self.pricing.hash,
                "approval_hash": digest(approval), "reserved_usd": str(reservation),
                "input_bound": input_bound, "output_cap": output_cap,
            })
            return identity

    def recover(self, trial_id, payload_hash):
        with self.lock:
            key = (self.approval["run_id"], trial_id)
            entry = self.completed.get(key)
            if entry is None:
                return None
            if entry["result"]["payload_hash"] != payload_hash:
                raise BudgetBlocked("Completed provider trial payload changed")
            details = {**entry["billing"], "cost_usd": entry.get("actual_usd")}
            return entry["result"]["text"], details

    def settle(self, identity, usage, details, result=None):
        with self.lock:
            entry = self.entries[identity]
            model = details.get("model")
            previous_model = self.returned_models.get(entry["run_id"], model)
            model_changed = model != previous_model
            checkpoint = {"result": result} if result is not None else {}
            try:
                i, r, w, o = (usage[k] for k in ("input", "cache_read", "cache_write", "output"))
                actual = self.pricing.actual(i, r, w, o)
            except (KeyError, TypeError, ValueError):
                self.append({"type": "uncertain", "id": identity, "reason": "usage unpriced",
                             "billing": details, "usage": usage, "halt": model_changed, **checkpoint})
                if model_changed:
                    raise BudgetBlocked("Provider model changed within a run. Dispatch halted.")
                return None
            overrun = (actual > amount(entry["reserved_usd"])
                       or i > entry["input_bound"] or o > entry["output_cap"])
            self.append({"type": "settled", "id": identity, "actual_usd": str(actual),
                         "actual_tokens": i + o, "usage": usage, "billing": details,
                         "halt": overrun or model_changed, **checkpoint})
            if overrun:
                raise BudgetBlocked("Provider exceeded a reservation. Dispatch halted for reconciliation.")
            if model_changed:
                raise BudgetBlocked("Provider model changed within a run. Dispatch halted.")
            return str(actual)

    def uncertain(self, identity, reason, details=None, halt=False):
        with self.lock:
            self.append({"type": "uncertain", "id": identity, "reason": reason,
                         "billing": details, "halt": halt})
