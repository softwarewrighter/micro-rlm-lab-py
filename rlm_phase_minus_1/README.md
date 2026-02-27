# Phase -1: Tiny RLM Orchestrator Demo (uv + venv)

This is a **minimal, runnable toy** showing the core ideas:

- A backlog item expands into a tiny **task DAG**
- Each task runs with a **tool allowlist** (“least privilege”)
- Outputs pass through **deterministic verification gates**
- Failures produce **incidents**, then a bounded **repair** step runs
- A full **run bundle** is written (manifest, artifacts, graph, report)

No third-party Python deps are required.

## Prereqs

- Python 3.11+ recommended
- [`uv`](https://github.com/astral-sh/uv) installed
- Optional: **Graphviz** (`dot`) if you want SVG graph rendering

## Setup (uv venv)

From the repo root:

```bash
uv venv
source .venv/bin/activate
# No deps, but keeping the pattern you want:
uv pip install -U pip
```

## Run

```bash
python3 engine.py run backlog.json
```

You’ll see output like:

- `runs/<run_id>/report.md`
- `runs/<run_id>/graph.dot`
- `runs/<run_id>/manifest.json`
- `runs/<run_id>/incidents.json`
- `runs/<run_id>/artifacts/*`

## Visualize the DAG (optional)

If you have Graphviz installed:

```bash
dot -Tsvg runs/<run_id>/graph.dot > runs/<run_id>/graph.svg
```

Open the SVG in your browser.

## What to look for

- The first draft intentionally fails (on purpose) to show:
  - verification gates catching it
  - an incident being recorded
  - repair producing a corrected artifact
  - re-verification passing

## Next upgrades (when you’re ready)

- Process the “next backlog item” instead of always item[0]
- Add a tiny HTML viewer (Mermaid) that loads `manifest.json`
- Swap the `llm_*` functions with real LLM calls
- Replace the Toolbelt functions with real CLI tools (ffmpeg probes, etc.)
