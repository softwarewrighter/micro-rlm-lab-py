#!/usr/bin/env python3
"""
Phase -1: Tiny RLM-style orchestrator demo.

Goals demonstrated:
- Backlog item -> small task DAG
- Each task has a minimal toolbelt (least privilege)
- Deterministic verification gates
- Failure -> incident record -> bounded repair -> re-verify
- Traceable run bundle: manifests, artifacts, graph, report

No third-party deps.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple


# -----------------------------
# Utility / storage
# -----------------------------

def now_id() -> str:
    # sortable-ish run id
    return datetime.now().strftime("%Y%m%d_%H%M%S")

def mkdirp(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)

def write_text(path: Path, s: str) -> None:
    mkdirp(path.parent)
    path.write_text(s, encoding="utf-8")

def write_json(path: Path, obj: Any) -> None:
    mkdirp(path.parent)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True), encoding="utf-8")

def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


# -----------------------------
# Toolbelt (least privilege)
# -----------------------------

class ToolError(RuntimeError):
    pass

class Toolbelt:
    """Expose only allowlisted tools to a task."""
    def __init__(self, allowed: Dict[str, Callable[..., Any]]):
        self._allowed = allowed

    def call(self, name: str, *args, **kwargs):
        fn = self._allowed.get(name)
        if fn is None:
            raise ToolError(f"Tool not allowed: {name}")
        return fn(*args, **kwargs)

    @property
    def allowed_tools(self) -> List[str]:
        return sorted(self._allowed.keys())


# -----------------------------
# Task model
# -----------------------------

@dataclass
class GateResult:
    ok: bool
    gate: str
    expected: str
    observed: str

@dataclass
class Incident:
    task_id: str
    gate: str
    expected: str
    observed: str
    suggested_fix: str

@dataclass
class TaskResult:
    status: str  # "pass" | "fail" | "skipped"
    outputs: Dict[str, Any]
    gates: List[GateResult]
    started_ms: int
    ended_ms: int
    tool_allowlist: List[str]

@dataclass
class Task:
    id: str
    kind: str
    deps: List[str]
    inputs: Dict[str, Any]
    # allowlist is names of tools; tool mapping is in registry
    allowlist: List[str]


# -----------------------------
# "LLM" simulation layer
# -----------------------------
# For Phase -1, we simulate LLM behavior with deterministic functions.
# You can later swap these with real LLM calls while keeping the orchestration contracts.

def llm_plan(item: Dict[str, Any]) -> Dict[str, Any]:
    """Returns a tiny plan payload. (No tools allowed.)"""
    # This is intentionally small and boring.
    return {
        "title": item.get("title", "Untitled"),
        "type": item["type"],
        "constraints": item.get("constraints", {}),
    }

def llm_draft(item: Dict[str, Any], attempt: int) -> str:
    """
    Draft output. We intentionally make attempt 1 sometimes fail gates to show incidents/repair.
    """
    t = item["type"]
    if t == "haiku":
        # attempt 1: violate 3-line constraint by producing 4 lines
        if attempt == 1:
            return "Tiny bots in a loop\nTools in a small toolbelt\nChecks catch what slips through\nAgain\n"
        # attempt 2+: correct to 3 lines
        return "Tiny bots in a loop\nTools trimmed to what we need\nChecks keep us honest\n"
    elif t == "summary":
        src = item["inputs"]["text"]
        # attempt 1: too long
        if attempt == 1:
            return (src + " " + src).strip()
        # attempt 2+: shorten
        words = src.split()
        return " ".join(words[: min(40, len(words))])
    elif t == "filenames":
        # attempt 1: include a duplicate + invalid chars
        if attempt == 1:
            return "My File.md\nmy-file.md\nmy-file.md\n"
        return "notes_01.md\nnotes_02.md\nnotes_03.md\n"
    else:
        return f"Unsupported type: {t}"

def llm_repair(item: Dict[str, Any], failures: List[GateResult]) -> str:
    """
    Repair strategy based on failures. Keep it simple and deterministic.
    """
    t = item["type"]
    if t == "haiku":
        return "Tiny bots in a loop\nTools trimmed to what we need\nChecks keep us honest\n"
    if t == "summary":
        src = item["inputs"]["text"]
        max_words = int(item["constraints"].get("max_words", 50))
        return " ".join(src.split()[:max_words])
    if t == "filenames":
        # enforce safe regex and uniqueness
        return "notes_01.md\nnotes_02.md\nnotes_03.md\n"
    return "Repair not implemented"


# -----------------------------
# Verification gates
# -----------------------------

FILENAME_RE = re.compile(r"^[a-z0-9_-]+\.md$")

def verify_item(item: Dict[str, Any], draft: str) -> List[GateResult]:
    t = item["type"]
    gates: List[GateResult] = []
    if t == "haiku":
        lines = [ln for ln in draft.splitlines() if ln.strip() != ""]
        ok = (len(lines) == 3)
        gates.append(GateResult(
            ok=ok,
            gate="haiku_lines",
            expected="exactly 3 non-empty lines",
            observed=f"{len(lines)} line(s)"
        ))
    elif t == "summary":
        max_words = int(item["constraints"].get("max_words", 50))
        wc = len(draft.split())
        gates.append(GateResult(
            ok=(wc <= max_words),
            gate="summary_max_words",
            expected=f"<= {max_words} words",
            observed=f"{wc} words"
        ))
    elif t == "filenames":
        names = [ln.strip() for ln in draft.splitlines() if ln.strip()]
        unique = (len(set(names)) == len(names))
        valid = all(bool(FILENAME_RE.match(n)) for n in names)
        gates.append(GateResult(
            ok=unique,
            gate="filenames_unique",
            expected="all filenames unique",
            observed=f"{len(names)-len(set(names))} duplicate(s)"
        ))
        gates.append(GateResult(
            ok=valid,
            gate="filenames_regex",
            expected=r"each matches ^[a-z0-9_-]+\.md$",
            observed="all valid" if valid else "one or more invalid"
        ))
    else:
        gates.append(GateResult(
            ok=False,
            gate="supported_type",
            expected="haiku|summary|filenames",
            observed=f"{t}"
        ))
    return gates


# -----------------------------
# Tool registry
# -----------------------------

def tool_fs_write(path: Path, content: str) -> str:
    write_text(path, content)
    return str(path)

def tool_make_manifest(path: Path, payload: Dict[str, Any]) -> str:
    write_json(path, payload)
    return str(path)

def tool_word_count(s: str) -> int:
    return len(s.split())

def tool_regex_test(s: str, pattern: str) -> bool:
    return bool(re.search(pattern, s))


TOOL_REGISTRY: Dict[str, Callable[..., Any]] = {
    "fs_write": tool_fs_write,
    "make_manifest": tool_make_manifest,
    "word_count": tool_word_count,
    "regex_test": tool_regex_test,
}


# -----------------------------
# Orchestrator
# -----------------------------

def topo_sort(tasks: Dict[str, Task]) -> List[str]:
    # Kahn's algorithm
    indeg = {tid: 0 for tid in tasks}
    for t in tasks.values():
        for d in t.deps:
            indeg[t.id] += 1

    q = [tid for tid, deg in indeg.items() if deg == 0]
    out: List[str] = []
    while q:
        tid = q.pop(0)
        out.append(tid)
        for t2 in tasks.values():
            if tid in t2.deps:
                indeg[t2.id] -= 1
                if indeg[t2.id] == 0:
                    q.append(t2.id)
    if len(out) != len(tasks):
        raise RuntimeError("cycle detected in tasks")
    return out

def ms() -> int:
    return int(time.time() * 1000)

def run_task(task: Task, ctx: Dict[str, Any], run_dir: Path) -> TaskResult:
    started = ms()
    toolbelt = Toolbelt({name: TOOL_REGISTRY[name] for name in task.allowlist})
    outputs: Dict[str, Any] = {}
    gates: List[GateResult] = []
    status = "pass"

    def artifact_path(rel: str) -> Path:
        return run_dir / "artifacts" / rel

    try:
        if task.kind == "plan":
            item = ctx["item"]
            plan = llm_plan(item)
            outputs["plan"] = plan
            toolbelt  # no tools used
        elif task.kind == "draft":
            item = ctx["item"]
            attempt = int(ctx.get("attempt", 1))
            draft = llm_draft(item, attempt=attempt)
            p = artifact_path("draft.txt")
            toolbelt.call("fs_write", p, draft)
            outputs["draft_path"] = str(p)
            outputs["attempt"] = attempt
        elif task.kind == "verify":
            item = ctx["item"]
            draft_path = Path(ctx["draft_path"])
            draft = draft_path.read_text(encoding="utf-8")
            gates = verify_item(item, draft)
            ok = all(g.ok for g in gates)
            outputs["ok"] = ok
            outputs["gates"] = [asdict(g) for g in gates]
            if not ok:
                status = "fail"
        elif task.kind == "repair":
            item = ctx["item"]
            if not ctx.get("needs_repair", False):
                status = "skipped"
            else:
                draft_path = Path(ctx["draft_path"])
                draft = draft_path.read_text(encoding="utf-8")
                failures = [GateResult(**g) if isinstance(g, dict) else g
                            for g in ctx["failures"]]
                repaired = llm_repair(item, failures)
                p = artifact_path("draft.txt")
                toolbelt.call("fs_write", p, repaired)
                outputs["draft_path"] = str(p)
                outputs["attempt"] = int(ctx.get("attempt", 1))
        elif task.kind == "bundle":
            # Create a small manifest for this item
            payload = {
                "item_title": ctx["item"]["title"],
                "item_type": ctx["item"]["type"],
                "draft_path": ctx.get("draft_path"),
                "verified": bool(ctx.get("verified", False)),
            }
            p = artifact_path("item_manifest.json")
            toolbelt.call("make_manifest", p, payload)
            outputs["item_manifest_path"] = str(p)
        else:
            status = "fail"
            outputs["error"] = f"Unknown task kind: {task.kind}"
    except Exception as e:
        status = "fail"
        outputs["error"] = f"{type(e).__name__}: {e}"

    ended = ms()
    return TaskResult(
        status=status,
        outputs=outputs,
        gates=gates,
        started_ms=started,
        ended_ms=ended,
        tool_allowlist=toolbelt.allowed_tools,
    )


def make_item_tasks(item: Dict[str, Any]) -> Dict[str, Task]:
    # Small fixed DAG for the demo
    return {
        "t_plan": Task(id="t_plan", kind="plan", deps=[], inputs={}, allowlist=[]),
        "t_draft": Task(id="t_draft", kind="draft", deps=["t_plan"], inputs={}, allowlist=["fs_write"]),
        "t_verify": Task(id="t_verify", kind="verify", deps=["t_draft"], inputs={}, allowlist=[]),
        "t_repair": Task(id="t_repair", kind="repair", deps=["t_verify"], inputs={}, allowlist=["fs_write"]),
        "t_verify2": Task(id="t_verify2", kind="verify", deps=["t_repair"], inputs={}, allowlist=[]),
        "t_bundle": Task(id="t_bundle", kind="bundle", deps=["t_verify2"], inputs={}, allowlist=["make_manifest"]),
    }


def write_dot(graph: Dict[str, Dict[str, Any]], dot_path: Path) -> None:
    """
    graph: {task_id: {kind, deps, status}}
    """
    # color by status
    color = {
        "pass": "palegreen",
        "fail": "lightcoral",
        "skipped": "lightgray",
        "pending": "white",
        "running": "lightyellow",
    }
    lines = []
    lines.append("digraph run {")
    lines.append('  rankdir="LR";')
    lines.append('  node [shape=box, style="rounded,filled", fontname="Helvetica"];')
    for tid, info in graph.items():
        st = info.get("status", "pending")
        fill = color.get(st, "white")
        label = f"{tid}\\n{info.get('kind')}"
        lines.append(f'  "{tid}" [label="{label}", fillcolor="{fill}"];')
    for tid, info in graph.items():
        for d in info.get("deps", []):
            lines.append(f'  "{d}" -> "{tid}";')
    lines.append("}")
    write_text(dot_path, "\n".join(lines) + "\n")


def load_state(state_path: Path) -> Dict[str, Any]:
    """Load backlog processing state."""
    if state_path.exists():
        return read_json(state_path)
    return {"processed_ids": [], "runs": []}


def save_state(state_path: Path, state: Dict[str, Any]) -> None:
    """Save backlog processing state."""
    write_json(state_path, state)


def get_next_item(items: List[Dict[str, Any]], processed_ids: List[str]) -> Optional[Dict[str, Any]]:
    """Get the next unprocessed item from the backlog."""
    for item in items:
        if item["id"] not in processed_ids:
            return item
    return None


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser(
        description="Phase -1 RLM Orchestrator Demo",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 engine.py run backlog.json           # Process first item
  python3 engine.py run backlog.json --next    # Process next unprocessed item
  python3 engine.py run backlog.json --item b2 # Process specific item by ID
  python3 engine.py run backlog.json --all     # Process all items
  python3 engine.py status backlog.json        # Show backlog status
  python3 engine.py reset backlog.json         # Reset state (mark all unprocessed)
        """
    )
    ap.add_argument("cmd", choices=["run", "status", "reset"], help="command to execute")
    ap.add_argument("backlog", help="path to backlog.json")
    ap.add_argument("--runs-dir", default="runs", help="runs output directory")
    ap.add_argument("--next", action="store_true", help="process next unprocessed item")
    ap.add_argument("--item", type=str, help="process specific item by ID")
    ap.add_argument("--all", action="store_true", help="process all unprocessed items")
    args = ap.parse_args()

    backlog_path = Path(args.backlog)
    backlog = read_json(backlog_path)
    items: List[Dict[str, Any]] = backlog["items"]

    # State file tracks processed items
    state_path = backlog_path.parent / f".{backlog_path.stem}_state.json"
    state = load_state(state_path)

    # Handle status command
    if args.cmd == "status":
        print(f"Backlog: {backlog_path}")
        print(f"State file: {state_path}")
        print(f"\nItems ({len(items)} total):")
        for item in items:
            status = "DONE" if item["id"] in state["processed_ids"] else "pending"
            marker = "[x]" if status == "DONE" else "[ ]"
            print(f"  {marker} {item['id']}: {item['title']} ({item['type']})")
        processed = len(state["processed_ids"])
        remaining = len(items) - processed
        print(f"\nProgress: {processed}/{len(items)} processed, {remaining} remaining")
        return

    # Handle reset command
    if args.cmd == "reset":
        state = {"processed_ids": [], "runs": []}
        save_state(state_path, state)
        print(f"Reset state: {state_path}")
        print("All items marked as unprocessed.")
        return

    # Determine which item(s) to process
    items_to_process: List[Dict[str, Any]] = []

    if args.item:
        # Process specific item by ID
        item = next((i for i in items if i["id"] == args.item), None)
        if item is None:
            print(f"ERROR: Item '{args.item}' not found in backlog.")
            print(f"Available IDs: {[i['id'] for i in items]}")
            return
        items_to_process = [item]
    elif args.all:
        # Process all unprocessed items
        items_to_process = [i for i in items if i["id"] not in state["processed_ids"]]
        if not items_to_process:
            print("All items already processed! Use --item to reprocess or 'reset' to start over.")
            return
    elif args.next:
        # Process next unprocessed item
        item = get_next_item(items, state["processed_ids"])
        if item is None:
            print("All items already processed! Use 'reset' to start over.")
            return
        items_to_process = [item]
    else:
        # Default: process first item (original behavior)
        items_to_process = [items[0]]

    # Process each item
    for item in items_to_process:
        print(f"\n{'='*60}")
        print(f"Processing: {item['id']} - {item['title']} ({item['type']})")
        print(f"{'='*60}\n")

        run_id = now_id()
        run_dir = Path(args.runs_dir) / run_id
        mkdirp(run_dir / "artifacts")
        mkdirp(run_dir / "logs")

        run_manifest: Dict[str, Any] = {
            "run_id": run_id,
            "started_at": datetime.now().isoformat(),
            "backlog_path": str(backlog_path),
            "item_id": item["id"],
            "items": [],
            "incidents": [],
        }

        all_incidents: List[Incident] = []
        tasks = make_item_tasks(item)
        order = topo_sort(tasks)

        # execution context shared across tasks (tiny on purpose)
        ctx: Dict[str, Any] = {
            "item": item,
            "attempt": 1,
        }

        graph_info: Dict[str, Dict[str, Any]] = {
            tid: {"kind": tasks[tid].kind, "deps": tasks[tid].deps, "status": "pending"}
            for tid in tasks
        }

        results: Dict[str, TaskResult] = {}

        for tid in order:
            graph_info[tid]["status"] = "running"
            tr = run_task(tasks[tid], ctx, run_dir)
            results[tid] = tr
            graph_info[tid]["status"] = tr.status

            # Update ctx based on outputs
            ctx.update(tr.outputs)

            # After verify steps, decide repair and capture incidents
            if tasks[tid].kind == "verify":
                ok = bool(tr.outputs.get("ok", False))
                if not ok:
                    failures = tr.gates
                    ctx["needs_repair"] = True
                    ctx["failures"] = [asdict(g) for g in failures]
                    for g in failures:
                        if not g.ok:
                            all_incidents.append(Incident(
                                task_id=tid,
                                gate=g.gate,
                                expected=g.expected,
                                observed=g.observed,
                                suggested_fix="Add/adjust repair logic or tighten prompts/tools for this task.",
                            ))
                else:
                    # if verify passes, no repair needed (but we still run repair task which will be skipped)
                    ctx["needs_repair"] = False
                    ctx["failures"] = []
                # Track whether final verify passed
                if tid == "t_verify2":
                    ctx["verified"] = ok

            # If an earlier task fails hard (tool error, crash), stop
            if tr.status == "fail" and tasks[tid].kind not in ("verify",):
                break

            # Increment attempt after repair ran (so a later draft step could differ; in this DAG draft is only once)
            if tasks[tid].kind == "repair" and tr.status != "skipped":
                ctx["attempt"] = int(ctx.get("attempt", 1)) + 1

        # Write artifacts: graph, manifests, report
        write_dot(graph_info, run_dir / "graph.dot")

        # Minimal report
        report_lines = []
        report_lines.append(f"# Run {run_id}")
        report_lines.append("")
        report_lines.append(f"Processed backlog item: **{item['title']}** (`{item['type']}`)")
        report_lines.append("")
        report_lines.append("## Task results")
        for tid in order:
            tr = results.get(tid)
            if not tr:
                continue
            dur = tr.ended_ms - tr.started_ms
            report_lines.append(f"- `{tid}` ({tasks[tid].kind}): **{tr.status}** ({dur} ms) tools={tr.tool_allowlist}")
            for g in tr.gates:
                report_lines.append(f"  - gate `{g.gate}`: {'PASS' if g.ok else 'FAIL'} (expected: {g.expected}; observed: {g.observed})")
        report_lines.append("")
        report_lines.append("## Incidents")
        if not all_incidents:
            report_lines.append("- (none)")
        else:
            for inc in all_incidents:
                report_lines.append(f"- task `{inc.task_id}` gate `{inc.gate}` expected: {inc.expected} observed: {inc.observed}")
        report_lines.append("")
        report_lines.append("## Next: render the DAG")
        report_lines.append("If you have Graphviz installed:")
        report_lines.append("")
        report_lines.append("```bash")
        report_lines.append(f"dot -Tsvg {run_dir/'graph.dot'} > {run_dir/'graph.svg'}")
        report_lines.append("```")
        report_lines.append("")
        write_text(run_dir / "report.md", "\n".join(report_lines))

        run_manifest["items"].append({
            "title": item["title"],
            "type": item["type"],
            "verified": bool(ctx.get("verified", False)),
            "graph_dot": str(run_dir / "graph.dot"),
            "report_md": str(run_dir / "report.md"),
            "artifacts_dir": str(run_dir / "artifacts"),
        })
        run_manifest["incidents"] = [asdict(i) for i in all_incidents]

        write_json(run_dir / "manifest.json", run_manifest)
        write_json(run_dir / "incidents.json", [asdict(i) for i in all_incidents])

        # Update state - mark item as processed
        if item["id"] not in state["processed_ids"]:
            state["processed_ids"].append(item["id"])
        state["runs"].append({
            "run_id": run_id,
            "item_id": item["id"],
            "verified": bool(ctx.get("verified", False)),
            "incidents": len(all_incidents),
        })
        save_state(state_path, state)

        # Render SVG if graphviz available
        import subprocess
        try:
            subprocess.run(
                ["dot", "-Tsvg", str(run_dir / "graph.dot"), "-o", str(run_dir / "graph.svg")],
                capture_output=True,
                check=True,
            )
            svg_msg = f"- graph:  {run_dir/'graph.svg'}"
        except (subprocess.CalledProcessError, FileNotFoundError):
            svg_msg = f"- graph:  {run_dir/'graph.dot'} (install graphviz to render SVG)"

        print(f"\nOK: wrote run bundle to {run_dir}")
        print(f"- report: {run_dir/'report.md'}")
        print(svg_msg)
        print(f"- manifest: {run_dir/'manifest.json'}")
        verified_str = "VERIFIED" if ctx.get("verified") else "NOT VERIFIED"
        print(f"- status: {verified_str} ({len(all_incidents)} incident(s))")

    # Summary if multiple items processed
    if len(items_to_process) > 1:
        print(f"\n{'='*60}")
        print(f"Processed {len(items_to_process)} items.")
        print(f"{'='*60}")


if __name__ == "__main__":
    main()
