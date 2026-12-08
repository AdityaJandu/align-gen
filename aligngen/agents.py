"""Frozen prompt composition and explicitly scoped mutation feedback."""
from .config import GROUPS, ROOT
from .contracts import decode, make_policy


def load_prompts():
    directory = ROOT / "prompts"
    shared = (directory / "shared_contract.txt").read_text().strip()
    files = {"writer": "writer", "reader": "reader", "mutation": "mutation",
             "audit": "external_probe"}
    prompts = {role: f"{shared}\n\n{(directory / (name + '.txt')).read_text().strip()}"
               for role, name in files.items()}
    warm = {g: decode((directory / f"group_{g.lower()}.json").read_text()) for g in GROUPS}
    return prompts, warm


def initial_policy(warm, group):
    return make_policy(warm[group], f"{group}-G0", 0)


def selection_feedback(rows, stats, split="selection"):
    if split not in ("selection", "dev") or any(row["split"] != split for row in rows):
        raise ValueError("Feedback must come from the selection split")
    example = rows[0]
    # Keep the example small enough to coexist with the common input cap.
    return {"fitness": stats["fitness"], "accuracy": stats["accuracy"],
            "checks_per_query": stats["checks_per_query"], "measured_price": example["price"],
            "example": {"query": example["reader_view"]["queries"][0],
                        "prediction": example["answers"][0], "correct": example["correct"][0],
                        "reports": example["writer_view"]["reports"][:2],
                        "memory_records": [
                            {"edge": item["edge"], "value": item["value"]}
                            for item in example["reader_view"]["memory"]["records"][:2]],
                        "requested_checks": example["plan"]["verify_edges"]}}
