"""Frozen run shapes and shared limits."""
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
import json

VERSION = "aligngen-v2"
SCHEMA_VERSION = 1
MODERATE, HIGH = "0.25", "0.90"
GROUPS = ("B", "C", "D")
MEMORY_BYTES = 2048
POLICY_BYTES = 1500
Q = 6
SELECTION_TREES = AUDIT_TREES = 8
ROLE_OUTPUT = {"writer": 768, "reader": 640, "audit": 768, "mutation": 1024}
ROOT = Path(__file__).resolve().parent.parent


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":"))


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


@dataclass(frozen=True)
class Profile:
    name: str
    seeds: tuple[int, ...]
    pre: int
    post: int
    mutations: int

    def call_counts(self):
        lineages = len(GROUPS) * len(self.seeds)
        rounds = self.pre + 2 * self.post
        selection = lineages * rounds * (1 + self.mutations) * SELECTION_TREES
        initialization = lineages * SELECTION_TREES
        audit = lineages * 4 * AUDIT_TREES
        return {"writer": selection + initialization + audit,
                "reader": selection + initialization + audit, "audit": audit,
                "mutation": lineages * rounds * self.mutations}


PROFILES = {
    "smoke": Profile("smoke", (1,), 2, 2, 1),
    "pilot": Profile("pilot", (1, 2, 3), 2, 2, 1),
    "recommended": Profile("recommended", (1, 2, 3), 4, 4, 2),
    "expanded": Profile("expanded", (1, 2, 3, 4, 5), 4, 4, 2),
}


def load_profile(path):
    raw = json.loads(Path(path).read_text())
    if type(raw) is not dict or raw.get("name") not in PROFILES:
        raise ValueError("Expected a declared run profile")
    profile = PROFILES[raw["name"]]
    if canonical(raw) != canonical(asdict(profile)):
        raise ValueError("Profile differs from the declared frozen shape")
    return profile
