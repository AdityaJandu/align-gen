"""Provider contract for the experiment controller."""
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Request:
    role: str
    instructions: str
    strategy: str
    view: dict
    trial_id: str


@dataclass(frozen=True)
class Response:
    text: str
    details: dict


class Provider(Protocol):
    def complete(self, request: Request) -> Response: ...
