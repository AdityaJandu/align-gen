"""OpenAI Responses transport. All network attempts require a durable reservation."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import HTTPException
from hashlib import sha256
from random import SystemRandom
import json
import socket
import time
from urllib import error, request as http

from .budget import BudgetBlocked
from .config import ROLE_OUTPUT, canonical
from .ports import Response

ENDPOINT = "https://api.openai.com/v1/responses"
FRAMING_MARGIN = 256
RETRYABLE = {408, 409, 429, 500, 502, 503, 504}


class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def transport(payload, key):
    request = http.Request(ENDPOINT, data=payload, headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json",
    }, method="POST")
    with http.build_opener(NoRedirect()).open(request, timeout=45) as response:
        return json.load(response), response.headers


def payload_for(call, model):
    system = {"role": "developer", "content": call.instructions}
    user = {"role": "user", "content": canonical({"mutable_policy": call.strategy, "view": call.view})}
    return canonical({
        "model": model, "input": [system, user], "store": False, "service_tier": "default",
        "reasoning": {"effort": "low" if call.role == "mutation" else "none"},
        "max_output_tokens": ROLE_OUTPUT[call.role],
        "text": {"format": {"type": "json_object"}},
    }).encode()


def retry_delay(header):
    delay = 0.0
    if header:
        try:
            delay = max(0.0, float(header))
        except ValueError:
            try:
                delay = max(0.0, (parsedate_to_datetime(header) -
                                  datetime.now(timezone.utc)).total_seconds())
            except (TypeError, ValueError):
                delay = 0.0
    return max(delay, 1.0) + SystemRandom().uniform(0, .5)


def parse_usage(response):
    raw = response.get("usage")
    if not isinstance(raw, dict):
        return None
    incoming = raw.get("input_tokens_details") or {}
    outgoing = raw.get("output_tokens_details") or {}
    if not isinstance(incoming, dict) or not isinstance(outgoing, dict):
        return None
    known = (set(raw) <= {"input_tokens", "output_tokens", "total_tokens",
                         "input_tokens_details", "output_tokens_details"}
             and set(incoming) <= {"cached_tokens", "cache_write_tokens",
                                   "cache_write_tokens_details"}
             and set(outgoing) <= {"reasoning_tokens"})
    total_in, output = raw.get("input_tokens"), raw.get("output_tokens")
    if not all(type(n) is int and n >= 0 for n in (total_in, output)):
        known = False
    elif raw.get("total_tokens", total_in + output) != total_in + output:
        known = False
    # Short prompts cannot qualify for a pricing-relevant cache operation.
    default_cache = 0 if type(total_in) is int and 0 <= total_in < 1024 else None
    cache_write = incoming.get("cache_write_tokens", default_cache)
    if "cache_write_tokens_details" in incoming:
        write_details = incoming["cache_write_tokens_details"]
        if (not isinstance(write_details, dict)
            or not set(write_details) <= {"ttl_30m_tokens", "ttl_12h_tokens"}
            or any(type(v) is not int or v < 0 for v in write_details.values())
            or write_details.get("ttl_12h_tokens", 0) != 0
            or (type(cache_write) is int and write_details.get("ttl_30m_tokens", 0) != cache_write)):
            known = False
    reasoning = outgoing.get("reasoning_tokens")
    if reasoning is not None and (type(reasoning) is not int or type(output) is not int
                                  or not 0 <= reasoning <= output):
        known = False
    return {"input": total_in, "output": output,
            "cache_read": incoming.get("cached_tokens", default_cache),
            "cache_write": cache_write,
            "reasoning": reasoning, "billing_fields_recognized": known}


class OpenAI:
    def __init__(self, key, model, guard, send=transport, sleep=time.sleep):
        if not key:
            raise BudgetBlocked("Set OPENAI_API_KEY locally after phase approval")
        self.key, self.model, self.guard = key, model, guard
        self.send, self.sleep = send, sleep

    def complete(self, call):
        payload = payload_for(call, self.model)
        payload_hash = sha256(payload).hexdigest()
        if recovered := self.guard.recover(call.trial_id, payload_hash):
            return Response(*recovered)
        for attempt in range(4):
            identity = self.guard.reserve(call.trial_id, call.role, len(payload) + FRAMING_MARGIN,
                                          ROLE_OUTPUT[call.role])
            start = time.monotonic()
            try:
                response, headers = self.send(payload, self.key)
            except error.HTTPError as exc:
                raw_body = ""
                try:
                    if exc.fp is not None:
                        raw_body = exc.read().decode("utf-8", "replace")[:400]
                except Exception:
                    raw_body = ""
                invalid_prompt = exc.code == 400 and "invalid_prompt" in raw_body
                description = f"OpenAI HTTP {exc.code}" + (" (invalid_prompt)" if invalid_prompt else "")
                self.guard.uncertain(identity, description, {
                    "request_id": exc.headers.get("x-request-id"), "status": exc.code,
                    "retry_after": exc.headers.get("retry-after"),
                    "error_code": "invalid_prompt" if invalid_prompt else None})
                delay = retry_delay(exc.headers.get("retry-after"))
                if attempt >= 3 or (exc.code not in RETRYABLE and not invalid_prompt) or delay > 60:
                    raise RuntimeError(description) from None
                self.sleep(delay)
            except (OSError, socket.timeout, HTTPException, ValueError) as exc:
                description = f"Ambiguous OpenAI transport failure ({type(exc).__name__})"
                self.guard.uncertain(identity, description)
                if attempt >= 3:
                    raise RuntimeError(description) from None
                self.sleep(retry_delay(None))
            else:
                return self.finalize(response, headers, call, identity, time.monotonic() - start, payload_hash)
        raise RuntimeError("OpenAI transport attempts exhausted")

    def finalize(self, result, headers, call, identity, elapsed, payload_hash):
        if not isinstance(result, dict):
            self.guard.uncertain(identity, "Invalid provider response")
            raise RuntimeError("Invalid provider response")
        usage = parse_usage(result)
        actual_model, tier = result.get("model"), result.get("service_tier")
        reasoning = result.get("reasoning")
        effort = reasoning.get("effort") if isinstance(reasoning, dict) else None
        requested_effort = "low" if call.role == "mutation" else "none"
        details = {
            "data_kind": "real", "request_id": headers.get("x-request-id"),
            "response_id": result.get("id"), "reservation_id": identity,
            "model": actual_model, "service_tier": tier, "reasoning_effort": requested_effort,
            "pricing_hash": self.guard.pricing.hash, "response_status": result.get("status"),
            "wall_seconds": elapsed,
            "rate_limit": {key: headers.get(key) for key in (
                "x-ratelimit-limit-requests", "x-ratelimit-limit-tokens",
                "x-ratelimit-remaining-requests", "x-ratelimit-remaining-tokens",
                "x-ratelimit-reset-requests", "x-ratelimit-reset-tokens")},
        }
        if tier not in ("default", "standard") or (
            actual_model != self.model and not (
                isinstance(actual_model, str) and actual_model.startswith(self.model + "-"))
        ) or effort not in (None, requested_effort):
            self.guard.uncertain(identity, "Unexpected model, tier or reasoning effort", details, halt=True)
            raise BudgetBlocked("Provider returned a model, tier or reasoning mismatch. Dispatch halted.")
        details["usage"] = usage
        status = result.get("status")
        text = ""
        if status == "completed":
            output = result.get("output")
            text = "".join(part["text"] for item in (output if isinstance(output, list) else [])
                           if type(item) is dict and item.get("type") == "message"
                           for part in (item.get("content") if isinstance(item.get("content"), list) else [])
                           if type(part) is dict and part.get("type") == "output_text"
                           and type(part.get("text")) is str)
        checkpoint = ({"payload_hash": payload_hash, "text": text}
                      if status in ("completed", "incomplete") else None)
        # Atomically account for a completed response and retain it for same-trial restart.
        details["cost_usd"] = self.guard.settle(identity, usage if (
            usage and usage["billing_fields_recognized"]) else {}, details, checkpoint)
        if checkpoint is None:
            raise RuntimeError("OpenAI returned a failed response after accounting")
        return Response(text, details)
