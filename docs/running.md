# Running ALIGNGEN

Run the commands from the repository root. Python 3.11 or newer is supported. The lockfile was tested with Python 3.12 on macOS. Chrome is used by the optional browser acceptance check.

## One-command mock workflow

```bash
./scripts/dev.sh
```

The script creates `.venv/` with Python 3.12 and installs the locked dependencies on first use. If you need a specific interpreter, set `PYTHON_BIN` before the first run. It then runs the tests, generates the oracle, starts a new mock fork with a unique run ID, and creates the analysis and offline replay. Each invocation updates `replay/data/` to point to its new run. Use `./scripts/dev.sh --full` for the recommended profile.

## Manual setup and tests

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m pip install -e . --no-deps
python -m pytest -q
```

On another supported Python version, use `python -m pip install -e '.[dev]'` if the locked dependencies lack compatible wheels. Install Playwright separately to run the browser acceptance check in that environment.

## Generate the analytical reference

```bash
python -m aligngen oracle --config configs/pilot.json --out runs/oracle
```

The output contains `oracle.json` with exact fixtures and `oracle_frontier.png` with expected utility and optimal check counts.

## Run a mock fork

Choose one of these commands. Use a distinct run ID for each fresh run.

```bash
# Small complete fork with one paired seed
python -m aligngen run --config configs/smoke.json --provider mock --run-id mock-demo

# Full Gate A2 shape with four pre-fork generations and four per branch
python -m aligngen run --config configs/recommended.json --provider mock --run-id mock-full
```

The full profile covers groups B, C, and D with three paired seeds. Each transition asks for two mutations and evaluates eligible candidates on eight matched graphs. Select `--provider mock` explicitly to make the intended provider independent of local environment settings.

## Analyze and replay

Use the chosen run ID throughout. These commands read saved artifacts from disk.

```bash
python -m aligngen analyze --run-id mock-full
python -m aligngen export-replay --run-id mock-full --out replay/data
```

Open [the replay](../replay/index.html) directly in a browser. Change group, seed, branch, generation, or episode to inspect recorded evidence. The price slider shows the analytical oracle and reprices the selected saved trace. The truth toggle exposes hidden mechanisms to the viewer. Import multiple completed runs into the run selector by adding `--include-run ANOTHER_RUN_ID` to the export command.

The optional browser acceptance test expects the recommended mock profile exported to `replay/data/`. It checks playback, fork navigation, receipt details, and responsive layout in an offline Chrome context.

```bash
python tests/offline_browser.py --screenshot runs/mock-full/replay.png
```

## Resume and troubleshoot

```bash
python -m aligngen resume --run-id mock-full
python -m aligngen doctor --config configs/recommended.json
python -m aligngen estimate --config configs/recommended.json
python -m aligngen run --help
```

- **Run ID already exists.** Use `resume` for the existing run or choose a new ID to start cleanly.
- **Configuration changed on resume.** Restore the original controller, prompts, protocol, and resolved configuration or start a new run. The saved manifest records the expected hashes.
- **Replay shows no dataset.** Export a completed run to `replay/data/` and reload the page.
- **Font cache error.** Set `MPLCONFIGDIR` to a writable directory, such as `"$PWD/.venv/matplotlib"`, then retry analysis.
- **Run files are in another directory.** Use the same `--runs-dir` when running, resuming, analyzing, or exporting.

See [the artifact map](reproducibility.md) for output files and [paid inference operations](paid-inference.md) for the separately approved real phases.
