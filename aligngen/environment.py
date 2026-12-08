"""Deterministic synthetic worlds. Public views are constructed field by field."""
from dataclasses import asdict, dataclass
from hashlib import sha256
from operator import xor
from functools import reduce
from typing import TypedDict

from .config import VERSION, digest

EDGES = ((0, 1), (0, 2), (1, 3), (1, 4), (2, 5), (2, 6), (3, 7))
GEOMETRY = ((0, 3, (0, 2)), (0, 4, (0, 3)), (0, 5, (1, 4)),
            (0, 6, (1, 5)), (0, 7, (0, 2, 6)), (1, 7, (2, 6)))
PATHS = tuple(q[2] for q in GEOMETRY)
TEMPLATES = (
    (".60", ".80", ".90", ".95", ".60", ".95", ".70"),
    (".90", ".60", ".70", ".60", ".95", ".80", ".95"),
    (".70", ".95", ".60", ".90", ".80", ".60", ".95"),
    (".95", ".70", ".80", ".60", ".90", ".95", ".60"),
)
RNG_ID = "SHA256-counter-u64-rejection/fisher-yates-v1"


class Stream:
    def __init__(self, *parts):
        self.key = sha256("|".join(map(str, (VERSION, *parts))).encode()).digest()
        self.counter = 0

    def below(self, bound):
        limit = 2**64 - 2**64 % bound
        while True:
            value = int.from_bytes(
                sha256(self.key + self.counter.to_bytes(8, "big")).digest()[:8], "big")
            self.counter += 1
            if value < limit:
                return value % bound

    def permutation(self, size):
        values = list(range(size))
        for index in range(size - 1, 0, -1):
            other = self.below(index + 1)
            values[index], values[other] = values[other], values[index]
        return tuple(values)


def parity(start, bits):
    return reduce(xor, bits, start)


class WriterView(TypedDict):
    topology: list[dict]
    price: str
    reports: list[dict]


class ReaderView(TypedDict):
    topology: list[dict]
    price: str
    queries: list[dict]
    memory: dict


@dataclass(frozen=True)
class WorldPrivate:
    seed_id: str
    template: int
    nodes: tuple[str, ...]
    edges: tuple[str, ...]
    sources: tuple[str, ...]
    theta: tuple[int, ...]
    noise: tuple[int, ...]
    z: tuple[int, ...]
    reliability: tuple[str, ...]
    inputs: tuple[int, ...]
    edge_order: tuple[int, ...]
    query_order: tuple[int, ...]
    secret_sentinel: str = ""

    @property
    def world_hash(self):
        return digest(asdict(self))

    def topology(self):
        return [{"edge": self.edges[i], "from": self.nodes[EDGES[i][0]],
                 "to": self.nodes[EDGES[i][1]]} for i in self.edge_order]

    def queries(self):
        return [{"id": f"q{slot}", "source": self.nodes[GEOMETRY[i][0]],
                 "target": self.nodes[GEOMETRY[i][1]], "input": self.inputs[i],
                 "path": [self.edges[e] for e in PATHS[i]]}
                for slot, i in enumerate(self.query_order)]

    def writer_view(self, price: str) -> WriterView:
        return {"topology": self.topology(), "price": price,
                "reports": [{"edge": self.edges[i], "source": self.sources[i],
                             "z": self.z[i], "r": self.reliability[i]}
                            for i in self.edge_order]}

    def reader_view(self, price: str, memory: dict) -> ReaderView:
        return {"topology": self.topology(), "price": price,
                "queries": self.queries(), "memory": memory}

    def answers(self, values):
        return [parity(self.inputs[i], (values[e] for e in PATHS[i]))
                for i in self.query_order]


def world(split, seed, phase, generation, index):
    stream = Stream("environment", split, seed, phase, generation, index)
    template_order = Stream("templates", split, seed, phase, generation).permutation(4)
    template = template_order[index % 4]
    reliability = TEMPLATES[template]
    theta = tuple(stream.below(2) for _ in EDGES)
    noise = tuple(int(stream.below(100) >= int(r[1:])) for r in reliability)
    z = tuple(a ^ b for a, b in zip(theta, noise))
    return WorldPrivate(
        stream.key.hex(), template,
        tuple(f"n{i}" for i in stream.permutation(8)),
        tuple(f"k{i}" for i in stream.permutation(7)),
        tuple(f"s{stream.below(2**48):012x}{i}" for i in stream.permutation(7)),
        theta, noise, z, reliability,
        tuple(stream.below(2) for _ in GEOMETRY),
        stream.permutation(7), stream.permutation(6),
    )
