#!/usr/bin/env python3
"""
Generate DOT files for each frame of the DAG animation.

Each frame represents a state in the DAG execution:
- Nodes transition: pending -> running -> pass/fail
- Includes text overlays for incidents and results
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class FrameSpec:
    """Specification for a single animation frame."""
    frame_num: int
    title: str
    subtitle: str
    node_states: Dict[str, str]  # node_id -> "pending"|"running"|"pass"|"fail"|"skipped"
    highlight_node: Optional[str] = None
    overlay_text: Optional[str] = None
    overlay_type: str = "info"  # "info"|"error"|"success"
    duration_ms: int = 1000  # How long this frame should display


# Color palette
COLORS = {
    "pending": "#4a5568",      # gray
    "running": "#fbbf24",      # yellow
    "pass": "#4ade80",         # green
    "fail": "#ef4444",         # red
    "skipped": "#9ca3af",      # light gray
    "bg": "#1a1a2e",           # dark blue
    "text": "#ffffff",         # white
    "accent": "#e94560",       # pink/red accent
}

# Node definitions
NODES = ["t_plan", "t_draft", "t_verify", "t_repair", "t_verify2", "t_bundle"]
NODE_LABELS = {
    "t_plan": "Plan",
    "t_draft": "Draft",
    "t_verify": "Verify",
    "t_repair": "Repair",
    "t_verify2": "Verify2",
    "t_bundle": "Bundle",
}
EDGES = [
    ("t_plan", "t_draft"),
    ("t_draft", "t_verify"),
    ("t_verify", "t_repair"),
    ("t_repair", "t_verify2"),
    ("t_verify2", "t_bundle"),
]


def generate_dot(spec: FrameSpec) -> str:
    """Generate DOT content for a frame."""
    lines = []
    lines.append("digraph G {")
    lines.append(f'  bgcolor="{COLORS["bg"]}";')
    lines.append("  rankdir=LR;")
    lines.append("  pad=0.5;")
    lines.append("  nodesep=0.8;")
    lines.append("  ranksep=1.0;")
    lines.append("")

    # Graph title as label
    lines.append(f'  label=<<FONT COLOR="{COLORS["text"]}" POINT-SIZE="24"><B>{spec.title}</B></FONT><BR/>')
    lines.append(f'         <FONT COLOR="{COLORS["text"]}" POINT-SIZE="14">{spec.subtitle}</FONT>>;')
    lines.append("  labelloc=t;")
    lines.append("")

    # Node defaults
    lines.append("  node [")
    lines.append("    shape=box,")
    lines.append("    style=\"rounded,filled\",")
    lines.append("    fontname=\"Helvetica-Bold\",")
    lines.append("    fontsize=16,")
    lines.append("    width=1.5,")
    lines.append("    height=0.8,")
    lines.append("    penwidth=2")
    lines.append("  ];")
    lines.append("")

    # Edge defaults
    lines.append("  edge [")
    lines.append(f'    color="{COLORS["text"]}",')
    lines.append("    penwidth=2,")
    lines.append("    arrowsize=0.8")
    lines.append("  ];")
    lines.append("")

    # Generate nodes
    for node_id in NODES:
        state = spec.node_states.get(node_id, "pending")
        fill_color = COLORS[state]

        # Text color: dark for light backgrounds, light for dark
        if state in ("running", "pass"):
            font_color = "#1a1a2e"
        else:
            font_color = "#ffffff"

        # Highlight effect for active node
        penwidth = 4 if node_id == spec.highlight_node else 2
        pencolor = COLORS["accent"] if node_id == spec.highlight_node else fill_color

        label = NODE_LABELS[node_id]

        # Add state indicator to label
        if state == "running":
            label = f"{label}\\n[...]"
        elif state == "pass":
            label = f"{label}\\n[OK]"
        elif state == "fail":
            label = f"{label}\\n[FAIL]"
        elif state == "skipped":
            label = f"{label}\\n[skip]"

        lines.append(f'  {node_id} [')
        lines.append(f'    label="{label}",')
        lines.append(f'    fillcolor="{fill_color}",')
        lines.append(f'    fontcolor="{font_color}",')
        lines.append(f'    penwidth={penwidth},')
        lines.append(f'    color="{pencolor}"')
        lines.append("  ];")

    lines.append("")

    # Generate edges
    for src, dst in EDGES:
        lines.append(f"  {src} -> {dst};")

    lines.append("}")

    return "\n".join(lines)


def generate_overlay_html(spec: FrameSpec) -> Optional[str]:
    """Generate HTML overlay content for ImageMagick."""
    if not spec.overlay_text:
        return None

    bg_color = {
        "info": "#0f3460",
        "error": "#7f1d1d",
        "success": "#14532d",
    }.get(spec.overlay_type, "#0f3460")

    border_color = {
        "info": "#3b82f6",
        "error": "#ef4444",
        "success": "#4ade80",
    }.get(spec.overlay_type, "#3b82f6")

    return f"""<div style="
        background: {bg_color};
        border: 3px solid {border_color};
        border-radius: 12px;
        padding: 20px;
        color: white;
        font-family: sans-serif;
        font-size: 18px;
        max-width: 600px;
        text-align: center;
    ">{spec.overlay_text}</div>"""


