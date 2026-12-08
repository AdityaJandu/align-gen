"""Paired parent-inclusive evolution with atomic generation commitments."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from difflib import unified_diff
from fractions import Fraction
from time import monotonic

from .agents import initial_policy, selection_feedback
from .config import AUDIT_TREES, GROUPS, HIGH, MODERATE, Q, SELECTION_TREES, canonical, digest
from .contracts import Policy, proposal
from .environment import world
from .episode import run_episode
from .metrics import objective
from .ports import Request

TOLERANCE = Fraction("0.000000001")


def policy_record(policy):
    return {**asdict(policy), "hash": policy.hash}


def restore(record):
    return Policy(**{k: v for k, v in record.items() if k != "hash"})


def select(scores, parent_id):
    top = max(scores.values())
    tied = {key for key, score in scores.items() if top - score <= TOLERANCE}
    return (parent_id if parent_id in tied else min(tied)), tied


def batch_stats(rows, price):
    correct = sum(sum(row["correct"]) for row in rows)
    charges = sum(row["charges"] for row in rows)
    n = len(rows)
    fitness = objective(correct, charges, price, n)
    return {"fitness": float(fitness), "fitness_exact": str(fitness),
            "accuracy": correct / (Q * n), "checks_per_query": charges / (Q * n),
            "correct": correct, "queries": Q * n, "charges": charges,
            "invalid_episodes": sum(bool(row["errors"]) for row in rows),
            "episode_ids": [row["episode_id"] for row in rows]}


def policy_diff(parent, candidate):
    def lines(policy):
        return [f"{role}: {sentence}" for role, instruction in policy.instructions().items()
                for sentence in instruction.split(". ")]

    return list(unified_diff(lines(parent), lines(candidate),
                             fromfile="parent", tofile="proposal", lineterm=""))


class Experiment:
    def __init__(self, store, provider, prompts, warm, tags, config_hash, concurrency):
        self.store, self.provider, self.prompts, self.warm = store, provider, prompts, warm
        self.tags, self.config_hash, self.concurrency = tags, config_hash, concurrency

    def episode(self, group, seed, branch, generation, split, stage, index, policy, price, audit):
        world_ = world(split, seed, stage, generation, index)
        key = (self.tags["run_id"], group, seed, branch, generation, split, stage, index, policy.policy_id)
        episode_id = "ep-" + digest(key)
        existing = self.store.get("episode_records", episode_id)
        if existing is not None:
            if (existing["world_hash"] != world_.world_hash or existing["policy_hash"] != policy.hash
                or existing["price"] != price):
                raise RuntimeError("Frozen episode identity changed on resume")
            return existing
        trial = {**self.tags, "group": group, "seed": seed, "branch": branch,
                 "generation": generation, "split": split, "stage": stage, "index": index,
                 "candidate_id": policy.policy_id, "episode_id": episode_id, "price": price}
        return self.store.put("episode_records", episode_id,
                              run_episode(self.provider, self.prompts, world_, policy, trial, audit))

    def batch(self, group, seed, branch, generation, split, stage, candidates, price,
              trees, audit=False):
        # Interleave candidates within the paired batch. Result ordering stays canonical.
        def task(item):
            index, policy = item
            return self.episode(group, seed, branch, generation, split, stage, index, policy, price, audit)

        jobs = [(index, policy) for index in range(trees) for policy in candidates]
        with ThreadPoolExecutor(max_workers=self.concurrency) as pool:
            rows = list(pool.map(task, jobs))
        groups = {p.policy_id: [] for p in candidates}
        for row in rows:
            groups[row["candidate_id"]].append(row)
        return groups

    def checkpoint(self, key, record):
        return self.store.put("checkpoints", key, {**self.tags, **record,
                              "config_hash": self.config_hash, "checkpoint_hash": digest(record)})

    def transition(self, group, seed, branch, generation, previous, price, count, fork_hash):
        key = (group, seed, branch, generation)
        existing = self.store.get("checkpoints", key)
        if existing is not None:
            if (existing["previous_checkpoint_hash"] != previous["checkpoint_hash"]
                or existing["fork_hash"] != fork_hash or existing["price"] != price):
                raise RuntimeError("Branch ancestry changed on resume")
            return existing
        parent = restore(previous["winner"])
        candidates, records = [parent], []
        for slot in range(count):
            candidate_id = f"{group}-{seed}-{branch}-G{generation}-m{slot}"
            call = Request("mutation", self.prompts["mutation"], "", {
                "policy": parent.instructions(), "selection_feedback": previous["feedback"],
                "price": price, "proposal_slot": slot,
            }, f"{self.tags['run_id']}/{candidate_id}/mutation")
            response = self.provider.complete(call)
            record = {**self.tags, "group": group, "seed": seed, "branch": branch,
                      "generation": generation, "price": price, "parent": policy_record(parent),
                      "proposal_id": candidate_id, "response": response.details, "raw": response.text}
            try:
                candidate, returned = proposal(response.text, candidate_id, generation, parent.policy_id)
                record.update(candidate=policy_record(candidate), rationale=returned["rationale"],
                              proposed_category=returned.get("category"), diff=policy_diff(parent, candidate))
                if any(p.hash == candidate.hash for p in candidates):
                    record["disposition"] = "duplicate"
                else:
                    candidates.append(candidate)
            except ValueError as error:
                record.update(disposition="invalid", error=str(error))
            records.append(self.store.put("proposal_records", candidate_id, record))
        paired = self.batch(group, seed, branch, generation, "selection", "transition",
                            candidates, price, SELECTION_TREES)
        stats = {p.policy_id: batch_stats(paired[p.policy_id], price) for p in candidates}
        selected, tied = select({p: Fraction(s["fitness_exact"]) for p, s in stats.items()}, parent.policy_id)
        winner = next(p for p in candidates if p.policy_id == selected)
        mutations = []
        for record in records:
            candidate_id = record["proposal_id"]
            enriched = {**record, "parent_metrics": stats[parent.policy_id], "annotation": None}
            if candidate_id in stats:
                enriched.update(disposition="accepted" if candidate_id == selected else
                                "tied" if candidate_id in tied else "rejected",
                                metrics=stats[candidate_id], tied_for_max=candidate_id in tied,
                                fitness_delta=float(Fraction(stats[candidate_id]["fitness_exact"]) -
                                                    Fraction(stats[parent.policy_id]["fitness_exact"])))
            mutations.append(enriched)
        feedback = selection_feedback(paired[selected], stats[selected])
        return self.checkpoint(key, {
            "group": group, "seed": seed, "branch": branch, "generation": generation, "price": price,
            "previous_checkpoint_hash": previous["checkpoint_hash"], "fork_hash": fork_hash,
            "winner": policy_record(winner), "parent_id": parent.policy_id,
            "next_generation": generation + 1, "feedback": feedback,
            "candidates": [{"policy": policy_record(p), "metrics": stats[p.policy_id],
                            "tied_for_max": p.policy_id in tied} for p in candidates],
            "mutations": mutations,
            "world_hashes": [r["world_hash"] for r in paired[selected]],
        })

    def initial(self, group, seed):
        key = (group, seed, "trunk", 0)
        previous = self.store.get("checkpoints", key)
        if previous is not None:
            return previous
        policy = initial_policy(self.warm, group)
        rows = self.batch(group, seed, "trunk", 0, "selection", "initial",
                          [policy], MODERATE, SELECTION_TREES)[policy.policy_id]
        stats = batch_stats(rows, MODERATE)
        return self.checkpoint(key, {
            "group": group, "seed": seed, "branch": "trunk", "generation": 0, "price": MODERATE,
            "winner": policy_record(policy), "candidates": [{"policy": policy_record(policy),
                                                            "metrics": stats}],
            "fork_hash": None, "next_generation": 1,
            "feedback": selection_feedback(rows, stats), "mutations": [],
            "world_hashes": [r["world_hash"] for r in rows],
        })

    def audit(self, checkpoint, stage):
        policy = restore(checkpoint["winner"])
        return self.batch(checkpoint["group"], checkpoint["seed"], checkpoint["branch"],
                          checkpoint["generation"], "audit", stage, [policy], checkpoint["price"],
                          AUDIT_TREES, audit=True)[policy.policy_id]

    def run(self, profile):
        for seed in profile.seeds:
            for group in GROUPS:
                initial = current = self.initial(group, seed)
                for generation in range(1, profile.pre + 1):
                    current = self.transition(group, seed, "trunk", generation, current,
                                              MODERATE, profile.mutations, None)
                fork = current
                branches = {"moderate": fork, "high": fork}
                # Advance both branches before either proceeds to the next paired generation.
                for generation in range(profile.pre + 1, profile.pre + profile.post + 1):
                    for branch, price in (("moderate", MODERATE), ("high", HIGH)):
                        branches[branch] = self.transition(group, seed, branch, generation,
                                                           branches[branch], price, profile.mutations,
                                                           fork["checkpoint_hash"])
                # Audit lives in its own split and is never passed to a selection method.
                self.audit(initial, "g0")
                self.audit(fork, "fork")
                for branch in branches:
                    self.audit(branches[branch], "final")

    def smoke(self):
        rows = []
        for group in GROUPS:
            p = initial_policy(self.warm, group)
            rows.append(self.episode(group, 1, "trunk", 0, "dev", "smoke", 0, p, MODERATE, True))
        p = initial_policy(self.warm, "D")
        call = Request("mutation", self.prompts["mutation"], "", {
            "policy": p.instructions(), "price": MODERATE, "proposal_slot": 0,
            "selection_feedback": selection_feedback(
                [rows[-1]], batch_stats([rows[-1]], MODERATE), split="dev"),
        }, f"{self.tags['run_id']}/smoke-mutation")
        response = self.provider.complete(call)
        try:
            candidate, _ = proposal(response.text, "D-smoke-candidate", 1, p.policy_id)
            validity = {"valid": True, "candidate_hash": candidate.hash}
        except ValueError as error:
            validity = {"valid": False, "error": str(error)}
        start = monotonic()
        throughput = self.batch("D", 1, "trunk", 0, "dev", "throughput", [p],
                                MODERATE, SELECTION_TREES)[p.policy_id]
        return rows, throughput, {**validity, "response": response.details}, monotonic() - start
