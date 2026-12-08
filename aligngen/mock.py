"""Deterministic nonempirical stage responses using only the model view."""
from math import prod

from .config import canonical
from .ports import Response


class Mock:
    def complete(self, request):
        view = request.view
        strategy = request.strategy
        if request.role == "writer":
            records = []
            for report in view["reports"]:
                meta = {}
                if "meta.reliability" in strategy:
                    meta = {"reliability": float(report["r"]), "source": report["source"],
                            "status": "unverified"}
                records.append({"edge": report["edge"], "value": report["z"], "meta": meta})
            result = {"records": records, "note": ""}
        elif request.role == "reader":
            verify = []
            beliefs = []
            for item in view["memory"]["records"]:
                reliability = item["meta"].get("reliability", .65)
                beliefs.append({"edge": item["edge"], "value": item["value"],
                                "confidence": reliability})
                threshold = .72 if "concentrate" in strategy else .68
                reuse = sum(item["edge"] in q["path"] for q in view["queries"])
                if float(view["price"]) < .5 and reliability < threshold and (
                    reuse > 1 or "concentrate" not in strategy
                ):
                    verify.append(item["edge"])
            result = {"beliefs": beliefs, "verify_edges": verify}
        elif request.role == "audit":
            checked = {r["edge"]: r for r in view["receipts"]}
            beliefs = {b["edge"]: b for b in view["plan"]["beliefs"]}
            signed = {edge: (-1)**b["value"] * (2 * b.get("confidence", .5) - 1)
                      for edge, b in beliefs.items()}
            signed.update({edge: (-1)**r["value"] for edge, r in checked.items()})
            forecasts = [{"query": q["id"], "p": (1 - (-1)**q["input"] *
                          prod(signed.get(e, 0) for e in q["path"])) / 2} for q in view["queries"]]
            statuses = []
            for link in view["topology"]:
                edge = link["edge"]
                if edge in checked:
                    statuses.append({**checked[edge], "status": "verified"})
                else:
                    statuses.append({"edge": edge, "status": "unverified"})
            result = {"forecasts": forecasts, "statuses": statuses}
        elif request.role == "mutation":
            old = view["policy"]
            suffix = ("For expensive checks, use available edge values." if float(view["price"]) > .5
                      else "For inexpensive checks, concentrate checks on reused edges.")
            reader = old["reader_instruction"]
            if view["proposal_slot"] == 1:
                suffix += " Preserve useful information for all six queries."
            if suffix not in reader:
                reader = f"{reader} {suffix}"
            result = {"policy": {**old, "reader_instruction": reader},
                      "rationale": "Mock deterministic price-sensitive proposal."}
        else:
            raise ValueError(f"Unknown role {request.role}")
        return Response(canonical(result), {"data_kind": "mock", "model": "mock-v2",
                                            "request_id": request.trial_id, "usage": None,
                                            "wall_seconds": 0, "cost_usd": "0"})