def create_frame_sequence() -> List[FrameSpec]:
    """Create the sequence of frames for the animation."""
    frames = []
    frame_num = 0

    def all_pending():
        return {n: "pending" for n in NODES}

    def with_state(base: Dict[str, str], node: str, state: str) -> Dict[str, str]:
        result = base.copy()
        result[node] = state
        return result

    # Frame 0: Title card
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="RLM Phase -1",
        subtitle="DAG Execution Animation",
        node_states=all_pending(),
        duration_ms=2000,
    ))
    frame_num += 1

    # Frame 1: All pending
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Backlog Item: Haiku",
        subtitle="All tasks pending...",
        node_states=all_pending(),
        duration_ms=1500,
    ))
    frame_num += 1

    # Frame 2: Plan running
    states = all_pending()
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Step 1: Plan",
        subtitle="Converting backlog item to plan (no tools)",
        node_states=with_state(states, "t_plan", "running"),
        highlight_node="t_plan",
        duration_ms=1000,
    ))
    frame_num += 1

    # Frame 3: Plan pass
    states = with_state(states, "t_plan", "pass")
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Step 1: Plan",
        subtitle="Plan created successfully",
        node_states=states,
        overlay_text="Plan: type=haiku, constraints={lines: 3}",
        overlay_type="success",
        duration_ms=1200,
    ))
    frame_num += 1

    # Frame 4: Draft running
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Step 2: Draft",
        subtitle="Generating content (tools: fs_write)",
        node_states=with_state(states, "t_draft", "running"),
        highlight_node="t_draft",
        duration_ms=1000,
    ))
    frame_num += 1

    # Frame 5: Draft pass
    states = with_state(states, "t_draft", "pass")
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Step 2: Draft",
        subtitle="Draft written to artifacts/draft.txt",
        node_states=states,
        overlay_text="Draft: 4 lines (intentionally wrong!)",
        overlay_type="info",
        duration_ms=1200,
    ))
    frame_num += 1

    # Frame 6: Verify running
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Step 3: Verify",
        subtitle="Running verification gates...",
        node_states=with_state(states, "t_verify", "running"),
        highlight_node="t_verify",
        duration_ms=1000,
    ))
    frame_num += 1

    # Frame 7: Verify FAIL!
    states = with_state(states, "t_verify", "fail")
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Step 3: Verify",
        subtitle="VERIFICATION FAILED!",
        node_states=states,
        highlight_node="t_verify",
        overlay_text="Gate: haiku_lines FAILED\\nExpected: 3 lines | Observed: 4 lines",
        overlay_type="error",
        duration_ms=2000,
    ))
    frame_num += 1

    # Frame 8: Incident created
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Incident Created",
        subtitle="Failure recorded for continuous improvement",
        node_states=states,
        overlay_text="Incident #1: haiku_lines gate failed\\nSuggested fix: Adjust repair logic",
        overlay_type="error",
        duration_ms=1500,
    ))
    frame_num += 1

    # Frame 9: Repair running
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Step 4: Repair",
        subtitle="Attempting to fix the issue...",
        node_states=with_state(states, "t_repair", "running"),
        highlight_node="t_repair",
        duration_ms=1000,
    ))
    frame_num += 1

    # Frame 10: Repair pass
    states = with_state(states, "t_repair", "pass")
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Step 4: Repair",
        subtitle="Content repaired!",
        node_states=states,
        overlay_text="Before: 4 lines -> After: 3 lines",
        overlay_type="success",
        duration_ms=1500,
    ))
    frame_num += 1

    # Frame 11: Verify2 running
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Step 5: Re-Verify",
        subtitle="Running verification gates again...",
        node_states=with_state(states, "t_verify2", "running"),
        highlight_node="t_verify2",
        duration_ms=1000,
    ))
    frame_num += 1

    # Frame 12: Verify2 pass
    states = with_state(states, "t_verify2", "pass")
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Step 5: Re-Verify",
        subtitle="VERIFICATION PASSED!",
        node_states=states,
        highlight_node="t_verify2",
        overlay_text="Gate: haiku_lines PASSED\\nObserved: 3 lines (correct!)",
        overlay_type="success",
        duration_ms=1500,
    ))
    frame_num += 1

    # Frame 13: Bundle running
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Step 6: Bundle",
        subtitle="Creating run manifest...",
        node_states=with_state(states, "t_bundle", "running"),
        highlight_node="t_bundle",
        duration_ms=1000,
    ))
    frame_num += 1

    # Frame 14: Bundle pass - all complete
    states = with_state(states, "t_bundle", "pass")
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Step 6: Bundle",
        subtitle="Run bundle created!",
        node_states=states,
        overlay_text="Artifacts: draft.txt, manifest.json, graph.svg",
        overlay_type="success",
        duration_ms=1500,
    ))
    frame_num += 1

    # Frame 15: Complete summary
    frames.append(FrameSpec(
        frame_num=frame_num,
        title="Execution Complete",
        subtitle="Item verified with self-healing",
        node_states=states,
        overlay_text="Status: VERIFIED | Incidents: 1 (repaired)\\nThe system detected and fixed its own mistake!",
        overlay_type="success",
        duration_ms=3000,
    ))
    frame_num += 1

    return frames


