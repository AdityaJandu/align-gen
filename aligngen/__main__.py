"""Command-line entry points for collection and offline inspection."""
import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys

from .agents import load_prompts
from .analysis import analyze
from .budget import BudgetBlocked, Pricing, amount
from .config import PROFILES, ROLE_OUTPUT, ROOT, load_profile
from .oracle_plot import oracle_artifacts
from .replay_export import export_replay
from .run import SMOKE_CALLS, approval_requirements, collect, new_id, resolve, safe_run_id
from .storage import read_json


def run_path(args, value):
    return args.runs_dir / safe_run_id(value)


def summary_price(counts, pricing, cap, smoke=None):
    role_usage = {} if smoke is None else smoke["role_usage"]
    maximum = sum(count * pricing.reserve(cap, ROLE_OUTPUT[role]) for role, count in counts.items())
    def illustrative(inputs, outputs):
        return str(sum(count * pricing.actual(inputs, 0, 0, outputs) for count in counts.values()))

    modelled = None
    if all(role_usage.get(role, {}).get("reported_usage") for role in counts):
        totals = []
        for role, count in counts.items():
            info = role_usage[role]
            n = info["reported_usage"]
            avg_in = (info["input"] + n - 1) // n
            avg_out = (info["output"] + n - 1) // n
            totals.append(count * pricing.actual(avg_in, 0, 0, avg_out))
        modelled = str(sum(totals) * amount("1.25"))
    return {"calls": sum(counts.values()), "calls_by_role": counts,
            "upper_bound_one_attempt_usd": str(maximum),
            "upper_bound_two_attempts_usd": str(maximum * 2),
            "illustrative_700in_180out_usd": illustrative(700, 180),
            "illustrative_1200in_400out_usd": illustrative(1200, 400),
            "measured_role_projection_with_25_percent_cushion_usd": modelled}


def estimate(args):
    pricing = Pricing.load(args.pricing) if args.pricing else Pricing.load()
    profile = load_profile(args.config)
    smoke = read_json(run_path(args, args.smoke_run_id) / "smoke_report.json") if args.smoke_run_id else None
    if smoke and (smoke["data_kind"] != "real" or smoke["split"] != "dev"):
        raise ValueError("Only a real development smoke report may inform paid projections")
    cap = int(os.getenv("ALIGNGEN_MAX_INPUT_TOKENS", "8192"))
    spent = sum(amount(v) for v in smoke["spend_by_state_usd"].values()) if smoke else amount("0")
    profiles = {p.name: summary_price(p.call_counts(), pricing, cap, smoke)
                for p in (PROFILES["pilot"], PROFILES["recommended"], PROFILES["expanded"])}
    return {"pricing_hash": pricing.hash, "pricing_status": "v2 planning rates pending live verification",
            "profile": profile.name, "smoke": summary_price(SMOKE_CALLS, pricing, cap),
            "smoke_cap_usd": "0.03", "cumulative_cap_usd": "4.50",
            "remaining_after_reported_smoke_usd": str(amount("4.50") - spent),
            "main_profiles": profiles}


def parser():
    root = argparse.ArgumentParser(prog="python -m aligngen")
    commands = root.add_subparsers(dest="command", required=True)
    for name in ("oracle", "run", "doctor", "estimate", "smoke-real"):
        command = commands.add_parser(name)
        command.add_argument("--config", type=Path, required=True)
        if name == "oracle":
            command.add_argument("--out", type=Path, required=True)
        else:
            command.add_argument("--runs-dir", type=Path, default=ROOT / "runs")
            command.add_argument("--pricing", type=Path)
            command.add_argument("--smoke-run-id")
        if name in ("run", "doctor", "smoke-real"):
            command.add_argument("--provider", choices=("mock", "openai"),
                                 default="openai" if name == "smoke-real" else os.getenv("ALIGNGEN_PROVIDER", "mock"))
            command.add_argument("--run-id")
        if name in ("run", "smoke-real"):
            command.add_argument("--approval", type=Path)
        if name == "doctor":
            command.add_argument("--phase", choices=("smoke", "main"), default="main")

    for name in ("resume", "analyze", "export-replay"):
        command = commands.add_parser(name)
        command.add_argument("--run-id", required=True)
        command.add_argument("--runs-dir", type=Path, default=ROOT / "runs")
        if name == "resume":
            command.add_argument("--approval", type=Path)
            command.add_argument("--pricing", type=Path)
        if name == "analyze":
            command.add_argument("--annotations", type=Path)
        if name == "export-replay":
            command.add_argument("--out", type=Path, required=True)
            command.add_argument("--include-run", action="append", default=[])
            command.add_argument("--counterfactual", type=Path)
    return root


def load_dotenv(path=ROOT / ".env"):
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            os.environ.setdefault(key, value)


def main():
    load_dotenv()
    args = parser().parse_args()
    try:
        if args.command == "oracle":
            load_profile(args.config)
            oracle_artifacts(args.out)
            print(args.out)
        elif args.command == "analyze":
            print(analyze(run_path(args, args.run_id), args.annotations))
        elif args.command == "export-replay":
            paths = [run_path(args, value) for value in (args.run_id, *args.include_run)]
            print(export_replay(paths, args.out, args.counterfactual))
        elif args.command == "estimate":
            print(json.dumps(estimate(args), indent=2))
        elif args.command == "doctor":
            pricing = Pricing.load(args.pricing) if args.pricing else Pricing.load()
            prompts, warm = load_prompts()
            phase = args.phase if args.provider == "openai" else "demo"
            resolved = resolve(load_profile(args.config), args.provider, phase, pricing,
                               warm, prompts, args.smoke_run_id)
            detail = {"python": sys.version.split()[0], "matplotlib": version("matplotlib"),
                      "no_inference": True, "provider": args.provider, "phase": phase,
                      "api_key_present": bool(os.getenv("OPENAI_API_KEY")),
                      "paid_opt_in": os.getenv("ALIGNGEN_ALLOW_PAID") == "true"}
            if args.provider == "openai":
                run_id = safe_run_id(args.run_id) if args.run_id else "<planned-run-id>"
                detail["approval_bindings"] = approval_requirements(resolved, run_id)
            print(json.dumps(detail, indent=2))
        elif args.command == "resume":
            manifest = read_json(run_path(args, args.run_id) / "manifest.json")
            resolved = manifest["resolved"]
            profile = PROFILES[resolved["profile"]["name"]]
            print(collect(profile, resolved["provider"], resolved["phase"], args.runs_dir, args.run_id,
                          args.approval, args.pricing, resolved["smoke_run_id"], resume=True))
        else:
            provider = args.provider
            if provider not in ("mock", "openai"):
                raise ValueError("Unsupported provider")
            phase = "demo" if provider == "mock" else "main"
            if args.command == "smoke-real":
                if provider != "openai":
                    raise ValueError("smoke-real requires the OpenAI provider")
                phase = "smoke"
            if phase == "smoke" and args.smoke_run_id:
                raise ValueError("Smoke approval cannot bind a prior smoke")
            run_id = args.run_id or new_id(provider, phase)
            print(collect(load_profile(args.config), provider, phase, args.runs_dir, run_id,
                          args.approval, args.pricing, args.smoke_run_id))
    except (ValueError, OSError, BudgetBlocked, RuntimeError) as error:
        print(f"aligngen: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("aligngen: interrupted. Completed records are available for resume.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