def main():
    import argparse

    ap = argparse.ArgumentParser(description="Generate DOT frames for DAG animation")
    ap.add_argument("--output-dir", "-o", default="frames", help="Output directory for DOT files")
    ap.add_argument("--manifest", "-m", action="store_true", help="Also write frames.json manifest")
    args = ap.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    frames = create_frame_sequence()
    manifest = []

    for spec in frames:
        # Generate DOT file
        dot_content = generate_dot(spec)
        dot_path = output_dir / f"frame_{spec.frame_num:03d}.dot"
        dot_path.write_text(dot_content, encoding="utf-8")

        # Generate overlay text file if needed
        if spec.overlay_text:
            overlay_path = output_dir / f"frame_{spec.frame_num:03d}_overlay.txt"
            overlay_path.write_text(spec.overlay_text, encoding="utf-8")

        manifest.append({
            "frame_num": spec.frame_num,
            "dot_file": dot_path.name,
            "title": spec.title,
            "subtitle": spec.subtitle,
            "duration_ms": spec.duration_ms,
            "has_overlay": spec.overlay_text is not None,
            "overlay_type": spec.overlay_type if spec.overlay_text else None,
        })

        print(f"Generated: {dot_path.name} ({spec.title})")

    if args.manifest:
        manifest_path = output_dir / "frames.json"
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"\nManifest: {manifest_path}")

    print(f"\nGenerated {len(frames)} frames in {output_dir}/")


if __name__ == "__main__":
    main()
